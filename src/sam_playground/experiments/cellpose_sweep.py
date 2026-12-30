"""CPU-only reconstruction from the overnight batch's existing Cellpose predictions."""

import fcntl
import json
import subprocess
import time

import numpy as np
import torch
import yaml
from cellpose import dynamics
from scipy.ndimage import gaussian_filter

from ..config import PLANS, WEB
from ..imaging.stitching import merge
from .checkpoints import save
from .runner import BASE, CFG, CONFIG, OUT, Batch, grid


def reconstruct(flow, probability, settings):
    if settings.get("smoothing"):
        flow = gaussian_filter(flow, [0, *settings["smoothing"]])
    return dynamics.resize_and_compute_masks(
        flow,
        probability,
        niter=settings["iterations"],
        cellprob_threshold=settings["threshold"],
        min_size=settings["min_size"],
        do_3D=True,
        device=torch.device("cpu"),
    )


def power_ok():
    status = subprocess.check_output(["pmset", "-g", "batt"], text=True)
    return (
        "AC Power" in status
        and not json.loads((WEB / "power.json").read_text())["paused"]
    )


class Sweep(Batch):
    progress_path = WEB / "cp-progress.json"
    metrics_path = WEB / "cp-metrics.csv"

    def checkpoint(self, name, done, total, phase):
        while not power_ok():
            self.update(phase="Waiting for power")
            time.sleep(15)
        super().checkpoint(name, done, total, phase)

    def cell(self, name, cfg, tiles, size):
        result = np.zeros(self.cp.shape, np.uint32)
        last = 0
        for i, (y, x, top, left) in enumerate(tiles):
            self.checkpoint(name, i, len(tiles), "Reconstructing cached Cellpose flows")
            with np.load(OUT / "flows" / f"{i}.npz") as block:
                masks = reconstruct(block["d"], block["p"], cfg)
            target = result[:, y : y + size, x : x + size]
            if target.shape != masks.shape:
                raise ValueError("Flow dimensions do not match the source")
            last = merge(target, masks, top, left, last)
        return result


def main():
    torch.set_num_threads(4)
    lock = (OUT / "cellpose-sweep.lock").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    frozen = yaml.safe_load((OUT / "experiments.yaml").read_text())
    if frozen != CONFIG:
        raise ValueError("Flow source configuration has changed")
    plan = yaml.safe_load((PLANS / "cellpose_sweep.yaml").read_text())
    rows = {
        k: {"state": "queued", "settings": {**plan["defaults"], **v}}
        for k, v in plan["trials"].items()
    }
    if set(rows).intersection(set(BASE) | set(CFG)):
        raise ValueError("Trial names must be unique across queues")
    if Sweep.progress_path.exists():
        state = json.loads(Sweep.progress_path.read_text())
        if state["batch"] != CONFIG["batch"] or {
            k: r["settings"] for k, r in state["rows"].items()
        } != {k: r["settings"] for k, r in rows.items()}:
            raise ValueError("Sweep settings changed")
        if state["phase"] == "Finished":
            return
    else:
        state = {
            "batch": CONFIG["batch"],
            "phase": "Preparing",
            "start": time.time(),
            "rows": rows,
        }
        save(Sweep.progress_path, json.dumps(state, indent=2))
    save(OUT / "cellpose_sweep.yaml", yaml.safe_dump(plan, sort_keys=False))
    batch = Sweep()
    tiles = grid(*batch.cp.shape[1:], 1024, 96)
    for i in range(len(tiles)):
        if not (OUT / "flows" / f"{i}.npz").is_file():
            raise FileNotFoundError(f"Missing flow block {i}")
    batch.run()


if __name__ == "__main__":
    main()
