# Mosaic imaging suite

[Open the suite](https://jrlin1001.github.io/mosaic-viewer/suite/) or go straight to [Viewer](https://jrlin1001.github.io/mosaic-viewer/suite/#viewer), [Library](https://jrlin1001.github.io/mosaic-viewer/suite/#library), [Data](https://jrlin1001.github.io/mosaic-viewer/suite/#data), [Slideport](https://jrlin1001.github.io/mosaic-viewer/suite/#slideport) or [Report](https://jrlin1001.github.io/mosaic-viewer/suite/#report).

The [project history](https://jrlin1001.github.io/mosaic-viewer/suite/#about) links to selected commits, dated in UTC. The [AI-assisted development example](https://jrlin1001.github.io/mosaic-viewer/suite/#development) illustrates a change to Mosaic Data.

This directory is an independent static page on the gh-pages branch. Run `python3 -m http.server 8000` from the repository root and open [the local page](http://localhost:8000/suite/). No build or external asset service is required. The IF and H&E comparison uses pre-rendered views. The animated gate plot loads local coordinates on demand. Both are teaching examples.

## Updating the site

- Keep the tool fragments stable. Each selector links to its matching article even with scripting disabled.
- For a release, update the version in both the tool article and download list in `index.html`. Check the ZIP filename, size and linked tag. Viewer and Library use different tags in the same repository.
- [Slideport 1.5](https://github.com/jrlin1001/slideport/releases/tag/v1.5) links to the Windows ZIP, collaborator quick start and [batch tutorial](https://jrlin1001.github.io/slideport/#batch). Check the [source selector screenshot](https://github.com/jrlin1001/slideport/blob/v1.5/docs/assets/start15.jpg) and both workflow entry points when updating Slideport.
- [Data 1.8.1](https://github.com/jrlin1001/mosaic-data/releases/tag/v1.8.1) includes the [Image QC tutorial](https://jrlin1001.github.io/mosaic-data/#image-qc). Confirm the sample PDF and standalone HTML, the demo ZIP and the application ZIP when updating.
- [Report 2.5.0](https://github.com/jrlin1001/mosaic-report/releases/tag/v2.5.0) links to the Windows ZIP, [template exercise](https://jrlin1001.github.io/mosaic-report/#templates), offline tutorial and simulated Standard dataset. Mini comes with the application.
- The tool cards read their version from the corresponding article. Keep the article and download URLs in sync. Check that switching between the two Data and Report previews keeps each caption with its screenshot.
- Test all five tool links, screenshots, the channel comparison, Fit and Full, mobile navigation, keyboard interaction, reduced motion and the sample PDF. Keep the original Viewer tutorial, guide and Library pages intact.

## Examples and attribution

- The CyCIF, H&E and single-channel images are display exports from the same [Mosaic Viewer example](https://github.com/jrlin1001/mosaic-viewer/blob/main/exhibit.json), based on the P37_S29-CRC01 Minerva Story example. See the [image attribution and MIT license](assets/CRC01-LICENSE.txt). The site uses a dark overlay on the opening background for text contrast. The comparison dialog displays the registered views with no overlay.
- The [Viewer and Library](https://github.com/jrlin1001/mosaic-viewer/tree/main/tutorial/library), [Data](https://github.com/jrlin1001/mosaic-data/tree/main/docs/assets) and [Slideport](https://github.com/jrlin1001/slideport/tree/main/docs/assets) screenshots are from the respective tutorials.
- The Data previews use the original [Image QC heatmap](https://github.com/jrlin1001/mosaic-data/blob/v1.8.1/docs/assets/image-qc.jpg) and [UMAP selection](https://github.com/jrlin1001/mosaic-data/blob/v1.8.1/docs/assets/ecad-umap.jpg). The QC example uses display intensities. The CD45 gate uses intensities from the measurement table.
- The [five-page sample report](assets/Mosaic-Report-Exemplar-001-ROI.pdf), [coded tables](assets/Mosaic-Report-Exemplar-001-ROI-tables.zip) and the two Report screenshots come from [Mosaic Report 2.5.0](https://github.com/jrlin1001/mosaic-report/tree/v2.5.0). In [Compare ROIs](https://jrlin1001.github.io/mosaic-report/#roi), use the original Exemplar-001 section F01 and all four regions. The other two sections are copies of the same field. Set CD45p as the lead measurement, choose **ROI comparison** and **Scientific report**, and generate the report. No cell QC flags are supplied in this demo. All 10,991 cells enter the analysis.
- Save the PDF and its coded tables from the same run. The first finding on page 1 corresponds to the first data row of `roi_contrasts.csv`. CD45 positivity is 75.37% in ROI 1 and 3.17% in ROI 2. Page 2 summarizes all four regions. Use **Edit outline & findings** for the second screenshot. Regenerate the workflow thumbnail after changing the sample PDF.
- The static [Fit](assets/fit.png) and [Full](assets/full.png) plots come from the [Mosaic Data tutorial](https://github.com/jrlin1001/mosaic-data/tree/main/docs/assets). These remain available when scripting or the coordinate file is unavailable.
- Manrope is bundled under the [SIL Open Font License](assets/Manrope-LICENSE.txt).

## Reproducing the interactive plot

Use the [MCMICRO Exemplar-001 table distributed with Report 2.5.0](https://github.com/jrlin1001/mosaic-report/blob/v2.5.0/demo/Exemplar-001.csv). From the root of the gh-pages branch, run the following with Python 3.9 or later.

```sh
python3 suite/scripts/prepare-gate-demo.py /path/to/mosaic-report/demo/Exemplar-001.csv
```

The script writes only the log-transformed CD45 and FOXP3 coordinates and display parameters to `assets/exemplar-gates.json`. It checks the quadrant counts, fitted range and every cell’s gate membership after rounding. The demonstration uses fixed gates. Fit draws 10,955 of 10,991 points, Full draws all 10,991 and both retain 3,967 double positives. This illustrates a display change and does not establish biological thresholds.

See [Mosaic Data pull request 17](https://github.com/jrlin1001/mosaic-data/pull/17), the [gate calculations](https://github.com/jrlin1001/mosaic-data/blob/v1.3.1/src/gate-math.js) and the [regression test](https://github.com/jrlin1001/mosaic-data/blob/v1.3.1/tests/focus_ui.py#L37-L79).

## From OMERO or a local folder to a shared report

Start the 40-second illustration with an [OMERO link](https://jrlin1001.github.io/mosaic-viewer/suite/#workflow) or a [local folder](https://jrlin1001.github.io/mosaic-viewer/suite/#workflow-batch). The folder example uses the filenames from the Slideport tutorial. The tissue images and measurements come from the separate public Exemplar-001 example. The page uses bundled teaching assets. It never reads a visitor’s files or connects to OMERO or Dropbox.

1. The imaging core uses [Slideport](https://jrlin1001.github.io/slideport/) to export a Mosaic HTML story from an authorized OMERO link. Alternatively, the core converts a folder of local images and picks one story to share. Batch conversion preserves subfolders and skips existing outputs. Use a new destination to regenerate stories after changing the source images.
2. The core publishes it in [Mosaic Library](https://jrlin1001.github.io/mosaic-viewer/library/#publisher). The partner opens the shared Dropbox folder with Mosaic Collaborator.
3. In [Mosaic Viewer](https://jrlin1001.github.io/mosaic-viewer/guide/), the partner saves the ROI outlines in a waypoint and exports a new copy of the story.
4. Check staining in [Image QC](https://jrlin1001.github.io/mosaic-data/#image-qc). [Cell review](https://jrlin1001.github.io/mosaic-data/#roi) also needs the matching mask and cell table. Export All cells and ROI membership together for the section.
5. Use [Import Mosaic Data](https://jrlin1001.github.io/mosaic-report/#import) in Report to load both CSVs. Select ROI comparison, check the draft findings against the tables and send both the PDF and the tables back to the core. The linked sample files use the bundled Exemplar-001 demo.

The player runs once when in view and pauses offscreen. Use the package buttons, arrow keys or timeline to revisit a step. Reduced motion disables autoplay and uses still illustrations. A complete ordered list is available when scripts or assets are unavailable.

### Rebuilding the illustrations

Use the [Mosaic Data v1.8.1 demo](https://github.com/jrlin1001/mosaic-data/tree/v1.8.1/demo) and [Mosaic Report v2.5.0 demo](https://github.com/jrlin1001/mosaic-report/tree/v2.5.0/demo). From the gh-pages root, run the following with Node.js and Poppler.

```sh
node suite/scripts/prepare-workflow.mjs /path/to/mosaic-data/demo/Exemplar-001-4x.html /path/to/mosaic-report/demo
pdftoppm -f 1 -l 1 -scale-to 640 -jpeg -jpegopt quality=92 -singlefile suite/assets/Mosaic-Report-Exemplar-001-ROI.pdf suite/assets/workflow/page
```

The script extracts three unmodified display tiles from the story. The player uses the Tissue group colors for DNA, ECAD and CD45. See [the original image, authors and processing method](https://github.com/jrlin1001/mosaic-data/tree/v1.8.1/demo#sources-and-method) and [Schapiro et al., Nature Methods](https://doi.org/10.1038/s41592-021-01308-y).

The script computes regional counts in source pixels with a 0.5-pixel shift to pixel centers before display rounding. The 99 cells in more than one region enter each applicable region. Their union counts them once. Raw CD45 intensity of at least 1,500 is the demonstration gate. It selects 2,198 of 10,991 cells. The four fractions are 306/406, 7/221, 212/451 and 228/513. The figure shows results for this example field only.
