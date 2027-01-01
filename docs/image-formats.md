# Loading images and Leica stacks

## Leica LIF stacks

Place local .lif files in the study’s data/ folder (default study/data/) and refresh the page. The browser lists supported
series and requests planes from the server. It never uploads a whole LIF file.
The reader supports ordinary XY stacks with Z, channel and time dimensions.
Unmerged tile axes and other non-singleton dimensions are unsupported.
3D analysis needs calibrated XYZ spacing and at least two Z planes.

1. Compare the same region across channels. The UI uses one-based channel and
   plane numbers. The API and settings file use zero-based indices. For the
   viewer, choose a channel by inspecting the signal.
   Channel colors come from Leica display metadata. Type labels under the tiles
   to save them locally in the browser. Channels are auto-contrasted individually.
2. Choose up to three channels, a time point, and a Z range. To replace the
   sole channel, add the next one before removing the first. Stack shows a
   composite in selection order. The overview and View menu control zoom.
   Display gain, zoom and panning never change the analysis input.
3. Choose a model and click **Segment whole field**. Both methods process the
   complete XY field at native resolution through the selected Z range.
   The browser polls for progress. You can refresh the page during processing.
4. Inspect the result at multiple zoom levels without running inference again.
   The object count covers the entire analyzed volume. Each XY overlay is a
   crop of the saved label plane. Click the stack image to move the XZ section
   through the first selected channel. The latest whole-field job for each
   model is restored when you open the series. Changing channels, time or the
   Z range hides mismatched overlays.
5. Download the full ZYX integer label volume (OME-TIFF), CSV with voxel counts
   and estimated volumes, and JSON with source and settings. Each job persists
   in study/.results/ with local display arrays. Delete obsolete result folders when
   no longer needed. Data, results and model caches are Git-ignored.

## Single images

Open, paste or drop a JPEG, PNG or WebP up to 20 MiB and 25 megapixels.
Enter a short noun phrase and run segmentation again after changing the prompt
or minimum confidence. Click object rows to hide or restore individual masks.
The percentages below object names measure image area. Scores on the right
show model confidence.

The server processes the image in memory at up to 1280 pixels on its longest
side. The browser scales results to the original dimensions for PNG export.
Overlay saves the current view with boxes and tint. Mask saves the union of
visible masks as white on black. Images stay on the local machine.
