# SAM Playground

Local image and microscopy stack segmentation on Apple Silicon. FastAPI serves the UI and runs
[SAM 3.1](https://github.com/facebookresearch/sam3) via mlx-vlm on Metal.
Lit 3.3.3 and its dependencies are local ES modules under static/vendor with
their license files. No frontend build or Node installation is needed.

## Run

From a regular Mac terminal with uv installed, run

```sh
uv run --locked uvicorn app:app --port 8013
```

Visit http://127.0.0.1:8013. Keep the default loopback binding for personal use.
If no LIF files are present, the single-image sample runs automatically. On a fresh checkout, the first request downloads
[the MLX weights](https://huggingface.co/mlx-community/sam3.1-bf16) and CLIP
tokenizer to .hf unless HF_HOME is set. Allow several GB for the model.
With dependencies and weights cached, run offline using

```sh
HF_HUB_OFFLINE=1 uv run --offline --locked uvicorn app:app --port 8013
```

The server uses MLX directly. It checks ~/.lmstudio/models/mlx-community/sam3.1-bf16
for a complete model before using Hugging Face. Set SAM_MODEL to override the
model directory. LM Studio's server is not required.

## Leica LIF stacks

Place local .lif files in data/ and refresh the page. The browser lists supported
series and requests planes from the server. It never uploads a whole LIF file.
The reader supports ordinary XY stacks with Z, channel and time dimensions.
Unmerged tile axes and other non-singleton dimensions are unsupported.
3D analysis needs calibrated XYZ spacing and at least two Z planes.

1. Compare the same region across channels. The UI uses one-based channel and
   plane numbers. The API and settings file use zero-based indices. For the
   viewer, choose a channel by inspecting the signal.
   Channel colors come from Leica display metadata. Type labels under the tiles
   to save them locally in the browser. Channels are auto-contrasted individually.
2. Choose up to three channels, a time point, and a Z range. To replace the
   sole channel, add the next one before removing the first. Stack shows a
   composite in selection order. The overview and View menu control zoom.
   Display gain, zoom and panning never change the analysis input.
3. Choose a model and click **Segment whole field**. Both methods process the
   complete XY field at native resolution through the selected Z range.
   The browser polls for progress. You can refresh the page during processing.
4. Inspect the result at multiple zoom levels without running inference again.
   The object count covers the entire analyzed volume. Each XY overlay is a
   crop of the saved label plane. Click the stack image to move the XZ section
   through the first selected channel. The latest whole-field job for each
   model is restored when you open the series. Changing channels, time or the
   Z range hides mismatched overlays.
5. Download the full ZYX integer label volume (OME-TIFF), CSV with voxel counts
   and estimated volumes, and JSON with source and settings. Each job persists
   in .results/ with local display arrays. Delete obsolete result folders when
   no longer needed. Data, results and model caches are Git-ignored.

### Whole-field segmentation

SAM 3.1 analyzes 256 × 256 native-pixel tiles with at least 48 pixels of
overlap (smaller inputs use their actual dimensions). Contrast is estimated
per tile across the selected Z range. Confidence and maximum mask area apply
to each tile individually. The area filter can suppress large tissue regions.
After XY stitching, adjacent planes are matched one-to-one using intersection
over union (IoU) of at least 0.20. SAM does not bridge gaps between planes.

Cellpose 4 uses cpsam_v2, downloaded on first use to .cellpose/. It processes
3D blocks with full selected depth, Z/XY spacing correction and CPU
post-processing on Apple Silicon. The XY block width is at most 1024 pixels
and depends on the expanded depth. XY pixels should be approximately square.

Both methods compare IDs over the shared footprint of adjacent tiles or
blocks (minimum IoU 0.35) and place the seam halfway through the overlap.
Masks that disagree near a boundary may still split or merge. Verify the
results against the source before using measurements. IDs are per run.

Preview requests read individual planes. Inference assembles the selected
channels and depths in memory. The maximum is 120 million spatial voxels per
job with a 32-pixel minimum XY side. Reduce the Z range for larger volumes.
Whole-field jobs can take minutes to hours. Only one volume runs at a time.
Keep the server running for the duration of the job.

## Single images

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

## Overnight comparison

Open /static/experiments.html on the running local server to compare six
matched fields across nine Z planes. The outlines show instance boundaries.
The metrics cover the complete stack. Cellpose agreement is a foreground
Dice score and cannot establish accuracy or correct instance separation.

Open /static/methods.html for a guide to the baselines and each variation.
The experiment IDs in the results table link directly to their descriptions.

experiments.yaml defines this local study, including the two existing baseline
IDs in .results/. The baselines, private LIF and trained weights must be
present to resume. The following command resumes the same queue from cached
flow blocks and SAM tiles. The nine-hour target is for planning only.

```sh
HF_HUB_OFFLINE=1 caffeinate -s uv run --offline --locked overnight.py
```

The supervisor prevents a duplicate launch, pauses the worker on battery,
and runs until the queue finishes or is manually stopped. The supervisor starts night_power.py automatically to pause at low charge.
Keep the laptop plugged in with its lid open. Checkpoints, OME-TIFFs, and
measurements go in .results/round-01/. Local dashboard previews and metrics
are in static/night/. Both directories are excluded from Git. Keep the web
server bound to loopback because it serves the image crops.

The hybrid keeps baseline Cellpose labels and fills unoccupied pixels from
A2 objects that span at least two planes, contain at least 100 voxels and
have at most 5% overlap with Cellpose. E6 retains A2 pixels supported by
either the original SAM run or A1. These are exploratory rules. Inspect
possible splits, false positives and missing objects before interpreting counts.

### Additional Cellpose trials

The 24 variants in cellpose_sweep.yaml use all 12 cached flow blocks from
CP1. They run on CPU using four PyTorch threads. They do not run the neural
network again. CP04–CP20 vary a single setting relative to the Cellpose
baseline. CP21–CP27 combine settings. Smoothing sigmas are in Z/Y/X voxel
order, minimum sizes are voxel counts, and thresholds are Cellpose scores.

Resume this independent queue with
`HF_HUB_OFFLINE=1 caffeinate -s nice -n 5 uv run --offline --locked cellpose_sweep.py`.
Keep the original flow files and experiment configuration in place. The
worker skips completed trials and reconstructs the current trial from the
cached blocks on restart. Its lock, progress file and CSV are independent
of the SAM queue. See static/night/cp-progress.json and cp-metrics.csv.
The dashboard combines both queues. The CPU worker checks AC power and
the main low-battery watcher's status between blocks.

## Review the completed Ch 10 study

Open [Instance review](http://localhost:8013/static/review.html) to compare
60 selected disagreements. Votes are saved in the current browser for that
origin. Export the CSV to retain them elsewhere. No label volume is edited.

After the local batch completes, regenerate the review with
`uv run --locked python instance_review.py` then
`uv run --locked python review_cases.py`. These read the existing volumes
without running either model. The dashboard's Compare objects button switches
to the 3D correspondence table. Downloads include the 52 comparisons and a
case inventory for the five curated contrasts. The inventory uses zero-based
coordinates. The review UI and vote CSV show one-based Z planes.

The reference is baseline Cellpose. Matches require 3D IoU > 0.5. An object
is flagged as removed or added if less than 10% of its voxels intersect any
foreground of the other segmentation. A possible merge is a candidate covering
at least 50% of each of at least two reference labels, with each intersection
contributing at least 15% of the candidate. Splits reverse these roles.
Categories are independent and do not partition the object count.

For each group the viewer shows 12 evenly spaced ranks from the lowest to
highest local contrast. The CP12 group excludes losses already seen with
CP11. Contrast uses the largest XY section, comparing the average raw 8-bit
signal with nearby unlabeled pixels within a 5-pixel square dilation. The
sample deliberately covers extremes. It cannot estimate precision or recall.

## Round 2 · preprocessing and hybrids

Open [Round 2](static/round2.html) on the local server. The page refreshes
every 10 seconds. It reads local checkpoints under static/night/round2.
Round 2 continues on battery, including at low charge. Keep the Mac awake.

```sh
caffeinate -i uv run --locked --offline python -u round2.py
```

This study requires the completed first round, the same sample.lif and
the cached model weights. The plan and label volumes are stored separately
under .results/round-02. The supervisor retries failed workers once,
skips completed trials on restart and reuses complete tile and flow files.
The time target does not terminate a trial. The progress bar weights runs
by estimated duration. Inference times include any pauses after launch.

Each trial covers all nine planes of channel 10 at native resolution.
P0 passes through the original 8-bit signal. P1–P7 first apply
`255 * (input / 255) ** (1 / gamma)`, then Gaussian blur using the listed
XYZ voxel widths, then `clip((value - 10) * 255 / 245, 0, 255)`, rounded
once to 8 bits. These operations implement the supplied settings without
a pixel-level comparison to Imaris. SAM receives the same values in RGB
with no further tile contrast adjustment. Cellpose retains its internal
normalization. CP07 reuses each corresponding CP flow cache.

The hybrid trials start from original Cellpose and D4. H3–H8 consider
two-child disagreements where each child overlaps the parent by at least
30 voxels, covers at least 15% of it and lies mostly inside it.
H3 uses a seeded watershed inside the original boundary. H4 requires
two-plane support, at least 75 voxels per daughter, peaks at least 1.5 µm
apart and an intensity drop of 15% or more. H5 also tests merging touching
Cellpose labels if D4 spans multiple planes and the dip is at most 8%.
H6 requires CP07 to agree at both peak locations. H7 uses the H3 rule with
P1-D4 support. H8 applies H5 with P1-D4 support, then fills gaps as in H2.
These are exploratory thresholds. The signal checks use the original image
with one-pixel XY smoothing.

H8 generates a review sample of up to 200 fields, including random locations.
Every fifth sample within each group is held out. The split is by case
within the same volume, so it cannot establish generalization to other
specimens. Ratings are saved in local browser storage and exportable to CSV.
