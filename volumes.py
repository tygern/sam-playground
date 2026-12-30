"""Local Leica stacks. File paths never come from the client."""

import csv
import json
import logging
import os
import re
import time
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from typing import Literal
from uuid import uuid4

import numpy as np
import tifffile
from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse
from liffile import LifFile
from PIL import Image
from pydantic import BaseModel, Field

import whole

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUTPUT = ROOT / ".results"
os.environ.setdefault("CELLPOSE_LOCAL_MODELS_PATH", str(ROOT / ".cellpose"))
router = APIRouter(prefix="/api/lif")


def sources():
    return {
        p.name: p
        for p in DATA.glob("*")
        if p.suffix.lower() == ".lif" and not p.is_symlink() and p.is_file()
    }


def describe(a):
    sizes = a.sizes
    coords = a.coords
    units = {
        d.get("DimID"): d.get("Unit")
        for d in a.xml_element.findall(
            "Data/Image/ImageDescription/Dimensions/DimensionDescription"
        )
    }
    spacing = []
    for i, axis in enumerate("XYZ", 1):
        factor = {"m": 1e6, "mm": 1e3, "µm": 1, "um": 1}.get(units.get(str(i)))
        value = None
        if factor and sizes.get(axis, 1) > 1:
            value = abs(float(coords[axis][1] - coords[axis][0])) * factor
        spacing.append(value or None)
    channels = [
        c.get("LUTName", "")
        for c in a.xml_element.findall(
            "Data/Image/ImageDescription/Channels/ChannelDescription"
        )
    ]
    return {
        "name": a.name,
        "width": sizes["X"],
        "height": sizes["Y"],
        "depth": sizes.get("Z", 1),
        "times": sizes.get("T", 1),
        "spacing": spacing,
        "dtype": str(a.dtype),
        "colors": (channels or [""])[: sizes.get("C", 1)],
        "supported": all(k in "XYZCT" or v == 1 for k, v in sizes.items()),
    }


@router.get("")
def catalog():
    entries = []
    for name, path in sources().items():
        try:
            with LifFile(path) as lif:
                for i, a in enumerate(lif.images):
                    entries.append(dict(file=name, series=i, **describe(a)))
        except Exception:
            logging.getLogger(__name__).exception("Error opening LIF")
            entries.append(
                {"file": name, "name": "Unreadable file", "supported": False}
            )
    return entries


