Mosaic Viewer 2.7.0 lets you work with a standalone multiplex image story from Python or MATLAB. Edit settings in a script, control a local browser, and bring hand-drawn regions back to your analysis.

## Get started

- **[Mosaic-Viewer-2.7.0.zip](https://github.com/jrlin1001/mosaic-viewer/releases/download/v2.7.0/Mosaic-Viewer-2.7.0.zip)** includes the viewer, example images, APIs, scripts and tutorials. Extract the whole folder. Open `index.html` to view the sample or `tutorial/api/index.html` for the scripting exercise.
- **[Mosaic-XT344-v2.7.0.html](https://github.com/jrlin1001/mosaic-viewer/releases/download/v2.7.0/Mosaic-XT344-v2.7.0.html)** opens offline in a browser. This 1,901 × 1,902 preview includes 15 channels and eight waypoints. No Python or MATLAB installation is needed for viewing.

[Python walkthrough](https://jrlin1001.github.io/mosaic-viewer/api/#python) · [MATLAB walkthrough](https://jrlin1001.github.io/mosaic-viewer/api/#matlab) · [API reference](https://github.com/jrlin1001/mosaic-viewer/blob/v2.7.0/API.md) · [XT344 attribution](https://github.com/jrlin1001/mosaic-viewer/blob/v2.7.0/examples/XT344.md)

## Run the examples

Use Python 3.10 or newer. MATLAB uses its built-in Python interface with a compatible Python installation. Start from the extracted folder.

- Python users can run `python python/demo.py`.
- MATLAB users can run `addpath('matlab'); demoViewer`.
- Use **API connected** to copy the private session URL for a second local client. Keep the owner session open and the URL private.

Both APIs support channel groups, rendering, zoom and orientation, waypoint creation and ROI exchange. Live controls stay outside distributed stories. Save As creates a separate file. Update master writes only the reserved settings area and refuses stale or oversized edits. Back up the original before overwriting. For older stories without a reservation, use **Open → Upgrade Mosaic HTML** on a copy first.

Verified with the XT344 preview and full-resolution MCMICRO Exemplar-001 using Python, MATLAB R2025b and Chromium. API saves kept the original HTML sizes. Use original acquisition data for quantitative measurements.
