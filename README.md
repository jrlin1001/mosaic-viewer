# Mosaic 2.7.0

Mosaic is an offline-capable viewer and story editor for multiplex tissue imaging. Explore an image, mix fluorescence channels, annotate regions and distribute a guided tour as one HTML file or a ZIP of image tiles. Recipients can open either format without a server or a Python installation.

**[Watch the 2:22 Viewer tour](https://jrlin1001.github.io/mosaic-viewer/guide/#tour)** · [Download MP4](https://jrlin1001.github.io/mosaic-viewer/tour/mosaic-viewer.mp4) · [Read the steps](https://jrlin1001.github.io/mosaic-viewer/tour/steps.txt)

Compare fluorescence with H&E in the colorectal example. Then use XT344 to count points, measure a path, save a waypoint and reopen it offline. Seven chapters have on-screen instructions without audio.

## Python and MATLAB APIs

**[Download the XT344 practice ZIP](https://jrlin1001.github.io/mosaic-viewer/api/Mosaic-XT344-API.zip)** with the Viewer files, image and both lessons. Extract the folder and follow [START-HERE.txt](tutorial/api/START-HERE.txt). Already have Viewer 2.7.0? Put the [Jupyter notebook](tutorial/api/XT344_Viewer.ipynb) or [MATLAB Live Script](tutorial/api/XT344_Viewer.mlx) beside `index.html` in the extracted release.

**Watch the XT344 demos** · [Python (1:18)](https://jrlin1001.github.io/mosaic-viewer/api/#python) · [MATLAB (1:18)](https://jrlin1001.github.io/mosaic-viewer/api/#matlab)

[Follow the interactive tutorial](https://jrlin1001.github.io/mosaic-viewer/api/) or [open the API guide](API.md) to try the [Python demo](python/demo.py) or [MATLAB demo](matlab/demoViewer.m) on XT344. Edit a local HTML from a script or control a browser and read back manually drawn ROIs. Existing self-contained stories with reserved settings can be updated in place without rewriting tiles or increasing their size. The live controls stay outside the distributed HTML.

## Count points and measure distances

| Tool | How to use it |
| --- | --- |
| **Point** (D) | Choose a category and layer, then click each cell or landmark. Press Esc to stop. Open **ROIs** for counts by layer and category and a counts CSV. |
| **Line** (I) | Drag between two features for a straight distance. |
| **Polyline** (T) | Click successive bends along a vessel or boundary. Double-click or press Enter to finish. The label shows total length. |
| **Move** (G) | Drag a point, an endpoint or a bend. Drag a segment to move the whole path. Press V to pan. |

Use **Point and line options** to set the marker, color, width, opacity, numbering and line style. Use the pencil in **ROIs** to edit a mark’s name, notes and style. Lengths use µm or mm with pixel calibration and viewer pixels otherwise. Check calibration before measuring. See [annotation exchange](docs/ROIs.md) for CSV, GeoJSON and QuPath coordinates.

For an older standalone story, use **Open → Upgrade Mosaic HTML** in this viewer, then open the downloaded copy.

## Personal and master settings

[Set up collaborative editing](docs/Collaboration.md) in Library or open a downloaded Viewer 2.6 HTML. **Local** automatically saves your personal settings. **Master** previews the official HTML. **Mix** chooses categories independently and **Compare** shows both versions with a linked camera. Press **Ctrl+S** for a local save. **Ctrl+Shift+S** opens **Update master** for an explicit, selective update. **Save as** creates a separate copy.

**[OME-TIFF contrast](docs/Import.md#tissue-aware-contrast-and-histograms)** lets you estimate marker ranges inside a tissue mask, preview intensity histograms and adjust black point, white point and gamma before creating a story. For cohorts, use **Batch OME-TIFF → Shared by marker** in Library to apply consistent display settings across slides.

**Map** (M) opens a navigator that tracks your field of view as you rotate and zoom. Click or drag in the overview to pan. Select **Layers** to draw into a named annotation layer and filter ROIs and arrows by layer, author or category. See [annotation layers](docs/ROIs.md#annotation-layers).

## Mosaic Library 1.2.0 · Local catalog and Dropbox sharing

Run `python library/server.py` from a checkout with Python 3.10+ or use **Start Mosaic Library.cmd** on Windows. [Mosaic Library](library/README.md) organizes projects, folders and datasets in a local SQLite catalog. Use [From URL](library/README.md#fetch-a-minerva-story) to preview a Minerva story and save it directly to a dataset. Choose where to keep the catalog and new offline stories in **Settings**. Link existing OME-TIFFs, Mosaic HTML stories, published ZIPs and local exhibits without copying originals. Use [Import folder](library/README.md#import-a-folder-of-html-stories) to scan HTML stories, mirror subfolders as datasets and review duplicate and error reports. Select multiple images and drag them to a dataset, copy links, move entire folders or undo recent organization changes. Open a record in Mosaic and use **Update master** to keep edits in a local HTML. No catalog is required to view a standalone story.

**[Slideport 1.3](library/README.md#slideport-and-omero)** stories keep OMERO shape IDs, labels, styles and PathViewer channel visibility through Local and Master saves. Select **Show group** to view a group that PathViewer saved with every marker off.

**[Batch OME-TIFF](library/README.md#batch-ome-tiff)** creates a portable HTML or ZIP story per file from a folder, a file selection or selected Library records. Choose markers, group size and resolution. The report shows actual output dimensions and any failures.

**[Batch rendering](library/README.md#batch-rendering)** copies channel groups, colors and brightness from a reference HTML or live viewer mix to one or more stories. Review marker matches, then save independent copies or update the original HTML with verified local backups. Published projects sync automatically.

**[Shared Library Mode](library/README.md#shared-library-mode)** keeps selected projects, folders, datasets, metadata and new HTML stories in sync through one Dropbox manifest. One publisher manages the collection. Each user keeps a local SQLite catalog. Publishers can opt into shared master editing.

[Share stories with Dropbox](library/README.md#share-stories-with-dropbox) through a synced desktop folder. Review new HTML files, import datasets or publish a searchable snapshot that recipients can open offline. Each workstation keeps its own catalog.

[Reset Library](library/README.md#reset-library) in **Settings** can clear the catalog, restore preferences or do both. Each reset automatically backs up local records and settings. Original images and shared stories stay in place.

## Interactive tutorials

**[Watch the 2:54 Library tour](https://jrlin1001.github.io/mosaic-viewer/library/#tour)** · [Download MP4](https://jrlin1001.github.io/mosaic-viewer/library/tour/mosaic-library.mp4) · [Read the steps](https://jrlin1001.github.io/mosaic-viewer/library/tour/steps.txt)

Organize XT344 by project, folder and dataset. Follow the same story from a second catalog and compare personal and master settings. The video illustrates Dropbox invitations and simulates the folder transfer locally.

**[Share stories with Dropbox](https://jrlin1001.github.io/mosaic-viewer/library/)** in Mosaic Library 1.2.0. Follow the illustrated [publisher](https://jrlin1001.github.io/mosaic-viewer/library/#publisher) or [collaborator](https://jrlin1001.github.io/mosaic-viewer/library/#collaborator) walkthrough using the included XT344 example.

**[Getting started with Mosaic Viewer](https://jrlin1001.github.io/mosaic-viewer/guide/)** covers the viewer in eight hands-on lessons. Compare fluorescence with H&E, annotate a field, build a tour, try autoplay, export a report and import your own images. The [self-contained guide](guide/index.html) also works offline. Download it and open it in a browser.

**[Start the interactive XT344 tutorial](https://jrlin1001.github.io/mosaic-viewer/)** to explore a kidney xenograft, compare markers and save your own waypoint. The tutorial includes a 5 MB Mosaic preview with eight views. [Offline instructions](tutorial/).

Read [How Mosaic Viewer works](docs/Mosaic-Viewer-1.4.1.md) for the rendering logic, offline storage and code map.

## Floating channel toolbar

Open [XT344](https://jrlin1001.github.io/mosaic-viewer/XT344.html) and choose **Focus** beside the camera or press **2**. The image fills the space previously occupied by the sidebar. Choose a channel group and click the colored marker names to turn channels off and on. A slashed circle marks a hidden channel.

- Drag the dotted handle to move the toolbar. Double-click the handle to recenter it. Use the chevron to collapse the marker buttons.
- Open the sliders icon to adjust brightness and color, show more channels, use the lens or start a side-by-side comparison. In a comparison, choose **A · Left** or **B · Right** before editing channels.
- Click **Sidebar** or press **1** to return to the original layout with your current mix. **F** still toggles full image view without channel controls.

The sidebar is the default for new stories. Standalone HTML files contain their own viewer. To use the toolbar with an older export, open the file through an updated Mosaic Library and export a new HTML copy.

## Compare fluorescence and H&E side by side

[Try the interactive comparison](https://jrlin1001.github.io/mosaic-viewer/guide/#compare) and choose **Show IF and H&E**.

1. In **Channels**, click **Side by side** or press **B**. Choose two groups above the image. Mosaic suggests H&E when available. Use the center arrows to swap the two mixes.
2. Pan or zoom in either pane. The other pane follows the same tissue location, magnification and rotation. Hover to see the corresponding point or draw an ROI to mark it in both panes.
3. Choose **A · Left** or **B · Right** under **Adjust** to edit brightness, colors and visibility independently. The reset and save-group buttons apply to that side.
4. Save a waypoint and export HTML or ZIP to keep both mixes. PNG snapshots and story video include both group labels. **B** or **×** returns to the left view. **Lens** switches to a circular comparison.

Both groups use the same registered image. The viewer does not register separate slides. A single-group project needs a second saved group before comparison is available.

## Compare registered images with a lens

1. Open a story with two or more channel groups. Choose **Lens** beside Channels or press **L**. Mosaic offers H&E first when available. You can select any other saved group in the lens menu.
2. In Pan mode, drag inside the circle to move it, drag the rim to resize it or drag outside to pan. Adjust **Opacity** to blend the views. Use the target in the lens panel to recenter the circle. Drawing tools still work inside it.
3. Use the pencil to update the waypoint or **+** to add a comparison. Export HTML or ZIP to keep your work. Snapshots and video include the visible lens.

[Try the Channels lesson](https://jrlin1001.github.io/mosaic-viewer/guide/#channels). To reproduce the [Orion CRC04 tumor budding view](https://labsyspharm.github.io/orion-crc/minerva-story/P37_S32-CRC04/index.html#s=1#w=7#g=6#m=-1#a=-100_-100#v=57.6399_1.5058_0.1615#o=-100_-100_1_1#p=Q#r=133), paste that full link into **From URL**, select **Fetch story**, then **Stream story**. The circle shows H&E over Tumor fluorescence at the same magnification. The link opens with a radius of 133 pixels. Restore returns to the authored view at 150 pixels. Use registered groups from the same tissue section. Mosaic assumes their coordinates already match.

## Rotate or flip the image while building a story

1. For a new OME-TIFF or aligned image stack, choose the starting rotation and flips during setup. An imported Minerva story starts with its published orientation.
2. Choose **Rotate image** beside **Fit**. Drag the slider or enter an angle such as `−12.5°` (type `-12.5`). Positive angles rotate clockwise. Press **[** or **]** to turn by 90°. **Horizontal** (Shift+H) mirrors left and right. **Vertical** (Shift+V) mirrors top and bottom. Both work in screen coordinates after rotation. **Reset view** (Shift+0) clears flips and rotation.
3. **Save to waypoint** changes only that waypoint’s orientation. To keep the previous view and create a new one, rotate and use **+** beside Story. **Apply to all** replaces all saved orientations. The target beside Next restores the saved view after a temporary turn.
4. **Save as** saves the changes. HTML, ZIP, autoplay and video use the saved orientations. Drawing coordinates and raw image pixels stay unchanged.

[Try it on XT344](https://jrlin1001.github.io/mosaic-viewer/XT344.html). The initial orientation is −137°. Use **Fit** after turning to see the whole section.

## Record a story as video

1. Open [XT344](https://jrlin1001.github.io/mosaic-viewer/XT344.html) or your own embedded story. Save waypoint edits and set the **Autoplay** interval. Allow extra reading time for long descriptions.
2. Choose **Record video** → **Story video · 1080p** → **Start recording**. Keep Mosaic visible. It plays the saved views from the beginning, waits for tiles and stops after the final interval, even with Loop enabled. To explore freely, uncheck **Play all saved waypoints once** and use **Stop** when done.
3. Choose **Save MP4** or **Save WebM**. Mosaic prefers H.264 MP4 and uses another supported format when needed. Save before leaving the page. Choose **Discard** to clear the in-memory clip before recording again.

Story video runs locally without screen sharing or sound. It includes the visible image, annotations, scale, waypoint narrative and channel key. Very long text and legends may be shortened. For an extracted ZIP, use **Open** to select the image folder if the browser blocks canvas access. For a narrated tutorial with sound already playing in the tab, choose **Browser tab**, enable tab audio and share only the Mosaic tab. This mode includes visible controls and requires browser permission. It does not request microphone access.

[Try the playback lesson](https://jrlin1001.github.io/mosaic-viewer/guide/#playback). Recording ends when the page is hidden, a dialog opens or the clip reaches about 500 MB. An interactive HTML or ZIP export retains editable waypoints and channel data.

## Draw, classify and exchange regions of interest

1. Choose a category beneath the image toolbar. Open **ROIs → + Category** to create your own label and color.
2. Press **C** and drag from the center for a circle, **E** and drag between opposite corners for an oval, **R** for a rectangle or **P** to trace a polygon. Release to finish. **Esc** cancels the current drawing.
3. In **ROIs**, name each region, change its category, locate it or remove it. **Save waypoint** before navigating and **Save as** to keep an editable HTML or ZIP copy.
4. Use **Import file** to preview CSV, GeoJSON or QuPath annotation GeoJSON and append regions to this view. Export the current view or all waypoints. Verify the pixel origin and downsampling when using a cropped or reduced image.

[Try the annotation lesson](https://jrlin1001.github.io/mosaic-viewer/guide/#annotate) · [QuPath workflow, CSV example and coordinates](docs/ROIs.md). Older standalone files keep their original viewer.

## Try the bundled colorectal example

1. Download the repository ZIP and extract it, or clone this repository.
2. Open **index.html** in a desktop browser. Keep the **images** directory beside it.
3. Step through the five waypoints with the arrow keys or choose **Autoplay**. Set the interval from 1 to 600 seconds (default 5) and select **Loop** to repeat the tour. Choose **H&E** in the Channels menu to compare histology with the current fluorescence view.
4. Click **Open** to build from an OME-TIFF, convert a Minerva project, import a published folder or ZIP, or combine aligned grayscale images. Use **+** beside Channels to save a mix and **+** beside Story to save a waypoint.
5. Use **Save as** before closing. To embed every tile, first open the data folder through the file picker. The browser can then read the local images for export.

The demonstration includes Hoechst, Pan-CK, CD45, CD31, CD3e, CD20, Ki67 and alpha-SMA, with a registered H&E view. It uses a cropped display pyramid from the [Minerva Story colorectal example](https://github.com/labsyspharm/minerva-story/tree/d29eaaf708bed4ee7dbefd9b96546409583b8d9b/data/images/P37_S29-CRC01). Its scale is in pixels.

## Kidney xenograft example (XT344)

The [original CyCIF Minerva story](https://s3.us-east-1.amazonaws.com/www.cycif.org/karadagi-hirose-2026/214_Kidney_Xenotransplant_NHP/XT344/index.html#s=0#w=0#g=4#m=-1#a=-100_-100#v=0.7_0.4997_0.5#o=-100_-100_1_1#p=Q#r=100) shows multiplex imaging of an HTG-D kidney xenograft at day 167. Copy the link into **From URL** and choose **Fetch story**. Mosaic loads the story and tiles from CyCIF. The [tutorial](tutorial/) includes a reduced-resolution HTML preview. CyCIF hosts the full-resolution source.

Follow the [XT344 walkthrough](examples/XT344.md) to compare marker groups and export an offline copy.

## Mosaic Studio

Open **Studio** in the toolbar to edit the project title, specimen label, introduction and pixel calibration. **Waypoints** lets you reorder, duplicate, edit and delete saved views. **Groups** lets you switch channel mixes and rename groups while keeping waypoint references synchronized. Use **Export** to keep your changes.

Choose **From URL** to inspect a published Minerva story. Paste a complete public Minerva link, including everything after the first `#`. Mosaic reads embedded configuration from HTML pages and restores the selected waypoint, channel group and field of view. Directory, direct JSON and ZIP links also work. Select **Stream story** to load images as you explore, or **Make offline copy** to download a chosen resolution and export a portable file. Both the manifest and tile host need to allow cross-origin browser requests. If a site requires sign-in or blocks browser reads, use a local export. See [URL import and troubleshooting](docs/Import.md#fetch-a-minerva-story-from-a-url).

### Try a shared view

Copy the [Liu and Lin PG link](https://www.cycif.org/data/liu-lin-2019/PG.html#s=2#w=1#g=0#m=-1#a=-100_-100#v=17.1993_0.2911_0.3772#o=-100_-100_1_1#p=Q) into **From URL** and choose **Fetch story**. For this link, check that the preview shows **Figure 3a, left panel (cont.)** at zoom **17.1993**. If the page is blocked, select **Use CyCIF source on GitHub** or choose a saved HTML or JSON file with the original link still in the box. The image server must allow browser reads for streaming and offline downloads.

## Build or convert directly in the viewer

| In the **Open** menu | What to select |
| --- | --- |
| **Fetch from URL** | A public Minerva story, manifest or ZIP URL with browser read access. |
| **Build from OME-TIFF** | A single-file grayscale OME-TIFF. Review the channel names, colors and calibration. Choose a smaller region under **Region and contrast** for a large slide. |
| **Minerva Author project** | A saved `.story.json` and the matching original OME-TIFF. Check the channel mapping before converting. |
| **Minerva folder** | A local published story directory containing `exhibit.json` and the tile folders. |
| **Minerva or Mosaic ZIP** | An archive containing one published exhibit and its images. |

Use the pencil to update the first waypoint, then pan, zoom and select **+** beside Story to add views. Choose **Save as** to save the result. Local file imports stay on this computer. URL imports contact the selected servers. Raw OME-TIFFs are converted to display tiles.

Browser TIFF conversion supports single-plane, unsigned 8/16-bit multiplex images. It allows 32 million pixels per plane and 128 million pixels total. Use a pixel region or the Python packager below for larger images. See [import formats and limits](docs/Import.md) for details.

## Command-line packaging

Run these commands from the repository root with Python 3.10 or newer. Packaging a published Minerva folder uses only the standard library.

```sh
python tools/mosaic.py . Mosaic.html
python tools/mosaic.py path/to/published-story story.zip
python tools/mosaic.py published.zip story.html
```

To convert a grayscale CYX or YX OME-TIFF, install the optional dependencies first. Channel numbers start at 1.

```sh
python -m pip install -r tools/requirements.txt
python tools/mosaic.py slide.ome.tif slide.zip --select 1,3,7,12 --names Hoechst,Pan-CK,CD45,CD31
python tools/mosaic.py slide.ome.tif project.zip --story project.story.json
python tools/mosaic.py slide.ome.tif region.html --region 1000 2000 2048 1536 --rotation -12.5 --flip-horizontal
```

Use a new output filename each time. For detailed instructions, see the [user guide](docs/User-Guide.txt).

## Formats and limitations

| Format | Intended use |
| --- | --- |
| Embedded HTML | Up to 500 MB of source tiles, about 667 MB after Base64 encoding |
| ZIP | Up to 1 GB of image tiles and fewer than 65,000 tiles in the browser. Extract before opening index.html. Use the Python packager for larger stories. |
| exhibit.json | Story settings for an existing tile directory |

Mosaic supports single-image Minerva exhibits, including slides with a saved rotation. Segmentation masks, plots and multi-image grids are outside this version. The TIFF converter creates contrast-adjusted 8-bit display tiles. Use original image data for quantitative analysis. Whole-slide performance has not been benchmarked.

**Before sharing**, review the full tile set, channel labels, notes and metadata. Hidden channels remain in exports. Keep confidential images and unreviewed exports out of version control.

## Development

The [developer notes](docs/Development.md) describe the source files, release checks and offline test procedure. Run the unit tests from the repository root.

```sh
python -m unittest discover -s tools -v
```

## Credits

Mosaic is an independent implementation inspired by [Minerva Author](https://github.com/labsyspharm/minerva-author), [Minerva Story](https://github.com/labsyspharm/minerva-story) and [Minerva Browser](https://github.com/labsyspharm/minerva-browser). See [Hoffer et al., JOSS 2020](https://doi.org/10.21105/joss.02579) and the [upstream notice for the example imagery](NOTICE.txt).
