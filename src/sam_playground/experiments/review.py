"""Create local review crops and measurements for the local Ch 10 study."""

import csv
import json

import cv2
import liffile
import numpy as np
from scipy.ndimage import find_objects

from ..config import DATA
from .comparison import BATCH, CONFIG, RESULTS, WEB, load

SETS = [
    (
        "CP11",
        "lost",
        "Size filter · 50 voxels",
        "Does the small outline mark a distinct object or a fragment?",
    ),
    (
        "CP12",
        "lost",
        "Size filter · 100 voxels",
        "Is there a separate object here? These baseline labels survived CP11.",
    ),
    (
        "CP3",
        "merges",
        "Smoothing · possible merges",
        "Do the neighboring regions look separate across depth?",
    ),
    (
        "H1",
        "added",
        "Hybrid · SAM additions",
        "Does the extra outline follow a structure across planes?",
    ),
    (
        "CP04",
        "added",
        "Lower threshold · additions",
        "Does the new outline follow a faint structure or background?",
    ),
]


def measure(raw, labels, boxes, label):
    z, y, x = boxes[label - 1]
    mask = labels[z, y, x] == label
    sizes = mask.sum((1, 2))
    k = int(sizes.argmax())
    plane = z.start + k
    sy, sx = np.where(mask[k])
    # Center on an actual foreground pixel nearest the section's centroid.
    idx = np.argmin((sy - sy.mean()) ** 2 + (sx - sx.mean()) ** 2)
    cy, cx = int(sy[idx] + y.start), int(sx[idx] + x.start)
    ys = slice(max(0, y.start - 6), y.stop + 6)
    xs = slice(max(0, x.start - 6), x.stop + 6)
    section = labels[plane, ys, xs]
    focus = (section == label).astype("uint8")
    ring = (cv2.dilate(focus, np.ones((11, 11), "uint8")) > 0) & (section == 0)
    pixels = raw[plane, ys, xs]
    signal = float(pixels[focus > 0].mean())
    contrast = signal - float(pixels[ring].mean()) if ring.any() else None
    return {
        "label": int(label),
        "voxels": int(sizes.sum()),
        "planes": int(np.count_nonzero(sizes)),
        "end": z.start == 0 or z.stop == len(raw),
        "x": cx,
        "y": cy,
        "z": plane,
        "signal": round(signal, 2),
        "contrast": round(contrast, 2) if contrast is not None else None,
    }


def render(out, raw, baseline, candidate, case, prefix):
    x, y = case["x"], case["y"]
    # Pad edge cases so that the focus stays centered.
    left, top = max(0, x - 48), max(0, y - 48)

    def crop(stack):
        window = stack[:, top : y + 48, left : x + 48]
        padded = np.zeros((len(stack), 96, 96), dtype=window.dtype)
        oy, ox = top - y + 48, left - x + 48
        padded[:, oy : oy + window.shape[1], ox : ox + window.shape[2]] = window
        return padded

    def save(name, data):
        if not cv2.imwrite(str(out / f"{prefix}-{name}.png"), np.hstack(data)):
            raise OSError("Could not write review image")

    save("raw", crop(raw))
    for name, labels in [("base", baseline), ("trial", candidate)]:
        ids = crop(labels)
        edges = np.zeros_like(ids, dtype="uint8")
        for axis in [1, 2]:
            a, b = (np.moveaxis(arr, axis, 1) for arr in (ids, edges))
            changes = a[:, 1:] != a[:, :-1]
            b[:, 1:] |= changes
            b[:, :-1] |= changes
        save(name, 255 * edges * (ids > 0))


def main():
    settings = json.loads((RESULTS / CONFIG["cellpose"] / "settings.json").read_text())
    with liffile.LifFile(DATA / settings["file"]) as f:
        a = f.images[settings["series"]]
        raw = np.stack(
            [
                a.frame(
                    C=settings["channels"][0],
                    Z=i,
                    **({"T": settings["t"]} if "T" in a.sizes else {}),
                )
                for i in range(settings["first"], settings["last"] + 1)
            ]
        )
    baseline = load("Cellpose")
    assert baseline.shape == raw.shape and raw.dtype == np.uint8
    out = WEB / "review"
    out.mkdir(exist_ok=True)
    info = {"batch": CONFIG["batch"], "groups": [], "depth": len(raw)}
    all_rows = []
    baseline_boxes = find_objects(baseline)
    for trial, kind, title, question in SETS:
        candidate = load(trial)
        ids = np.load(BATCH / "correspondence" / f"{trial}.npz")[kind]
        if trial == "CP12":
            ids = np.setdiff1d(ids, np.load(BATCH / "correspondence/CP11.npz")["lost"])
        ref = baseline if kind == "lost" else candidate
        boxes = baseline_boxes if ref is baseline else find_objects(candidate)
        rows = [measure(raw, ref, boxes, label) for label in ids]
        all_rows.extend(
            dict(
                trial=trial,
                kind=kind,
                source="Cellpose" if ref is baseline else trial,
                **r,
            )
            for r in rows
        )
        valid = sorted(
            (r for r in rows if r["contrast"] is not None), key=lambda r: r["contrast"]
        )
        if not valid:
            continue
        selected = [
            valid[i]
            for i in np.linspace(0, len(valid) - 1, min(12, len(valid)), dtype=int)
        ]
        for i, r in enumerate(selected):
            render(out, raw, baseline, candidate, r, f"{trial}-{i}")
        summary = {
            "trial": trial,
            "kind": kind,
            "title": title,
            "question": question,
            "total": len(rows),
            "one": sum(r["planes"] == 1 for r in rows),
            "end": sum(r["end"] for r in rows),
            "median": float(np.median([r["voxels"] for r in rows])),
            "medianContrast": float(np.median([r["contrast"] for r in valid])),
            "samples": selected,
        }
        print(trial, {k: v for k, v in summary.items() if k != "samples"}, flush=True)
        info["groups"].append(summary)
    if not info["groups"]:
        raise ValueError("No reviewable cases for the selected methods.")
    (out / "index.json").write_text(json.dumps(info, indent=2))
    with (out / "cases.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0]))
        w.writeheader()
        w.writerows(all_rows)


if __name__ == "__main__":
    main()
