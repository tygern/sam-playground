# SAM Playground

Compare **SAM 3.1** and **Cellpose** on an Apple Silicon Mac. Explore a Leica LIF stack, inspect individual masks through depth, or try a text prompt on a single photo.

[Received a study ZIP?](START-HERE.md) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Review masks](#review-masks) · [Share a study](docs/sharing.md)

![Stack viewer showing colored Cellpose labels, a horizontal section line, and the corresponding XZ slice below](docs/images/volume.png)

*Cellpose on a synthetic 15-plane volume. The horizontal line in the upper image picks the cross-section shown below. Click another row to move it.*

## Quick start

**Received a study ZIP?** [Follow the setup guide](START-HERE.md). Keep the ZIP compressed. Clone the app once and import the private data separately.

```sh
git clone https://github.com/tygern/sam-playground.git
cd sam-playground
```

Move the downloaded ZIP into the **imports** folder inside `sam-playground`. In the same terminal on Mac or Windows, run these commands one at a time.

```sh
uv run sam import
uv run sam serve
```

If several archives appear, choose one by number. Later, stop the server, run `git pull --ff-only` and restart with `uv run sam serve`. The imported `study/` folder stays outside Git.

Run `uv run sam --help` for all commands. If your existing workspace has `data/` and `.results/` at the repository root, use `uv run sam serve --study .`.

**Starting from source?** Install [uv](https://docs.astral.sh/uv/) and run these commands from the repository root in a Mac terminal with Metal access.

```sh
uv run sam serve
```

Open [the local app](http://127.0.0.1:8013). To explore microscopy data, place a `.lif` file in `study/data/` and refresh. Pick a channel and Z range, then choose **Segment whole field**. Zooming changes the view while inference uses the full field at native resolution.

Without a LIF file, the app starts with a sample photograph. The first inference can download several GB of model weights.

<details>
<summary><strong>Try a photo first</strong> · See the result for the prompt <code>person</code></summary>

![SAM 3.1 selecting astronaut Eileen Collins with a translucent mint mask and bounding box](docs/images/photo.png)

Open [single-image mode](http://127.0.0.1:8013/?photo). Try a different noun phrase, switch between the overlay and the original, then save the mask as a PNG. The sample is a [NASA photograph from scikit-image](THIRD_PARTY.md).

</details>

## How it works

![SAM 3.1 segments individual planes and links masks across Z. Cellpose processes 3D blocks. Both paths produce a label volume and object measurements.](docs/images/segmentation.svg)

In the stack viewer, SAM uses a text prompt to find objects on each plane. Cellpose uses the stack’s physical spacing when processing the selected depth. Both paths export an **OME-TIFF** with integer object IDs, a **CSV** of measurements, and **JSON** settings.

The experiment plans also test [preprocessing](docs/preprocessing.md) and [hybrid methods](docs/segmentation-methods.md), including using SAM detections to propose splits inside a Cellpose mask.

## Review masks

Look at the elongated object in the center. The mint Cellpose outline and the orange SAM outline trace its edge differently. Step through neighboring planes before choosing which fits better.

![Review page showing the original signal beside Cellpose and SAM outlines for the same synthetic crop, with keyboard voting controls](docs/images/review.png)

*Both microscopy screenshots use generated test data supplied to the viewer in memory. The masks are actual model outputs. Here D4 is SAM 3.1 with the prompt “white blob”. These examples illustrate the interface and do not measure accuracy.*

| During review | Keys |
| --- | --- |
| Change case | ← / → |
| Move through depth | ↓ / ↑ |
| Toggle outlines | O |
| Show all shortcuts | ? |

Use **Export all reviews** to return both rounds in one JSON file. Organizers can [combine reviews](docs/reviewing-results.md#combining-reviews) and revisit cases where reviewers disagree.

[Review saved results](docs/reviewing-results.md) or [run an experiment](docs/running-experiments.md). The public checkout includes the plans. The dashboards populate from local results.

## Local setup and development

FastAPI serves the app on loopback with no authentication. Keep it private. Images and masks stay on your machine unless you share them. The interface uses local Lit modules with no frontend build.

[Installation and offline use](docs/installation.md) · [Images and exports](docs/image-formats.md) · [Architecture](docs/architecture.md) · [Development](docs/development.md) · [Third-party notices](THIRD_PARTY.md)
