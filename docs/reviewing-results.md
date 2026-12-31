# Reviewing results

On the [first dashboard](http://127.0.0.1:8013/static/experiments.html), select a field and plane, then compare two completed trials. Select a trial ID for the methods guide. Dice measures foreground overlap with Cellpose. Neither object counts nor agreement with a baseline establish segmentation accuracy.

The [first review](http://127.0.0.1:8013/static/review.html) samples up to twelve representative cases per comparison group. Check the central structure across depth and choose which outline looks closer. The [second dashboard](http://127.0.0.1:8013/static/round2.html) offers side-by-side input previews and matched outlines. Select a completed trial ID to show its result on the right.

H8 generates a review sample of up to 200 fields, including random locations.
Every fifth sample within each group is held out. The split is by case
within the same volume, so it cannot establish generalization to other
specimens. Ratings are saved in local browser storage and exportable to CSV.


Review votes belong to a batch and browser origin. Export them before switching ports or browsers. When migrating a study, keep the same batch IDs and use the same browser, hostname and port to access existing ratings. Review pages never edit source masks.

## Keyboard shortcuts

Click a review image to return to shortcuts after using a slider or dropdown. Press **?** for the guide and **Esc** to close it.

| Keys | Action |
| --- | --- |
| ← / → | Previous or next case |
| ↓ / ↑ | Lower or higher Z plane |
| P | Return to the case's initial plane |
| O | Hide or show the outlines |
| 0 | Clear the current vote or selected rating |

**Round 1** uses **1** for Cellpose, **2** for the candidate, **3** for neither and **4** for unsure. Press the same key again to remove a vote. Use **N** for the next unrated case or **[** and **]** to change groups.

**Round 2** uses **A S D F** for the four mask views, left to right. Check the highlighted view before pressing **1–7** for Correct, Merged, Split, Missed, False detection, Boundary error or Ambiguous. Each rating stays with the underlying method when names are hidden. The view order can change between cases.
