import numpy as np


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
