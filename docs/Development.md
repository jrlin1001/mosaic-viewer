# Developing Mosaic

## Repository layout

| Path | Purpose |
| --- | --- |
| `tools/viewer.html` | Editable HTML, CSS and JavaScript template |
| `tools/studio.js` and `tools/studio.css` | Project, source, waypoint, group and export panels |
| `tools/measure.js` | Points, open paths, measurement labels, counts and interactive editing |
| `tools/measure_smoke.py` | Offline XT344 geometry, profiles, measurement and export regression tests |
| `tools/roi.js` | Area overlays, category palette, ROI editing and CSV/GeoJSON/QuPath exchange |
| `tools/compare.js` | Synchronized panes, group selection, shared pointer coordinates and labeled PNGs |
| `tools/lens.js` | Comparison controls, pointer handling, clipped rendering and lens metadata |
| `tools/video.js` | Story composition, optional tab capture, MediaRecorder and clip download |
| `tools/video_smoke.py` | Offline XT344 video, manual recording and tab sharing tests |
| `tools/remote.js` | URL inspection, bounded tile streaming and offline transfers |
| `tools/links_smoke.py` | Embedded HTML, deep links, saved sources, CyCIF fallback and portable reopening |
| `tools/studio_smoke.py` | Browser tests using a separate HTTP origin on loopback |
| `tools/imports.js` | Offline OME inspection, channel selection, tile generation and Minerva migration |
| `tools/minerva.py` | Project mapping and published archive extraction for the CLI |
| `tools/codecs.js` | Generated TIFF and ZIP decoders with upstream notices |
| `tools/browser_smoke.py` | Optional offline Chromium integration tests |
| `tools/test_imports.py` | Conversion tests and synthetic fixtures |
| `tools/mosaic.py` | Command-line packager and optional TIFF converter |
| `tools/test_mosaic.py` | Regression tests for packaging, paths and TIFF conversion |
| `tools/requirements.txt` | Optional imaging libraries |
| `exhibit.json` | Demonstration channels, views, narrative and provenance |
| `images/` | Public example tiles |
| `index.html` | Generated linked viewer for the included example |
| `docs/User-Guide.txt` | Navigation, authoring, sharing and troubleshooting |

## Data model

The packager inlines the codecs, import logic, Studio interface, styles and network client into viewer.html before filling the `__PAYLOAD__` placeholder inside a JSON script element. The payload includes exhibit metadata and either a tile index or a flag for relative image paths. Embedded HTML stores each tile in one or more inert Base64 script blocks with up to 3 MiB of input per block. At startup, Mosaic detaches the blocks before copying the viewer shell. It decodes each tile when needed for display or export. Both HTML exporters count source bytes before encoding and accept up to 500,000,000 bytes. A linked HTML file still contains its own copy of the exhibit. Rebuild after editing the template or JSON.

Level zero contains the highest resolution. Tile paths follow `Images[0].Path/Channels[i].Path/level_x_y.jpg`. Coarser levels halve the image dimensions. The viewer composites the visible tiles of each enabled plane in a canvas. RGB layers retain their source colors. The rendered output is for visual review.

Waypoints use Minerva Pan, Zoom, Group, Overlays and Arrows. Coordinates use image height as one unit. Rotation is a clockwise viewport angle in degrees. The viewer maps screen input back to the original axes, requests tiles within the inverse-rotated viewport bounds, and rotates the composited image in one pass. MosaicLayers records channel visibility, gain and color. MosaicGains stores group brightness. MosaicTail preserves arrow geometry. MosaicFit requests a fit-to-window view. MosaicStart is an optional zero-based opening waypoint index in the exported sequence. An explicit Minerva hash at startup takes precedence. MosaicPlayback stores the interval in whole seconds (`seconds`, 1–600, default 5) and whether the tour repeats (`loop`, default false). Playback starts only on user input. Other viewers may ignore these extra fields.

## Side-by-side comparison

A waypoint stores its left mix in `Group` and `MosaicLayers`. The optional `MosaicComparison` object carries the right `Group` and its own `MosaicLayers`. With only a group name, the right pane uses the group defaults. A missing or duplicate group falls back to a single view. The lens and side-by-side modes are mutually exclusive.

`paneWidth()` returns half of the canvas CSS width in comparison mode. Both panes use the same center, scale, angle, tile level and annotation coordinates. Saved zoom is the image height divided by the width visible in one pane, in image pixels. Pointer events subtract the active pane offset before inverse rotation. The drawing pane stays fixed until pointer release. The renderer clips the two passes separately, reuses the tile cache and rotation buffer and counts both passes before advancing playback.

