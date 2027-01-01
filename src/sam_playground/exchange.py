"""Exchange studies, individual LIF images and segmentation results."""

import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

import numpy as np
import tifffile

from . import study_archive
from .config import DATA, OUTPUT, ROOT
from .saved import NAME, lookup, trials

ASSETS = ("objects.csv", "settings.json", "labels.ome.tif", "depth.npy")
CHUNK = 2**20


def copy_hash(source, target=None):
    h = hashlib.sha256()
    while data := source.read(CHUNK):
        h.update(data)
        if target is not None:
            target.write(data)
    return h.hexdigest()


def lif_path(name):
    if Path(name).name != name or Path(name).suffix.lower() != ".lif":
        raise ValueError("Expected a LIF filename in data/")
    file = DATA / name
    if file.is_symlink():
        raise ValueError("LIF symlinks are not supported")
    return file


def pack(target, filename=None, run=None):
    if run:
        entry = lookup(run)
        if not entry:
            raise ValueError("Use an ID from uv run sam list")
        filename = entry.job["settings"]["file"]
        paths = {name: entry.folder / name for name in ASSETS}
        paths["depth.npy"] = entry.depth
        info = {"kind": "experiment", "job": entry.job, "name": run}
    else:
        paths = {"image.lif": lif_path(filename)}
        info = {"kind": "dataset"}
    original = lif_path(filename)
    info.update(version=1, file=filename, hashes={})
    if run:
        with original.open("rb") as f:
            info["source_sha256"] = copy_hash(f)
    target.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(target, "x", ZIP_DEFLATED, compresslevel=1) as archive:
        for key, path in paths.items():
            with (
                path.open("rb") as src,
                archive.open(key, "w", force_zip64=True) as dst,
            ):
                info["hashes"][key] = copy_hash(src, dst)
        archive.writestr("exchange.json", json.dumps(info, indent=2))
    print(target)


def install(source):
    with ZipFile(source) as z:
        if "exchange.json" not in z.namelist():
            return study_archive.install(z, ROOT)
        info = json.loads(z.read("exchange.json"))
        if info["version"] != 1 or info["kind"] not in ("dataset", "experiment"):
            raise ValueError("Unknown exchange format")
        original = lif_path(info["file"])
        dataset = info["kind"] == "dataset"
        if dataset:
            target = original
            names = ["image.lif"]
        else:
            if not NAME.fullmatch(info["name"]):
                raise ValueError("Invalid result name")
            if not original.exists():
                raise ValueError("Import the matching dataset first")
            with original.open("rb") as f:
                if copy_hash(f) != info["source_sha256"]:
                    raise ValueError("This result belongs to a different LIF file")
            target = OUTPUT / "shared" / info["name"]
            names = ASSETS
        if target.exists():
            raise ValueError(f"Destination already exists: {target}")
        if len(z.infolist()) != len(names) + 1 or set(z.namelist()) != {
            *names,
            "exchange.json",
        }:
            raise ValueError("Unexpected archive contents")
        target.parent.mkdir(parents=True, exist_ok=True)
        if (
            sum(i.file_size for i in z.infolist())
            > shutil.disk_usage(target.parent).free
        ):
            raise ValueError("Not enough free space")
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            folder = Path(tmp) / "incoming"
            folder.mkdir()
            for name in names:
                with z.open(name) as src, (folder / name).open("xb") as dest:
                    if copy_hash(src, dest) != info["hashes"][name]:
                        raise ValueError(f"Checksum mismatch: {name}")
            if dataset:
                (folder / "image.lif").rename(original)
            else:
                s = info["job"]["settings"]
                if s["file"] != original.name:
                    raise ValueError("Inconsistent source")
                shape = (s["last"] - s["first"] + 1, s["height"], s["width"])
                for arr in (
                    np.load(folder / "depth.npy", mmap_mode="r"),
                    tifffile.memmap(folder / "labels.ome.tif", mode="r"),
                ):
                    if arr.shape != shape or arr.dtype.kind != "u":
                        raise ValueError("Unexpected label or depth volume")
                del arr  # Release the last file mapping before renaming on Windows.
                (folder / "job.json").write_text(json.dumps(info["job"], indent=2))
                folder.rename(target)
        print("Installed", target)


def archive_kind(path):
    with ZipFile(path) as z:
        for name in ("exchange.json", "manifest.json", "SAM-Playground/manifest.json"):
            if name not in z.namelist():
                continue
            if z.getinfo(name).file_size > 64 * 1024**2:
                raise ValueError("Manifest too large")
            raw = z.read(name)
            if name == "exchange.json":
                info = json.loads(raw)
                if not isinstance(info, dict):
                    break
                if info.get("version") == 1 and info.get("kind") in (
                    "dataset",
                    "experiment",
                ):
                    return info["kind"]
            else:
                study_archive.read_records(
                    raw, legacy=name.startswith(study_archive.LEGACY)
                )
                return "study"
    raise ValueError("Unrecognized ZIP")


def choose_archive(folder):
    folder.mkdir(exist_ok=True)
    choices = []
    for path in sorted(folder.iterdir(), key=lambda p: p.name.casefold()):
        if path.suffix.lower() != ".zip" or not path.is_file():
            continue
        try:
            choices.append((path, archive_kind(path)))
        except (
            BadZipFile,
            OSError,
            ValueError,
            RuntimeError,
            KeyError,
            AttributeError,
            TypeError,
        ):
            print(f"Skipping {path.name} (unrecognized or incomplete ZIP).")
    if not choices:
        raise ValueError(
            f"Put a SAM Playground ZIP in {folder.resolve()} and run uv run sam import again. Leave it compressed."
        )
    if len(choices) == 1:
        return choices[0][0]
    print("Available archives in imports/:")
    for i, (path, kind) in enumerate(choices, 1):
        size = path.stat().st_size
        label = f"{size / 1e9:.2f} GB" if size >= 1e9 else f"{size / 1e6:.1f} MB"
        print(f"  {i}. {path.name}  ({kind}, {label})")
    while True:
        answer = input("Choose a number [1] or q to cancel: ").strip() or "1"
        if answer.lower() == "q":
            raise SystemExit("Cancelled.")
        if answer.isdecimal() and len(answer) < 10 and 1 <= int(answer) <= len(choices):
            return choices[int(answer) - 1][0]
        print(f"Enter a number from 1 to {len(choices)}.")


def dispatch(args):
    if args.command == "list":
        for path in OUTPUT.glob("*/status.json"):
            if entry := lookup(path.parent.name):
                print(
                    path.parent.name, entry.job["model"], entry.job["settings"]["file"]
                )
        for result in trials():
            print(result.job["id"], result.job["title"])
    elif args.command == "verify":
        study_archive.verify(ROOT)
    elif args.command == "share":
        study_archive.pack(ROOT, args.zip.expanduser())
    elif args.command == "import":
        path = (
            args.archive.expanduser()
            if args.archive
            else choose_archive(Path("imports"))
        )
        print(f"Loading {path.name} into {ROOT}", flush=True)
        try:
            install(path)
        except (
            KeyError,
            TypeError,
            AttributeError,
            BadZipFile,
            json.JSONDecodeError,
        ) as error:
            raise ValueError(
                "Invalid or incomplete archive. Check the download and try again."
            ) from error
        option = "" if args.study == "study" else f' --study "{args.study}"'
        print(f"Ready. Start the app with uv run sam serve{option}")
    elif args.command == "experiment":
        pack(args.zip.expanduser(), run=args.run)
    elif args.command == "dataset":
        pack(args.zip.expanduser(), filename=args.file)
