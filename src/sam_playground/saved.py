"""Resolve saved masks through local report indexes, without loading a model."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .config import OUTPUT, WEB

NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]*")


@dataclass(frozen=True)
class Result:
    job: dict
    folder: Path
    depth: Path


def load(path):
    return json.loads(path.read_text())


def trials():
    first = WEB / "progress.json"
    if first.exists():
        study = load(first)
        batch = study["batch"]
        if not NAME.fullmatch(batch):
            raise ValueError("Invalid batch")
        import yaml

        config_path = OUTPUT / batch / "experiments.yaml"
        if config_path.is_file():
            config = yaml.safe_load(config_path.read_text())
            uid = config["cellpose"]
            if not re.fullmatch("[a-f0-9]{32}", uid):
                raise ValueError("Invalid baseline")
            baseline = OUTPUT / uid
            settings = load(baseline / "settings.json")
            for report, group in [
                (first, "R1"),
                (WEB / "cp-progress.json", "R1"),
                (WEB / "round2/progress.json", "R2"),
            ]:
                if not report.is_file():
                    continue
                state = load(report)
                if not NAME.fullmatch(state["batch"]):
                    continue
                for key, row in state["rows"].items():
                    if (
                        key in ("SAM", "Cellpose")
                        or row["state"] != "done"
                        or not NAME.fullmatch(key)
                    ):
                        continue
                    folder = OUTPUT / state["batch"] / key
                    if not (folder / "labels.ome.tif").is_file():
                        continue
                    params = row["settings"]
                    model = params.get("model", "sam")
                    options = {
                        k: v
                        for k, v in params.items()
                        if k in {"prompt", "max_area", "threshold", "confidence"}
                    }
                    job = {
                        "id": f"trial-{group}-{key}",
                        "title": f"{group} · {key}",
                        "state": "done",
                        "model": model,
                        "settings": {**settings, **options, "model": model},
                        "count": row["count"],
                        "seconds": row["seconds"],
                    }
                    yield Result(job, folder, baseline / "depth.npy")
    for meta in sorted((OUTPUT / "shared").glob("*/job.json")):
        job = load(meta)
        if not NAME.fullmatch(meta.parent.name):
            continue
        job.update(
            id="shared-" + meta.parent.name,
            state="done",
            title="Shared · " + meta.parent.name,
        )
        yield Result(job, meta.parent, meta.parent / "depth.npy")


def lookup(uid):
    if re.fullmatch("[a-f0-9]{32}", uid):
        folder = OUTPUT / uid
        if (folder / "status.json").is_file():
            job = load(folder / "status.json")
            if job["state"] == "done":
                job.pop("pid", None)
                job["settings"] = load(folder / "settings.json")
                return Result(job, folder, folder / "depth.npy")
        return None
    return next((r for r in trials() if r.job["id"] == uid), None)
