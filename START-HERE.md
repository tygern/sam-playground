# Open the shared microscopy study

This folder contains the app and a private study. Keep the complete folder together, including hidden files. There is no need to clone a repository. Work locally after downloading the ZIP. The original LIF, experiment outputs, and review images may be sensitive. Share only with authorized collaborators.

## On an Apple Silicon Mac

1. **Extract the full study ZIP.** Allow about 60 GB of free space for this delivery, including the ZIP, extracted files and Python dependencies. Double-click the downloaded ZIP in Finder. Open the extracted `SAM-Playground` folder. It should contain `Makefile`, `manifest.json` and `study/`. The full ZIP includes the app. Skip `make import`, which is for separate dataset and experiment packages.

2. **Set up your Mac.** Install [uv](https://docs.astral.sh/uv/getting-started/installation/). If you use Homebrew, run `brew install uv`. Open Terminal and check `uv --version` and `make --version`. If Make is missing, run `xcode-select --install` and finish installing Apple's command line tools. Stay online for the first setup.

3. **Start the app from the extracted folder.** In Terminal, type `cd` followed by a space, drag the extracted `SAM-Playground` folder into Terminal and press Return. Verify the delivery before changing any files.

    ```sh
    make verify
    ```

    Wait for “Verified … files”. If verification fails on a fresh copy, extract again into a new folder or ask the sender for a fresh download. Keep any existing work. After verification, run the following in the same Terminal window.

    ```sh
    make serve
    ```

    The first launch installs the software dependencies. When the server starts, open [the study](http://127.0.0.1:8013/). Leave Terminal running. Press Control-C to stop. Next time, return to the same folder and run only `make serve`.

    If Make reports “No rule to make target”, check that you opened the folder containing `Makefile`. If the port is busy, use `make serve PORT=8014` and change the port in the links below to 8014. Keep using the same port and browser profile to see your saved ratings.

## Inspect the results

- **Saved results** in the viewer lists the two original model runs and saved experiments. Select a result, zoom, and click the image to inspect its XZ section. Download OME-TIFF, CSV or settings from the selection.
- **[Round 1](http://127.0.0.1:8013/static/experiments.html)** compares the original trials and links to [methods](http://127.0.0.1:8013/static/methods.html) and [case review](http://127.0.0.1:8013/static/review.html).
- **[Round 2](http://127.0.0.1:8013/static/round2.html)** compares preprocessing and hybrid methods. Scroll down to score masked examples. The holdout cases are separate from the initial review set.

Viewing saved results requires no model inference. To create a new result, select the model button in the viewer, choose channels and range, and click **Segment whole field**. The first inference may download model files. Run one inference at a time. Existing results remain available in the selector.

## Score cases and send your reviews back

1. Use a regular browser window. Enter a unique name or alias in **Reviewer** on either review page. Use one browser profile per person. Changing the name relabels all your votes. The original ZIP contains no votes.
2. In [Round 1 case review](http://127.0.0.1:8013/static/review.html), compare the center of the original image with both outlines across Z planes. Choose the closer result, **Neither**, or **Unsure**. Press **N** for the next unrated case.
3. In [Round 2](http://127.0.0.1:8013/static/round2.html), scroll to **Disagreement review**. Keep **Hide names** checked for blinded review. Select a view with **A / S / D / F**, then rate it with **1–7**. Repeat for each view. Leave **Holdout set** off unless asked to review it. Press **?** for shortcuts.
4. Click **Export all reviews** on either page. Send the small `reviews-<name>.json` file to the organizer via the agreed private channel. It contains your name, study identifier and scores for both rounds, including partial work. You do not need to return images or the ZIP. Export again after any changes and send the latest copy.

Scores stay in this browser until you export. Clearing site data loses local scores. Finish blind scoring before inspecting the JSON or dashboard, which reveal method names. The individual CSV buttons are for spreadsheet use.

**Organizers** can open [Import & consensus](http://127.0.0.1:8013/static/consensus.html) and drop in the JSON files. See [combining reviews](docs/reviewing-results.md#combining-reviews) for details.

## Send a new result back

Run `make list` in a second terminal in this folder. Use the ID for your completed job in `make experiment RUN=job_id ZIP=exports/my-result.zip`. The recipient runs `make import ZIP=/path/to/my-result.zip` in their copy and refreshes the viewer. See [sharing](docs/sharing.md) for dataset transfers and full exports.

These are exploratory segmentations. Compare the original image and masks before interpreting counts or measurements.
