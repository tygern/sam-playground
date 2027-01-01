"""Exchange studies, individual LIF images and segmentation results."""

import argparse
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
            raise ValueError("Use an ID from make list")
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
                (folder / "job.json").write_text(json.dumps(info["job"], indent=2))
                folder.rename(target)
        print("Installed", target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["share", "verify", "dataset", "experiment", "import", "list"]
    )
    parser.add_argument("--file")
    parser.add_argument("--run")
    parser.add_argument("--zip", type=Path)
    args = parser.parse_args()
    if args.action == "list":
        for path in OUTPUT.glob("*/status.json"):
            if entry := lookup(path.parent.name):
                print(
                    path.parent.name, entry.job["model"], entry.job["settings"]["file"]
                )
        for record in trials():
            print(record.job["id"], record.job["title"])
        return
    if args.action == "verify":
        return study_archive.verify(ROOT)
    if not args.zip:
        parser.error("Specify ZIP")
    if args.action == "share":
        study_archive.pack(ROOT, args.zip)
    elif args.action == "import":
        install(args.zip)
    elif args.action == "experiment" and args.run:
        pack(args.zip, run=args.run)
    elif args.action == "dataset" and args.file:
        pack(args.zip, filename=args.file)
    else:
        parser.error("Specify RUN for an experiment or FILE for a dataset")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, BadZipFile) as error:
        raise SystemExit(str(error)) from None
