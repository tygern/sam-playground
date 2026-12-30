"""Build matched nine-plane crops for blinded local comparison."""

import json

import cv2
import numpy as np
import tifffile
from scipy.ndimage import find_objects

from .checkpoints import save
from .comparison import compare
from .review import measure
from .runner import labels


def sample_cases(raw, cp, d4, p1):
    rng = np.random.default_rng(20261230)
    groups = compare(cp, d4)[1]
    changed = compare(d4, p1)[1]
    used = set()
    cases = []

    def take(title, n, labels, ids):
        boxes = find_objects(labels)
        count = 0
        for i in rng.permutation(ids):
            point = measure(raw, labels, boxes, i)
            x, y, z = (point[k] for k in "xyz")
            if any((x - a) ** 2 + (y - b) ** 2 < 24**2 for a, b in used):
                continue
            used.add((x, y))
            cases.append(
                {"group": title, "x": x, "y": y, "z": z, "holdout": count % 5 == 4}
            )
            count += 1
            if count == n:
                break

    take("D4 separates", 50, cp, groups["splits"])
    take("Cellpose separates", 40, d4, groups["merges"])
    take("P1 changes", 40, d4, np.union1d(changed["splits"], changed["lost"]))
    take("D4 only", 15, d4, groups["added"])
    take("Cellpose only", 15, cp, groups["lost"])
    for i in range(40):
        z, y, x = map(int, rng.integers([0, 48, 48], np.array(raw.shape) - [0, 48, 48]))
        cases.append(
            {"group": "Random field", "x": x, "y": y, "z": z, "holdout": i % 5 == 4}
        )
    rng.shuffle(cases)
    return cases


def build(raw, combined, out, web):
    def read(name):
        return tifffile.memmap(out / name / "labels.ome.tif", mode="r")

    cp, d4 = labels("Cellpose"), labels("D4")
    p1 = read("P1-D4")
    cases = sample_cases(raw, cp, d4, p1)
    folder = web / "cases"
    folder.mkdir(exist_ok=True)
    stacks = {
        "raw": raw,
        "Cellpose": cp,
        "CP07": labels("CP07"),
        "D4": d4,
        "P1-D4": p1,
        "H8": combined,
    }
    for key in ["H2", "H3", "H4", "H5", "H6", "H7"]:
        if (out / key / "labels.ome.tif").exists():
            stacks[key] = read(key)
    for i, case in enumerate(cases):
        x, y = case["x"], case["y"]
        for name, stack in stacks.items():
            crop = np.zeros((len(raw), 96, 96), stack.dtype)
            left, top = max(x - 48, 0), max(y - 48, 0)
            patch = stack[:, top : y + 48, left : x + 48]
            a, b = top - y + 48, left - x + 48
            crop[:, a : a + patch.shape[1], b : b + patch.shape[2]] = patch
            if name != "raw":
                edge = np.zeros(crop.shape, bool)
                for axis in (1, 2):
                    ids, border = (np.moveaxis(arr, axis, 1) for arr in (crop, edge))
                    diff = ids[:, 1:] != ids[:, :-1]
                    border[:, 1:] |= diff
                    border[:, :-1] |= diff
                crop = (255 * (edge & (crop != 0))).astype("u1")
            if not cv2.imwrite(str(folder / f"{i}-{name}.png"), np.hstack(crop)):
                raise OSError("Failed to write review crop")
    save(
        folder / "index.json",
        json.dumps({"cases": cases, "methods": list(stacks)[1:], "depth": len(raw)}),
    )
    return len(cases)
