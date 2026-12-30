"""Full-volume local preprocessing and hybrid comparison."""

import fcntl
import json
import logging
import sys
import time

from PIL import Image

from ..config import WEB as REPORTS
from ..imaging.preprocessing import transform as apply_recipe
from . import runner
from .checkpoints import save, worker
from .settings import load_plan

PLAN = load_plan("round-02")
WEB = REPORTS / "round2"
OUT = runner.OUT.parent / PLAN["batch"]
RECIPES = PLAN["recipes"]
REFERENCES = PLAN["references"]


def transform(data, key):
    return apply_recipe(data, key, RECIPES)


def plan():
    rows = {}
    for name, trial in PLAN["trials"].items():
        cfg = trial.copy()
        desc = cfg.pop("description")
        estimate = cfg.pop("estimate")
        base = cfg.pop("base", None)
        rows[name] = {
            "state": "queued",
            "description": desc,
            "estimate": estimate,
            "settings": {**(runner.CFG[base] if base else {}), **cfg},
        }
    return rows


class Trial(runner.Batch):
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
            from ..models.hybrid import combine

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
                from .round2_review import build

                self.checkpoint(name, 0, 0, "Preparing disagreement review")
                self.state["cases"] = build(self.data[..., 0], result, OUT, WEB)
        else:
            size = cfg.get("size", 1024)
            tiles = runner.grid(*self.cp.shape[1:], size, cfg.get("overlap", 96))
            method = self.cell if cfg.get("model") == "cellpose" else self.segment
            result = method(name, cfg, tiles, size)
        self.finish(name, result, cfg, tiles, time.time() - started)


def read():
    return json.loads(Trial.progress_path.read_text())


def write(state, **values):
    state.update(values, updated=time.time())
    save(Trial.progress_path, json.dumps(state, indent=2))


def supervise():
    OUT.mkdir(exist_ok=True, parents=True)
    WEB.mkdir(exist_ok=True, parents=True)
    lock = (OUT / "lock").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    rows = plan()
    config = json.dumps(
        {"recipes": RECIPES, "plan": rows, "source": runner.CONFIG}, indent=2
    )
    frozen = OUT / "plan.json"
    if frozen.exists() and json.loads(frozen.read_text()) != json.loads(config):
        raise ValueError("Plan changed. Use a separate output directory.")
    save(frozen, config)
    if not Trial.progress_path.exists():
        refs = {}
        for filename in ["progress.json", "cp-progress.json"]:
            refs.update(json.loads((REPORTS / filename).read_text())["rows"])
        start = time.time()
        write(
            {
                "batch": OUT.name,
                "fields": runner.CONFIG["fields"],
                "recipes": RECIPES,
                "references": {k: refs[k] for k in REFERENCES},
                "rows": rows,
                "start": start,
                "target": start + PLAN["hours"] * 3600,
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
            code = worker("round2", name, WEB)
            if code == 0:
                break
            state = read()
            row = state["rows"][name]
            row.setdefault("error", f"Worker exited {code}")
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
