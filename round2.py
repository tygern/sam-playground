"""Full-volume local preprocessing and hybrid comparison."""

import fcntl
import json
import logging
import re
import subprocess
import sys
import time

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

import overnight as old

WEB = old.WEB / "round2"
OUT = old.OUT.parent / "round-02"
# Gamma, Gaussian sigma XYZ. P0 bypasses the stretch too.
RECIPES = {
    "P0": (1, (0, 0, 0)),
    "P1": (2.5, (1, 1, 1)),
    "P2": (2.5, (0, 0, 0)),
    "P3": (1, (1, 1, 1)),
    "P4": (2.5, (1, 1, 0)),
    "P5": (2.5, (1, 1, 0.25)),
    "P6": (2, (1, 1, 1)),
    "P7": (3, (1, 1, 1)),
}
REFERENCES = ["Cellpose", "CP07", "D4", "H1"]
HYBRIDS = {
    "H2": "Fill empty space with D4 objects spanning ≥2 planes, ≥100 voxels and ≤5% overlap.",
    "H3": "Split Cellpose objects by 3D watershed using D4 seeds.",
    "H4": "Require separated peaks, an intensity dip and persistent daughters for D4 splits.",
    "H5": "Evaluate splits in either direction using raw intensity and depth support.",
    "H6": "Require CP07 support for D4 splits and merges.",
    "H7": "Require P1 and original D4 agreement on proposed splits.",
    "H8": "Combine conservative corrections with P1 support and D4 gap filling.",
}


def transform(data, key):
    if data.dtype != np.uint8 or data.shape[-1] != 1:
        raise ValueError("Expected single-channel 8-bit ZYXC stack")
    if key == "P0":
        return data
    gamma, xyz = RECIPES[key]
    f = (data[..., 0].astype("f") / 255) ** (1 / gamma) * 255
    if any(xyz):
        gaussian_filter(f, xyz[::-1], output=f)
    return np.rint(np.clip((f - 10) * (255 / 245), 0, 255)).astype("u1")[..., None]


def plan():
    rows = {}

    def add(name, desc, seconds, **cfg):
        rows[name] = {
            "state": "queued",
            "description": desc,
            "estimate": seconds,
            "settings": cfg,
        }

    def sam(p, small=False):
        cfg = {**old.CFG["D4"], "method": "fixed8", "recipe": p}
        if small:
            cfg.update(size=192)
        add(
            p + ("-D4-A2" if small else "-D4"),
            f"SAM · “white blob” · {cfg['size']} px",
            2304 if small else 1098,
            **cfg,
        )

    def cp(p):
        cfg = {"recipe": p, "model": "cellpose", "threshold": 0, "flows": p + "-flows"}
        add(p + "-CP", "Cellpose · 3D", 7228, **cfg)
        add(
            p + "-CP07",
            "Cellpose · smooth flows in XY",
            157,
            **cfg,
            smoothing=[0, 1, 1],
        )

    def hybrid(i):
        name = f"H{i}"
        add(name, HYBRIDS[name], 80, model="hybrid", variant=name)

    sam("P1")
    for i in range(2, 9):
        hybrid(i)
    cp("P1")
    sam("P4")
    sam("P0")
    cp("P4")
    sam("P1", True)
    for p in ["P5", "P2", "P3", "P6", "P7"]:
        sam(p)
    cp("P5")
    return rows


