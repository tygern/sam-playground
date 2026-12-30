"""One local, checkpointed microscopy experiment batch. Run with uv run overnight.py."""

import csv
import fcntl
import json
import logging
import os
import shutil
import signal
import subprocess
import sys
import threading
import time

import cv2
import numpy as np
import tifffile
import yaml
from PIL import Image
from scipy.ndimage import gaussian_filter

import app
import night_power
import volumes
import whole

ROOT = app.ROOT
CONFIG = yaml.safe_load((ROOT / "experiments.yaml").read_text())
OUT = volumes.OUTPUT / CONFIG["batch"]
WEB = ROOT / "static/night"
BASE = {"SAM": CONFIG["sam"], "Cellpose": CONFIG["cellpose"]}
CFG = {}
for name, options in CONFIG["trials"].items():
    CFG[name] = (
        {**CFG.get(options.get("replay"), CONFIG["defaults"]), **options}
        if "model" not in options
        else options
    )


def save(path, text):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text)
    tmp.replace(path)


def arrays(path, **values):
    tmp = path.with_suffix(".tmp")
    with tmp.open("wb") as f:
        np.savez(f, **values)
    tmp.replace(path)


def grid(h, w, size, overlap):
    ys, xs = whole.starts(h, size, overlap), whole.starts(w, size, overlap)
    return [
        (y, x, ys[i - 1] + size - y if i else 0, xs[j - 1] + size - x if j else 0)
        for i, y in enumerate(ys)
        for j, x in enumerate(xs)
    ]


def labels(name):
    if name in BASE:
        return np.load(volumes.OUTPUT / BASE[name] / "labels.npy", mmap_mode="r")
    return tifffile.memmap(OUT / name / "labels.ome.tif", mode="r")


