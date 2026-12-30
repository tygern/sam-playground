import numpy as np
from scipy import ndimage as ndi
from skimage.segmentation import watershed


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
