"""Local server and experiment commands. Inference libraries load only when needed."""

import argparse
import json
import os
import subprocess
import sys
import time
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from zipfile import BadZipFile

import yaml


def status():
    from .config import WEB

    found = False
    for file in ["progress.json", "cp-progress.json", "round2/progress.json"]:
        path = WEB / file
        if path.is_file():
            found = True
            d = json.loads(path.read_text())
            print(
                file,
                d["batch"],
                d.get("phase"),
                d.get("current") or "",
                dict(Counter(r["state"] for r in d["rows"].values())),
            )
    if not found:
        print("No saved experiments in", WEB)


def record(folder, settings):
    from .config import PACKAGE
    from .experiments.checkpoints import save
    from .models.sam import MODEL

    folder.mkdir(parents=True, exist_ok=True)
    git = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        cwd=PACKAGE,
        check=False,
    )
    snapshot = {
        "revision": git.stdout.strip() or None,
        "time": time.time(),
        "python": sys.version,
        "packages": {
            k: version(k) for k in ("cellpose", "numpy", "torch", "sam-playground")
        },
        "models": {"sam": MODEL, "cellpose": "cpsam_v2"},
        "source": settings,
    }
    if sys.platform == "darwin" and os.uname().machine == "arm64":
        snapshot["packages"]["mlx-vlm"] = version("mlx-vlm")
    save(folder / f"run-{time.time_ns()}.json", json.dumps(snapshot, indent=2))


def launch(arg, resuming):
    from .config import OUTPUT, WEB

    path = Path(arg)
    if path.is_file():
        doc = yaml.safe_load(path.read_text())
        name = "round-02" if "recipes" in doc else "round-01"
        os.environ["SAM_PLAN_" + name[-2:]] = str(path.resolve())
    elif arg in ("round-01", "round-02"):
        name = arg
    else:
        raise ValueError("Choose round-01, round-02 or a YAML path.")
    from .experiments import round2, runner

    module = runner if name == "round-01" else round2
    progress = module.WEB / "progress.json"
    if resuming and not progress.is_file():
        raise ValueError("No checkpoint found for this plan.")
    if (
        progress.is_file()
        and json.loads(progress.read_text())["batch"] != module.OUT.name
    ):
        raise ValueError(
            "Different batch in this report directory. Choose a separate SAM_HOME."
        )
    for model, uid in runner.BASE.items():
        if not uid or not all(
            (OUTPUT / uid / f).is_file()
            for f in ("settings.json", "status.json", "labels.npy")
        ):
            raise ValueError(
                f"Missing {model} baseline. Set SAM_BASE_{model.upper()} to a completed job ID."
            )
    if name == "round-02":
        for f in ["progress.json", "cp-progress.json"]:
            state = json.loads((WEB / f).read_text())
            if state["batch"] != runner.OUT.name or any(
                r["state"] != "done" for r in state["rows"].values()
            ):
                raise ValueError("Complete Round 1 and the Cellpose sweep first.")
    settings = {
        k: json.loads((OUTPUT / v / "settings.json").read_text())
        for k, v in runner.BASE.items()
    }
    record(module.OUT, settings)
    module.supervise()
    state = json.loads(progress.read_text())
    if any(r["state"] != "done" for r in state["rows"].values()):
        raise SystemExit("Incomplete trials. Check experiments status.")


def main():
    parser = argparse.ArgumentParser(prog="uv run sam")
    commands = parser.add_subparsers(dest="command", required=True)
    workspace = argparse.ArgumentParser(add_help=False)
    workspace.add_argument(
        "--study",
        default=os.getenv("SAM_HOME", "study"),
        help="Study folder (default: study/ or SAM_HOME)",
    )

    def command(name, help_text):
        return commands.add_parser(name, help=help_text, parents=[workspace])

    incoming = command("import", "Load a ZIP from imports/ or a given path")
    incoming.add_argument("archive", type=Path, nargs="?", help="Optional ZIP path")
    command("verify", "Recheck an imported study against its manifest")
    command("list", "List saved result IDs")
    command("status", "Show experiment progress")
    for name, help_text in [
        ("share", "Export a complete study"),
        ("dataset", "Export a single LIF file"),
        ("experiment", "Export a saved result"),
    ]:
        export = command(name, help_text)
        if name == "dataset":
            export.add_argument("file", help="Filename in the study's data folder")
        if name == "experiment":
            export.add_argument("run", help="Result ID from uv run sam list")
        export.add_argument(
            "--zip",
            type=Path,
            default=Path("exports")
            / ("study.zip" if name == "share" else name + ".zip"),
            help="Destination ZIP path",
        )
    serve = command("serve", "Start the local FastAPI server")
    serve.add_argument("--port", type=int, default=8013)
    exp = command("experiments", "Run or resume experiment batches")
    actions = exp.add_subparsers(dest="action", required=True)
    for a in ["run", "resume"]:
        actions.add_parser(a).add_argument(
            "plan", help="round-01, round-02 or YAML path"
        )
    for a in ["status", "sweep", "review", "templates"]:
        actions.add_parser(a)
    args = parser.parse_args()
    # Set the study before importing any module that reads config, including workers.
    os.environ["SAM_HOME"] = str(Path(args.study).expanduser().resolve())
    if args.command == "serve":
        import uvicorn

        uvicorn.run("sam_playground.main:app", host="127.0.0.1", port=args.port)
        return
    try:
        if args.command not in ("experiments", "status"):
            from .exchange import dispatch

            return dispatch(args)
        if args.command == "status" or args.action == "status":
            status()
        elif args.action == "templates":
            from .config import PLANS

            print(PLANS)
        elif args.action == "sweep":
            from .experiments import cellpose_sweep

            cellpose_sweep.main()
        elif args.action == "review":
            from .experiments import comparison, review

            comparison.main()
            review.main()
        else:
            launch(args.plan, args.action == "resume")
    except (ValueError, OSError, BadZipFile, yaml.YAMLError) as err:
        raise SystemExit(str(err)) from None
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("Cancelled.") from None
