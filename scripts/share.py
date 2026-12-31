"""Build and verify portable study archives with Python's standard library."""

import argparse
import hashlib
import json
import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "SAM-Playground/"
CHUNK = 2**20
CODE = [
    "README.md",
    "START-HERE.md",
    "THIRD_PARTY.md",
    "pyproject.toml",
    "uv.lock",
    ".python-version",
    "Makefile",
    ".gitignore",
    "experiments/example.yaml",
]
DIRS = ["src", "docs", "scripts", "tests"]


def digest(file):
    h = hashlib.sha256()
    with file.open("rb") as stream:
        while chunk := stream.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def files(root):
    for file in sorted(root.rglob("*")):
        if file.is_symlink():
            raise ValueError(f"Refusing symlink {file}")
        if (
            file.is_file()
            and "__pycache__" not in file.parts
            and file.name != ".DS_Store"
        ):
            yield file


def add(z, path, relative, records):
    size = path.stat().st_size
    h = hashlib.sha256()
    with (
        path.open("rb") as src,
        z.open(PREFIX + relative, "w", force_zip64=size >= 2**31) as out,
    ):
        while chunk := src.read(CHUNK):
            out.write(chunk)
            h.update(chunk)
    records[relative] = {"bytes": size, "sha256": h.hexdigest()}


def data_archive(study, target):
    records = {}
    if not (study / "data").is_dir():
        raise ValueError("Expected a study directory with data/")
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for path in files(study):
            name = path.relative_to(study)
            if name.parts[0] not in {"data", ".results", "experiments", "dataset.json"}:
                continue
            if path.suffix.lower() not in {
                ".lif",
                ".json",
                ".yaml",
                ".csv",
                ".png",
                ".npy",
                ".npz",
                ".tif",
            }:
                continue
            if path.stat().st_size > 200_000_000:
                print(name, flush=True)
            add(z, path, "study/" + name.as_posix(), records)
    return records


def finish(target, records):
    with zipfile.ZipFile(target, "a", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name in CODE:
            add(z, ROOT / name, name, records)
        for folder in DIRS:
            for path in files(ROOT / folder):
                if path.name.endswith(".local.yaml") or path.suffix not in {
                    ".py",
                    ".md",
                    ".js",
                    ".cjs",
                    ".css",
                    ".html",
                    ".LICENSE",
                    ".svg",
                    ".png",
                    ".yaml",
                }:
                    continue
                add(z, path, path.relative_to(ROOT).as_posix(), records)
        manifest = {"format": 1, "files": records}
        z.writestr(PREFIX + "manifest.json", json.dumps(manifest, indent=2))
    print(f"Packed {len(records)} files in {target} ({target.stat().st_size:,} bytes)")


def verify():
    manifest = json.loads((ROOT / "manifest.json").read_text())
    if manifest["format"] != 1:
        raise ValueError("Unknown archive version")
    records = manifest["files"]
    for name, expected in records.items():
        path = (ROOT / name).resolve()
        if (
            not path.is_relative_to(ROOT)
            or not path.is_file()
            or path.stat().st_size != expected["bytes"]
            or digest(path) != expected["sha256"]
        ):
            raise ValueError(f"Missing or changed file: {name}")
    print(
        f"Verified {len(records)} files including {sum(n.endswith('.ome.tif') for n in records)} label volumes."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["share", "verify"])
    parser.add_argument("--study", type=Path, default=ROOT / "study")
    parser.add_argument("--output", type=Path, default=ROOT / "exports/study.zip")
    args = parser.parse_args()
    if args.action == "verify":
        verify()
        return
    output = args.output.resolve()
    output.parent.mkdir(exist_ok=True, parents=True)
    if output.exists() or output.is_relative_to(args.study.resolve()):
        raise ValueError("Choose a new ZIP outside the study directory.")
    tmp = output.with_suffix(".zip.partial")
    records = data_archive(args.study.resolve(), tmp)
    finish(tmp, records)
    os.rename(tmp, output)
    print(digest(output), output)


if __name__ == "__main__":
    main()
