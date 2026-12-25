# Mosaic Library 0.1

Mosaic Library is an optional local catalog for Mosaic Viewer 2.0.0. Use one workstation and one editing session. No Mosaic account, hosted service or online connection is needed to work with local files. Standalone Mosaic HTML stories still work independently.

## Start

- **Windows x64 package** — Extract the whole ZIP to a permanent local folder. Double-click **Start Mosaic Library.cmd**. The package includes a Python runtime. Leave the console open while using the catalog.
- **Source checkout** — Use Python 3.10 or later with SQLite. From the repository root, run `python library/server.py`. On Windows the same launcher uses an installed Python if the runtime is absent. No pip packages are required for the catalog.
- **Browser** — Use a recent desktop Chrome or Edge. If the browser does not start, paste the local address printed by the launcher into your browser on the same computer. Treat the address as private. The port and address change on restart.
- **Exit** — Export unfinished stories, close the tabs and press Ctrl+C in the console. Restart the launcher to return to the same catalog.

## A two-minute tour

1. Create a project such as **Imaging pilot**. Select **Folder** to add an optional level or **Dataset** to make an image collection directly in the project.
2. Select the dataset, then **Try sample images → Load examples**. This links the bundled CRC01 exhibit and XT344 HTML to the dataset.
3. Select an image and choose **Open in Mosaic**. Try **B** on the colorectal image to compare fluorescence and H&E. The viewer opens in a separate tab. Return to Library to see its preview and channel names.
4. Use **Edit details** to change a display name, tags or notes. Search filters the selected collection. Switch to All images for a library-wide search.
5. Make a second dataset, then choose an existing image under All images and **Link to dataset**. Removing a link retains the original. The last unlink places the record under Unfiled. **Forget image** removes only the unfiled catalog record and its metadata.
6. Use **Export story** inside Mosaic to keep edits, waypoints and ROIs. Add the downloaded HTML or ZIP as another record to keep it in your library. The catalog does not autosave viewer sessions or manage revisions.

## Add your own data

Use **Add images** to choose up to 200 files, or paste full paths, one per line. On non-Windows systems the native picker needs Tk and a desktop session. Pasting paths works without Tk. The catalog indexes files in place. Re-adding the same resolved path reuses the record. Two separate copies with different paths are tracked separately.

| Source | What opens |
| --- | --- |
| Local exhibit.json or its folder path | The linked single-image Minerva/Mosaic exhibit. Keep the local tile folders together. |
| Standalone Mosaic 2.0 HTML | Embedded data is read by the bundled viewer. Imported HTML scripts are not executed. This first catalog reader accepts files up to 300 MB. Open larger stories directly. |
| Published ZIP | The existing Mosaic import screen. Confirm **Open in Mosaic**. Existing browser ZIP limits apply. |
| Grayscale single-file OME-TIFF | The existing setup dialog. Choose channels and a region if needed. Files above 512 MB require reselecting the original in the browser for direct access. Mosaic’s conversion limits still apply, including 32 MP per plane and 128 MP across selected planes. |

Adding a file records its path and size. Format compatibility is checked when opening it. Preview and display metadata are taken from the viewer after rendering, so a converted crop reflects its selected region and channels. The **Check files** shortcut flags missing or changed source paths by file size and modification time. For exhibits it checks the manifest. Mosaic reports missing tiles when displayed. **Relink file** updates all references to the record. Check the identity of the replacement first.

## Storage and backup

- Windows uses `%LOCALAPPDATA%\MosaicLibrary\catalog.sqlite`. Other systems use `~/.mosaic-library/catalog.sqlite`. To use a different local path, run `python library/server.py --catalog "/path/to/catalog.sqlite"`.
- The SQLite database holds absolute paths, thumbnails, tags, notes and memberships. Follow the permissions and data-handling rules of the workstation. Anyone who can read this database can see those details. All datasets sharing an image share its catalog notes.
- Put the active database on a local disk. Linked images may live on a mounted drive. Unavailable storage can slow refresh. Keep original files and their backups separate from the catalog.
- **Back up catalog** downloads a consistent SQLite snapshot. To restore, stop the launcher, preserve the current database, then open the snapshot with `--catalog` or copy it into the default location as `catalog.sqlite`. Reconnect any moved files. The snapshot does not include the linked originals.
- This version has no accounts, remote access, file synchronization or simultaneous editing support. Keep the launcher on the local computer. Do not share its session address.

## Developer notes

The catalog stores stable UUIDs and a versioned schema. A separate membership table keeps dataset links independent of source locations. The local HTTP layer binds to loopback and handles browser requests. A future server could replace the storage layer and introduce authenticated project access without changing the viewer export format. That migration is outside this release.

Run `python -m unittest discover -s library` for catalog tests. For desktop browser checks install Playwright and Chromium and run `python library/smoke.py`. Set `CHROMIUM` for a custom browser executable. Set `TEST_TIFF=1` with NumPy and tifffile installed for the synthetic TIFF check.

To assemble the Windows package, obtain the [Python 3.14.3 embeddable x64 ZIP](https://www.python.org/ftp/python/3.14.3/python-3.14.3-embed-amd64.zip) and run `python library/bundle.py python-3.14.3-embed-amd64.zip Mosaic-Library-0.1-Win64.zip` from the repository. The builder verifies the pinned SHA-256 and includes the Python license. Build only from an unmodified checkout with the public examples.

The preview thumbnails use the public CRC01 and XT344 images included with Mosaic. See [CRC01 credits](../NOTICE.txt) and [XT344 source and attribution](../examples/XT344.md).
