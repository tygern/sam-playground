# Segmentation methods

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


## Hybrid experiments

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
