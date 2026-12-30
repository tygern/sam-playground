# Development

Use the locked uv environment. The default test suite uses generated arrays and mock inference. Optional tests cover a particular local Leica reference volume and live SAM inference.

```sh
uv sync --locked
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked python -m unittest -v
uv build --wheel
```

Set SAM_TEST_LIF to the reference filename in SAM_DATA to run the two reference stack checks. They expect a 3782 × 2863 image with 14 channels and nine planes. Set SAM_TEST_METAL=1 to exercise SAM with the bundled sample on a Metal-capable Mac. This can load model weights and use the GPU.

## Optional browser checks

Run the server on port 18013, then use a second terminal with Node installed.

```sh
npm install --no-save --no-package-lock playwright@1.56.1
npx playwright install chromium
node tests/smoke.cjs
```

The browser test intercepts the photo inference request. Set BASE_URL to target another development server or CHROME_CHANNEL=chrome to use installed Chrome. Application startup itself needs no Node tools.

Keep private plan files under experiments with a .local.yaml suffix. Never stage local data, masks, reports, caches, tokens or downloaded weights. Review staged changes before publishing.
