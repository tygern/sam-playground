import asyncio
import base64
import logging
from io import BytesIO
from time import monotonic

import numpy as np
from fastapi import APIRouter, Form, HTTPException, UploadFile
from PIL import Image, ImageOps

from ..models.sam import predictor
from .worker import worker

router = APIRouter()


def encode_mask(mask, size):
    plane = Image.fromarray((np.asarray(mask) > 0).astype(np.uint8) * 255)
    if plane.size != size:
        plane = plane.resize(size, Image.Resampling.NEAREST)
    buffer = BytesIO()
    plane.convert("1").save(buffer, "PNG")
    return base64.b64encode(buffer.getvalue()).decode(), plane.histogram()[255]


def analyze(data, prompt, confidence):
    start = monotonic()
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as source:
            if source.width * source.height > 25_000_000:
                raise HTTPException(413, "Choose an image up to 25 megapixels.")
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Choose a valid JPEG, PNG or WebP image.") from exc

    image.thumbnail((1280, 1280))
    try:
        result = predictor().predict(
            image, text_prompt=prompt, score_threshold=confidence
        )
    except Exception as exc:
        logging.getLogger(__name__).exception("SAM inference failed")
        message = "SAM could not run. Check the server log and model download."
        if "Metal device" in str(exc):
            message = (
                "Metal is unavailable. Start the server in a regular Mac terminal."
            )
        raise HTTPException(503, message) from exc

    objects = []
    for idx in np.argsort(-np.asarray(result.scores)):
        mask, pixels = encode_mask(result.masks[idx], image.size)
        if pixels:
            box = np.clip(result.boxes[idx], 0, [*image.size, *image.size])
            objects.append(
                {
                    "mask": mask,
                    "box": box.tolist(),
                    "pixels": pixels,
                    "score": float(result.scores[idx]),
                }
            )
    return {
        "width": image.width,
        "height": image.height,
        "objects": objects,
        "prompt": prompt,
        "seconds": round(monotonic() - start, 2),
    }


@router.post("/api/segment")
async def segment(
    image: UploadFile,
    prompt: str = Form(max_length=120),
    confidence: float = Form(0.4, ge=0.05, le=0.95),
):
    if not prompt.strip():
        raise HTTPException(422, "Enter an object to find.")
    limit = 20 * 1024 * 1024
    data = await image.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "Choose a file up to 20 MB.")
    return await asyncio.get_running_loop().run_in_executor(
        worker, analyze, data, prompt.strip(), confidence
    )
