# Open a shared study on Mac or Windows

The app comes from GitHub. The study ZIP comes from the organizer and contains the original images, saved segmentations and review cases. **Leave the ZIP compressed.** Keep it in authorized storage. Allow about 60 GB free for the example delivery, including the download, imported files and software.

## First setup

1. **Install [Git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/).** Open Terminal on Mac or PowerShell on Windows. Check that `git --version` and `uv --version` both print a version. Reopen the terminal after installing software.

2. **Download the app once.** Run these commands one line at a time. They create a folder called `sam-playground` in your home folder.

    ```sh
    cd ~
    git clone https://github.com/tygern/sam-playground.git
    cd sam-playground
    ```

3. **Load your study.** In Finder or File Explorer, open `sam-playground` and move the downloaded ZIP into its **imports** folder. Back in the same terminal, run the following command.

    ```sh
    uv run sam import
    ```

    Stay online while uv installs the software on first use. One recognized ZIP loads automatically. If several appear, type the number beside yours and press Enter. You can type `q` to cancel. The importer checks each file while extracting it into `study/` and leaves your ZIP intact. Wait for “Ready” and run the following command.

    ```sh
    uv run sam serve
    ```

    Open [the study](http://127.0.0.1:8013/) once the server starts. Leave the terminal open. Press Ctrl+C to stop. If the command can't find the project, run `cd ~/sam-playground` first.

## Next time

You only need two commands. Keep the same browser profile, hostname and port to see your previous ratings.

```sh
cd ~/sam-playground
uv run sam serve
```

**To update the app**, stop the server with Ctrl+C. From the cloned folder run the following commands. Your local study stays in place.

```sh
git pull --ff-only
uv run sam serve
```

**To open a revised study**, export your ratings first. Put the new ZIP in `imports/`, then use a new folder and port to keep your old work and votes separate.

```sh
uv run sam import --study studies/v2
uv run sam serve --study studies/v2 --port 8014
```

Select the new ZIP if prompted. Use the same serve command and [port 8014](http://127.0.0.1:8014/) for that version, including in the links below. The importer refuses to overwrite an existing study. Older bundled ZIPs also work. Only their study files are imported.

## Inspect the results

- **Saved results** in the viewer lists the two original model runs and saved experiments. Select a result, zoom, and click the image to inspect its XZ section. Download OME-TIFF, CSV or settings from the selection.
- **[Round 1](http://127.0.0.1:8013/static/experiments.html)** compares the original trials and links to [methods](http://127.0.0.1:8013/static/methods.html) and [case review](http://127.0.0.1:8013/static/review.html).
- **[Round 2](http://127.0.0.1:8013/static/round2.html)** compares preprocessing and hybrid methods. Scroll down to score masked examples. The holdout cases are separate from the initial review set.

Viewing saved results requires no model inference. New SAM runs require an Apple Silicon Mac with Metal. To create a new result, select the model button in the viewer, choose channels and range, and click **Segment whole field**. The first inference may download model files. Run one inference at a time. Existing results remain available in the selector.

## Score cases and send your reviews back

1. Use a regular browser window. Enter a unique name or alias in **Reviewer** on either review page. Use one browser profile per person. Changing the name relabels all your votes. The original ZIP contains no votes.
2. In [Round 1 case review](http://127.0.0.1:8013/static/review.html), compare the center of the original image with both outlines across Z planes. Choose the closer result, **Neither**, or **Unsure**. Press **N** for the next unrated case.
3. In [Round 2](http://127.0.0.1:8013/static/round2.html), scroll to **Disagreement review**. Keep **Hide names** checked for blinded review. Select a view with **A / S / D / F**, then rate it with **1–7**. Repeat for each view. Leave **Holdout set** off unless asked to review it. Press **?** for shortcuts.
4. Click **Export all reviews** on either page. Send the small `reviews-<name>.json` file to the organizer via the agreed private channel. It contains your name, study identifier and scores for both rounds, including partial work. You do not need to return images or the ZIP. Export again after any changes and send the latest copy.

Scores stay in this browser until you export. Clearing site data loses local scores. Finish blind scoring before inspecting the JSON or dashboard, which reveal method names. The individual CSV buttons are for spreadsheet use.

**Organizers** can open [Import & consensus](http://127.0.0.1:8013/static/consensus.html) and drop in the JSON files. See [combining reviews](docs/reviewing-results.md#combining-reviews) for details.

## Send a new result back

Run `uv run sam list` in a second terminal in this folder. Use the ID for your completed job in `uv run sam experiment job_id --zip exports/my-result.zip`. The recipient places the ZIP in `imports/`, runs `uv run sam import` in their copy, and refreshes the viewer. See [sharing](docs/sharing.md) for dataset transfers and full exports.

These are exploratory segmentations. Compare the original image and masks before interpreting counts or measurements.