class Trial(old.Batch):
    require_ac = False
    web = WEB
    output = OUT
    progress_path = WEB / "progress.json"
    metrics_path = WEB / "metrics.csv"

    def execute(self, name):
        row = self.rows[name]
        cfg = row["settings"]
        p = cfg.get("recipe", "P0")
        row.update(state="running")
        started = row.setdefault("started", time.time())
        self.checkpoint(name, 0, 0, "Preparing " + p)
        original = self.data
        self.data = transform(original, p)
        if name == "P1-D4":
            for recipe in RECIPES:
                preview = self.data if recipe == p else transform(original, recipe)
                for field, (x, y) in self.state["fields"].items():
                    for z, plane in enumerate(preview):
                        Image.fromarray(plane[y : y + 256, x : x + 256, 0]).save(
                            WEB / f"{recipe}-{field}-{z}.png"
                        )
            del preview
        del original
        if cfg.get("model") == "hybrid":
            from hybrids import combine

            tiles = []
            result, changes = combine(
                name,
                self.data[..., 0],
                self.spacing,
                OUT,
                lambda a, b, c: self.checkpoint(name, a, b, c),
            )
            row.update(changes=changes)
            if name == "H8":
                from round2_review import build

                self.checkpoint(name, 0, 0, "Preparing disagreement review")
                self.state["cases"] = build(self.data[..., 0], result, OUT, WEB)
        else:
            size = cfg.get("size", 1024)
            tiles = old.grid(*self.cp.shape[1:], size, cfg.get("overlap", 96))
            method = self.cell if cfg.get("model") == "cellpose" else self.segment
            result = method(name, cfg, tiles, size)
        self.finish(name, result, cfg, tiles, time.time() - started)


def read():
    return json.loads(Trial.progress_path.read_text())


def write(state, **values):
    state.update(values, updated=time.time())
    old.save(Trial.progress_path, json.dumps(state, indent=2))


def supervise():
    OUT.mkdir(exist_ok=True)
    WEB.mkdir(exist_ok=True)
    lock = (OUT / "lock").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    rows = plan()
    config = json.dumps(
        {"recipes": RECIPES, "plan": rows, "source": old.CONFIG}, indent=2
    )
    frozen = OUT / "plan.json"
    if frozen.exists() and frozen.read_text() != config:
        raise ValueError("Plan changed. Use a separate output directory.")
    old.save(frozen, config)
    if not Trial.progress_path.exists():
        refs = {}
        for filename in ["progress.json", "cp-progress.json"]:
            refs.update(json.loads((old.WEB / filename).read_text())["rows"])
        start = time.time()
        write(
            {
                "batch": OUT.name,
                "fields": old.CONFIG["fields"],
                "recipes": RECIPES,
                "references": {k: refs[k] for k in REFERENCES},
                "rows": rows,
                "start": start,
                "target": start + 9.5 * 3600,
                "phase": "Starting",
            }
        )
    for name in rows:
        state = read()
        row = state["rows"][name]
        if row["state"] == "done":
            continue
        row.pop("error", None)
        row.update(state="running")
        write(state, current=name, phase="Loading", done=0, total=0)
        for attempt in range(2):
            print(time.ctime(), name, flush=True)
            proc = subprocess.Popen([sys.executable, __file__, name])
            try:
                while proc.poll() is None:
                    status = subprocess.check_output(["pmset", "-g", "batt"], text=True)
                    charge = re.search(r"(\d+)%", status)
                    level = int(charge[1]) if charge else 100
                    old.save(
                        WEB / "power.json",
                        json.dumps(
                            {"paused": False, "charge": level, "updated": time.time()}
                        ),
                    )
                    time.sleep(5)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait()
            if proc.returncode == 0:
                break
            state = read()
            row = state["rows"][name]
            row.setdefault("error", f"Worker exited {proc.returncode}")
            row["state"] = "error" if attempt else "retrying"
            write(state, phase=row["state"])
    state = read()
    failed = any(r["state"] != "done" for r in state["rows"].values())
    write(
        state,
        phase="Finished with errors" if failed else "Finished",
        current=None,
        done=0,
        total=0,
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        supervise()
    else:
        try:
            Trial().execute(sys.argv[1])
        except Exception as exc:
            logging.getLogger(__name__).exception("Trial failed")
            state = read()
            state["rows"][sys.argv[1]]["error"] = str(exc)[:220]
            write(state, phase="Worker error")
            sys.exit(1)
