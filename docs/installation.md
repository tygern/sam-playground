# Installation

For shared studies on Mac or Windows, follow [the setup guide](../START-HERE.md). The CLI uses `study/` by default. Use `--study .` for older workspaces with data and results at the project root.

For SAM inference, use Python 3.12 through uv on Apple Silicon. Run from a regular terminal to give MLX access to Metal. The Python package includes the Lit modules, styles and sample image.

```sh
uv sync --locked
uv run --locked sam serve --port 8013
```

The first SAM request checks for a local model under `~/.lmstudio/models/mlx-community/sam3.1-bf16`. If unavailable, it resolves [the MLX weights](https://huggingface.co/mlx-community/sam3.1-bf16) from Hugging Face. MLX runs inference directly. You can leave LM Studio closed. Set `SAM_MODEL` to override the location. Cellpose fetches cpsam_v2 on first use. Allow space for models, label volumes, flow caches and tile predictions.

After caching the dependencies and model files, use the following command for offline startup.

```sh
HF_HUB_OFFLINE=1 uv run --locked --offline sam serve
```

| Variable | Purpose | Default |
| --- | --- | --- |
| SAM_HOME | Local working directory | `study/` for the CLI |
| SAM_DATA | Read local LIF files here | SAM_HOME/data |
| SAM_CHANNEL | Initially selected channel, one-based | 1 |
| SAM_REPORTS | Dashboard JSON, CSV and previews | SAM_HOME/.results/reports |
| HF_HOME | Hugging Face cache | SAM_HOME/.hf |
| CELLPOSE_LOCAL_MODELS_PATH | Cellpose cache | SAM_HOME/.cellpose |

Use the same environment when starting the server and the experiments. Choose a dedicated directory for SAM_REPORTS. Its JSON, CSV, PNG and text files are accessible through the local server. Keep source data and credentials outside it.
