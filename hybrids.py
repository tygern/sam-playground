"""Conservative two-way proposals on fixed Cellpose and D4 label volumes."""

from collections import defaultdict

import numpy as np
import tifffile
from scipy import ndimage as ndi
from skimage.segmentation import watershed

import overnight as old


def pairs(a, b):
    """Return one-to-two disagreements with substantial shared volume."""
    na = np.bincount(a.ravel())
    nb = np.bincount(b.ravel())
    stride = len(nb)
    shared = []
    for x, y in zip(a, b):
        keep = (x > 0) & (y > 0)
        shared.append(x[keep].astype("i8") * stride + y[keep])
    ids, n = np.unique(np.concatenate(shared), return_counts=True)
    left, right = np.divmod(ids, stride)

    def proposals(i, j, ni, nj):
        groups = defaultdict(list)
        good = (n >= 30) & (n >= 0.15 * ni[i]) & (n > 0.5 * nj[j])
        for parent, child in zip(i[good], j[good]):
            groups[parent].append(child)
        return {k: v for k, v in groups.items() if len(v) == 2}

    return proposals(left, right, na, nb), proposals(right, left, nb, na)


def centers(image, masks):
    return tuple(
        np.unravel_index(np.where(m, image, -1).argmax(), image.shape) for m in masks
    )


def dip(image, points, spacing):
    a, b = np.array(points)
    if np.linalg.norm((a - b) * spacing[::-1]) < 1.5:
        return None
    line = ndi.map_coordinates(image, np.linspace(a, b, 21).T, order=1)
    peak = min(line[0], line[-1])
    return float(line[4:-4].min() / peak) if peak > 0 else None


def agreement(other, points, split):
    a, b = (other[p] for p in points)
    return bool(a and b and ((a != b) == split))


def partition(image, mask, seeds, spacing, strict, other=None):
    if not all(m.any() for m in seeds):
        return None
    points = centers(image, seeds)
    if other is not None and not agreement(other, points, True):
        return None
    if strict:
        ratio = dip(image, points, spacing)
        if ratio is None or ratio > 0.85:
            return None
        if any(np.count_nonzero(m.any((1, 2))) < 2 for m in seeds):
            return None
    markers = np.zeros(mask.shape, "i4")
    for i, p in enumerate(points, 1):
        markers[p] = i
    parts = watershed(-image, markers, mask=mask)
    if np.any(mask & (parts == 0)):
        return None
    for label in [1, 2]:
        region = parts == label
        if region.sum() < (75 if strict else 30):
            return None
        if strict and np.count_nonzero(region.any((1, 2))) < 2:
            return None
    return parts == 2


def fill(result, d4):
    counts, planes = old.occupancy(d4)
    overlap = sum(
        np.bincount(b[a > 0], minlength=len(counts)) for a, b in zip(result, d4)
    )
    valid = np.flatnonzero((counts >= 100) & (planes >= 2) & (overlap <= 0.05 * counts))
    valid = valid[valid != 0]
    lookup = np.zeros(len(counts), "u4")
    lookup[valid] = int(result.max()) + 1 + np.arange(len(valid))
    for plane, source in zip(result, d4):
        blank = plane == 0
        plane[blank] = lookup[source[blank]]
    return len(valid)


def combine(name, raw, spacing, out, report):
    cp = old.labels("Cellpose")
    d4 = old.labels("D4")
    result = cp.astype("u4")
    changes = {"split": 0, "merge": 0, "add": 0}
    if name != "H2":
        other = None
        if name == "H6":
            other = old.labels("CP07")
        if name in ("H7", "H8"):
            other = tifffile.memmap(out / "P1-D4/labels.ome.tif", mode="r")
        report(0, 0, "Matching objects")
        splits, merges = pairs(cp, d4)
        boxes = ndi.find_objects(cp)
        image = ndi.gaussian_filter(raw.astype("f"), (0, 1, 1))
        last = int(cp.max())
        modified = set()
        for index, (parent, children) in enumerate(splits.items()):
            if index % 250 == 0:
                report(index, len(splits), "Checking splits")
            box = boxes[parent - 1]
            mask = cp[box] == parent
            seeds = [(d4[box] == c) & mask for c in children]
            piece = partition(
                image[box],
                mask,
                seeds,
                spacing,
                name not in ("H3", "H7"),
                None if other is None else other[box],
            )
            if piece is not None:
                last += 1
                result[box][piece] = last
                changes["split"] += 1
                modified.add(parent)
        if name in ("H5", "H6", "H8"):
            for index, (parent, (a, b)) in enumerate(merges.items()):
                if index % 250 == 0:
                    report(index, len(merges), "Checking merges")
                if a in modified or b in modified:
                    continue
                box = tuple(
                    slice(min(x.start, y.start), max(x.stop, y.stop))
                    for x, y in zip(boxes[a - 1], boxes[b - 1])
                )
                first, second = (cp[box] == i for i in (a, b))
                if not (ndi.binary_dilation(first) & second).any():
                    continue
                joint = d4[box] == parent
                if np.count_nonzero(joint.any((1, 2))) < 2:
                    continue
                points = centers(image[box], [first, second])
                ratio = dip(image[box], points, spacing)
                if ratio is None or ratio < 0.92:
                    continue
                if other is not None and not agreement(other[box], points, False):
                    continue
                result[box][second] = a
                modified.update((a, b))
                changes["merge"] += 1
    if name in ("H2", "H8"):
        report(0, 0, "Filling gaps")
        changes["add"] = fill(result, d4)
    return result, changes
