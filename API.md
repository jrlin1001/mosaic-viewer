# Mosaic Viewer 2.7.0 · Python and MATLAB

Open a single Mosaic HTML to inspect or edit its embedded **master** settings. Call `show()` to work with the same session in a browser. You can start in Python, attach from MATLAB, draw a region manually and read it back from either language.

Use a complete checkout of this version. Keep `python/`, `tools/` and `index.html` together. Python 3.10+ needs only its standard library. MATLAB uses its built-in Python interface with a Python version supported by your MATLAB release. Run the examples from the repository root. The bundled [XT344 practice story](tutorial/XT344.html) contains a downsampled kidney xenograft. The demonstration annotations are arbitrary.

**[Download the XT344 practice ZIP](https://jrlin1001.github.io/mosaic-viewer/api/Mosaic-XT344-API.zip)** with the Viewer files, image and both lessons. Extract the folder and follow [START-HERE.txt](tutorial/api/START-HERE.txt). Already have Viewer 2.7.0? Put the [Jupyter notebook](tutorial/api/XT344_Viewer.ipynb) or [MATLAB Live Script](tutorial/api/XT344_Viewer.mlx) beside `index.html` in the extracted release.

Run one cell or section at a time and pause at step 4 for your browser click. For a trial without a browser, set `LIVE = False` or `liveMode = false` in step 1. Each run writes a working copy, a reviewed HTML and point coordinates in source pixels to a new subfolder under `XT344-results`. The practice point should read (7520, 6240).

The [MATLAB source](examples/matlab/XT344_Viewer.m) is included for review. To rebuild the binary, open the source as a live script and save to `tutorial/api/XT344_Viewer.mlx`. From the repository root, run `python tools/build_xt344_lessons.py` to rebuild `dist/Mosaic-XT344-API.zip`.

**Watch the XT344 demos** · [Python (1:18)](https://jrlin1001.github.io/mosaic-viewer/api/#python) · [MATLAB (1:18)](https://jrlin1001.github.io/mosaic-viewer/api/#matlab)

Each video follows the example in the [web tutorial](https://jrlin1001.github.io/mosaic-viewer/api/). The player includes chapter buttons and a download link. Open the [Python MP4](tutorial/api/xt344-python.mp4) or [MATLAB MP4](tutorial/api/xt344-matlab.mp4) from a checkout for offline viewing. The clips use on-screen text without sound.

## Try Python or Jupyter

Run `python python/demo.py` for an interactive exercise, or use the following in a notebook.

```python
import sys
sys.path.insert(0, "python")
from mosaicviewer import Viewer

v = Viewer.open("tutorial/XT344.html")
print(v.metadata())
print([g["Name"] for g in v.groups()])
v.create_group("Review", {"CD45": "#00ff99", "SMA": "#ff4a60"})
v.set_group("Review")
v.set_channel("CD45", on=True, gain=130)
v.add_waypoint("Review field", "Confirm this example region.")
v.add_circle(950, 951, 60, layer="Review", name="Example")
v.zoom_to(950, 951, 2)
v.save_as("review-copy.html")   # New file only. Leave out show() for file mode.
```

```python
url = v.show()                  # Keep the notebook kernel running.
```

Wait for **API connected** in the browser. Draw a polygon, finish it and run the next cell.

```python
for roi in v.get_rois(units="source"):
    print(roi["name"], roi["type"], roi["points"])
v.save_as("review-with-marks.html")
v.close()
```

## Try MATLAB

Run `addpath('matlab'); demoViewer` for the live exercise. To select a Python installation, configure `pyenv` before the first call. When using an external process, for example, use `pyenv('Version','/path/to/python','ExecutionMode','OutOfProcess')`.

```matlab
addpath('matlab')
v = mosaicViewer.open('tutorial/XT344.html');
m = v.metadata();
v.createGroup('Review',{'CD45','SMA'},{'#00ff99','#ff4a60'});
v.setGroup('Review');
v.setBrightness('CD45',1.3);
v.addCircle(m.width/2,m.height/2,60,'layer','Review');
v.saveAs('matlab-copy.html');
v.show();
% After drawing in the browser
regions = v.getROIs('units','source');
v.saveAs('matlab-with-marks.html');
v.close();
```

## Attach a second client

Click **API connected** to copy the private URL, or use the owner's `v.url` in Python or `v.URL` in MATLAB. Pass it to `Viewer.attach(url)` or `mosaicViewer.attach(url)`. Keep the address private. Anyone holding it on this computer can view the story and change the live view. Only the owner handle exposes file writes. Closing an attached handle detaches that client. Closing the owner ends the local service. Close the browser tab too when finished.

Each session has one viewer tab. Wait for it to load before issuing commands. To open a browser manually call `v.show(False)` in Python or `v.show(false)` in MATLAB, then open the returned address. Use one session per image. A standalone HTML opened by double-click has no listener. Its personal settings in browser storage are separate from API sessions.

## Reference

Both APIs read the same state. Commands wait for a browser acknowledgment in live mode. Complete any drawing gesture before sending a command. Use the fields below with `v.command(group="Lymphocytes", rotation=45, flip_h=True)` or `v.command('group','Lymphocytes','rotation',45,'flip_h',true)`.

| Operation | Python | MATLAB |
|---|---|---|
| Inspect dimensions, calibration, origin, tile count and capacity | `v.metadata()` | `v.metadata()` |
| Read channel definitions, groups and waypoint records | `v.channels()`, `v.groups()`, `v.waypoints()` | Same |
| Read active group, center, orientation and channel layers | `v.state()` | Same |
| Set a channel in the active waypoint | `v.set_channel("CD45", on=True, color="#00ff00", gain=125)` | `v.setChannel('CD45','on',true,'color','#00ff00','gain',125)` |
| Copy the current view and marks to a new waypoint | `v.add_waypoint("Detail")` | `v.addWaypoint('Detail')` |
| Change waypoint, fit the view or flip vertically | `v.command(waypoint=0, fit=True, flip_v=True)` | `v.command('waypoint',0,'fit',true,'flip_v',true)` |
| Center in source coordinates | `v.zoom_to(900,1200,3,"source")` | `v.zoomTo(900,1200,3,'source')` |
| Compare or use a lens with another group | `v.command(comparison="Lymphocytes")` | `v.command('lens','Lymphocytes')` |
| Add a line | `v.add_roi("line", [[10,20],[100,200]], layer="Review")` | `v.addROI('line',[10 20;100 200],'layer','Review')` |
| Filter current-waypoint annotations | `v.get_rois(layer="Review")` | `v.getROIs('layer','Review')` |
| Explicitly patch the open HTML | `v.update_master()` | `v.updateMaster()` |

- Waypoints are zero-based in both command APIs. The MATLAB array returned by `waypoints()` uses ordinary MATLAB indexing. Zoom is image height divided by the visible width in image pixels. Rotation is clockwise in degrees. Set `comparison` or `lens` to false to turn it off.
- Gain is 0–200 percent. Brightness takes a factor from 0 to 2. Switching groups resets the active mix to that group's defaults. Channels identified by duplicate names are rejected for edits. Rendered RGB composites cannot be recolored.
- Pass an N × 2 list of x,y vertices for `point`, `line`, `polyline`, `polygon`, `box`, `ellipse` or `arrow`. Boxes and ellipses use two opposite corners. Arrow coordinates go from tail to tip. Polygon holes use an optional list of rings. Area and path metadata include name, layer, author and category. A color changes the category palette. Circles are stored as ellipses.
- All coordinates are zero-based, before viewer rotation or flips. `px` means display image pixels. `source` uses the recorded crop origin and downsample. `um` means micrometers from the displayed image origin and requires calibration. Check the scale on imported slides. Mosaic tiles are display data. Use original TIFFs for raw measurements.
- An API command changes the in-memory view. A save includes the current view and marks. When navigating manually use the viewer's **Save waypoint** before leaving a marked view. The API does not sync unsaved edits from other browser tabs, local profiles or a Library catalog.

## File behavior

Open a trusted, embedded single-image HTML. Linked folders, ZIPs and live URLs require a standalone export first. Make a backup before overwriting a master. Use copies for managed or shared stories and publish through Library to preserve its history and permissions.

- Opening reads the manifest without decoding tiles. Closing discards unsaved changes. Save As creates a new independent file and ID. The handle stays on the original. Use a fresh destination each time.
- Update master writes only the changed-length settings prefix in the existing reservation, verifies the write and rejects stale revisions. The in-place write has no crash journal. A synced folder's transfer behavior depends on the sync client.
- Both save paths preserve byte length. If the reservation is missing, upgrade a copy in Viewer. If settings do not fit, reduce annotations or export a new story in Viewer. An upgrade or repack can change file size.
- The loopback service uses a random per-session URL. It streams the repository's viewer and validated tile blocks. The transient browser controls load after the export template has been captured. No session address, API code or extra dependency travels with the distributed story.

## Reproduce the tests

Install Playwright for tests only. From a [Mosaic Data checkout](https://github.com/jrlin1001/mosaic-data) run `python tools/prepare_demo.py` to reconstruct and verify the full-resolution Exemplar-001 HTML. Back in the Viewer checkout run the following.

```sh
python -m unittest discover -s python
python -m pip install playwright
python -m playwright install chromium
python ci/viewer_api.py ../mosaic-data/demo/Exemplar-001.html ../mosaic-data/demo/Exemplar-001-4x.html
```

The smoke test edits temporary copies, compares size and hashes outside the settings reservation, controls a real browser, reads a point drawn on the canvas and reopens the saved story offline. [CI](.github/workflows/viewer-api.yml) also runs [MATLAB integration checks](ci/viewer_matlab.m).
