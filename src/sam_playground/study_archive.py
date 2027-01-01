"""Transfer a study independently of the application checkout."""

import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

MANIFEST = "manifest.json"
LEGACY = "SAM-Playground/"
SUFFIXES = {".lif", ".json", ".yaml", ".csv", ".png", ".npy", ".npz", ".tif"}
CHUNK = 2**20


def supported(name):
    path = Path(name)
    return (
        name == "dataset.json"
        or (
            len(path.parts) >= 2
            and path.parts[0] in {"data", ".results", "experiments"}
            and path.suffix.lower() in SUFFIXES
        )
    ) and (
        path.as_posix() == name
        and ".." not in path.parts
        and "\\" not in name
        and "\x00" not in name
    )


def record(source, target=None):
    h = hashlib.sha256()
    size = 0
    while chunk := source.read(CHUNK):
        h.update(chunk)
        size += len(chunk)
        if target is not None:
            target.write(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def pack(study, output):
    study, output = study.resolve(), output.resolve()
    if not (study / "data").is_dir():
        raise ValueError("Expected a study directory with data/")
    if output.exists() or output.is_relative_to(study):
        raise ValueError("Choose a new ZIP outside the study directory.")
    output.parent.mkdir(exist_ok=True, parents=True)
    records = {}
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        archive = Path(tmp) / "study.zip"
        with ZipFile(archive, "x", ZIP_DEFLATED, compresslevel=1) as z:
            for path in sorted(study.rglob("*")):
                if path.is_symlink():
                    raise ValueError(f"Refusing symlink {path}")
                name = path.relative_to(study).as_posix()
                if not supported(name) or not path.is_file():
                    continue
                if path.stat().st_size > 200_000_000:
                    print(name, flush=True)
                with (
                    path.open("rb") as src,
                    z.open("study/" + name, "w", force_zip64=True) as dst,
                ):
                    records[name] = record(src, dst)
            if not any(n.startswith("data/") for n in records):
                raise ValueError("No supported data files")
            z.writestr(MANIFEST, manifest(records))
        archive.rename(output)
    print(
        f"Packed {len(records)} study files in {output} ({output.stat().st_size:,} bytes)"
    )


def manifest(records):
    return json.dumps({"format": 2, "kind": "study", "files": records}, indent=2)


def read_records(raw, legacy=False):
    info = json.loads(raw)
    if legacy and info.get("format") == 1:
        records = {
            key.removeprefix("study/"): value
            for key, value in info["files"].items()
            if key.startswith("study/")
        }
    elif not legacy and info.get("format") == 2 and info.get("kind") == "study":
        records = info["files"]
    else:
        raise ValueError("Unsupported study format")
    if not isinstance(records, dict) or not any(n.startswith("data/") for n in records):
        raise ValueError("Missing study data")
    if not all(supported(n) for n in records):
        raise ValueError("Unexpected study path")
    return records


def report(records):
    volumes = sum(n.endswith(".ome.tif") for n in records)
    print(f"Verified {len(records)} files including {volumes} label volumes.")


def install(z, study):
    if study.exists() or study.is_symlink():
        raise ValueError(f"{study} already exists. Choose a new STUDY=studies/name.")
    prefix = LEGACY if LEGACY + MANIFEST in z.namelist() else ""
    if prefix + MANIFEST not in z.namelist():
        raise ValueError("Expected a study, dataset or experiment ZIP")
    records = read_records(z.read(prefix + MANIFEST), legacy=bool(prefix))
    # Older bundles also carry application files. Never extract those.
    folder = prefix + "study/"
    names = [n for n in z.namelist() if not prefix or n.startswith(folder)]
    expected = {folder + name for name in records}
    if not prefix:
        expected.add(MANIFEST)
    if len(names) != len(expected) or set(names) != expected:
        raise ValueError("Unexpected archive contents")
    study.parent.mkdir(parents=True, exist_ok=True)
    total = sum(z.getinfo(folder + n).file_size for n in records)
    if total > shutil.disk_usage(study.parent).free:
        raise ValueError("Not enough free space")
    with tempfile.TemporaryDirectory(dir=study.parent, prefix=".sam-import-") as tmp:
        incoming = Path(tmp) / "incoming"
        processed = 0
        print(f"Importing {len(records):,} files ({total / 1e9:.1f} GB)…", flush=True)
        for name, metadata in records.items():
            path = incoming / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with z.open(folder + name) as src, path.open("xb") as dst:
                if record(src, dst) != metadata:
                    raise ValueError(f"Checksum mismatch: {name}")
            before = processed
            processed += metadata["bytes"]
            if processed // 2_000_000_000 > before // 2_000_000_000:
                print(
                    f"Checked {processed / 1e9:.1f} of {total / 1e9:.1f} GB", flush=True
                )
        (incoming / MANIFEST).write_text(manifest(records))
        incoming.rename(study)
    report(records)
    print("Installed", study)


def verify(study):
    records = read_records((study / MANIFEST).read_text())
    for name, expected in records.items():
        path = (study / name).resolve()
        if not path.is_relative_to(study.resolve()):
            raise ValueError(f"Invalid study path: {name}")
        with path.open("rb") as src:
            if record(src) != expected:
                raise ValueError(f"Changed file: {name}")
    report(records)
