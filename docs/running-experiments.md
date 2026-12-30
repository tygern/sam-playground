# Running experiments

The included plans reproduce a particular nine-plane, single-channel study. The input and completed baseline jobs are local prerequisites. The plans are templates, and their preview coordinates need to fit your image.

1. Create matching whole-field SAM and Cellpose jobs using the same LIF file, series, time, channels and Z range in the viewer. Use a calibrated 8-bit stack. For the original SAM baseline use “nucleus”, 11% confidence and an 11% maximum tile area. Use Cellpose threshold 0.
2. Find the completed job IDs in [the jobs list](http://127.0.0.1:8013/api/lif/jobs). The IDs identify folders in `.results/`. Set the following variables in the terminal that will run the experiments.

```sh
export SAM_BASE_SAM=replace_with_sam_job_id
export SAM_BASE_CELLPOSE=replace_with_cellpose_job_id
uv run --locked sam-playground experiments templates
```

3. For custom fields copy the printed directory's `round-01.yaml` to `experiments/round-01.local.yaml`. Set the named XY origins for the 256-pixel review crops. Local plans override the bundled defaults. Use a separate SAM_HOME for a different study. The smaller [example](../experiments/example.yaml) can be run with `uv run --locked sam-playground experiments run experiments/example.yaml` in a separate workspace containing matching baseline jobs.
4. Run the full comparison in this order. Keep the Mac awake. There is no time cutoff.

```sh
caffeinate -i uv run --locked sam-playground experiments run round-01
uv run --locked sam-playground experiments sweep
uv run --locked sam-playground experiments review
caffeinate -i uv run --locked sam-playground experiments run round-02
```

Check progress with `uv run --locked sam-playground experiments status`. Resume with `uv run --locked sam-playground experiments resume round-02`, substituting round-01 or the original YAML path as needed. Rerun sweep to resume reconstruction. Keep the baseline IDs, settings, local plans and cache directories unchanged. Do not run multiple supervisors for the same batch.

## Storage and compatibility

Round 1 uses two baseline jobs and 26 variations. The 24 additional Cellpose reconstructions reuse saved flows. Round 2 has 22 variations including seven hybrids. The YAML files select trial settings. Hybrid algorithms and review groups are implemented in Python. The review and sweep commands expect the full named trial set.

Each experiment directory stores the frozen plan, settings, per-object measurements and OME-TIFF labels. The run command also records the Python environment, model identifiers, package versions, baseline metadata and available Git revision. Keep caches local. A threshold replay can be much faster than the original model pass.

To inspect older reports, copy the old `static/night/` contents into a dedicated reports directory and set SAM_REPORTS to that copy when serving. No model run is needed. To resume an old batch after its original supervisor exits, preserve its output folders and frozen configuration, including the original batch IDs. Use the saved first-round experiments.yaml as the local Round 1 plan. Set the local Round 2 batch name to the original second-round directory name. The runner compares the expanded plan against the saved plan before resuming.
