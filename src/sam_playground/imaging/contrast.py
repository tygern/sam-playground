import cv2
import numpy as np


def preprocess(tile, method, bounds):
    if method == "fixed8":
        return np.repeat(tile, 3, axis=-1)
    raw = tile[..., 0]
    lo, hi = (
        bounds
        if method == "global"
        else np.percentile(raw.ravel()[:: max(1, raw.size // 200000)], [1, 99.8])
    )
    gray = np.clip(
        (raw.astype("f") - np.float32(lo)) * np.float32(255 / max(hi - lo, 1e-8)),
        0,
        255,
    ).astype("uint8")

    def enhance(stack):
        clahe = cv2.createCLAHE(clipLimit=2, tileGridSize=(8, 8))
        return np.stack([clahe.apply(img) for img in stack])

    if method in ("subtract", "subtract_clahe", "filters"):
        sub = np.stack([cv2.subtract(a, cv2.GaussianBlur(a, (0, 0), 12)) for a in gray])
        if method == "filters":
            return np.stack([gray, enhance(gray), sub], axis=-1)
        gray = sub
    if method in ("clahe", "subtract_clahe"):
        gray = enhance(gray)
    if method == "gamma":
        gray = (255 * (gray.astype("f") / 255) ** 0.6).astype("uint8")
    if method in ("projection", "adjacent"):
        prev = np.concatenate([gray[:1], gray[:-1]])
        following = np.concatenate([gray[1:], gray[-1:]])
        window = np.stack([prev, gray, following], axis=-1)
        if method == "adjacent":
            return window
        return np.stack(
            [gray, window.max(-1), window.mean(-1).astype("uint8")], axis=-1
        )
    return np.repeat(gray[..., None], 3, axis=-1)
