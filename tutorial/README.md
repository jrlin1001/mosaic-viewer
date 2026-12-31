# Explore XT344 in Mosaic Viewer

**[Launch the live tutorial](https://jrlin1001.github.io/mosaic-viewer/)** or [open the XT344 viewer directly](https://jrlin1001.github.io/mosaic-viewer/XT344.html).

**[Watch the 2:22 Viewer tour](https://jrlin1001.github.io/mosaic-viewer/guide/#tour)** · [Download MP4](https://jrlin1001.github.io/mosaic-viewer/tour/mosaic-viewer.mp4) · [Read the steps](https://jrlin1001.github.io/mosaic-viewer/tour/steps.txt)

Compare fluorescence with H&E in the colorectal example. Then use XT344 to count points, measure a path, save a waypoint and reopen it offline. Seven chapters have on-screen instructions without audio.

Try the original eight views of the HTG-D kidney xenograft on day 167. The embedded Mosaic 2.7.0 preview contains 15 unique image layers at 1,901 × 1,902 pixels. It works offline.

**[Download the repository ZIP](https://github.com/jrlin1001/mosaic-viewer/archive/refs/heads/main.zip)**, extract it, then open **`tutorial/index.html`** in your browser. Keep `XT344.html` in the same folder. Open [XT344.html](XT344.html) directly after downloading if you prefer just the viewer. GitHub's source view displays HTML as code.

**[Watch the 2:54 Library tour](https://jrlin1001.github.io/mosaic-viewer/library/#tour)** · [Download MP4](https://jrlin1001.github.io/mosaic-viewer/library/tour/mosaic-library.mp4) · [Read the steps](https://jrlin1001.github.io/mosaic-viewer/library/tour/steps.txt)

Organize XT344 by project, folder and dataset. Follow the same story from a second catalog and compare personal and master settings. The video illustrates Dropbox invitations and simulates the folder transfer locally.

**[Share stories with Dropbox](https://jrlin1001.github.io/mosaic-viewer/library/)** in Mosaic Library 1.2.0. Follow the illustrated [publisher](https://jrlin1001.github.io/mosaic-viewer/library/#publisher) or [collaborator](https://jrlin1001.github.io/mosaic-viewer/library/#collaborator) walkthrough using the included XT344 example.

**[Download the XT344 practice ZIP](https://jrlin1001.github.io/mosaic-viewer/api/Mosaic-XT344-API.zip)** with the Viewer files, image and both lessons. Extract the folder and follow [START-HERE.txt](api/START-HERE.txt). Already have Viewer 2.7.0? Put the [Jupyter notebook](api/XT344_Viewer.ipynb) or [MATLAB Live Script](api/XT344_Viewer.mlx) beside `index.html` in the extracted release.

**Watch the XT344 demos** · [Python (1:18)](https://jrlin1001.github.io/mosaic-viewer/api/#python) · [MATLAB (1:18)](https://jrlin1001.github.io/mosaic-viewer/api/#matlab)

**[Use XT344 from Python or MATLAB](https://jrlin1001.github.io/mosaic-viewer/api/)** to create a marker group, draw an ROI and read source coordinates back.

## 1. Navigate the specimen

In the tutorial, select **Next** in the Story panel to move from Introduction to Tissue architecture. Drag the image to pan and scroll to zoom. The target icon restores the saved view. Try **Autoplay** at five seconds per view.

## 2. Compare two markers

Choose **Compare markers** and select the fifth Story segment, **T Cell Composition**. In the hosted tutorial, **Show view 5** jumps there directly. Toggle the eye next to CD8a to hide and show the cyan signal. Compare it with CD3e in white without moving the field. The target icon restores the original channel mix.

## 3. Add a waypoint

Zoom into a region, choose the marker combination and press D to mark points, I to drag a line or T to trace a path. Press Enter to finish a path. Try Shift+H or Shift+V to flip the view. Click **+** beside Story, enter your title and observation, then click **Save waypoint**. Your view follows the current waypoint.

## 4. Save the edited story

Choose **Export story** in the viewer and select **Single HTML**. Reopen the exported file offline and check your new waypoint. The tutorial's **Download HTML** button always saves the original preview without your changes.

## Load full resolution

Copy the [original CyCIF Minerva link](https://s3.us-east-1.amazonaws.com/www.cycif.org/karadagi-hirose-2026/214_Kidney_Xenotransplant_NHP/XT344/index.html#s=0#w=0#g=4#m=-1#a=-100_-100#v=0.7_0.4997_0.5#o=-100_-100_1_1#p=Q#r=100) into **From URL** and select **Fetch story**. Choose **Stream story** for online access or **Make offline copy** to download all layers. The full-resolution exhibit spans 15,202 × 15,211 pixels and 4,650 tiles. Use **Export story** before closing the tab.

The [source exhibit](https://s3.us-east-1.amazonaws.com/www.cycif.org/karadagi-hirose-2026/214_Kidney_Xenotransplant_NHP/XT344/exhibit.json) supplies the images, narrative and annotations. See [XT344 provenance](../examples/XT344.md), [import help](../docs/Import.md) and the [technical guide](../docs/Mosaic-Viewer-1.4.1.md). Use the original acquisition data for quantitative measurements.
