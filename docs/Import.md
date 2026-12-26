# Building and converting Mosaic stories

Use **Open** in the downloaded viewer. The import workflows below create an editable story. Click **Export story** to save your changes. A single HTML includes the viewer and its image data. For a tiled ZIP, extract it and open `index.html`.

## Fetch a Minerva story from a URL

1. Choose **From URL** in the toolbar or **Studio → From URL**. Paste a public HTTPS address and select **Fetch story**.
2. For HTML links and extensionless CyCIF study pages, Mosaic looks for embedded Minerva JSON. Ordinary viewer pages can fall back to a sibling `exhibit.json`. Directories use `exhibit.json`. You can also link to JSON directly or specify a same-origin `?exhibit=` URL. ZIP links download the archive before review.
3. Check the story title, tile host, dimensions and file count. A tile server on a different origin is identified before Mosaic requests its images. No remote page scripts are run.
4. **Stream story** downloads visible tiles as you navigate. A failed request appears in the footer. Use the retry icon after connectivity returns. Saving the settings JSON alone does not save pixels.
5. **Make offline copy** fetches all layers from the selected resolution through the coarsest level. The displayed file count includes every layer. Large stories can use a lower resolution. Pixel calibration is rescaled, and positions retain the same relative coordinates. If you have unsaved changes, confirm the switch before downloading. The current project stays open until the new copy is complete. Mosaic retries transient errors twice. If a tile remains unavailable, use **Retry download** or select a lower resolution without closing the dialog. Verified tiles are reused while the dialog stays open. Canceling stops the transfer and discards the temporary tiles.
6. When the download finishes, Mosaic opens the story and shows its waypoint panel. Use **Export story** to write HTML or ZIP. During streaming, use **Export → Download for offline use** to bring your edits into the offline copy. Review your rights to share the imagery and check hidden layers and metadata.

### Fetch troubleshooting

| Message or behavior | What to do |
| --- | --- |
| HTTP 404 or 410 | Check the exact path, spelling and capitalization. On CyCIF pages, try **Use CyCIF source on GitHub** if offered. |
| HTTP 401 or 403 | Use a public link that works without signing in, or open an authorized local copy. |
| HTTP 429, server error or timeout | Wait and retry. Offline downloads reuse verified tiles while the dialog stays open. |
| Browser could not read the URL | Check connectivity, redirects and cross-origin permissions. Browsers can hide HTTP details when CORS blocks a response. |
| Configuration error | Check for a published Minerva exhibit with a single image. A known legacy name-only placeholder is ignored. Real multi-image layouts still need Minerva. |
| Unavailable tiles | Select **Details** in the footer to see the failed resource and cause. Close the dialog and retry with the circular arrow. |

Some layers omit intermediate zoom levels. For a missing intermediate tile (HTTP 404), Mosaic can downsample the complete corresponding region from the next finer level of the same layer. The footer reports rebuilt previews, and offline copies retain the count. Rebuilding may request additional tiles. If the source region is incomplete, Mosaic reports the failure. It never fills missing full-resolution pixels from a coarser view.

