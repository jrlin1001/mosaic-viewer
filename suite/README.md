# Mosaic imaging suite

[Open the suite](https://jrlin1001.github.io/mosaic-viewer/suite/) or go straight to [Viewer](https://jrlin1001.github.io/mosaic-viewer/suite/#viewer), [Library](https://jrlin1001.github.io/mosaic-viewer/suite/#library), [Data](https://jrlin1001.github.io/mosaic-viewer/suite/#data), [Slideport](https://jrlin1001.github.io/mosaic-viewer/suite/#slideport) or [Report](https://jrlin1001.github.io/mosaic-viewer/suite/#report).

This directory is an independent static page on the gh-pages branch. Run `python -m http.server 8000` from the repository root and open [the local page](http://localhost:8000/suite/). No build or external asset service is required. The comparisons use pre-rendered views for teaching. Use the original data for analysis.

## Updating the site

- Keep the tool fragments stable. Each selector links to its matching article even with scripting disabled.
- For a release, update the version in both the tool article and download list in `index.html`. Check the ZIP filename, size and linked tag. Viewer and Library use different tags in the same repository.
- Report 1.2.0 links to a Windows Actions build and the build history because artifacts can expire. Switch to a tagged download when the reporting features have a regular release. The legacy 0.1.0 download provides an earlier application.
- Test the comparison slider, each channel, mobile menus, keyboard navigation, article links, screenshots and sample PDF. Check that the original Viewer tutorial, guide and Library pages still open.

## Examples and attribution

- The CyCIF, H&E and single-channel images are display exports from the same [Mosaic Viewer example](https://github.com/jrlin1001/mosaic-viewer/blob/main/exhibit.json), based on the P37_S29-CRC01 Minerva Story example. See the [image attribution and MIT license](assets/CRC01-LICENSE.txt). The site uses a dark overlay on the opening background for text contrast. The comparison dialog displays the registered views with no overlay.
- The [Viewer and Library](https://github.com/jrlin1001/mosaic-viewer/tree/main/tutorial/library), [Data](https://github.com/jrlin1001/mosaic-data/tree/main/docs/assets) and [Slideport](https://github.com/jrlin1001/slideport/tree/main/docs/assets) screenshots are from the respective tutorials.
- The Report screenshot and [sample PDF](assets/Mosaic-Report-simulated-study.pdf) were generated with [Mosaic Report 1.2.0](https://github.com/jrlin1001/mosaic-report/tree/6ad2db021a059f7ff6f06a69a9470f6e1c98ba4a). Choose **Try raw example**, **Compare patients**, then **Generate report**. The study is simulated.
- Manrope is bundled under the [SIL Open Font License](assets/Manrope-LICENSE.txt).
