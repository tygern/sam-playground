# SAM Playground

Text-guided image segmentation on Apple Silicon. FastAPI serves the UI and runs
[SAM 3.1](https://github.com/facebookresearch/sam3) via mlx-vlm on Metal.
Lit 3.3.3 and its dependencies are local ES modules under static/vendor with
their license files. No frontend build or Node installation is needed.

## Run

From a regular Mac terminal with uv installed, run

```sh
uv run --locked uvicorn app:app --port 8013
```

Visit http://127.0.0.1:8013. Keep the default loopback binding for personal use.
The sample runs automatically. On a fresh checkout, the first request downloads
[the MLX weights](https://huggingface.co/mlx-community/sam3.1-bf16) and CLIP
tokenizer to .hf unless HF_HOME is set. Allow several GB for the model.
With dependencies and weights cached, run offline using

```sh
HF_HUB_OFFLINE=1 uv run --offline --locked uvicorn app:app --port 8013
```

The server uses MLX directly. It checks ~/.lmstudio/models/mlx-community/sam3.1-bf16
for a complete model before using Hugging Face. Set SAM_MODEL to override the
model directory. LM Studio's server is not required.

## Use

Open, paste or drop a JPEG, PNG or WebP up to 20 MiB and 25 megapixels.
Enter a short noun phrase and run segmentation again after changing the prompt
or minimum confidence. Click object rows to hide or restore individual masks.
The percentages below object names measure image area. Scores on the right
show model confidence.

The server processes the image in memory at up to 1280 pixels on its longest
side. The browser scales results to the original dimensions for PNG export.
Overlay saves the current view with boxes and tint. Mask saves the union of
visible masks as white on black. Images stay on the local machine.

## Test

Run `uv run --locked python -m unittest -v` on a Mac with Metal access.
The integration test uses real model weights and the bundled
[NASA photo of Eileen Collins](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.astronaut)
from scikit-image. The API schema is available at /docs.