def preprocess(tile, method, bounds):
    if method == "fixed8":
        return np.repeat(tile, 3, axis=-1)
    raw = tile[..., 0]
    lo, hi = (
        bounds
        if method == "global"
        else np.percentile(raw.ravel()[:: max(1, raw.size // 200000)], [1, 99.8])
    )
    gray = np.clip(
        (raw.astype("f") - np.float32(lo)) * np.float32(255 / max(hi - lo, 1e-8)),
        0,
        255,
    ).astype("uint8")

    def enhance(stack):
        clahe = cv2.createCLAHE(clipLimit=2, tileGridSize=(8, 8))
        return np.stack([clahe.apply(img) for img in stack])

    if method in ("subtract", "subtract_clahe", "filters"):
        sub = np.stack([cv2.subtract(a, cv2.GaussianBlur(a, (0, 0), 12)) for a in gray])
        if method == "filters":
            return np.stack([gray, enhance(gray), sub], axis=-1)
        gray = sub
    if method in ("clahe", "subtract_clahe"):
        gray = enhance(gray)
    if method == "gamma":
        gray = (255 * (gray.astype("f") / 255) ** 0.6).astype("uint8")
    if method in ("projection", "adjacent"):
        prev = np.concatenate([gray[:1], gray[:-1]])
        following = np.concatenate([gray[1:], gray[-1:]])
        window = np.stack([prev, gray, following], axis=-1)
        if method == "adjacent":
            return window
        return np.stack(
            [gray, window.max(-1), window.mean(-1).astype("uint8")], axis=-1
        )
    return np.repeat(gray[..., None], 3, axis=-1)


def infer_tile(path, images, prompt):
    import zlib

    # Sparse masks compress well after bit packing. Store each plane separately.
    values = {}
    for z, plane in enumerate(images):
        result = app.predictor().predict(
            Image.fromarray(plane), text_prompt=prompt, score_threshold=0.05
        )
        values[f"s{z}"] = np.asarray(result.scores)
        packed = np.packbits(np.asarray(result.masks, dtype=bool), axis=None)
        values[f"m{z}"] = np.frombuffer(zlib.compress(packed, 1), dtype="u1")
    arrays(path, **values)


def decode_tile(cache, z, h, w, cfg):
    import zlib

    scores = cache[f"s{z}"]
    bits = np.frombuffer(zlib.decompress(cache[f"m{z}"]), dtype="u1")
    masks = np.unpackbits(bits, count=len(scores) * h * w).reshape(len(scores), h, w)
    current = np.zeros((h, w), dtype=np.uint32)
    for n, i in enumerate(np.argsort(scores), 1):
        if scores[i] <= cfg["confidence"]:
            continue
        pixels = np.count_nonzero(masks[i])
        if cfg["min_pixels"] <= pixels <= cfg["max_area"] * h * w:
            current[masks[i] > 0] = n
    return current


def occupancy(v):
    counts = np.stack([np.bincount(p.ravel(), minlength=int(v.max()) + 1) for p in v])
    return counts.sum(0), np.count_nonzero(counts, axis=0)


def dice(a, b):
    common = sum(np.count_nonzero((x != 0) & (y != 0)) for x, y in zip(a, b))
    return round(2 * common / max(1, np.count_nonzero(a) + np.count_nonzero(b)), 4)


def crossings(v, tiles):
    ratios = []
    for axis in (1, 2):
        seams = sorted({t[axis - 1] + t[axis + 1] // 2 for t in tiles if t[axis + 1]})
        if not seams:
            continue
        a = v.take(np.array(seams) - 1, axis=axis)
        b = v.take(seams, axis=axis)
        valid = (a > 0) & (b > 0)
        if valid.any():
            ratios.append(np.mean(a[valid] != b[valid]))
    return round(float(np.mean(ratios)), 4) if ratios else None


class Batch:
    require_ac = True
    output = OUT
    web = WEB
    progress_path = WEB / "progress.json"
    metrics_path = WEB / "metrics.csv"

    def __init__(self):
        self.state = json.loads(self.progress_path.read_text())
        self.rows = self.state["rows"]
        self.request = volumes.Analysis(
            **json.loads((volumes.OUTPUT / BASE["SAM"] / "settings.json").read_text())
        )
        cp = json.loads(
            (volumes.OUTPUT / BASE["Cellpose"] / "settings.json").read_text()
        )
        assert all(
            cp[k] == v
            for k, v in self.request.model_dump().items()
            if k
            in (
                "series",
                "t",
                "channels",
                "file",
                "x",
                "y",
                "width",
                "height",
                "scale",
                "first",
                "last",
            )
        )
        with self.request.open() as lif:
            a = self.request.image(lif)
            self.spacing = volumes.describe(a)["spacing"]
            self.data = np.stack(
                [
                    self.request.read(a, z)
                    for z in range(self.request.first, self.request.last + 1)
                ]
            )
        self.bounds = np.percentile(
            self.data.ravel()[:: max(1, self.data.size // 200000)], [1, 99.8]
        )
        self.cp = labels("Cellpose")
        self.sam = labels("SAM")
        assert self.cp.shape == self.sam.shape == self.data.shape[:3]
        self.last_power = 0

    def update(self, **kwargs):
        self.state.update(kwargs, updated=time.time())
        save(self.progress_path, json.dumps(self.state, indent=2))

    def checkpoint(self, name, done, total, phase):
        if time.time() - self.last_power > 15:
            while self.require_ac and not ac():
                self.update(phase="Waiting for AC power")
                time.sleep(15)
            self.last_power = time.time()
            if shutil.disk_usage(OUT).free < 12 * 1024**3:
                raise SystemExit("Less than 12 GiB free")
        self.update(current=name, done=done, total=total, phase=phase)

    def cell(self, name, cfg, tiles, size):
        result = np.zeros(self.cp.shape, np.uint32)
        last = 0
        folder = self.output / cfg.get("flows", "flows")
        folder.mkdir(exist_ok=True)
        model = volumes.cellpose()
        for i, (y, x, top, left) in enumerate(tiles):
            path = folder / f"{i}.npz"
            self.checkpoint(
                name,
                i,
                len(tiles),
                "Reusing Cellpose flows"
                if path.exists()
                else "Computing Cellpose 3D flows",
            )
            block = self.data[:, y : y + size, x : x + size]
            if not path.exists():
                flows = model.eval(
                    block.copy(),
                    channel_axis=3,
                    z_axis=0,
                    do_3D=True,
                    anisotropy=self.spacing[2] / self.spacing[0],
                    compute_masks=False,
                )[1]
                arrays(path, d=flows[1], p=flows[2])
                del flows
            with np.load(path) as cache:
                d, p = cache["d"], cache["p"]
            if "smoothing" in cfg:
                d = gaussian_filter(d, [0, *cfg["smoothing"]])
            masks = model._compute_masks(
                block.shape,
                d,
                p,
                niter=200,
                do_3D=True,
                cellprob_threshold=cfg["threshold"],
            )
            last = whole.merge(
                result[:, y : y + size, x : x + size], masks, top, left, last
            )
        return result

    def segment(self, name, cfg, tiles, size):
        result = np.zeros(self.cp.shape, np.uint32)
        ids = [0] * len(result)
        folder = self.output / cfg.get("replay", name) / "tiles"
        folder.mkdir(parents=True, exist_ok=True)
        for i, (y, x, top, left) in enumerate(tiles):
            path = folder / f"{i}.npz"
            self.checkpoint(
                name,
                i,
                len(tiles),
                "Replaying saved masks" if path.exists() else "Running SAM 3.1",
            )
            tile = self.data[:, y : y + size, x : x + size]
            if not path.exists():
                images = preprocess(tile, cfg["method"], self.bounds)
                infer_tile(path, images, cfg["prompt"])
            with np.load(path) as cache:
                for z in range(len(result)):
                    plane = decode_tile(cache, z, *tile.shape[1:3], cfg)
                    ids[z] = whole.merge(
                        result[z, y : y + size, x : x + size], plane, top, left, ids[z]
                    )
        last = 0
        for z in range(len(result)):
            result[z], last = volumes.link(
                result[z - 1] if z else None, result[z], last, cfg["iou"]
            )
        if cfg["persistence"] > 1:
            _, planes = occupancy(result)
            result[planes[result] < cfg["persistence"]] = 0
        if "consensus" in cfg:
            a, b = map(labels, cfg["consensus"])
            for z in range(len(result)):
                result[z][(a[z] == 0) & (b[z] == 0)] = 0
        return result

    def hybrid(self, cfg):
        source = labels(cfg["source"])
        count, planes = occupancy(source)
        overlaps = sum(
            np.bincount(s[c > 0], minlength=len(count)) for s, c in zip(source, self.cp)
        )
        keep = (
            (count >= cfg["min_voxels"])
            & (planes >= cfg["min_planes"])
            & (overlaps <= cfg["max_overlap"] * count)
        )
        keep[0] = False
        merged = self.cp.astype("uint32")
        offset = int(merged.max())
        for c, s in zip(merged, source):
            add = (c == 0) & keep[s]
            c[add] = s[add] + offset
        return merged

    def preview(self, name, v):
        for field, (x, y) in CONFIG["fields"].items():
            for z, plane in enumerate(v):
                crop = np.s_[y : y + 256, x : x + 256]
                ids = plane[crop].astype("float32")
                if name == "Cellpose":
                    raw = np.clip(
                        self.data[z, :, :, 0][crop].astype("f")
                        * 255
                        / max(1, self.bounds[1]),
                        0,
                        255,
                    )
                    Image.fromarray(raw.astype("uint8")).save(
                        self.web / f"raw-{field}-{z}.png"
                    )
                edge = (ids != cv2.erode(ids, np.ones((3, 3), "u1"))) & (ids > 0)
                Image.fromarray((edge * 255).astype("uint8")).convert("1").save(
                    self.web / f"{name}-{field}-{z}.png"
                )

    def finish(self, name, v, cfg, tiles, seconds):
        self.update(phase="Measuring and exporting", done=len(tiles), total=len(tiles))
        counts, planes = occupancy(v)
        ids = np.flatnonzero(counts[1:]) + 1
        voxel = float(np.prod(self.spacing))
        folder = self.output / name
        folder.mkdir(exist_ok=True)
        if name not in BASE:
            tmp = folder / "writing.ome.tif"
            tifffile.imwrite(
                tmp,
                v,
                photometric="minisblack",
                metadata={
                    "axes": "ZYX",
                    **{"PhysicalSize" + a: n for a, n in zip("XYZ", self.spacing)},
                    **{"PhysicalSize" + a + "Unit": "µm" for a in "XYZ"},
                },
            )
            tmp.replace(folder / "labels.ome.tif")
        save(
            folder / "settings.json",
            json.dumps(
                {
                    "source": self.request.file,
                    "channels": self.request.channels,
                    "series": self.request.series,
                    "first": self.request.first,
                    "last": self.request.last,
                    "parameters": cfg,
                },
                indent=2,
            ),
        )
        with (folder / "objects.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["label", "voxels", "planes", "volume_um3"])
            writer.writerows(
                (i, counts[i], planes[i], round(counts[i] * voxel, 4)) for i in ids
            )
        self.preview(name, v)
        row = self.rows[name]
        row.update(
            count=len(ids),
            single=round(float(np.mean(planes[ids] == 1)), 4) if len(ids) else None,
            median=round(float(np.median(counts[ids]) * voxel), 2)
            if len(ids)
            else None,
            coverage=round(float(counts[ids].sum() / v.size), 4),
            dice=dice(v, self.cp),
            seams=crossings(v, tiles),
            seconds=round(seconds, 1),
            state="done",
        )
        self.update(phase="Saved")
        columns = [
            "name",
            "count",
            "single",
            "median",
            "coverage",
            "dice",
            "seams",
            "seconds",
        ]
        with self.metrics_path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            for key, r in self.rows.items():
                if r["state"] == "done":
                    writer.writerow([key] + [r[k] for k in columns[1:]])

    def run(self):
        for name, row in self.rows.items():
            if row["state"] in ("done", "error"):
                continue
            self.checkpoint(name, 0, 0, "Preparing")
            cfg = row["settings"]
            cp = cfg.get("model") == "cellpose"
            size = cfg.get("size", 1024)
            tiles = grid(*self.cp.shape[1:], size, cfg.get("overlap", 96))
            started = row.setdefault("started", time.time())
            row["state"] = "running"
            try:
                if name in BASE:
                    result = labels(name)
                    seconds = json.loads(
                        (volumes.OUTPUT / BASE[name] / "status.json").read_text()
                    )["seconds"]
                else:
                    if cp:
                        result = self.cell(name, cfg, tiles, size)
                    elif cfg.get("model") == "hybrid":
                        result = self.hybrid(cfg)
                        tiles = []
                    else:
                        result = self.segment(name, cfg, tiles, size)
                    seconds = time.time() - started
                self.finish(name, result, cfg, tiles, seconds)
                del result
            except Exception as error:
                logging.getLogger(__name__).exception("Trial %s failed", name)
                row.update(state="error", error=str(error)[:160])
                self.update(phase="Trial failed")
        self.update(current=None, phase="Finished", done=0, total=0)


def ac():
    return "AC Power" in subprocess.check_output(["pmset", "-g", "batt"], text=True)


def supervise():
    OUT.mkdir(exist_ok=True, parents=True)
    WEB.mkdir(exist_ok=True, parents=True)
    lock = (OUT / "lock").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    path = WEB / "progress.json"
    frozen = OUT / "experiments.yaml"
    if frozen.exists():
        previous = yaml.safe_load(frozen.read_text())
        previous.pop("max_hours", None)
        if previous != CONFIG:
            raise SystemExit("Configuration changed. Choose a new batch name.")
    save(frozen, yaml.safe_dump(CONFIG, sort_keys=False))
    if path.exists() and json.loads(path.read_text())["batch"] == CONFIG["batch"]:
        state = json.loads(path.read_text())
    else:
        configs = {
            "Cellpose": {"model": "cellpose", "threshold": 0},
            "SAM": CONFIG["defaults"],
            **CFG,
        }
        state = {
            "batch": CONFIG["batch"],
            "fields": CONFIG["fields"],
            "phase": "Waiting for AC power",
            "rows": {k: {"state": "queued", "settings": v} for k, v in configs.items()},
        }
        save(path, json.dumps(state))
    if state["phase"] == "Finished":
        return
    if "deadline" in state:
        del state["deadline"]
        save(path, json.dumps(state, indent=2))
    while not state.get("start"):
        if ac() and not any(
            j["state"] in ("queued", "running") for j in volumes.recent()
        ):
            state.update(
                start=time.time(),
                target=time.time() + CONFIG["hours"] * 3600,
                phase="Starting",
            )
            save(path, json.dumps(state))
        else:
            time.sleep(15)
    threading.Thread(target=night_power.watch, args=(os.getpid(),), daemon=True).start()
    for attempt in range(3):
        proc = subprocess.Popen([sys.executable, __file__, "work"])
        try:
            paused = False
            while proc.poll() is None:
                if ac() == paused:
                    proc.send_signal(signal.SIGCONT if paused else signal.SIGSTOP)
                    paused = not paused
                    if paused:
                        (WEB / "paused.txt").write_text("Waiting for AC power")
                    else:
                        (WEB / "paused.txt").unlink(missing_ok=True)
                time.sleep(5)
            if proc.returncode == 0:
                return
        finally:
            if proc.poll() is None:
                proc.terminate()
                if paused:
                    proc.send_signal(signal.SIGCONT)
            (WEB / "paused.txt").unlink(missing_ok=True)
            if proc.poll() is None:
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
        time.sleep(5)
    state = json.loads(path.read_text())
    state.update(phase="Interrupted", updated=time.time())
    for row in state["rows"].values():
        if row["state"] == "running":
            row["state"] = "partial"
    save(path, json.dumps(state))


if __name__ == "__main__":
    if sys.argv[1:] == ["work"]:
        Batch().run()
    else:
        supervise()
