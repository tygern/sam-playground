# Open a shared study on an Apple Silicon Mac

Get the app from GitHub and the private study ZIP from the organizer. **Leave the ZIP compressed.** The import command reads it directly. The study includes the original LIF, saved segmentations, dashboards and review cases. Keep it in authorized storage.

## First setup

1. **Prepare your Mac.** Allow about 60 GB free for this delivery, including the download, imported files and software. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) or use `brew install uv` if you have Homebrew. In Terminal, check `uv --version`, `git --version` and `make --version`. If Git or Make is missing, run `xcode-select --install` and finish installing Apple's command line tools.

2. **Clone the app once.** Run these commands in Terminal. Stay online for the first setup.

    ```sh
    cd ~
    git clone https://github.com/tygern/sam-playground.git
    cd sam-playground
    ```

3. **Load the study and open the app.** Replace `study.zip` below with the actual download name. You can also type `make import ZIP=` and drag the ZIP from Finder into Terminal immediately after the equals sign.

    ```sh
    make import ZIP="$HOME/Downloads/study.zip"
    ```

    The first run installs dependencies. Import checks every study file as it unpacks into `study/`. Wait for “Verified” and “Installed”. You can repeat the integrity check at any time before modifying the data with `make verify`. Then start the app.

    ```sh
    make serve
    ```

    Open [the study](http://127.0.0.1:8013/) once the server starts. Leave Terminal running. Press Control-C to stop. If Make reports “No rule to make target”, run `cd ~/sam-playground` first.

## Next time

Run `cd ~/sam-playground` and `make serve`. No need to import again. Keep using the same browser profile, hostname and port to see your saved ratings.

**To update the app**, stop the server with Control-C. From the cloned folder run the following commands. Your local study stays in place.

```sh
git pull --ff-only
make serve
```

**To open a revised study**, export your ratings first. Import into a new folder and use a different port to keep browser votes separate. Replace the example name with the new download. Use the same folder and port each time you return to that study.

```sh
make import STUDY=studies/v2 ZIP="$HOME/Downloads/study-v2.zip"
make serve STUDY=studies/v2 PORT=8014
```

Use [port 8014](http://127.0.0.1:8014/) for that version, including in the links below. The importer refuses to overwrite an existing study. If you received an older ZIP containing both code and data, the same import command reads only its study files.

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
