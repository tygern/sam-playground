import os
from functools import lru_cache
from pathlib import Path

REPO = "mlx-community/sam3.1-bf16"
LM_PATH = Path.home() / ".lmstudio/models" / REPO
MODEL = os.getenv(
    "SAM_MODEL", str(LM_PATH) if (LM_PATH / "model.safetensors").exists() else REPO
)


@lru_cache(maxsize=1)
def predictor():
    from mlx_vlm.models.sam3.generate import Sam3Predictor
    from mlx_vlm.models.sam3_1.processing_sam3_1 import Sam31Processor
    from mlx_vlm.utils import get_model_path, load_model

    path = get_model_path(MODEL)
    return Sam3Predictor(load_model(path), Sam31Processor.from_pretrained(str(path)))