## Comparison lens

A published Minerva waypoint can specify `"Lensing": {"Group": "H&E", "Rad": 150}`. The radius is in CSS pixels. A shared URL can override it with `#r=133` for the opening view. Mosaic saves `MosaicOpacity` (0–1) and `MosaicCenter` (fractional canvas x and y) inside Lensing. Other readers may ignore these two additions. The center stays fixed on screen while the tissue pans underneath. The visible radius is capped at 46% of the shorter viewport dimension.

The lens uses the base canvas’s tile grid, color compositor and scale. Its inverse-rotated center determines which tiles to load from the second group. A scratch canvas holds the comparison square, which is clipped to a circle and blended over the base before drawing annotations. While comparison tiles load or fail, a status label replaces the group name and the base remains visible. Both tile sets participate in the ready checks for autoplay, snapshots and recording.

## Orientation and path annotations

Run `python tools/build_viewers.py` to refresh the existing linked demo and XT344 viewer shells and rebuild the interactive guide. The shell refresh preserves the embedded story and tile blocks. Repackage separately after changing exhibit data.

Each waypoint’s `MosaicPaths` contains point, line or polyline objects. Each vertex in `points` uses untransformed image-height units. Multiply the sum of segment lengths by image height for viewer pixels and divide by `PixelsPerMicron` for µm. Apply the crop and downsample only for source-coordinate exchange. Loss of calibration falls back to viewer pixels. Path style and notes follow the annotation settings. Drawing defaults and global label visibility are session options.

`MosaicFlipH` and `MosaicFlipV` are boolean project defaults with independent waypoint overrides, including false. A screen-axis reflection follows rotation. Pointer input applies the inverse reflection before undoing rotation. Both panes share this transform. Text uses a counter-transform so labels stay upright. Local/Master selection groups flips with rotation under Orientation.

The project’s Minerva `Rotation` field sets the clockwise angle in degrees. A finite numeric `MosaicRotation` on a waypoint overrides it, including zero. Loading a waypoint sets the angle before calculating fit, pan, zoom and arrow geometry. Fit mode follows the bounding rectangle of the rotated section. Zoomed views keep their center and zoom within the viewer’s scale limits.

**Save to waypoint** updates orientation independently of other edits. **Apply to all** sets the absolute project angle and removes individual overrides. The CLI offers the same global operation with `--rotation DEGREES`, `--flip-horizontal` and `--flip-vertical`. These operations adjust Minerva screen-space arrow angles by the change in rotation. Arrow tips, explicit tails, rectangles, polygons and source tiles stay in image coordinates. Other viewers may ignore waypoint overrides.

## Recording

The story recorder copies a fully painted image into a 1920 × 1080 canvas and scales the bar by the same factor. It holds the last frame while tiles load. A timer keeps static frames flowing to the encoder. The existing playback scheduler gives the last waypoint a full interval and ignores Loop during a recorded tour. A manual navigation switches the tour to manual capture. A hidden page or a modal stops recording. The separate tab mode uses getDisplayMedia and rejects screens and windows.

MediaRecorder tries H.264 MP4, then WebM and browser defaults for supported containers. One-second chunks stay in memory until saved and discarded or the page closes. The 500 MB stop threshold can be exceeded by the last chunk. No encoder, data upload or transcoding service is required on the server.

## Rebuild and verify

Run from the root in a clean checkout. Use an empty build directory. The packager refuses to overwrite existing files.

```sh
python -m pip install -r tools/requirements.txt
python -m unittest discover -s tools -v
python tools/mosaic.py . build-example.zip
python tools/mosaic.py . build-example.html
```

To refresh the checked-in viewer after a source change, extract index.html from the new ZIP into the repository root. Inspect its diff. Keep the example tile tree and manifest together. Never substitute local study data in the checked-in example.

## Offline integration tests

Install the TIFF dependencies, then run the following from the repository root.

```sh
python -m pip install playwright
python -m playwright install chromium
python tools/browser_smoke.py
python tools/studio_smoke.py
python tools/links_smoke.py
python tools/playback_smoke.py
python tools/polygon_smoke.py
python tools/roi_smoke.py
python tools/rotation_smoke.py
python tools/lens_smoke.py
python tools/compare_smoke.py
python tools/video_smoke.py
```

Set the CHROMIUM environment variable to an existing browser executable to skip the browser download. The local import tests disable network access, synthesize multi-channel OME images and a Minerva Author project, then check crop dimensions, calibration, markers, annotations and both export paths.

