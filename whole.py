"""Native-resolution inference, independent of the preview window."""

import time

import numpy as np
from PIL import Image


def starts(length, size=256, overlap=48):
    if length <= size:
        return [0]
    steps = (length - size + size - overlap - 1) // (size - overlap)
    return np.linspace(0, length - size, steps + 1).round().astype(int).tolist()


def merge(dest, tile, top, left, next_id):
    """Match instances using only the already visited part of this tile."""
    mapping = np.zeros(int(tile.max()) + 1, np.uint32)
    if len(mapping) == 1:
        return next_id
    if top or left:
        # Use each pixel of the L-shaped common footprint exactly once.
        a = np.concatenate([dest[..., :top, :].ravel(), dest[..., top:, :left].ravel()])
        b = np.concatenate([tile[..., :top, :].ravel(), tile[..., top:, :left].ravel()])
        both = (a > 0) & (b > 0)
        pairs, sizes = np.unique(
            a[both].astype("int64") * len(mapping) + b[both], return_counts=True
        )
        old, new = np.divmod(pairs, len(mapping))
        iou = sizes / (np.bincount(a)[old] + np.bincount(b)[new] - sizes)
        used = set()
        for i in np.argsort(-iou):
            if iou[i] < 0.35:
                break
            if old[i] not in used and mapping[new[i]] == 0:
                mapping[new[i]] = old[i]
                used.add(old[i])
    # Keep predictions away from the outer edge of each tile where possible.
    core = np.s_[..., top // 2 :, left // 2 :]
    for label in np.unique(tile[core]):
        if label and not mapping[label]:
            next_id += 1
            mapping[label] = next_id
    dest[core] = mapping[tile[core]]
    return next_id


def tiled_sam(data, request, predictor, job, rgb, link, report):
    depth, height, width = data.shape[:3]
    ys, xs = starts(height), starts(width)
    labels = np.zeros((depth, height, width), dtype=np.uint32)
    ids = [0] * depth
    model = predictor()
    start = time.monotonic()
    total = len(ys) * len(xs)
    done = 0
    for iy, y in enumerate(ys):
        for ix, x in enumerate(xs):
            tile = data[:, y : y + 256, x : x + 256]
            images = np.clip(rgb(tile), 0, 255).astype("uint8")
            top = ys[iy - 1] + 256 - y if iy else 0
            left = xs[ix - 1] + 256 - x if ix else 0
            for z, plane in enumerate(images):
                result = model.predict(
                    Image.fromarray(plane),
                    text_prompt=request.prompt.strip(),
                    score_threshold=request.confidence,
                )
                current = np.zeros(plane.shape[:2], dtype=np.uint32)
                for n, index in enumerate(np.argsort(result.scores), 1):
                    mask = result.masks[index] > 0
                    if mask.mean() <= request.max_area:
                        current[mask] = n
                dest = labels[z, y : y + 256, x : x + 256]
                ids[z] = merge(dest, current, top, left, ids[z])
            done += 1
            job.update(
                message=f"SAM 3.1 · {done} / {total} tiles",
                done=done,
                total=total,
                seconds=round(time.monotonic() - start, 1),
            )
            report(job)
    last = 0
    for z in range(depth):
        labels[z], last = link(labels[z - 1] if z else None, labels[z], last)
    return labels


def tiled_cellpose(data, request, model, spacing, job, report):
    """Keep the full Z axis together, including when the XY field is large."""
    depth, height, width = data.shape[:3]
    # Cellpose resamples Z before evaluating the three orthogonal views.
    # Bound the expanded volume of each block, even for anisotropic stacks.
    ratio = spacing[2] / spacing[0]
    size = max(128, min(1024, int((64000000 / (depth * max(1, ratio))) ** 0.5)))
    overlap = min(96, size // 4)
    ys, xs = starts(height, size, overlap), starts(width, size, overlap)
    labels = np.zeros((depth, height, width), dtype=np.uint32)
    total = len(ys) * len(xs)
    last = 0
    for iy, y in enumerate(ys):
        for ix, x in enumerate(xs):
            done = iy * len(xs) + ix
            job.update(
                message=f"Cellpose 3D · block {done + 1} of {total}",
                done=done,
                total=total,
            )
            report(job)
            tile = data[:, y : y + size, x : x + size]
            masks = model.eval(
                tile.copy(),
                channel_axis=3,
                z_axis=0,
                do_3D=True,
                anisotropy=ratio,
                cellprob_threshold=request.threshold,
            )[0]
            if masks.shape != tile.shape[:3]:
                raise ValueError("Unexpected Cellpose dimensions")
            top = ys[iy - 1] + size - y if iy else 0
            left = xs[ix - 1] + size - x if ix else 0
            last = merge(labels[:, y : y + size, x : x + size], masks, top, left, last)
    job.update(done=total)
    return labels
