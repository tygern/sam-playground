"""Local Leica stacks. File paths never come from the client."""

import csv
import json
import logging
import time

import numpy as np
import tifffile

from ..config import OUTPUT
from ..models.base import MODELS


def report(job):
    folder = OUTPUT / job["id"]
    folder.mkdir(exist_ok=True, parents=True)
    temp = folder / "status.tmp"
    temp.write_text(json.dumps(job))
    temp.replace(folder / "status.json")


def run(job, req, spacing):
    start = time.monotonic()
    try:
        job.update(state="running", message="Reading selected channels…")
        report(job)
        with req.open() as lif:
            a = req.image(lif)
            data = np.stack([req.read(a, z) for z in range(req.first, req.last + 1)])
        dx, dy, dz = spacing
        labels = MODELS[req.model].segment(data, req, spacing, job, report)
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
