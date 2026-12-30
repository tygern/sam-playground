# Architecture

The package lives under `src/sam_playground/`. Configuration resolves package assets separately from user data so that a wheel installation can operate from a writable study directory.

| Module | Responsibility |
| --- | --- |
| main, api | FastAPI routes, validation, file responses and the shared inference worker |
| imaging | LIF access, contrast transforms, full-volume preprocessing, tiling and stitching |
| models | Lazy SAM and Cellpose loaders, volume adapters and hybrid corrections |
| segmentation | Job persistence, Z linking, seeded watershed and measurement |
| experiments | YAML plans, worker processes, atomic checkpoints, comparisons and review crops |
| static | HTML entry points, Lit pages, components, styles and vendored dependencies |

The interactive path reads a ZYXC array and returns integer ZYX labels. A model adapter receives the full selected field, spacing and a progress callback. The API renders zoomed overlays from saved labels. Hybrid processing operates on multiple previously saved volumes in the experiment queue.

The experiment CLI runs independently of the interactive worker. Round 2 launches fresh processes to release accelerator memory between trials. Run one study per working directory and avoid concurrent inference on the same device. Battery charge is informational. The queue checks free disk space at checkpoints and can stop below 12 GiB.

Dashboard assets are served through `/api/experiments/`. The historical `/static/night/` route remains available for existing pages. FastAPI publishes the local API schema at [interactive docs](http://127.0.0.1:8013/docs).