The [graphical abstract](https://www.cycif.org/data/lin-wang-coy-2021/viz.html) and [CRC01 introduction](https://www.cycif.org/data/HTA-CRCATLAS-1/crc01-introduction) use the legacy placeholder. [Orion CRC02](https://www.cycif.org/data/orion-crc/P37_S30-CRC02) provides a single overview with an H&E lens.

### Shared Minerva views

Paste the entire URL. For example, the [PG shared view](https://www.cycif.org/data/liu-lin-2019/PG.html#s=2#w=1#g=0#m=-1#a=-100_-100#v=17.1993_0.2911_0.3772#o=-100_-100_1_1#p=Q) uses `#s=2#w=1#g=0` to select the second story, its second waypoint and the first group. Its `#v=17.1993_0.2911_0.3772` sets the zoom and center. The preview lists the destination before any tiles are requested. The link fragment stays in the browser.

| Parameter | Behavior |
| --- | --- |
| `s` | Story 0 opens the introduction. Authored stories start at 1. Empty stories are skipped. |
| `w` | Waypoint within the selected story, starting at 0. |
| `g` | Channel group starting at 0, overriding the authored mix for the opening view. |
| `v` | Zoom, x and y separated by underscores. Centers use image height as one unit. Mosaic constrains zoom to its supported range. |
| `r` | Lens radius in screen pixels (60–600). This only overrides a lens already defined for the selected view. |
| `a`, `o` | Arrow point or rectangle. The Minerva sentinel coordinates −100, −100 leave authored annotations in place. |

Both repeated `#` and `&` separators work. Invalid selections are flagged in the preview. A published waypoint with `Lensing.Group` displays another registered channel group in a draggable circle. Missing groups and comparisons with the same base group are skipped. URL mask selections, polygon fragments and linked plots are unsupported. When you revisit a waypoint, its original settings return. To share the linked field, export before navigating away. Keep **Update this waypoint with the current view** and **Open the exported story at this waypoint** selected. Uncheck the former to retain the original view. Mosaic exports combine stories into one sequence, so story numbering can change. The selected opening waypoint is stored separately in the exported file.

### If an HTML page is blocked

For a CyCIF study page, **Use CyCIF source on GitHub** requests the matching public configuration from the labsyspharm/cycif.org repository using the study and figure names. This optional lookup may fail for pages with custom layouts. It excludes the URL query and fragment. Alternatively, leave the full URL in the box and expand **Page blocked?** to select a saved copy of the HTML source or JSON configuration. The original address resolves relative image paths. Check the tile host before streaming. A saved page alone does not include the image tiles.

Mosaic accepts strict JSON inline as an `exhibit` property or assignment, or in a JSON script block. The importer reads text only, with a 16 MB limit. Pages that generate data dynamically or contain several exhibits need a direct JSON URL.

### Host requirements

Use the final public URL. Sign-in, redirects and private cookies are unsupported. Mosaic sends credential-free browser requests with no referrer. Both the manifest and tiles must be readable by the browser. Local HTML files often have an opaque origin. A public static host can allow unauthenticated cross-origin reads using the appropriate CORS response headers. A successful visit to the original website does not guarantee access from a downloaded HTML file.

The client accepts an image directory relative to the manifest or an absolute HTTPS directory, relative layer folders, and level_x_y tile names. JPEG is the default. PNG or WebP need the corresponding Format in the layer or image. Directory query parameters are unsupported. For local testing only, HTTP on localhost or 127.0.0.1 is also accepted. If access is blocked, use an authorized local folder or ZIP. Do not paste passwords or access tokens.

Offline downloads and browser ZIP exports support up to 1 GB (1,000,000,000 bytes) of image tiles and fewer than 65,000 tiles. HTML export accepts up to 500 MB (500,000,000 bytes) of source tiles. Base64 adds about 33% to the file size. Large files need extra memory to open. Use a lower resolution if a transfer exceeds the limit. ZIP URL import uses the archive limits below.

## Tissue-aware contrast and histograms

Open **Build from OME-TIFF** in Viewer or open a linked OME-TIFF in Library. These controls apply before JPEG tiles are generated.

1. Choose your channels and crop. The default uses all pixels in the region. For a tissue estimate choose **Tissue · DAPI** or another nuclear reference from the drop-down beside **Preview histogram**. You can deselect the reference in the channel list to leave it out of the story.
2. Click **Preview histogram**. Select a marker. The histogram shows log-scaled pixel counts, the transfer curve and two white lines for the display limits. **Full axis** shows the whole 8- or 16-bit range. **Fit axis** shows zero through 120% of the white point, capped at the data type maximum. The clipping percentages always use the full measured distribution.
3. Check **Show mask**. Purple indicates excluded background on the example thumbnail. Exclusion only affects display statistics. It never removes image pixels. If the estimate misses tissue, change the reference or choose **All pixels**.
4. Use the sliders or enter integer **Min** and **Max** and a **Gamma** from 0.1 to 5. The preview updates without creating files. Gamma above 1 brightens midtones. **Auto range** restores the percentile calculation and gamma 1 for this marker. Changing channels, the crop, reference or percentiles clears the preview and manual ranges.
5. Select **Create story**. Keep the original OME-TIFF. Display tiles are contrast-scaled 8-bit JPEGs. Later brightness adjustments and partial saves cannot recover clipped intensities. Rebuild from the source to change the original window.

### How the estimates work

Mosaic computes the mean reference intensity in square blocks up to 16 pixels wide on the output grid. It uses an Otsu threshold on those means and includes all pixels in brighter blocks so nearby non-nuclear signal can contribute. The resulting mask is a rough estimate. Check it on dense tissue, uneven illumination, sparse sections and images with bright artifacts. An absent, uniform or insufficient reference triggers an error. Choose another channel or switch to all pixels.

By default Mosaic uses the 1st and 99.9th percentiles of the included pixels for each marker. Tied bounds fall back to the observed minimum and maximum, then to the full data type range for a constant channel. The display value is `255 × clamp((raw − min) / (max − min), 0, 1)^(1 / gamma)`. The manifest preserves per-channel `DisplayWindow`, `DisplayGamma`, `DisplayImages` and `DisplayMethod`. `MosaicContrast` records bit depth, requested percentiles, pooling scope and any reference mask statistics.

For [Library batch generation](../library/README.md#batch-ome-tiff), choose **Shared by marker** to estimate common windows from eligible images. The preview shows a pooled histogram and a thumbnail from the first eligible image containing that marker. A marker present in fewer slides uses only those slides. A consistent display range does not correct for staining, scanner or exposure differences. Compare original data for quantitative work. The Python converter and Minerva Author import retain their existing rendering methods.

## OME-TIFF

1. Choose **Build from OME-TIFF** and select one file. The first image in its OME metadata supplies the plane mapping, dimensions and labels.
2. Review the story title, pixel size in µm and marker assignments. Clear the pixel size to use a pixel scale. Equal X and Y spacing in µm, nm or mm is recognized automatically.
3. Select the desired channels and change their names or swatches. Open **Region and contrast** to crop or adjust intensity percentiles. The origin is the upper-left pixel, with X increasing right and Y increasing down.
4. Click **Create story**. Mosaic creates groups of up to four markers each. To make a custom group, toggle the desired markers under Channels and More channels, then click **+** beside Channels.
5. Set the opening view with the pencil beside Story. Use **+** beside Story to save other regions, annotations and display settings.

The browser reads the selected region from full-resolution TIFF planes and builds a new 512-pixel JPEG pyramid. By default, each selected plane is independently scaled using the requested percentiles of that region. The defaults are 1 and 99.9. The display window is recorded in the manifest. A crop uses a new local origin. `MosaicRegion` records the source rectangle and `SourceChannel` is one-based. The original TIFF is not packaged. Do quantitative analysis on the original data.

Supported browser input is a single-file OME-TIFF or BigTIFF with a single Z and T, one unsigned 8- or 16-bit MINISBLACK plane per channel and top-left orientation. Supported compression includes raw, LZW, Deflate and PackBits. The viewer does not combine files or register cycles. For a multi-cycle experiment, use an already registered channel stack.

Browser conversion allows up to 32 million pixels per plane, 128 million across all output layers and 512 layers. A large source strip can also exceed browser limits. Select a smaller field, or use the Python packager for complete whole-slide images. Python reads one memory-mapped plane at a time. Even with a crop, temporary storage for a decoded full plane may be needed.

## Minerva Author project

Choose **Minerva Author project** and select both files. The saved project references the original image by channel index. Confirm the correct slide, channel order, dimensions and orientation yourself. A filename comparison cannot establish identity.

Mosaic converts saved group colors, intensity ranges, waypoint descriptions, pan, zoom, rotation, arrows and rectangles. The project calibration takes precedence over TIFF metadata when available. A marker used at two different display ranges is exported as two separately labeled layers, preserving each group's rendering. In the browser this counts toward the pixel limit. A project uses full-image coordinates, so cropping is unavailable in this workflow. The project name and narrative are retained. The converter omits the saved local input path and autosave data.

For a large project, run this from the repository root after installing the TIFF requirements.

```sh
python tools/mosaic.py slide.ome.tiff story.zip --story slide.story.json
```

## Published Minerva Story

Choose **Minerva folder** or **Minerva or Mosaic ZIP**. Select a local export containing one `exhibit.json` and the referenced JPEG, PNG or WebP tiles. A wrapper directory is fine. Review the layer count, group names, waypoints and any warnings. Set a title and click **Open in Mosaic**. Test all waypoints before re-exporting. Mosaic reads local metadata and raster files and does not run the original HTML.

Local and URL ZIP imports allow up to 1 GB of expanded image tiles, fewer than 65,000 tiles, 32 MB per tile and one `exhibit.json` up to 16 MB. The archive itself may use up to 1.04 GB to accommodate the viewer, metadata and ZIP directory. Extract larger packages and choose the folder, or run `python tools/mosaic.py published.zip converted.zip`. The command-line route uses temporary disk space for the unpacked tiles. A published image that already combines markers into one RGB layer cannot be separated into individual channels.

## Fidelity and privacy

Mosaic supports one image with any finite rotation in degrees. The viewer rotates the image clockwise about the center of the view. Pan, arrows and rectangles stay anchored to source image coordinates. Fit uses the rotated outline. Export preserves the rotation without resampling the source tiles. Multiple stories play as a single sequence. Display text is plain. Masks, plots, audio, externally linked plots and custom scripts are outside this conversion. Keep the original files. Review all text, names, metadata and hidden channels before distribution. Exporting an existing published exhibit can retain additional manifest fields.
