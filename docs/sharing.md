# Share study data separately from the app

Send collaborators the [setup guide](../START-HERE.md) and a private download link to a study ZIP. They clone the app once. For software updates they can run `git pull --ff-only` and restart with `uv run sam serve`. There is no need to send a new ZIP for a code change.

## Export a complete study

Run commands from the repository root. The default workspace is `study/`. Append `--study "studies/my project"` to select another workspace.

```sh
uv run sam status
uv run sam list
uv run sam share
```

The default output is `exports/study.zip`. Use `uv run sam share --zip exports/version2.zip` for a new snapshot. Use a completed, dedicated workspace and pause edits while packing. Inspect it before sharing. The unencrypted ZIP includes supported files under `data/`, `.results/` and `experiments/`, plus `dataset.json` if present. This includes all LIF images, reports, review cases, labels, experiment caches and local YAML settings there. The application, normal model caches and browser votes stay outside the ZIP. Upload it yourself to restricted storage.

## Import or update a study

Put the compressed ZIP in the cloned project’s `imports/` folder. One recognized ZIP loads automatically. For multiple archives, select by number.

```sh
uv run sam import
uv run sam serve
```

Import verifies file sizes and SHA-256 checksums in a temporary directory before installing the study. Only use a trusted source. Checksums do not authenticate the sender. Older combined ZIPs are supported and their code is ignored. Use `uv run sam verify` to recheck the imported files against the original manifest. Changes to those files will cause verification to fail.

For a new snapshot, give the ZIP a new name and import it alongside the previous study. See [updating the app and study](../START-HERE.md#next-time). Keep a separate browser profile or port for each study, especially when batch names repeat. To send just one new result, use the smaller packages below.

## Incremental handoff

To send a single image and later an individual segmentation, use separate ZIPs. Replace the filenames and IDs with your own. The exporter refuses to overwrite an existing ZIP.

```sh
uv run sam dataset sample.lif --zip exports/image.zip
uv run sam list
uv run sam experiment trial-R2-H8 --zip exports/result.zip
```

Use a LIF filename relative to the study's data directory. The result ZIP includes its settings, object table, OME-TIFF, XZ display array and source file checksum. It contains image-derived data. It does not include the original LIF or recreate an entire dashboard.

On the receiving computer, move the files to `imports/`. You can specify a path to skip the menu. Skip the dataset import if the identical file already exists in the target study.

```sh
uv run sam import imports/image.zip
uv run sam import imports/result.zip
uv run sam serve
```

The importer checks the original file's name and SHA-256 before attaching a result. It rejects conflicting destinations. Refresh the page to see the result in **Saved results**. For another dataset, select a separate study directory. Always use the same `--study` value for import, serving, and export. Different studies with identical batch names should use separate browser profiles or ports so local votes stay independent.

## Research workflows

For existing reports choose `uv run sam serve`. For new interactive jobs use the model buttons. To define a new batch, use a new study directory with the LIF and create matching baseline jobs there. Follow [running experiments](running-experiments.md), setting SAM_HOME to that same study directory for the CLI. Resuming a completed plan skips its completed trials. Keep the delivered study intact for reference.

New model files are acquired separately. The original environment's byte-identical weights and exact numerical reproducibility are not guaranteed.
