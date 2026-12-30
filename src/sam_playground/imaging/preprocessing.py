import numpy as np
from scipy.ndimage import gaussian_filter


def rgb(data):
    # Per-channel contrast, shared across Z for inference.
    sample = data.reshape(-1, data.shape[-1])
    lo, hi = np.percentile(sample[:: max(1, len(sample) // 200000)], [1, 99.8], axis=0)
    values = np.clip(
        (data.astype(np.float32) - lo.astype("f"))
        * (255 / np.maximum(hi - lo, 1e-8)).astype("f"),
        0,
        255,
    ).astype("uint8")
    if values.shape[-1] == 1:
        return np.repeat(values, 3, axis=-1)
    return (
        values
        @ np.array([[79, 255, 184], [255, 68, 147], [90, 130, 255]], dtype="float32")[
            : values.shape[-1]
        ]
        / 255
    )


def transform(data, key, recipes):
    if data.dtype != np.uint8 or data.shape[-1] != 1:
        raise ValueError("Expected single-channel 8-bit ZYXC stack")
    if key == "P0":
        return data
    gamma, xyz = recipes[key]
    f = (data[..., 0].astype("f") / 255) ** (1 / gamma) * 255
    if any(xyz):
        gaussian_filter(f, xyz[::-1], output=f)
    return np.rint(np.clip((f - 10) * (255 / 245), 0, 255)).astype("u1")[..., None]
