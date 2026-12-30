# Mosaic imaging suite

[Open the suite](https://jrlin1001.github.io/mosaic-viewer/suite/) or go straight to [Viewer](https://jrlin1001.github.io/mosaic-viewer/suite/#viewer), [Library](https://jrlin1001.github.io/mosaic-viewer/suite/#library), [Data](https://jrlin1001.github.io/mosaic-viewer/suite/#data), [Slideport](https://jrlin1001.github.io/mosaic-viewer/suite/#slideport) or [Report](https://jrlin1001.github.io/mosaic-viewer/suite/#report).

The [project history](https://jrlin1001.github.io/mosaic-viewer/suite/#about) links to selected commits, dated in UTC. The [AI-assisted development example](https://jrlin1001.github.io/mosaic-viewer/suite/#development) illustrates a change to Mosaic Data.

This directory is an independent static page on the gh-pages branch. Run `python3 -m http.server 8000` from the repository root and open [the local page](http://localhost:8000/suite/). No build or external asset service is required. The IF and H&E comparison uses pre-rendered views. The animated gate plot loads local coordinates on demand. Both are teaching examples.

## Updating the site

- Keep the tool fragments stable. Each selector links to its matching article even with scripting disabled.
- For a release, update the version in both the tool article and download list in `index.html`. Check the ZIP filename, size and linked tag. Viewer and Library use different tags in the same repository.
- [Report 2.0.0](https://github.com/jrlin1001/mosaic-report/releases/tag/v2.0.0) links directly to the Windows ZIP, the [online tutorial](https://jrlin1001.github.io/mosaic-report/) and an offline copy. Check the workflow links to the slide, ROI and cohort sections when updating the tutorial.
- Test all five tool links, screenshots, the channel comparison, Fit and Full, mobile navigation, keyboard interaction, reduced motion and the sample PDF. Keep the original Viewer tutorial, guide and Library pages intact.

## Examples and attribution

- The CyCIF, H&E and single-channel images are display exports from the same [Mosaic Viewer example](https://github.com/jrlin1001/mosaic-viewer/blob/main/exhibit.json), based on the P37_S29-CRC01 Minerva Story example. See the [image attribution and MIT license](assets/CRC01-LICENSE.txt). The site uses a dark overlay on the opening background for text contrast. The comparison dialog displays the registered views with no overlay.
- The [Viewer and Library](https://github.com/jrlin1001/mosaic-viewer/tree/main/tutorial/library), [Data](https://github.com/jrlin1001/mosaic-data/tree/main/docs/assets) and [Slideport](https://github.com/jrlin1001/slideport/tree/main/docs/assets) screenshots are from the respective tutorials.
- Generate the Report screenshot and [four-page sample PDF](assets/Mosaic-Report-Exemplar-001-ROI.pdf) with [Mosaic Report 2.0.0](https://github.com/jrlin1001/mosaic-report/tree/v2.0.0). Follow [Compare ROIs](https://jrlin1001.github.io/mosaic-report/#roi) on the original Exemplar-001 section, keep all four example regions, set CD45p as the lead measurement and save the PDF. The other two sections are copies of the same field.
- The static [Fit](assets/fit.png) and [Full](assets/full.png) plots come from the [Mosaic Data tutorial](https://github.com/jrlin1001/mosaic-data/tree/main/docs/assets). These remain available when scripting or the coordinate file is unavailable.
- Manrope is bundled under the [SIL Open Font License](assets/Manrope-LICENSE.txt).

## Reproducing the interactive plot

Use the [MCMICRO Exemplar-001 table distributed with Report 2.0.0](https://github.com/jrlin1001/mosaic-report/blob/v2.0.0/demo/Exemplar-001.csv). From the root of the gh-pages branch, run the following with Python 3.9 or later.

```sh
python3 suite/scripts/prepare-gate-demo.py /path/to/mosaic-report/demo/Exemplar-001.csv
```

The script writes only the log-transformed CD45 and FOXP3 coordinates and display parameters to `assets/exemplar-gates.json`. It checks the quadrant counts, fitted range and every cell’s gate membership after rounding. The demonstration uses fixed gates. Fit draws 10,955 of 10,991 points, Full draws all 10,991 and both retain 3,967 double positives. This illustrates a display change and does not establish biological thresholds.

See [Mosaic Data pull request 17](https://github.com/jrlin1001/mosaic-data/pull/17), the [gate calculations](https://github.com/jrlin1001/mosaic-data/blob/v1.3.1/src/gate-math.js) and the [regression test](https://github.com/jrlin1001/mosaic-data/blob/v1.3.1/tests/focus_ui.py#L37-L79).