class View(BaseModel):
    file: str
    series: int = Field(ge=0)
    t: int = Field(ge=0, default=0)
    channels: list[int] = Field(min_length=1, max_length=3)
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    scale: int = Field(ge=1, le=128, default=1)

    def open(self):
        path = sources().get(self.file)
        if not path:
            raise HTTPException(404, "LIF file unavailable.")
        return LifFile(path)

    def image(self, lif):
        if self.series >= len(lif.images):
            raise HTTPException(404, "Unknown series.")
        a = lif.images[self.series]
        s = a.sizes
        if (
            self.x + self.width > s["X"]
            or self.y + self.height > s["Y"]
            or self.t >= s.get("T", 1)
            or min(self.channels) < 0
            or max(self.channels) >= s.get("C", 1)
            or self.scale > min(self.width, self.height)
            or any(k not in "XYZCT" and v > 1 for k, v in s.items())
        ):
            raise HTTPException(
                422, "Unsupported dimensions or selection outside stack."
            )
        return a

    def read(self, a, z):
        if not 0 <= z < a.sizes.get("Z", 1):
            raise HTTPException(422, "Invalid Z plane.")
        planes = []
        for c in self.channels:
            idx = {"Z": z, "C": c, "T": self.t}
            plane = a.frame(**{k: idx.get(k, 0) for k in a.sizes if k not in "YX"})
            crop = plane[self.y : self.y + self.height, self.x : self.x + self.width]
            if self.scale > 1:
                import cv2

                crop = cv2.resize(
                    crop.astype(np.float32),
                    (self.width // self.scale, self.height // self.scale),
                    interpolation=cv2.INTER_AREA,
                )
            planes.append(crop)
        return np.stack(planes, axis=-1)


def rgb(data):
    # Per-channel contrast, shared across Z for inference.
    sample = data.reshape(-1, data.shape[-1])
    lo, hi = np.percentile(sample[:: max(1, len(sample) // 200000)], [1, 99.8], axis=0)
    values = np.clip(
        (data.astype(np.float32) - lo.astype("f"))
        * (255 / np.maximum(hi - lo, 1e-8)).astype("f"),
        0,
        255,
    ).astype("uint8")
    if values.shape[-1] == 1:
        return np.repeat(values, 3, axis=-1)
    return (
        values
        @ np.array([[79, 255, 184], [255, 68, 147], [90, 130, 255]], dtype="float32")[
            : values.shape[-1]
        ]
        / 255
    )


def png(array):
    buf = BytesIO()
    Image.fromarray(array).save(buf, "PNG", compress_level=2)
    return Response(buf.getvalue(), media_type="image/png")


@router.post("/preview")
def preview(view: View, z: int):
    with view.open() as lif:
        plane = view.read(view.image(lif), z)
    return png(np.clip(rgb(plane), 0, 255).astype("uint8"))


class Analysis(View):
    # The legacy preview coordinates are accepted but never used for inference.
    x: int = 0
    y: int = 0
    width: int = 1
    height: int = 1
    scale: int = 1

    def full_field(self, lif):
        base = self.model_copy(
            update={"x": 0, "y": 0, "width": 1, "height": 1, "scale": 1}
        )
        info = describe(base.image(lif))
        return base.model_copy(
            update={"width": info["width"], "height": info["height"]}
        ), info

    model: Literal["cellpose", "sam"]
    prompt: str = Field(default="nuclei", max_length=120)
    confidence: float = Field(default=0.25, ge=0.05, le=0.95)
    max_area: float = Field(default=0.25, ge=0.01, le=1)
    threshold: float = Field(default=0, ge=-6, le=6)
    first: int = Field(ge=0)
    last: int = Field(ge=0)


@lru_cache(maxsize=1)
def cellpose():
    from cellpose.models import CellposeModel

    return CellposeModel(gpu=True, pretrained_model="cpsam_v2")


def link(previous, current, last_id, threshold=0.2):
    """One-to-one matching by adjacent-plane intersection over union."""
    count = int(current.max())
    mapping = np.zeros(count + 1, dtype=np.uint32)
    if previous is not None and count:
        a, b = previous.ravel(), current.ravel()
        mask = (a > 0) & (b > 0)
        pairs, overlap = np.unique(
            a[mask].astype("int64") * (count + 1) + b[mask], return_counts=True
        )
        left, right = np.divmod(pairs, count + 1)
        iou = overlap / (np.bincount(a)[left] + np.bincount(b)[right] - overlap)
        used = set()
        for i in np.argsort(-iou):
            if iou[i] < threshold:
                break
            if left[i] not in used and not mapping[right[i]]:
                mapping[right[i]] = left[i]
                used.add(left[i])
    for label in np.unique(current):
        if label and not mapping[label]:
            last_id += 1
            mapping[label] = last_id
    return mapping[current], last_id


def report(job):
    folder = OUTPUT / job["id"]
    folder.mkdir(exist_ok=True, parents=True)
    temp = folder / "status.tmp"
    temp.write_text(json.dumps(job))
    temp.replace(folder / "status.json")


def run(job, req, predictor, spacing):
    start = time.monotonic()
    try:
        job.update(state="running", message="Reading selected channels…")
        report(job)
        with req.open() as lif:
            a = req.image(lif)
            data = np.stack([req.read(a, z) for z in range(req.first, req.last + 1)])
        dx, dy, dz = spacing
        if req.model == "cellpose":
            labels = whole.tiled_cellpose(data, req, cellpose(), spacing, job, report)
        else:
            labels = whole.tiled_sam(data, req, predictor, job, rgb, link, report)
        if labels.shape != data.shape[:3]:
            raise ValueError("Unexpected segmentation dimensions")
        job["message"] = "Writing labels and measurements…"
        report(job)
        folder = OUTPUT / job["id"]
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / "labels.npy", labels)
        # Store a contrast-adjusted, single-channel context for XZ inspection.
        reference = data[..., 0]
        low, high = np.percentile(
            reference.ravel()[:: max(1, reference.size // 200000)], [1, 99.8]
        )
        depth = np.lib.format.open_memmap(
            folder / "depth.npy", mode="w+", dtype="uint8", shape=reference.shape
        )
        for i, frame in enumerate(reference):
            depth[i] = np.clip(
                (frame.astype("f") - low) * 255 / max(high - low, 1e-8), 0, 255
            )
        del depth
        (folder / "settings.json").write_text(req.model_dump_json(indent=2))
        tifffile.imwrite(
            folder / "labels.ome.tif",
            labels,
            photometric="minisblack",
            metadata={
                "axes": "ZYX",
                "PhysicalSizeX": dx,
                "PhysicalSizeY": dy,
                "PhysicalSizeZ": dz,
                "PhysicalSizeXUnit": "µm",
                "PhysicalSizeYUnit": "µm",
                "PhysicalSizeZUnit": "µm",
            },
        )
        counts = np.bincount(labels.ravel())
        with (folder / "objects.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["label", "voxels", "volume_um3"])
            writer.writerows(
                (i, int(n), round(n * dx * dy * dz, 4))
                for i, n in enumerate(counts)
                if i and n
            )
        job.update(
            state="done",
            count=int(np.count_nonzero(counts[1:])),
            seconds=round(time.monotonic() - start, 1),
            message="Complete",
        )
    except Exception:
        logging.getLogger(__name__).exception("Volume analysis failed")
        job.update(
            state="error", message="Analysis failed. See server log for details."
        )

    finally:
        report(job)


def install(app, worker, predictor):
    @router.post("/jobs")
    async def submit(req: Analysis):
        with req.open() as lif:
            req, info = req.full_field(lif)
        if (
            req.last >= info["depth"]
            or req.first >= req.last
            or not all(info["spacing"])
        ):
            raise HTTPException(422, "Select at least two calibrated planes.")
        if not req.prompt.strip() and req.model == "sam":
            raise HTTPException(422, "Enter a SAM prompt.")
        w, h = req.width, req.height
        n = (req.last - req.first + 1) * w * h
        if min(w, h) < 32 or n > 120_000_000:
            raise HTTPException(
                422,
                "Whole-field analysis requires at least 32 px per side and up to 120 million voxels. Reduce the Z range.",
            )
        if any(j["state"] in ("queued", "running") for j in recent()):
            raise HTTPException(
                409, "A whole-field job is already running. Refresh to view it."
            )
        uid = uuid4().hex
        job = {
            "id": uid,
            "state": "queued",
            "message": "Queued",
            "pid": os.getpid(),
            "model": req.model,
        }
        folder = OUTPUT / uid
        folder.mkdir(parents=True)
        (folder / "settings.json").write_text(req.model_dump_json(indent=2))
        report(job)
        worker.submit(run, job, req, predictor, info["spacing"])
        return status(uid)

    app.include_router(router)


@router.get("/jobs")
def recent():
    entries = []
    for path in sorted(
        OUTPUT.glob("*/status.json"), key=lambda p: p.stat().st_mtime, reverse=True
    ):
        if re.fullmatch("[0-9a-f]{32}", path.parent.name):
            entry = status(path.parent.name)
            if entry["state"] != "error":
                entries.append(entry)
    return entries


@router.get("/jobs/{uid}")
def status(uid: str):
    folder = OUTPUT / uid
    if not re.fullmatch("[0-9a-f]{32}", uid) or not (folder / "status.json").is_file():
        raise HTTPException(404, "Unknown job.")
    job = json.loads((folder / "status.json").read_text())
    pid = job.pop("pid", None)
    if job["state"] in ("queued", "running") and pid:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            job.update(
                state="error", message="Job interrupted. Run segmentation again."
            )
    job["settings"] = json.loads((folder / "settings.json").read_text())
    return job


@router.get("/jobs/{uid}/{asset}")
def result(
    uid: str,
    asset: str,
    z: int = 0,
    x: int = 0,
    y: int = 0,
    width: int | None = None,
    height: int | None = None,
):
    if status(uid)["state"] != "done":
        raise HTTPException(409, "Job unfinished.")
    folder = OUTPUT / uid
    if asset in ("labels.ome.tif", "objects.csv", "settings.json"):
        return FileResponse(folder / asset, filename=asset)
    if asset not in ("overlay", "depth", "depth-labels"):
        raise HTTPException(404)
    labels = np.load(folder / "labels.npy", mmap_mode="r")
    depth, h, w = labels.shape
    width = w if width is None else width
    height = h if height is None else height
    if x < 0 or y < 0 or width <= 0 or height <= 0 or x + width > w or y + height > h:
        raise HTTPException(422, "Invalid viewport.")
    if asset.startswith("depth"):
        if not 0 <= z < height:
            raise HTTPException(422, "Invalid Y position.")
        if asset == "depth":
            return png(
                np.load(folder / "depth.npy", mmap_mode="r")[:, y + z, x : x + width]
            )
        ids = labels[:, y + z, x : x + width]
    else:
        if not 0 <= z < depth:
            raise HTTPException(422, "Invalid plane.")
        ids = labels[z, y : y + height, x : x + width]
    # Color each ID once, then index into the palette even on a full-field view.
    palette = np.arange(int(ids.max()) + 1, dtype=np.uint32)
    colors = np.stack(
        [60 + (palette * k) % 196 for k in (73, 131, 179)] + [255 * (palette > 0)],
        axis=-1,
    )
    return png(colors.astype("uint8")[ids])
