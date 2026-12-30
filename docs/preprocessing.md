# Preprocessing

P0 passes through the original 8-bit signal. P1–P7 first apply
`255 * (input / 255) ** (1 / gamma)`, then Gaussian blur using the listed
XYZ voxel widths, then `clip((value - 10) * 255 / 245, 0, 255)`, rounded
once to 8 bits. These operations implement the supplied settings without
a pixel-level comparison to Imaris. SAM receives the same values in RGB
with no further tile contrast adjustment. Cellpose retains its internal
normalization. CP07 reuses each corresponding CP flow cache.


| Recipe | Gamma | Gaussian sigma XYZ |
| --- | --- | --- |
| P0 | 1 | Original signal, no stretch |
| P1 | 2.5 | 1 / 1 / 1 |
| P2 | 2.5 | None |
| P3 | 1 | 1 / 1 / 1 |
| P4 | 2.5 | 1 / 1 / 0 |
| P5 | 2.5 | 1 / 1 / 0.25 |
| P6 | 2 | 1 / 1 / 1 |
| P7 | 3 | 1 / 1 / 1 |

These presets require one 8-bit channel. Sigma is measured in voxels, so compare Z spacing with XY spacing before interpreting the effect of blur. Each preset transforms the full stack before tiling. The legacy D4 control uses tile contrast while P0 uses the original 8-bit scale.