The Studio suite checks 79° rotation with a shared introduction, cursor-anchored zoom, fit, pan and arrow placement. It starts a loopback server with CORS-enabled and blocked routes. It checks that loading a local file makes no remote requests, only selected layers stream, offline exports preserve calibration, and a failed transfer leaves the current project intact. Set VIEWER to the path of an embedded HTML file to verify a release directly.

The link suite intercepts all HTTPS requests and supplies a local HTML page, JSON and example tiles. Set `PG_JSON` to a local copy of [CyCIF PG.json](https://github.com/labsyspharm/cycif.org/blob/master/_data/config-liu-lin-2019/PG.json) to repeat with the published metadata. The tiles are still test fixtures. Verify live hosting separately by opening the README example and checking the selected group and field of view. A successful fixture run does not establish remote CORS availability.

For an optional boundary test, run `python tools/large_html_smoke.py` on a machine with several GB of free RAM and disk. This uses 100 padded JPEG tiles totaling exactly 500 MB, opens the Python-generated HTML in offline Chromium, checks the browser limit, exports it again and reopens the browser-generated file. Large files can take time to parse and require substantially more memory than their disk size.

The video test uses real browser encoding on the embedded XT344 preview and checks media streams with ffprobe when installed. A synthetic tab and audio track replace the permission picker. To check native tab sharing, open Mosaic over HTTPS, select Browser tab, grant access to that tab, then stop sharing and play the downloaded file.

The playback suite checks timing, pause, navigation, looping and saved HTML and ZIP settings. For a separate ZIP boundary test, run `python tools/large_zip_smoke.py` with several GB of free disk and memory. It imports exactly 1 GB of padded JPEG tiles, checks rejection at one byte over, verifies the exported ZIP checksums, then opens the export in a fresh offline browser.

## Area annotations

Read [ROI exchange](ROIs.md) for the file schema. The project stores the category palette as `MosaicCategories`, a list of name and color pairs. Source mapping uses `MosaicRegion.x`, `MosaicRegion.y` and `MosaicDownsample`. Cropping and reduction occur before the display rotation.

Rectangles use Minerva `Overlays`. Circles and ovals use `MosaicEllipses` with two opposite corners (x, y and u, v). The parallel arrays in `MosaicRegionInfo` store each shape’s name and category by type and index, plus any polygon holes. Legacy regions default to Unclassified.

Each waypoint can store `MosaicPolygons`, an array of outlines. Each outline contains at least three `[x, y]` pairs measured from the top left of the unrotated image. Divide **both** pixel coordinates by image height, as with waypoint overlays. The final edge back to the first point is implicit. The viewer applies the same pan, zoom and rotation as the image. The optional `MosaicMarkOrder` array lists mark types in drawing order so Undo works across boxes, ellipses, arrows and polygons after reopening.

These fields extend Mosaic stories. Other Minerva readers may ignore them. The camera renders visible outlines into the PNG. HTML, ZIP and story settings preserve the coordinates.

## Updating the offline decoders

Only maintainers rebuilding the decoder bundle need Node.js and npm. Run `npm ci` followed by `npm run codecs` and rebuild the example with the Python packager. The build bundles the GeoTIFF.js Blob reader and fflate ZIP reader. It excludes remote adapters and unsupported compression modules. License notices are embedded in the generated script and copied into every HTML export.

## Manual offline smoke test

1. Disable the network. Open the generated HTML, then the extracted ZIP in a second tab.
2. Check all five waypoints, including H&E. Verify there are no missing-tile messages.
3. Click Open and choose the extracted directory. Set one channel to 65% and hide another. Save a custom group.
4. Draw an arrow, a rectangle and a freehand polygon. Add a waypoint with a short title and description.
5. Export HTML and ZIP. Reopen both and check the new waypoint, colors, visibility, gain, shapes and image position.
6. Import two aligned grayscale images, set a known pixel size and check the scale bar.
7. Validate a representative TIFF subset before converting a full dataset. Check the selected plane order and calibration against the acquisition metadata.

## General tutorial

Run `python tools/build_guide.py` from the repository root to regenerate `guide/index.html` after changing the viewer, the example or `tools/guide.template.html`. The standard-library build uses the two coarsest levels of the bundled colorectal demo. It preserves the image credit and normalized waypoint geometry. The generated page embeds the viewer and tiles so it can run offline.

The live guide uses `guide/index.html` on the `gh-pages` branch. Publish only that file when refreshing the guide. Preserve the XT344 tutorial and its HTML example at the site root. Check that the guide loads five views, that H&E keeps the field fixed and that a newly annotated waypoint survives export and reopening.
