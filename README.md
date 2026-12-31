# SAM Playground

Run SAM 3.1 and Cellpose locally on an Apple Silicon Mac. Inspect channels in a Leica LIF stack, segment the full field through depth, export labeled volumes, and compare methods in a browser. The interface uses FastAPI and local Lit modules with no frontend build.

**Received a study ZIP?** Follow [START-HERE](START-HERE.md). Use `make serve` to open the bundled study. See [sharing](docs/sharing.md) for Makefile exports and imports.

## Quick start for a source checkout

Install [uv](https://docs.astral.sh/uv/) and run these commands from the repository root in a Mac terminal with Metal access.

```sh
uv sync --locked
uv run --locked sam-playground serve
```

Open [the local app](http://127.0.0.1:8013). Without a LIF file the app starts with a sample photograph. The first inference can download several GB of weights. To use microscopy data, put a local `.lif` file in `data/` and refresh. Choose a channel, inspect the Z planes, then select **Segment whole field**.

Image data and masks stay local. The server binds to loopback and has no authentication. Keep it private. Use this experimental software for research and visually verify measurements.

## Guides

- [Installation, model weights and offline use](docs/installation.md)
- [Images, LIF stacks and exports](docs/image-formats.md)
- [Segmentation methods](docs/segmentation-methods.md) and [preprocessing](docs/preprocessing.md)
- [Running and resuming experiments](docs/running-experiments.md)
- [Comparing results and reviewing disagreements](docs/reviewing-results.md)
- [Architecture](docs/architecture.md) and [development](docs/development.md)
- [Third-party notices](THIRD_PARTY.md)

The dashboards need local experiment outputs. The public source repository excludes microscopy datasets, model weights and study results. A shared ZIP can include a private study.
