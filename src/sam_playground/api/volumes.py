"""Local Leica stacks. File paths never come from the client."""

import json
import logging
import os
import re
from io import BytesIO
from uuid import uuid4

import numpy as np
import tifffile
from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse
from liffile import LifFile
from PIL import Image

from .. import saved
from ..config import OUTPUT
from ..imaging.lif import Analysis, View, describe, sources
from ..imaging.preprocessing import rgb
from ..segmentation.jobs import report, run
from .worker import worker

router = APIRouter(prefix="/api/lif")


@router.get("")
def catalog():
    entries = []
    for name, path in sources().items():
        try:
            with LifFile(path) as lif:
                for i, a in enumerate(lif.images):
                    entries.append(
                        dict(
                            file=name,
                            series=i,
                            preferredChannel=int(os.getenv("SAM_CHANNEL", "1")),
                            **describe(a),
                        )
                    )
        except Exception:
            logging.getLogger(__name__).exception("Error opening LIF")
            entries.append(
                {"file": name, "name": "Unreadable file", "supported": False}
            )
    return entries


def png(array):
    buf = BytesIO()
    Image.fromarray(array).save(buf, "PNG", compress_level=2)
    return Response(buf.getvalue(), media_type="image/png")


@router.post("/preview")
def preview(view: View, z: int):
    with view.open() as lif:
        plane = view.read(view.image(lif), z)
    return png(np.clip(rgb(plane), 0, 255).astype("uint8"))


@router.post("/jobs")
async def submit(req: Analysis):
    with req.open() as lif:
        req, info = req.full_field(lif)
    if req.last >= info["depth"] or req.first >= req.last or not all(info["spacing"]):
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
    worker.submit(run, job, req, info["spacing"])
    return status(uid)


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


@router.get("/saved")
def saved_jobs():
    return [record.job for record in saved.trials()]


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
    entry = None
    if uid.startswith(("trial-", "shared-")):
        entry = saved.lookup(uid)
        if entry is None:
            raise HTTPException(404, "Unknown saved result.")
    elif status(uid)["state"] != "done":
        raise HTTPException(409, "Job unfinished.")
    folder = entry.folder if entry else OUTPUT / uid
    if asset in ("labels.ome.tif", "objects.csv", "settings.json"):
        return FileResponse(folder / asset, filename=asset)
    if asset not in ("overlay", "depth", "depth-labels"):
        raise HTTPException(404)
    labels = (
        tifffile.memmap(folder / "labels.ome.tif", mode="r")
        if entry
        else np.load(folder / "labels.npy", mmap_mode="r")
    )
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
                np.load(entry.depth if entry else folder / "depth.npy", mmap_mode="r")[
                    :, y + z, x : x + width
                ]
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
