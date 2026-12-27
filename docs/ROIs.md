# Draw, measure and exchange annotations in Mosaic 2.6

[Try the annotation lesson](https://jrlin1001.github.io/mosaic-viewer/guide/#annotate) or [open the rotated XT344 kidney example](https://jrlin1001.github.io/mosaic-viewer/XT344.html). All annotation operations run locally.

## Annotation layers

Open **Layers** beside **ROIs**. Enter a name such as *Day 167* and click **Add layer**, or use **Draw into** to select an existing one. An optional author name labels new marks. The current display name is the default when available. Draw a point, path, region or arrow. Use the same ROI category across several conditions to keep its color consistent.

- Use **Move annotations in this waypoint** to move checked marks to the selected layer. Existing author labels are retained.
- Filter by layer, author and category independently. A mark must pass all three filters to appear. Use **Show all** to reset. These filters affect the current viewing session across waypoints. They do not remove marks or redact author names.
- Save the waypoint or use Local settings. Only layers containing saved marks travel with the story. Older marks appear under **General** and **Unassigned**. **Update master → Annotations** replaces the complete annotation set, including hidden marks. Coordinate edits with others first.
- CSV supports optional **layer** and **author** columns. GeoJSON and QuPath-style GeoJSON store them in feature properties. External editors may discard these custom fields. Imported areas without a layer use the active layer. Missing authors remain unassigned. Arrows are stored in the story and excluded from coordinate exchange.

## Count and measure

Choose **Layers** and a category before drawing. For example, make a layer for a review session, choose **Immune**, then press **D** and click each cell once. The counter follows the selected layer and category. Press **Esc** to stop.

- Open **Point and line options** for dots, open circles, crosshairs or stars, marker radius, line width, opacity, color, dashes, an arrowhead and length display. Markers have a constant on-screen size. Optional numbering takes the next number in this waypoint. Deleting a point leaves other numbers unchanged.
- In **ROIs**, expand the point count to see all points in this waypoint, including hidden ones, grouped by layer and category. **Export counts CSV** saves the summary. These are manual marks. Repeated clicks on one cell count separately.
- Press **I** and drag a straight line. For a curved vessel, press **T**, click along its centerline and double-click or press **Enter** to finish. The length sums consecutive segments, leaving the path open. Press **Esc** to cancel.
- Press **G** to move a point or drag a line endpoint or polyline vertex. Drag a segment to move the whole path. Press **V** to pan again. Use the pencil in **ROIs** for a name, notes and style.
- Check pixel size in **Studio**. The displayed length uses the viewer image calibration, switching from µm to mm at 1,000 µm. Without calibration the label uses viewer pixels. The export’s `length_px` follows the selected coordinate frame. With calibration, `length_um` gives the same physical distance regardless of zoom, flips or export downsample.
- Save the waypoint before changing views. **Save to waypoint** in the Orientation panel updates orientation only. Use the story pencil to save marks too.

## Draw and classify a region

Choose a category below the image toolbar. Open **ROIs** and use **+ Category** for a new label and color. To recolor a category, choose its name at the top of the panel and click the color swatch. The change applies to every waypoint using that category.

| Key | Shape | Gesture |
| --- | --- | --- |
| C | Circle | Drag from the center to the edge. The radius stops at the image boundary. |
| E | Oval | Drag between opposite corners of the oval’s bounding box. Its axes follow the tissue when you rotate the view. |
| R | Rectangle | Drag from one corner to the opposite corner. |
| P | Polygon | Trace the boundary and release to close it. |

Press **Esc** while drawing to cancel. Each completed area returns the viewer to Pan. The eye hides or shows all marks. Use **Undo** to remove the most recent mark.

Open **ROIs** to name regions, change their categories, locate one on the image or delete it. Select **Save waypoint…** and confirm the saved view before navigating away. To keep the whole project, choose **Export story** and save the HTML or ZIP before closing the browser.

## Transfer regions to or from QuPath

1. Open the same source image in both programs. Verify a small, easily recognized region before transferring a large set.
2. **Mosaic to QuPath** — Select **ROIs → QuPath GeoJSON**. Import the downloaded file as objects in QuPath. The file contains annotation objects, names, RGB colors and classifications. Unclassified regions omit the classification.
3. **QuPath to Mosaic** — Export selected annotations from QuPath as GeoJSON. In Mosaic choose **ROIs → Import file**, check the preview counts, then choose **Add to current view**. Save the waypoint.
4. Review the categories. If the same category is already in use with a different color, Mosaic retains the existing color and flags the conflict in the preview.

Mosaic reads 2D points, open lines and area annotations on the default image plane. Polygon holes are retained. Each part of a MultiPolygon becomes a separate region with the same name and category. Circles and ovals include a polygon outline for general readers and an ellipse flag in QuPath exports. A QuPath re-export may round pixel coordinates.

Arrows are story annotations and stay in the story. Detections, cells and nonzero Z or time planes are skipped. Use annotation GeoJSON for QuPath exchange. Binary QuPath projects and .qpdata files are unsupported. The ROI exporter omits object IDs, third-party measurements, hierarchy and image data.

## Coordinate system

Files use unrotated image pixels, with the origin at the upper left, X increasing rightward and Y increasing downward. Pan, zoom, rotation and horizontal or vertical flips do not affect exported positions. GeoJSON files use image coordinates without a geographic reference system.

For cropped and reduced images, check **ROIs → Pixel coordinates** before choosing a file. The two origins are source pixels. Downsample is the number of source pixels per viewer pixel along each axis.

    source X = origin X + viewer X × downsample
    source Y = origin Y + viewer Y × downsample

Mosaic reads the crop origin and reduction factor when available. For older files without this information, supply the values manually. To exchange coordinates with the displayed image itself, enter 0, 0 and 1. Overrides last until the dialog closes. Changing the coordinate settings clears the import preview, so select the file again.

| Example | Origin X | Origin Y | Downsample |
| --- | ---: | ---: | ---: |
| Full image at native resolution | 0 | 0 | 1 |
| Bundled CRC01 crop | 19120 | 34808 | 4 |
| CRC01 tutorial preview | 19120 | 34808 | 8 |
| XT344 preview | 0 | 0 | 8 |

The XT344 preview displays source pixel (400, 800) at image pixel (50, 100) before rotation. An export returns (400, 800). These settings assume the same registered image. They cannot align different tissue sections.

## CSV and GeoJSON

The following example places two practice regions on the bundled CRC01 crop. Save it as UTF-8 CSV and import it with the default pixel settings. The labels are for testing only.

```csv
roi_id,waypoint,shape,name,category,color,ring,vertex,x,y
1,1,Circle,Example A,Practice 1,#00bb88,0,0,21120,36108
1,1,Circle,Example A,Practice 1,#00bb88,0,1,22120,37108
2,1,Polygon,Example B,Practice 2,#bb88ff,0,0,23120,37208
2,1,Polygon,Example B,Practice 2,#bb88ff,0,1,24220,37508
2,1,Polygon,Example B,Practice 2,#bb88ff,0,2,23320,38408
```

- Assign a unique **roi_id** to each region in the file. Use one row per vertex in a polygon. The exterior is ring 0 and holes use successive ring numbers. Count vertices from zero within each ring.
- For a Circle, Oval or Rectangle, provide two opposite bounding corners. A circle has equal width and height. Use six-digit hexadecimal colors.
- Use shape Point with one vertex, Line with two or Polyline with two or more. Number the vertices from zero. Use ring 0 for all three. Optional columns include note, number and style.
- For GeoJSON, use Point, LineString or Polygon. MultiPoint, MultiLineString and MultiPolygon are split into separate marks. Other viewers may ignore Mosaic styling and notes. Mosaic writes a FeatureCollection with name, category, color, shape and waypoint properties.
- By default, exports include the active view and its unsaved edits. **Export all waypoints** adds the saved regions from other views, including any repeated regions. Waypoint numbers start at one. Import always appends to the current view. It does not rebuild the tour or deduplicate regions.
- Import accepts up to 20 MB and 10,000 annotations per file. Preview counts use bounding boxes. Regions entirely outside the displayed image are excluded. Partially visible regions retain their original coordinates.
