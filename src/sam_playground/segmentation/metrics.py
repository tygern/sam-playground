import numpy as np


def occupancy(v):
    counts = np.stack([np.bincount(p.ravel(), minlength=int(v.max()) + 1) for p in v])
    return counts.sum(0), np.count_nonzero(counts, axis=0)


def dice(a, b):
    common = sum(
        np.count_nonzero((x != 0) & (y != 0)) for x, y in zip(a, b, strict=False)
    )
    return round(2 * common / max(1, np.count_nonzero(a) + np.count_nonzero(b)), 4)


def crossings(v, tiles):
    ratios = []
    for axis in (1, 2):
        seams = sorted({t[axis - 1] + t[axis + 1] // 2 for t in tiles if t[axis + 1]})
        if not seams:
            continue
        a = v.take(np.array(seams) - 1, axis=axis)
        b = v.take(seams, axis=axis)
        valid = (a > 0) & (b > 0)
        if valid.any():
            ratios.append(np.mean(a[valid] != b[valid]))
    return round(float(np.mean(ratios)), 4) if ratios else None
