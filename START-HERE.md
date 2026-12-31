# Open the shared microscopy study

This folder contains the app and a private study. Keep the complete folder together, including hidden files. There is no need to clone a repository. Work locally after downloading the ZIP. The original LIF, experiment outputs, and review images may be sensitive. Share only with authorized collaborators.

## On an Apple Silicon Mac

1. Allow about 60 GB of free space for this delivery including the ZIP, extracted files and Python dependencies. New runs and model weights need more space. Double-click the ZIP in Finder and open the extracted SAM-Playground folder.
2. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and ensure Make is available. With Homebrew, use `brew install uv`. If macOS prompts for the command line developer tools when you run Make, install them.
3. In Terminal, type `cd ` with a trailing space, drag the extracted folder into Terminal, then press Return. Run the following commands in that folder.

```sh
make verify
make serve
```

Verification reads every file listed in the original manifest. Run it before changing the study. The first launch installs locked Python dependencies, so connect to the internet. Wait for the server to start and open [the study](http://127.0.0.1:8013/). Leave Terminal running. Press Control-C to stop.

## Inspect the results

- **Saved results** in the viewer lists the two original model runs and saved experiments. Select a result, zoom, and click the image to inspect its XZ section. Download OME-TIFF, CSV or settings from the selection.
- **[Round 1](http://127.0.0.1:8013/static/experiments.html)** compares the original trials and links to [methods](http://127.0.0.1:8013/static/methods.html) and [case review](http://127.0.0.1:8013/static/review.html).
- **[Round 2](http://127.0.0.1:8013/static/round2.html)** compares preprocessing and hybrid methods. Scroll down to score masked examples. The holdout cases are separate from the initial review set.
- Ratings stay in your browser. Export the CSV from each review page to share your judgments. No prior browser votes are included.

Viewing saved results requires no model inference. To create a new result, select the model button in the viewer, choose channels and range, and click **Segment whole field**. The first inference may download model files. Run one inference at a time. Existing results remain available in the selector.

## Send a new result back

Run `make list` in a second terminal in this folder. Use the ID for your completed job in `make experiment RUN=job_id ZIP=exports/my-result.zip`. The recipient runs `make import ZIP=/path/to/my-result.zip` in their copy and refreshes the viewer. See [sharing](docs/sharing.md) for dataset transfers and full exports.

These are exploratory segmentations. Compare the original image and masks before interpreting counts or measurements.
