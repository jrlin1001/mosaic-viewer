# How Mosaic Viewer works

**Version 1.4.1**  
A technical guide for multiplex imaging teams and developers

Mosaic lets a collaborator open an interactive tissue report in a desktop browser, follow the author’s interpretation, then explore the underlying display channels. The report can travel as a single HTML file or an extracted folder. A recipient with either complete package needs no server, internet connection or Python installation.

The key design choice is to **save instructions for reconstructing a view**. A waypoint describes where to look and which signals to display. It refers to the same image tiles as the other waypoints. A new view therefore adds a small amount of metadata without copying the image.

> **Before closing the tab, choose Export story.** Make offline copy downloads tiles into the current browser session. Export creates the file that you can reopen or share.

## 1. A five-minute walkthrough

Use the [XT344 kidney xenograft story](https://s3.us-east-1.amazonaws.com/www.cycif.org/karadagi-hirose-2026/214_Kidney_Xenotransplant_NHP/XT344/index.html#s=0#w=0#g=4#m=-1#a=-100_-100#v=0.7_0.4997_0.5#o=-100_-100_1_1#p=Q#r=100) as a working example. If you already have the exported HTML, open it locally and begin at step 3.

1. Open Mosaic, select **From URL**, paste the complete link and click **Fetch story**. Check the title, tile host and dimensions before downloading.
2. Choose **Stream story** for a quick look. To work offline, choose **Make offline copy**, select a resolution and click **Download tiles**. The 3,801 × 3,803 option is a useful preview. Wait for the Story panel to open.
3. Start at **Introduction** with the **Overview** channel group. Use **Next** to visit **Tissue architecture**. Switch channel groups while holding the field fixed to compare stains at the same coordinates.
4. Go to **T Cell Composition**. Toggle CD8a or change its gain, then use the target icon to return to the saved state. To keep an alternative view, click **+** beside Story and give it a title and description.
5. Choose **Export story**. Check whether the current view should replace its saved waypoint and whether the report should start there. Save **Single HTML**, disconnect from the network and open the downloaded file in a new tab.

The original author’s narrative and a reader’s temporary adjustments are distinct. Checking **Update this waypoint with the current view** at export can replace the saved view with the reader’s current field and channel mix. Clear it when preserving the original tour.

## 2. The three parts of a report

| Part | What it contains | What changes it |
|---|---|---|
| Viewer | HTML, styles, JavaScript, import decoders and the Canvas 2D renderer | Building or exporting with another viewer version |
| Exhibit | Image geometry, channel paths, groups, stories, waypoints and calibration | Editing the project or capturing a view |
| Tiles | Small raster images at multiple resolutions, organized by layer | Converting image data or selecting a different export resolution |

The **exhibit** is a JSON document. Mosaic reads one image coordinate system per project. It can draw many registered channels in that coordinate system. Registration and stitching happen upstream, for example in ASHLAR. Mosaic assumes the channels already align.

### How inputs become the same kind of project

| Input | Processing | Important constraint |
|---|---|---|
| Published Minerva URL | Read an embedded configuration or a referenced exhibit, resolve tile paths and interpret a shared view | The remote host must allow browser access to both metadata and tiles |
| Local published folder or ZIP | Find the exhibit and associate the relative tile paths with local files | Keep the folder structure intact |
| OME-TIFF | Read selected grayscale planes, map intensities to display values and build a tile pyramid | Browser conversion supports the documented single-plane unsigned 8- or 16-bit workflow |
| Minerva Author project | Map the saved story settings to channels in its matching source OME-TIFF | The project JSON alone lacks the image pixels |
| Aligned raster channels | Assign colors to matching grayscale images | Dimensions and alignment must agree |

The browser and Python packager both produce stories that the same viewer can read. The Python route is useful when a TIFF exceeds browser conversion limits. Its output is still a browser report.

## 3. How Mosaic interprets a Minerva story

The URL importer reads the external HTML as text. It looks for usable JSON without running the remote page’s JavaScript. For a page like XT344, it can load the neighboring `exhibit.json`. It separates the remote tile host from relative paths so an offline copy can resolve its own images.

The shared URL contains a fragment after the first `#`. The fragment describes the opening view. For XT344, the following fields explain why the first screen differs from the first authored waypoint.

| Fragment | Meaning in this example |
|---|---|
| `s=0#w=0` | Create an introduction from the exhibit header before the seven authored waypoints |
| `g=4` | Select the fifth group, Overview, using a zero-based index |
| `v=0.7_0.4997_0.5` | Set zoom to 0.7 and center the field at the supplied normalized coordinates |
| `a=-100_-100` and `o=-100_-100_1_1` | No additional link arrow or rectangle |
| `m=-1` and `p=Q` | No mask or polygon selection to reproduce |

Mosaic gets the **−137° rotation** from the exhibit. The link’s `r=100` does not set that rotation. For an authored story, `s=1` selects the first nonempty story and `w=0` selects its first waypoint. Mosaic flattens the authored waypoints into one ordered tour. Opening overrides apply to the displayed view. Capture or export that view explicitly if it should become permanent.

Compatibility is partial. Mosaic supports common Minerva fields, groups, arrows and rectangular overlays. Masks, lenses, linked plots and some fragment options do not carry over. Review any story that uses them against the original.

## 4. How the viewer reconstructs a field

### Image coordinates

Mosaic stores both axes in units of **image height**. For a stored pan of `[u, v]`, an image of height `H` and a canvas of CSS width `W`, the basic transform before zoom constraints is

```text
centerX = u × H
centerY = v × H
scale   = W × Zoom / H
screenX = (imageX − centerX) × scale + W / 2
screenY = (imageY − centerY) × scale + canvasHeight / 2
```

The horizontal midpoint is `imageWidth / (2 × H)`. This explains XT344’s opening x coordinate of approximately 0.4997. For a 2:1 image the corresponding x coordinate would be 1.0. Treating x as a fraction of width would place annotations incorrectly on nonsquare slides.

Mosaic rotates the composite around the viewport center. It applies the inverse rotation to pointer movements so a drag follows the cursor and a new annotation lands on the intended tissue. It also calculates the image area needed to cover the rotated viewport, including its corners.

### Tile pyramid and drawing order

Level 0 contains the finest available detail. At level `z`, one tile pixel spans approximately `2^z` pixels of level 0. A path such as `images/CD31/2_3_1.jpg` identifies a layer, level 2, column 3 and row 1. Actual channel folder names come from the exhibit.

1. **Select a level.** The renderer uses the zoom scale and the canvas backing resolution to choose an available level. The implementation uses `floor(log2(1 / (scale × pixelRatio)) + 0.36)`, bounded to the stored levels. At one device pixel per image pixel it selects level 0.
2. **Select the region.** Compute the tile columns and rows intersecting the field. Ignore channels with visibility off or gain zero.
3. **Resolve each tile.** Reuse a cached image or obtain it from a relative file, local Blob, embedded data block or remote request. As each image becomes ready, schedule another paint.
4. **Composite the signals.** For a grayscale tile, multiply the grayscale display values by the selected RGB color. Apply the gain and add the contribution to the canvas. Pre-rendered RGB layers retain their supplied colors. Bright overlapping signals can saturate.
5. **Draw the view.** Rotate the composite once, then draw the annotation geometry and update the scale bar, loading indicator and missing-tile count.

The viewer uses a **custom JavaScript engine with HTML Canvas 2D**. It implements its own navigation, level selection, fetching and caching. OpenSeadragon is a higher-level viewer library that could supply some of those functions. Version 1.4.1 has no OpenSeadragon dependency or custom WebGL shader pipeline. Offline portability comes from packaging the viewer and assets together.

### Memory and performance

The cache estimates decoded image memory as width × height × 4 bytes. Mosaic evicts older, offscreen records when the cache exceeds about 155 MB or 450 entries. Current-frame images remain available, so these thresholds are not a total process memory cap. The browser also holds the compressed source data, drawing surfaces and temporary export buffers.

Streaming allows up to six active tile loads. Offline copying uses four workers and visits the coarse levels first. A successful offline copy needs all selected tiles, including channels invisible in the opening view. The display cache can evict a decoded image without discarding the underlying downloaded tile.

## 5. How a waypoint becomes a reproducible view

The exhibit describes reusable channel groups. A waypoint selects a group, adds its own geometry and may save per-layer overrides. This shortened example illustrates the structure of a waypoint. The coordinates and label are illustrative.

```json
{
  "Name": "Review the vessel edge",
  "Description": "Compare the CD31 boundary with the adjacent T cells.",
  "Group": "T cells",
  "Pan": [0.42, 0.57],
  "Zoom": 5,
  "Overlays": [{"x": 0.40, "y": 0.55, "width": 0.04, "height": 0.03}],
  "Arrows": [{"Point": [0.42, 0.57], "Text": "Vessel edge"}]
}
```

When the reader selects a waypoint, `visit()` restores the group and layer settings, updates the viewport, rebuilds marks, refreshes the narrative and requests a redraw. The editing function `capture()` records the current state in image coordinates.

| Mosaic extension | Purpose |
|---|---|
| `MosaicLayers` and `MosaicGains` | Preserve per-waypoint layer settings and group brightness |
| `MosaicFit` | Fit the image to the available window |
| `MosaicTail` | Preserve the end of an arrow opposite its tip |
| `MosaicStart` | Select the zero-based opening waypoint in the exported sequence |
| `MosaicPlayback` | Remember seconds per waypoint and whether to loop |

**Autoplay** starts on request. The default interval is 5 seconds, adjustable from 1 to 600 seconds. The timer waits until the selected field finishes drawing. Missing tiles pause playback so the reader does not advance past an incomplete image. Manual navigation, opening a dialog, switching tabs or pressing Escape also pauses playback. An exported story remembers its interval and loop preference and opens paused.

## 6. Building a display pyramid from OME-TIFF

In the browser, select a region, channels and contrast settings. The converter derives a display window for each selected plane, maps intensities to 0–255 and clips values outside the window. It encodes up to 512 × 512 pixels per JPEG tile and averages neighboring 2 × 2 pixels to construct each coarser level. Existing Minerva stories can use a different tile size, including XT344’s 1,024-pixel tiles.

The browser accepts up to 32 million selected pixels per plane and 128 million across all selected planes. For example, a 4,000 × 4,000 crop contains 16 million pixels. Eight selected planes reach the aggregate limit. With nine planes, reduce the region or use the Python converter.

**Keep the original OME-TIFF for quantitative work.** Contrast clipping, conversion to 8-bit display data, JPEG compression, downsampling and additive blending all affect pixel values. Use Mosaic for image review and communication. Derive marker intensities and quantitative endpoints from the original data and validated analysis pipeline.

## 7. Offline storage and sharing

| Choice | Where the image data lives | What the recipient needs |
|---|---|---|
| Stream story | Remote tile host and temporary browser cache | Access to the host for uncached fields |
| Make offline copy | Browser-managed Blobs for this session | An export before closing or refreshing the tab |
| Single HTML | Base64 blocks inside the viewer file | The complete HTML file in a desktop browser |
| ZIP package | Separate image files beside the viewer and exhibit | Extract the entire package and open `index.html` |
| Linked HTML | Relative files in an accompanying image tree | Keep the HTML beside the original image folders |
| Story settings only | JSON metadata with no pixels | The matching image tree and a compatible viewer or packager |

A browser may keep Blobs in memory or use temporary disk storage. Mosaic 1.4.1 does not expose a persistent working directory. When a download encounters a temporary failure it retries twice. If it stops, **Retry download** can reuse verified tiles while the same dialog stays open. Canceling discards the partial copy. A successful export goes to the browser’s chosen download location.

### Size limits and encoding

- **Single HTML** accepts up to 500,000,000 bytes of source tiles. Base64 expands that to about 667 MB before viewer and metadata overhead. Mosaic uses blocks of at most 3 MiB of input and decodes them on demand.
- **Browser ZIP** supports up to 1,000,000,000 bytes of image tiles and fewer than 65,000 tiles. The archive can occupy up to 1.04 GB including overhead. ZIP import allows up to 32 MB per raster and 16 MB for the exhibit. The Python packager supports larger ZIP64 projects.
- **Resolution selection** drops finer levels and renumbers the retained levels from zero. Mosaic divides the image dimensions by the downsampling factor, rounds up and divides pixels per micron by the same factor. Normalized positions preserve the field to within pixel rounding.

## 8. XT344 worked example

The [source exhibit](https://s3.us-east-1.amazonaws.com/www.cycif.org/karadagi-hirose-2026/214_Kidney_Xenotransplant_NHP/XT344/exhibit.json) contains 20 channel records but only 15 distinct tile paths. Some groups reuse the same marker tiles. Mosaic resolves duplicate paths once while retaining the groups’ individual display colors.

| Measured property | Full-resolution HTML | Preview HTML |
|---|---:|---:|
| Image dimensions | 15,202 × 15,211 | 3,801 × 3,803 |
| Levels retained from source | 0–4 | 2–4 |
| Tile grids per layer | 15² + 8² + 4² + 2² + 1² | 4² + 2² + 1² |
| Tiles across 15 layers | 4,650 | 315 |
| Final file size, decimal MB | 205.7 | 17.4 |
| Views checked offline | 8 of 8 | 8 of 8 |

The preview is about 92% smaller by file size. It preserves the introduction and seven authored waypoints. The first two resolution levels account for most of the bytes and much of the detail available at high magnification. Use the preview for a tour and the full version when recipients need to inspect fine morphology.

These measurements come from the XT344 offline exports. In Chromium, both copies opened without network access. The checks covered image rendering, narrative text, the opening group, rotation and missing-tile counts at all eight views. This is a functional test of one exhibit. It does not establish quantitative equivalence or compatibility with every Minerva project.

## 9. Troubleshooting and release checks

| Symptom | What to check |
|---|---|
| The image opens but the story is missing | Press **F** to toggle the side panel. Version 1.4.1 restores the panel and scrolls to the first visible heading when loading a project. |
| A URL opens in a separate tab but Mosaic cannot fetch it | The host may restrict cross-origin browser reads. Try a direct exhibit URL or local published folder. A saved configuration still needs access to its tiles. |
| A transfer stops | Read the failed tile path, then retry in the same dialog. A missing high-resolution file may allow a coarser copy. |
| The report disappears after refreshing | Check the browser’s download history for an exported HTML or ZIP. A temporary offline copy alone cannot be recovered from a closed tab. |
| The exported file shows missing tiles | Confirm that an HTML file is embedded or that the linked images are alongside it. Extract the whole ZIP and preserve its folder structure. |
| A large slide exceeds a browser limit | Select a coarser pyramid level, crop the source, reduce channels, or package the project with Python. |

Before sharing, verify permission to distribute every included channel and review the title, tissue identifiers, notes and metadata. Hiding a channel changes what the reader sees initially. It does not remove that channel’s pixels from the package. Open the exact deliverable offline, visit each waypoint, inspect the scale bar and check the finest required detail.

## 10. Code map and reproducibility

The following links point to the [1.4.1 source snapshot](https://github.com/jrlin1001/mosaic-viewer/tree/fbf36b5e9c3bf9206c5ede989cdc8f35fcc616ad). Repository access may be required.

| Source | Where to start |
|---|---|
| [Viewer template](https://github.com/jrlin1001/mosaic-viewer/blob/fbf36b5e9c3bf9206c5ede989cdc8f35fcc616ad/tools/viewer.html) | `parse`, `start`, `tile`, `paint`, `visit`, `capture`, `scheduleAdvance`, `manifest` and `deliver` |
| [Remote importer](https://github.com/jrlin1001/mosaic-viewer/blob/fbf36b5e9c3bf9206c5ede989cdc8f35fcc616ad/tools/remote.js) | `embeddedExhibit`, `minervaOpening`, `remoteManifest`, `streamTile` and `offlinePanel` |
| [Local conversion](https://github.com/jrlin1001/mosaic-viewer/blob/fbf36b5e9c3bf9206c5ede989cdc8f35fcc616ad/tools/imports.js) | `autoWindow`, `half`, `pyramid` and `readZip` |
| [Mosaic Studio](https://github.com/jrlin1001/mosaic-viewer/blob/fbf36b5e9c3bf9206c5ede989cdc8f35fcc616ad/tools/studio.js) | Project editing, groups, waypoint order and export controls |
| [Python packager](https://github.com/jrlin1001/mosaic-viewer/blob/fbf36b5e9c3bf9206c5ede989cdc8f35fcc616ad/tools/mosaic.py) | `collect` and `package` for linked ZIP and embedded HTML |
| [Development guide](https://github.com/jrlin1001/mosaic-viewer/blob/fbf36b5e9c3bf9206c5ede989cdc8f35fcc616ad/docs/Development.md) | Rebuild instructions and Chromium test suites |

From the repository root, use fresh output filenames. The first example packages the bundled demonstration. The second packages an existing published folder. The third requires the optional imaging dependencies in `tools/requirements.txt`.

```sh
python tools/mosaic.py . example.html
python tools/mosaic.py path/to/published-story story.zip
python tools/mosaic.py slide.ome.tif region.html --region 1000 2000 2048 1536
```

For a tour of the code, follow one opening view from `minervaOpening()` through `start()`, `visit()` and `paint()`. Then follow the reverse path from `capture()` through `manifest()` and `deliver()` to see what survives export.
