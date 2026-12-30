import asyncio
import base64
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from time import monotonic

import numpy as np
from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps

import volumes

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(ROOT / ".hf"))
REPO = "mlx-community/sam3.1-bf16"
LM_PATH = Path.home() / ".lmstudio/models" / REPO
MODEL = os.getenv(
    "SAM_MODEL", str(LM_PATH) if (LM_PATH / "model.safetensors").exists() else REPO
)
app = FastAPI(title="SAM Playground")
app.mount("/static", StaticFiles(directory=ROOT / "static"))
worker = ThreadPoolExecutor(max_workers=1)


@app.get("/")
def index():
    return FileResponse(ROOT / "static/index.html")


@lru_cache(maxsize=1)
def predictor():
    from mlx_vlm.models.sam3.generate import Sam3Predictor
    from mlx_vlm.models.sam3_1.processing_sam3_1 import Sam31Processor
    from mlx_vlm.utils import get_model_path, load_model

    path = get_model_path(MODEL)
    return Sam3Predictor(load_model(path), Sam31Processor.from_pretrained(str(path)))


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


@app.post("/api/segment")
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


volumes.install(app, worker, predictor)
