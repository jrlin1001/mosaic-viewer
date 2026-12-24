# Building and converting Mosaic stories

Use **Open** in the downloaded viewer. The three import workflows below create an editable story. Click **Export story** to save your changes. A single HTML includes the viewer and its image data. For a tiled ZIP, extract it and open `index.html`.

## OME-TIFF

1. Choose **Build from OME-TIFF** and select one file. The first image in its OME metadata supplies the plane mapping, dimensions and labels.
2. Review the story title, pixel size in µm and marker assignments. Clear the pixel size to use a pixel scale. Equal X and Y spacing in µm, nm or mm is recognized automatically.
3. Select the desired channels and change their names or swatches. Open **Region and contrast** to crop or adjust intensity percentiles. The origin is the upper-left pixel, with X increasing right and Y increasing down.
4. Click **Create story**. Mosaic creates groups of up to four markers each. To make a custom group, toggle the desired markers under Channels and More channels, then click **+** beside Channels.
5. Set the opening view with the pencil beside Story. Use **+** beside Story to save other regions, annotations and display settings.

The browser reads the selected region from full-resolution TIFF planes and builds a new 512-pixel JPEG pyramid. Each selected plane is independently scaled using the requested percentiles of that region. The defaults are 1 and 99.9. The display window is recorded in the manifest. A crop uses a new local origin. `MosaicRegion` records the source rectangle and `SourceChannel` is one-based. The original TIFF is not packaged. Do quantitative analysis on the original data.

Supported browser input is a single-file OME-TIFF or BigTIFF with a single Z and T, one unsigned 8- or 16-bit MINISBLACK plane per channel and top-left orientation. Supported compression includes raw, LZW, Deflate and PackBits. The viewer does not combine files or register cycles. For a multi-cycle experiment, use an already registered channel stack.

Browser conversion allows up to 32 million pixels per plane, 128 million across all output layers and 512 layers. A large source strip can also exceed browser limits. Select a smaller field, or use the Python packager for complete whole-slide images. Python reads one memory-mapped plane at a time. Even with a crop, temporary storage for a decoded full plane may be needed.

## Minerva Author project

Choose **Minerva Author project** and select both files. The saved project references the original image by channel index. Confirm the correct slide, channel order, dimensions and orientation yourself. A filename comparison cannot establish identity.

Mosaic converts saved group colors, intensity ranges, waypoint descriptions, pan, zoom, arrows and rectangles. The project calibration takes precedence over TIFF metadata when available. A marker used at two different display ranges is exported as two separately labeled layers, preserving each group's rendering. In the browser this counts toward the pixel limit. A project uses full-image coordinates, so cropping is unavailable in this workflow. The project name and narrative are retained. The converter omits the saved local input path and autosave data.

For a large project, run this from the repository root after installing the TIFF requirements.

```sh
python tools/mosaic.py slide.ome.tiff story.zip --story slide.story.json
```

## Published Minerva Story

Choose **Minerva folder** or **Minerva or Mosaic ZIP**. Select a local export containing one `exhibit.json` and the referenced JPEG, PNG or WebP tiles. A wrapper directory is fine. Review the layer count, group names, waypoints and any warnings. Set a title and click **Open in Mosaic**. Test all waypoints before re-exporting. Mosaic reads local metadata and raster files and does not run the original HTML.

Direct browser ZIP input is limited to 256 MB compressed, 300 MB of selected decompressed entries, fewer than 65,000 selected entries and 32 MB per raster tile. Extract larger packages and choose the folder, or run `python tools/mosaic.py published.zip converted.zip`. The command-line route uses temporary disk space for the unpacked tiles. A published image that already combines markers into one RGB layer cannot be separated into individual channels.

## Fidelity and privacy

The supported layout has one image at zero rotation. Multiple stories play as a single sequence. Display text is plain. Masks, plots, lens effects, audio, external URLs and custom scripts are outside this conversion. Keep the original files. Review all text, names, metadata and hidden channels before distribution. Exporting an existing published exhibit can retain additional manifest fields.
