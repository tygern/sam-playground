import numpy as np


def link(previous, current, last_id, threshold=0.2):
    """One-to-one matching by adjacent-plane intersection over union."""
    count = int(current.max())
    mapping = np.zeros(count + 1, dtype=np.uint32)
    if previous is not None and count:
        a, b = previous.ravel(), current.ravel()
        mask = (a > 0) & (b > 0)
        pairs, overlap = np.unique(
            a[mask].astype("int64") * (count + 1) + b[mask], return_counts=True
        )
        left, right = np.divmod(pairs, count + 1)
        iou = overlap / (np.bincount(a)[left] + np.bincount(b)[right] - overlap)
        used = set()
        for i in np.argsort(-iou):
            if iou[i] < threshold:
                break
            if left[i] not in used and not mapping[right[i]]:
                mapping[right[i]] = left[i]
                used.add(left[i])
    for label in np.unique(current):
        if label and not mapping[label]:
            last_id += 1
            mapping[label] = last_id
    return mapping[current], last_id
