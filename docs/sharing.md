# Share study data separately from the app

Send collaborators the [setup guide](../START-HERE.md) and a private download link to a study ZIP. They clone the app once. For software updates they can run `git pull --ff-only` and restart with `make serve`. There is no need to send a new ZIP for a code change.

## Export a complete study

Run Make from the repository root. It sets `SAM_HOME` to `study/` by default. Use `STUDY="studies/my project"` consistently to select another workspace.

```sh
make status
make list
make share ZIP=exports/study.zip
```

Use a completed, dedicated workspace and pause edits while packing. Inspect it before sharing. The unencrypted ZIP includes supported files under `data/`, `.results/` and `experiments/`, plus `dataset.json` if present. This includes all LIF images, reports, review cases, labels, experiment caches and local YAML settings there. The application, normal model caches and browser votes stay outside the ZIP. Upload it yourself to restricted storage.

## Import or update a study

From a fresh clone, with the ZIP still compressed, run the following commands.

```sh
make import ZIP="$HOME/Downloads/study.zip"
make serve
```

Import verifies file sizes and SHA-256 checksums in a temporary directory before installing the study. Only use a trusted source. Checksums do not authenticate the sender. Older combined ZIPs are supported and their code is ignored. Use `make verify` to recheck the imported files against the original manifest. Changes to those files will cause verification to fail.

For a new snapshot, give the ZIP a new name and import it alongside the previous study. See [updating the app and study](../START-HERE.md#next-time). Keep a separate browser profile or port for each study, especially when batch names repeat. To send just one new result, use the smaller packages below.

## Incremental handoff

To send a single image and later an individual segmentation, use separate ZIPs. Replace the filenames and IDs with your own. Make refuses to overwrite an existing ZIP.

```sh
make dataset FILE=sample.lif ZIP=exports/image.zip
make list
make experiment RUN=trial-R2-H8 ZIP=exports/result.zip
```

Use a LIF filename relative to the study's data directory. The result ZIP includes its settings, object table, OME-TIFF, XZ display array and source file checksum. It contains image-derived data. It does not include the original LIF or recreate an entire dashboard.

On the receiving Mac, use this same software version. Skip the dataset import if the identical file already exists in the target study.

```sh
make import ZIP=exports/image.zip
make import ZIP=exports/result.zip
make serve
```

The importer checks the original file's name and SHA-256 before attaching a result. It rejects conflicting destinations. Refresh the page to see the result in **Saved results**. For another dataset, select a separate STUDY directory. Always use the same STUDY value for import, serving, and export. Different studies with identical batch names should use separate browser profiles or ports so local votes stay independent.

## Research workflows

For existing reports choose `make serve`. For new interactive jobs use the model buttons. To define a new batch, use a new study directory with the LIF and create matching baseline jobs there. Follow [running experiments](running-experiments.md), setting SAM_HOME to that same study directory for the CLI. Resuming a completed plan skips its completed trials. Keep the delivered study intact for reference.

New model files are acquired separately. The original environment's byte-identical weights and exact numerical reproducibility are not guaranteed.
