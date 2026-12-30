"""Measure label correspondence in the saved stack, without running inference."""

import csv
import json
from pathlib import Path

import numpy as np
import tifffile
import yaml

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "static/night"
RESULTS = ROOT / ".results"
CONFIG = yaml.safe_load((ROOT / "experiments.yaml").read_text())
BATCH = RESULTS / CONFIG["batch"]


def load(name):
    if name in ("Cellpose", "SAM"):
        return np.load(RESULTS / CONFIG[name.lower()] / "labels.npy", mmap_mode="r")
    return tifffile.memmap(BATCH / name / "labels.ome.tif", mode="r")


def sizes(labels):
    n = int(labels.max()) + 1
    return np.stack([np.bincount(p.ravel(), minlength=n) for p in labels])


def compare(a, b, a_sizes=None):
    """Sparse pairwise intersections. A is the reference and B the candidate."""
    if a.shape != b.shape:
        raise ValueError("Stack dimensions differ")
    sa = sizes(a) if a_sizes is None else a_sizes
    sb = sizes(b)
    na, nb = sa.sum(0), sb.sum(0)
    stride = len(nb)
    indices = []
    for plane, other in zip(a, b):
        common = (plane > 0) & (other > 0)
        indices.append(plane[common].astype("int64") * stride + other[common])
    pair, n = np.unique(np.concatenate(indices), return_counts=True)
    i, j = np.divmod(pair, stride)
    ia = np.bincount(i, weights=n, minlength=len(na))
    ib = np.bincount(j, weights=n, minlength=len(nb))
    # At >0.50 IoU each mask can match at most one other mask.
    matched = n > 0.5 * (na[i] + nb[j] - n)

    def groups(source, target, ns, nt):
        valid = (n >= 0.5 * ns[source]) & (n >= 0.15 * nt[target])
        return np.flatnonzero(np.bincount(target[valid]) >= 2)

    lost = np.flatnonzero((na > 0) & (ia < 0.1 * na) & (np.arange(len(na)) > 0))
    added = np.flatnonzero((nb > 0) & (ib < 0.1 * nb) & (np.arange(len(nb)) > 0))
    merges = groups(i, j, na, nb)
    splits = groups(j, i, nb, na)
    ta = (sa[0] > 0) | (sa[-1] > 0)
    tb = (sb[0] > 0) | (sb[-1] > 0)
    summary = {
        "objects": int(np.count_nonzero(nb[1:])),
        "matched": int(matched.sum()),
        "lost": len(lost),
        "lost_end": int(ta[lost].sum()),
        "added": len(added),
        "added_end": int(tb[added].sum()),
        "merges": len(merges),
        "splits": len(splits),
        "baseline_voxels_kept": round(float(n.sum() / max(1, na[1:].sum())), 6),
        "new_voxels": int(nb[1:].sum() - n.sum()),
        "touching_end": int(tb[1:].sum()),
        "one_plane_interior": int(
            ((np.count_nonzero(sb, axis=0)[1:] == 1) & ~tb[1:]).sum()
        ),
    }
    return summary, {"lost": lost, "added": added, "merges": merges, "splits": splits}


def main():
    a = load("Cellpose")
    sa = sizes(a)
    report = {}
    dest = BATCH / "correspondence"
    dest.mkdir(exist_ok=True)
    for file in ("progress.json", "cp-progress.json"):
        runs = json.loads((WEB / file).read_text())
        if runs["batch"] != CONFIG["batch"]:
            raise ValueError("Mismatched dashboard batch")
        for name, row in runs["rows"].items():
            if row["state"] != "done":
                continue
            summary, groups = compare(a, load(name), sa)
            assert summary["objects"] == row["count"]
            report[name] = summary
            np.savez(dest / f"{name}.npz", **groups)
            print(name, summary, flush=True)
    (WEB / "instances.json").write_text(json.dumps(report, indent=2))
    with (WEB / "instances.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["trial", *report["Cellpose"]])
        writer.writeheader()
        for name, summary in report.items():
            writer.writerow(dict(trial=name, **summary))


if __name__ == "__main__":
    main()
