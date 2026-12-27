# Mosaic Library 1.2.0

Mosaic Library is an optional local catalog for Mosaic Viewer 2.6.0. Use one editing session per local catalog. No Mosaic account, hosted service or online connection is needed to work with local files. Standalone Mosaic HTML stories still work independently.

**[Share stories with Dropbox](https://jrlin1001.github.io/mosaic-viewer/library/)** in Mosaic Library 1.2.0. Follow the illustrated [publisher](https://jrlin1001.github.io/mosaic-viewer/library/#publisher) or [collaborator](https://jrlin1001.github.io/mosaic-viewer/library/#collaborator) walkthrough using the included XT344 example.

## Start

- **Windows x64 package** — Extract the whole ZIP to a permanent local folder. Double-click **Start Mosaic Library.cmd**. The package includes a Python runtime. Leave the console open while using the catalog.
- **Source checkout** — Use Python 3.10 or later with SQLite. From the repository root, run `python library/server.py`. On Windows the same launcher uses an installed Python if the runtime is absent. No pip packages are required for the catalog.
- **Browser** — Use a recent desktop Chrome or Edge. If the browser does not start, paste the local address printed by the launcher into your browser on the same computer. Treat the address as private. The port and address change on restart.
- **Exit** — Export unfinished stories, close the tabs and press Ctrl+C in the console. Restart the launcher to return to the same catalog.

## Upgrade from 0.1 through 1.1.0

Use **Back up catalog** and close the old launcher before starting 1.2.0. Extract the new package into a separate folder. The launcher reuses your catalog and adds a recovery journal for interrupted saves. No reimport is needed. If you used a custom `--catalog` path, use it again. Existing sample links still point to the old installation. Keep those samples or use **Relink file** to point to the matching files in the new folder.

## Slideport and OMERO

1. In [Slideport 1.3](https://github.com/jrlin1001/slideport/releases/tag/v1.3), choose the PathViewer group set and include annotations. Review the imported and skipped shapes before saving the HTML. Library works with this local export. It does not write back to OMERO.
2. Use **Add images** to link the HTML. Select a waypoint or choose a channel group. The viewer respects individually hidden markers. A completely dark group can be intentional. Click **All markers off · Show group** to turn those markers on in the current view.
3. Open **ROIs** and expand an imported shape to inspect the OMERO ROI and shape IDs or edit its label and description. Imported regions, labels, points, lines and polylines retain their source information in the HTML. A legacy Slideport vector becomes a native path when loaded. Review the import counts for unsupported or unavailable annotations.
4. Press **Ctrl+S** to keep personal edits in the local catalog. **Update master** changes only the selected settings in a compatible HTML file. A contributor needs master editing enabled. Use **Save as** for a new copy with the updated offline viewer. A partial save leaves the original viewer code and tile bytes in place.
5. Upgrade all editors before sharing changes. Check **Master** against **Local** before publishing older personal edits. If an earlier version removed metadata, restore an intact backup or export again from Slideport. The missing IDs cannot be inferred from geometry.

When transferring group membership, saved visibility follows matched marker names. Colors and gains alone leave visibility unchanged. Each destination retains its own OMERO channel numbers and display windows. The JPEG tiles already contain the source display mapping. Changing brightness does not recover raw intensities.

## Batch OME-TIFF

1. In the regular Library, open a local dataset and click **Batch OME-TIFF**. **Choose folder** scans subfolders for names ending in .ome.tif or .ome.tiff. **Choose files** also accepts OME data with plain .tif or .tiff extensions. To use previously linked images, select available TIFF records before opening the dialog and click **Use selected**. For linked files over 512 MB, choose files directly to allow windowed reads.
2. Choose one destination dataset or **Unfiled**. The **Settings → Downloaded stories** folder holds the output files. Check the path before starting. A published dataset can automatically share new HTML stories. Use an unpublished dataset and a local output folder for private work.
3. Keep **Standalone HTML** for a portable file and Library editing. Use **Tiled ZIP** for an archive with an index and tiles. Enter case-sensitive comma-separated markers in the desired order or leave blank for all channels. Missing markers fail that file. Every panel gets one fit-to-image waypoint, with four channels by default. The default uses the 1st and 99.9th percentiles of each image. For comparable displays across slides, follow the contrast steps below.
4. **Auto** keeps the full pixel dimensions when possible. Otherwise Mosaic averages square blocks, doubling the reduction factor until each output plane fits 32 megapixels and the selected channels fit 128 megapixels together. **Full only** reports oversized inputs and skips them. Other Auto choices cap the maximum resolution. Mosaic adjusts the calibrated pixel size and retains the reduction factor for ROI exchange.
5. Click **Generate stories**. Keep the tab and launcher open. Files run sequentially. The report shows dimensions, reduction, skipped files and per-file errors. Identical generated outputs with the same name are reused. **Stop batch** leaves completed stories intact. A save already in progress can finish. Source files stay unchanged.

### Compare slides with shared display ranges

- In **Batch OME-TIFF**, set **Contrast pixels → Tissue only**. Leave the reference blank to detect the first DAPI, Hoechst or DNA channel or enter its exact OME name. The reference can be omitted from the output markers. Choose **All pixels** if no appropriate reference exists.
- Set **Rendering ranges → Shared by marker** and click **Preview histogram**. This first pass scans the files sequentially without saving stories. It pools pixel counts for each exact, case-sensitive marker name. Slides with more included pixels contribute more. Each slide is measured at its output resolution, after optional downsampling. Use similar acquisition conditions and matching resolution for comparison.
- Review the exclusion report. Missing requested markers, ambiguous names, a failed tissue estimate and incompatible bit depths exclude that file. The first eligible occurrence of each marker establishes its bit depth. When the marker list is blank, different panels are allowed. Only slides containing a marker contribute to its histogram.
- Check the preview image, mask and percentages outside the display limits. Adjust **Min**, **Max** and **Gamma** by marker. Click **Generate stories** for the second pass. Without a preview, generation automatically runs both passes. Expand **Display ranges** in the report to check each output.
- With **Per image**, preview uses the first eligible file. Explicit manual settings apply to matching markers throughout the batch. Other markers keep per-image auto contrast. Changing files, reference, markers, percentiles, resolution or rendering mode resets edits.
- Preview and pooling support up to 256 distinct markers. Only display ranges are shared. The original files are unchanged. See [how tissue estimation and gamma work](../docs/Import.md#tissue-aware-contrast-and-histograms).

The browser reads the first image series of a single-file OME-TIFF with a single Z and time point, 8- or 16-bit unsigned grayscale channels and top-left orientation. Supported encodings include uncompressed, LZW, Deflate and PackBits. Only matching, square X and Y spacing produces a calibrated scale. Very large source strips may require retiling. Retain original TIFFs for quantitative work. Even full-size stories use contrast-scaled JPEG tiles. The Library accepts HTML up to 300 MB.

Open a result and try **Map** (M) and **Layers**. Use **Local** for personal work and **Update master → Annotations** when ready to replace the shared annotation set. [Layer and author metadata](../docs/ROIs.md#annotation-layers) travel with saved marks. Visibility filters are temporary.

Run `python library/contrast_smoke.py` with Pillow installed for tissue, histogram and cohort checks. Run `python library/ome_smoke.py` with Playwright, Chromium, NumPy and tifffile installed to test folder processing, saved stories, XT344 navigation and annotation exchange.

## Local and master settings

Read the [collaboration guide](../docs/Collaboration.md) before enabling editing. Keep **Local** selected for automatic personal saves in SQLite or use **Ctrl+S**. **Master** is a temporary preview. **Compare** shows aligned views and **Mix** previews a different source for each category.

Choose **Update master** or **Ctrl+Shift+S**, enter your display name and select categories. Review the latest master before overwriting. An annotation update replaces the annotation set. **Options** can reset your personal version or load a previous master backup locally. Use **Save as** for a separate copy.

Select older HTML files and choose **Rendering → Upgrade HTML…** before enabling shared editing. Library checks the settings layout, verifies image blocks and makes a full backup on upgrade. See [partial saves](../docs/Partial-Save.md).

### Verification

The [Windows compatibility workflow](../.github/workflows/library-windows.yml) builds both ZIPs, verifies the Slideport 1.3 download and checks the actual launchers in Chrome using public HMS images 1604831 and 1917571 at 1/64 resolution. It uses separate temporary catalogs and a local folder to simulate a synced share. Public server access is required for this integration test. No images or catalog files are uploaded.

Run `python -m unittest discover -s library` for the local and shared storage checks. With Playwright and Chromium installed, run `python library/profile_smoke.py` for two users, selective updates and conflicts. Run `python library/partial_smoke.py` for browser and Library saves. The tests use disposable folders.

## Batch rendering

Mosaic Library 1.2.0 can transfer rendering settings from one standalone Mosaic HTML story to 1–1,000 selected records. The resulting HTML contains the settings and works offline without the catalog. Use the regular Library edition in **My library**. The collaborator edition and shared view are read-only for these operations.

### Copy and apply

1. Right-click a reference story and choose **Copy rendering settings** to copy its saved groups. To include unsaved adjustments, open a local HTML story in Mosaic, adjust the channels and choose **Copy to Library** below the channel list. Save newly created or renamed groups first. The source selection lasts for this launcher session.
2. Select destinations with Ctrl or Command, Shift, checkboxes, or **Select all** in a filtered dataset. Choose **Apply rendering…**. The source is excluded even if selected. A catalog record linked to several datasets is updated once and affects every link.
3. Select one named group or all groups. Choose the settings to transfer. **Use current visibility and mix** turns visible markers from the viewer into the selected group's members. For a saved story, **Use opening waypoint mix** uses its initial view. Other groups use their saved definitions. The sliders adjust display brightness only.
4. Choose a group policy. **Merge** updates same-name groups and adds missing groups. **Append** only adds new names. **Replace** requires a complete match and stops if an existing waypoint, lens, comparison or default would reference a missing group. Clearing **Group membership and order** limits the transfer to existing matching groups.
5. Saved waypoint mixes override the group defaults. Enable **Update matching waypoint mixes** to change those overrides in matching groups, including the second comparison pane. **Copy lens or comparison to opening view** is available when the source has one. It applies to the destination opening waypoint. Positions, zoom, rotation, captions, ROIs and sample metadata stay with the destination.
6. Choose **Update original HTML with backup** or **Create local copies in the same datasets**. Start with copies when evaluating a new panel. Copies appear as separate records under the same dataset links with the original tags and notes. Their files are stored under `Rendered stories` beside the settings file. Published projects will share them.
7. Choose **Preview compatibility**. Review paths, matched groups, marker aliases and saved mixes. Choose replacements for missing markers only when biologically appropriate, then **Recheck matches**. Partial matches start unchecked. Selecting a partial match applies only matched markers and can drop unmatched members of a same-name group. Groups with no matches are skipped. Confirm the checked rows and apply.
8. Keep the launcher running. **Stop after this file** preserves completed work. The report lists each success and error. Download it before starting another batch. The report includes local paths. **Rendering** reopens progress or the last report. Leave the browser tab open to rebuild thumbnails, or open updated records later. Reopen any viewer tabs that were already displaying a destination.

### Matching, validation and recovery

- Matching uses exact marker names first, then a unique match ignoring case and simple separators such as the hyphen in Pan-CK. Conflicting names, different RGB types, and missing markers are never silently substituted. Repeated Minerva references to the same marker and image plane count once. Data from a different antibody clone or staining batch may need separate review.
- Only trusted, standalone Mosaic HTML stories up to 300 MB with named channel groups and embedded image blocks are eligible. Convert other formats first. Source and destination are rechecked before saving. Preview reads the display metadata. Viewer 2.2 destinations use partial saves. For older HTML without a reserved area the batch still uses a verified full rewrite. Upgrade the selection first to avoid that rewrite. The viewer version and encoded pixels are preserved. A batch commits one file at a time.
- For upgrades and legacy full rewrites, allow room for a full backup per successful file plus a temporary copy of the largest destination. Select **Rendering → Restore a rendering backup…** to restore a record's most recent backup. Restoration makes a new backup of the current version. Externally edited or relinked files are protected. Older backups remain in `Rendering backups` beside the launcher settings (normally `%LOCALAPPDATA%\MosaicLibrary`). A .settings backup contains the previous settings only. For a full backup, the companion JSON records the original path and SHA-256. For manual recovery copy the matching `.bak` to a fresh `.html` file, inspect it, then use **Relink file**. Resetting the catalog clears its history but leaves backup files intact.
- The publisher updates the shared manifest after the batch. Failed publication leaves successful local updates in place. Resolve the reported error and use **Sync now**. Mosaic protects the configured Dropbox folder and managed assets from direct overwrites. For a relinked shared asset use local copies, inspect the new record and remove the previous dataset link only if appropriate.
- **Rendering → Review obsolete shared files…** is optional. Only previously published, retired files tracked since v0.7 are eligible. Current references, files linked by the publisher's catalog and unrelated files are protected. Wait for all collaborators to sync and check for direct links before confirming. Cleanup moves the selected set out of Dropbox and keeps recovery copies under `Retired assets` beside the local settings. It does not reclaim space on that local drive. Older offline revisions may need to resync.

## Shared Library Mode

One publisher shares selected projects. Collaborators automatically see the hierarchy and stories in a separate **Shared library** view with read-only publishing by default. **My library** stays private on each computer. Only Dropbox desktop needs to be signed in. A single active catalog follows or publishes one folder at a time.

### Publisher setup

1. Back up the catalog, close the previous launcher and start Mosaic Library 1.2.0 locally. Keep **Settings → Catalog folder** and **Downloaded stories** outside Dropbox.
2. Create or open a project, add folders and datasets, then link standalone Mosaic HTML stories to the datasets. For example, create **CRC → Orion** and add two HTML stories to the Orion dataset.
3. Create a dedicated Dropbox folder, such as `D:\Dropbox\Mosaic_folder\CRC-Team`. Choose **Shared library → Browse**, select that folder, enable **Enable publishing from Mosaic on this computer** and choose **Save folder**. If Dropbox is already connected, verify the destination and use **Enable publishing in Dropbox…** or **Dropbox → Change folder or permissions** as needed.
4. Select the projects to share. Optionally enable **Allow contributors to update master settings**. Use Library 1.2.0 on each computer for layer support. Open shared masters from Shared library, including on the publisher computer. Check the counts and decide whether to include tags or notes. Notes may contain saved source URLs. Confirm sharing of current and future stories, then choose **Start publishing**.
5. Check the shared view and wait for Dropbox to finish syncing. Grant trusted contributors edit access for collaborative projects and readers view-only access. Send them the collaborator ZIP separately. The entire folder is visible to its members.
6. Return to **My library** to add stories or change records. Selected projects include new subfolders and datasets automatically. **Select all current projects** applies only to today's selection. Add new projects through **Shared library → Manage sync → Update sharing**.

### Collaborator setup

1. Accept the Dropbox invitation. Use Dropbox desktop to make the whole shared folder available offline.
2. Extract the collaborator ZIP outside Dropbox and launch **Start Mosaic Library.cmd**. From source, use `python library/server.py --collaborator`. This edition disables publication and uses its own local catalog under `%LOCALAPPDATA%\MosaicCollaborator` on Windows or `~/.mosaic-collaborator` elsewhere. The regular edition can also follow with publishing disabled.
3. Select **Shared library → Browse** and choose the folder containing `mosaic-shared.json`. Choose **Save folder → Follow library**. No manual import is needed. Double-click a story to open it. Use Local for private changes and Update master for approved edits when enabled.
4. Keep the launcher running. Mosaic checks the local Dropbox folder at startup and about every 30 seconds. **Sync now** checks immediately. Dropbox transfer time is additional. Once files are local you can browse offline. Reopen the launcher to resume updates.

### What belongs in Dropbox

| Location | Contents |
| --- | --- |
| Shared folder | One `mosaic-shared.json` manifest, editable masters under `Stories` when enabled, and the managed `Mosaic.assets` directory of HTML stories and available JPEG previews. The directory is created when there are files to share. Keep both together. |
| Each computer | Application, `catalog.sqlite`, settings, downloads, backups, private notes and original source files. Never share a running catalog or its session URL. |

- The manifest preserves project, folder and dataset IDs, names, parent links, empty collections, story titles, image details and all selected dataset memberships. Tags and notes are off by default. The complete HTML story can itself include annotations and sensitive information. Review it before sharing.
- Only standalone Mosaic HTML files up to 300 MB per story are eligible. Unfiled records and other projects stay local. ZIP, OME-TIFF, linked exhibits and larger files are skipped. Export a standalone HTML story first. Missing, changed or invalid eligible sources pause publication until resolved. Use **Check files** to relink them.
- Removing a link or deselecting a project changes the next shared view. **Stop sync**, changing Dropbox folders or publishing permissions, and resetting Library stop automatic updates on this computer. None removes previously copied files. Use Dropbox to manage access. For a different audience, use a fresh folder.
- Existing dated snapshots remain independent. To switch, publish the original local projects to a fresh destination. **Import from folder** ignores the managed assets directory during ordinary scans.

### Sync and recovery

For editable masters, integrity checks cover the viewer and image data outside the reserved settings area. The local `shared_library` SQLite table holds the publisher identity, sync preferences and last complete manifest, separate from personal records. Content-addressed files are reused across links. Mosaic checks SHA-256 digests and publishes the manifest after copying assets. An unchanged library keeps its existing revision. A follower adopts a revision only when all referenced files are present and verified.

If the manifest arrives first, leave Dropbox running. **Manage sync** shows errors. The last complete view remains available while its files are present. If no manifest is found at setup, check the folder and retry **Follow library** after Dropbox finishes. For a conflict, stop competing launchers and resolve the Dropbox copies with the original publisher. Never run two copies of a publisher catalog or restore its backup on a second active computer. This is one-way synchronization. Folder permissions and a trusted publisher are essential.

## Reset Library

Go to **Settings → Reset Library**. Review the number of records and the active catalog location. Select one option, type `RESET` and press the button named for that option. Canceling leaves the library unchanged.

| Option | Local catalog | Storage and Dropbox |
| --- | --- | --- |
| **Clear catalog** | Clears records, folders, datasets, links, tags, notes and thumbnails | Keeps current folders and Dropbox connection |
| **Reset settings** | Preserves all catalog contents | Restores default folders, disconnects Dropbox and disables publishing |
| **Factory reset** | Clears the entire active catalog | Restores default folders, disconnects Dropbox and disables publishing |

None of these operations deletes original data, downloaded stories, annotations embedded in stories or published copies. **Clear catalog** keeps Dropbox connected, so files may appear as unlinked. Scan and import them again to rebuild the catalog. Finish any transfers, publications or folder imports first. Use only one launcher per catalog.

If a catalog was moved, **Reset settings** copies the current records into the default folder. **Factory reset** starts an empty catalog there. Earlier database files are left intact. If the default filename is taken, Mosaic uses a unique filename. An explicit `--catalog` always keeps its chosen path.

### Recover a reset

Before applying any reset, Mosaic creates a timestamped backup beside the settings file in `Backups`. The normal Windows location is `%LOCALAPPDATA%\MosaicLibrary\Backups`. If backup or database verification fails, the reset stops. Keep backups private. They can include paths, thumbnails, notes and previously enabled publishing preferences. Back up image files separately.

The completion dialog shows the backup directory. To restore, shut down the launcher and preserve the current catalog and preferences. Follow **RESTORE.txt** in the selected backup. Copy both **catalog.sqlite** and **settings.json** to the exact original paths named there, including the original filenames. Restart with the same launcher options. **Undo** cannot reverse a reset.

## Share stories with Dropbox

Mosaic uses the local folder synced by Dropbox desktop. It needs no Dropbox credentials or cloud server. Each workstation keeps its own SQLite catalog. The Dropbox desktop app handles transfers and the folder owner manages access.

### Manual import and one-time snapshots

For automatic updates, use [Shared Library Mode](#shared-library-mode). The following steps describe manual imports and dated copies.

1. Choose a dedicated, approved team subfolder in Dropbox desktop, for example `TIP/Mosaic/Kidney`. Make the stories available offline. Keep the launcher, settings, active catalog and private downloads on local storage outside the share.
2. In Mosaic, choose **Dropbox → Browse**, select the local folder and choose **Save folder**. Leave publishing disabled for read-only access. This does not change anyone's Dropbox permissions.
3. The sidebar checks file names on startup and once a minute while the tab is visible with no dialog open. **Unlinked** counts HTML paths outside your catalog, including possible duplicates and unrelated HTML. Open **Dropbox** to recheck. **Ready** describes the local listing only. Check sync completion in Dropbox desktop.
4. Choose **Import from folder → Scan folder**. Check destinations, skipped copies and errors before selecting **Import**. Scanning can download online-only files. The normal [folder rules](#how-folders-become-datasets) apply. New records from a published snapshot use its titles and any shared tags or notes. A file linked to multiple datasets can appear as identical copies. Clear **Skip identical copies at other paths** if you want each copy.
5. Rescan to add new stories. Existing local edits stay intact. Moving or removing files in Dropbox can break local links. Use **Check files → Relink file** to review changes. **Change folder or permissions → Disconnect folder** stops discovery and leaves existing links and files in place.

### Publish a collection

1. Check who can access the destination folder. Only publish trusted, approved standalone Mosaic HTML files up to 300 MB each. Mosaic copies whole files, including any scripts, embedded annotations and identifying details. It does not redact content. Other formats, changed sources and missing files are listed as skipped. Export a standalone HTML story from the viewer first if needed.
2. Select **Dropbox → Change folder or permissions**, enable publishing and choose **Save folder**. Open **Dropbox**, choose a project, folder or dataset and select **Review publication**. Check the file list and total copy size. Include tags and notes only if appropriate. Notes can include Minerva source URLs.
3. Choose **Publish copies**. Each publication creates a new dated folder with one copy per dataset link, a searchable read-only `index.html`, available thumbnail images and a portable `mosaic-library.json` manifest. The manifest uses relative paths. The active database and local catalog paths are excluded. Shared folder members may see files while the snapshot is being built.
4. Wait for Dropbox to finish syncing. Recipients sync or download the **entire snapshot folder**, extract it if zipped and open `index.html` locally in Chrome or Edge. Search and open stories offline. They can also import this folder in Mosaic Library. Only open HTML from trusted publishers.

**Windows publishing since 0.5.2.** Previous versions could hit WinError 32 while renaming an entire synced folder. Windows now reserves the final name before copying stories, checks each copy and writes `index.html` last. Mosaic retries temporary Windows file locks. Wait for the completion message and Dropbox sync before opening or distributing the result. The `.mosaic-incomplete` marker tells this version to skip unfinished snapshots during folder scans. It does not control visibility in Dropbox.

If a previous version failed during rename, close that launcher, start this version and publish the same collection again. Use your existing local catalog. If you still see a file lock, close open previews, wait for sync and retry. If Mosaic specifically says **All files were written** but the marker is locked, wait for sync and remove only the named marker from that completed snapshot. Leave incomplete folders alone while publication is running.

**Troubleshooting.** If the folder is unavailable, reconnect Dropbox desktop or change the folder in Mosaic. For a read-only share, keep **Settings → Downloaded stories** outside it. When publishing is enabled and this setting points inside the share, new URL downloads there are also shared. If a publication fails, check free space, file permissions and path length. A hard shutdown can leave an unfinished `.mosaic-building-` folder. Verify that no publication is running before removing it.

## Fetch a Minerva story

1. Select a dataset or start from **All images**. Choose **From URL** in the left sidebar.
2. Paste the full public HTTPS link, including the shared view after `#`. Select **Fetch story**. Mosaic recognizes embedded Minerva HTML, extensionless CyCIF pages, directory links, a direct `exhibit.json` or a published ZIP. A ZIP link downloads the archive at this step.
3. Check the title, layer count, opening view and host. **Stream preview** opens the viewer without saving a copy. For a ZIP the preview uses the downloaded archive. Return with **Back to download**. The Library saves the story from the link. Use **Save as** inside the preview to keep any separate edits.
4. Choose a resolution, dataset or **Unfiled**, and format. The default for tiled stories is the finest level with at most 500 tiles when possible. The menu shows the dimensions and tile count. A published ZIP keeps its packaged resolution.
5. Select **Save to Library**. Keep the launcher and tab open until the story appears. Double-click it to reopen offline. For ZIPs, confirm **Open in Mosaic** in the import dialog.

Try the [Orion CRC02 H&E lens](https://www.cycif.org/data/orion-crc/P37_S30-CRC02#s=0#w=0#g=0#m=-1#a=-100_-100#v=1_0.6057_0.5#o=-100_-100_1_1#p=Q). Choose **1,835 × 1,515** for a small offline example. Mosaic can rebuild missing intermediate previews from the next finer tiles of the same layer.

**Auto** chooses standalone HTML when the file fits comfortably within the Library reader's 300 MB limit and uses ZIP for larger stories. ZIP supports up to 1 GB of image tiles and fewer than 65,000 tiles. Large downloads use browser memory during transfer. If the transfer fails, select **Retry save** or lower the resolution in the same dialog to reuse verified tiles. Cancel discards the in-memory transfer. Mask overlays and linked plots are outside the viewer's supported features.

Online inspection and streaming contact the public hosts in your browser. An optional CyCIF configuration fallback contacts GitHub only when selected. The source address without the query or fragment appears in the new record's notes. The saved opening view keeps the supported link settings. Only the finished export is sent to the local launcher. Matching filenames with identical content are reused in the same download folder. Existing catalog notes and tags are preserved. See [fetch troubleshooting](../docs/Import.md#fetch-troubleshooting) for host restrictions and error messages.

## Set storage locations

Use **Settings** in the sidebar. Browse or paste absolute paths, then choose **Save settings**.

- **Downloaded stories** holds new offline HTML and ZIP copies. It defaults to a `Stories` folder beside the original catalog. A mounted drive can be used if it stays available. Changing this folder leaves earlier files and their catalog links in place.
- **Catalog folder** holds the active SQLite database. Choose an empty local folder, confirm the copy, then save. Library checks the copy, switches to it and retains the previous catalog as a snapshot. It refuses to overwrite an existing catalog. The old snapshot will not receive later changes.
- The launcher remembers these choices in `settings.json` in the original settings directory, even after the database moves. If the configured catalog becomes unavailable, reconnect the drive or launch with `--catalog` and a known backup. An explicit `--catalog` argument pins that database for the session and uses a separate settings file beside it.
- Browser downloads, including manual viewer exports and **Back up catalog**, continue to use your browser's download settings. Back up the linked originals and downloaded stories separately.

## Import a folder of HTML stories

1. Select **Import folder**. Use **Browse folders** or paste a full local or mounted folder path.
2. Choose **Use folder name as project** to create or reuse a project named after the selected folder. Alternatively, select an existing project or folder to place the imported tree underneath it.
3. Choose **Scan folder**. The scan includes subfolders. Use **Stop scan** to cancel. The preview leaves your catalog unchanged.
4. Review **Ready**, **Skipped** and **Errors**. Expand the lists to check the destinations, filenames and reasons. **Back** lets you change settings and rescan.
5. Choose **Import** to link the ready stories. Keep the launcher open. Progress shows the current filename and how many files have been processed. Select **Download report** to keep the full text log before closing the dialog. It can include local paths and filenames.

### How folders become datasets

If you select a directory named `Xenografts` and use its name as the project, the following files map to these locations.

| Relative path | Project | Folder | Dataset |
| --- | --- | --- | --- |
| `Overview.html` | Xenografts | — | Xenografts |
| `NHP/Kidney/XT344.html` | Xenografts | NHP | Kidney |
| `NHP/Kidney/XT418.html` | Xenografts | NHP | Kidney |
| `NHP/Summary.html` | Xenografts | NHP | Direct stories |

Intermediate folders keep their names. A directory containing both stories and deeper story directories gets a **Direct stories** dataset for its own files. Root-level stories go into a dataset named for the project when using the folder name as project. Empty branches are omitted. A matching collection of the same type is reused. If a dataset already occupies a required folder name or vice versa, the affected files are reported. Rename that collection or select a different destination and rescan.

### What gets imported

- The scanner looks for `.html` and `.htm` files regardless of case. It checks the embedded Mosaic manifest and block marker without executing page scripts. Mosaic checks the tiles when you open a story. The existing 300 MB per-story Library limit applies. Ordinary web pages, linked viewers, unreadable paths and incomplete exports can appear in the error list. Use **Add images** for local `exhibit.json` files.
- The 200-file manual selection limit does not apply to **Import folder**. The scanner skips symbolic links and junctions inside the selected folder. No original files are moved or modified.
- Existing paths are skipped across the whole catalog. Changed sources appear as errors for review under **Check files**. **Skip identical copies at other paths** is enabled by default. It compares equal-sized files by SHA-256, which can take time on network drives. Turn it off to keep independent copies at different paths. Different stories with the same filename are allowed.
- Each successful story is saved independently. A file that changes or disappears after the preview is reported without discarding the rest. Folder imports are outside the Undo history. Back up the catalog before a large import. To add new stories later, repeat the scan with the same destination.

## Organize images

Images are linked to datasets. Projects and folders group datasets. The count beside a folder includes each linked image once, even if several datasets contain it.

| Task | Steps |
| --- | --- |
| Select images | Check the boxes, Ctrl-click (⌘-click on Mac) to toggle an image, or Shift-click to select a range. Use Ctrl/⌘+A or the top checkbox to select all visible results. Esc clears the selection. Search removes hidden items from the selection. |
| Move images | Open the source dataset. Drag the selection to another dataset in the sidebar, check **From** and **To**, then choose **Move**. You can also right-click a selected image or use **Move to…** in the toolbar. |
| Keep both links | Choose **Copy link to…** or switch to **Copy links** in the review dialog. Dragging from All images, Unfiled, Check files, projects or folders defaults to copying links. Existing links are kept without duplicates. |
| Remove links | Choose **Remove**, check the source and confirm. Each image remains available in All images. An image without any dataset links also appears in Unfiled. |
| Move a dataset or folder | Drag it onto a project or folder, or use its right-click menu or the **…** beside its title. Confirm the destination. All contents move together. You cannot move a folder into its own subtree or merge same-named collections. |
| Undo | Use **Undo** or Ctrl/⌘+Z outside text fields. The launcher remembers the last 20 organization actions, including link changes, collection moves, empty collection removal and forgetting an unfiled image. The history clears on launcher exit. Adding files, creating collections, renaming, editing details and relinking files are outside this history. |

**Example** — If XT344 is in both Baseline and QC, moving it from Baseline to Review leaves QC intact. Undo restores Baseline. If Review already had XT344, undo keeps that link too. No image files are copied, moved or deleted.

When working across datasets, **Move** and **Remove** require one source dataset shared by the selection within the current view. Select a specific dataset in the sidebar to narrow the source, or copy links to bring mixed selections together. On smaller screens, select an image and choose **Details** to open its information panel.

## A two-minute tour

1. Create a project such as **Imaging pilot**. Select **Folder** to add an optional level or **Dataset** to make an image collection directly in the project.
2. Select the dataset, then **Try sample images → Load examples**. This links the bundled CRC01 exhibit and XT344 HTML to the dataset.
3. Select an image and choose **Open in Mosaic**. Try **B** on the colorectal image to compare fluorescence and H&E. The viewer opens in a separate tab. Return to Library to see its preview and channel names.
4. Use **Edit details** to change a display name, tags or notes. Search filters the selected collection. Switch to All images for a library-wide search.
5. Make a second dataset, then choose an existing image under All images and **Link to dataset**. Removing a link retains the original. The last unlink places the record under Unfiled. **Forget image** removes only the unfiled catalog record and its metadata.
6. Choose **Update master** to update a writable HTML or **Save as** for a copy. Add the downloaded HTML or ZIP as another record to keep it in your library. The catalog does not autosave viewer sessions or manage revisions.

## Add your own data

Use **Add images** to choose up to 200 files, or paste full paths, one per line. On non-Windows systems the native picker needs Tk and a desktop session. Pasting paths works without Tk. The catalog indexes files in place. Re-adding the same resolved path reuses the record. Two separate copies with different paths are tracked separately.

| Source | What opens |
| --- | --- |
| Local exhibit.json or its folder path | The linked single-image Minerva/Mosaic exhibit. Keep the local tile folders together. |
| Standalone Mosaic HTML | Embedded data is read by the bundled viewer. Imported HTML scripts are not executed. This first catalog reader accepts files up to 300 MB. Open larger stories directly. |
| Published ZIP | The existing Mosaic import screen. Confirm **Open in Mosaic**. Existing browser ZIP limits apply. |
| Grayscale single-file OME-TIFF | The existing setup dialog. Choose channels and a region if needed. Files above 512 MB require reselecting the original in the browser for direct access. Mosaic’s conversion limits still apply, including 32 MP per plane and 128 MP across selected planes. |

Adding a file records its path and size. Format compatibility is checked when opening it. Preview and display metadata are taken from the viewer after rendering, so a converted crop reflects its selected region and channels. The **Check files** shortcut flags missing or changed source paths by file size and modification time. For exhibits it checks the manifest. Mosaic reports missing tiles when displayed. **Relink file** updates all references to the record. Check the identity of the replacement first.

## Storage and backup

- By default, Windows uses `%LOCALAPPDATA%\MosaicLibrary\catalog.sqlite`. Other systems use `~/.mosaic-library/catalog.sqlite`. To use a different local path, run `python library/server.py --catalog "/path/to/catalog.sqlite"`.
- The SQLite database holds absolute paths, thumbnails, tags, notes and memberships. Follow the permissions and data-handling rules of the workstation. Anyone who can read this database can see those details. All datasets sharing an image share its catalog notes.
- Put the active database on a local disk. Linked images may live on a mounted drive. Unavailable storage can slow refresh. Keep original files and their backups separate from the catalog.
- **Back up catalog** downloads a consistent SQLite snapshot. To restore, stop the launcher, preserve the current database, then open the snapshot with `--catalog` or copy it into the default location as `catalog.sqlite`. Reconnect any moved files. The snapshot does not include the linked originals.
- Dropbox desktop synchronizes shared files. Each person uses a separate local catalog with one editor at a time. Keep the launcher on the local computer. Do not share its session address.

## Developer notes

The catalog stores stable UUIDs and a versioned schema. A separate membership table keeps dataset links independent of source locations. The local HTTP layer binds to loopback and handles browser requests. A future server could replace the storage layer and introduce authenticated project access without changing the viewer export format. That migration is outside this release.

The [Windows compatibility workflow](../.github/workflows/library-windows.yml) builds both ZIPs, verifies the Slideport 1.3 download and checks the actual launchers in Chrome using public HMS images 1604831 and 1917571 at 1/64 resolution. It uses separate temporary catalogs and a local folder to simulate a synced share. Public server access is required for this integration test. No images or catalog files are uploaded.

Run `python -m unittest discover -s library` for catalog tests. For desktop browser checks install Playwright and Chromium and run `python library/smoke.py` and `python library/render_smoke.py`. Set `CHROMIUM` for a custom browser executable. Set `TEST_TIFF=1` with NumPy and tifffile installed for the synthetic TIFF check.

To assemble the Windows package, obtain the [Python 3.14.3 embeddable x64 ZIP](https://www.python.org/ftp/python/3.14.3/python-3.14.3-embed-amd64.zip) and run `python library/bundle.py python-3.14.3-embed-amd64.zip Mosaic-Library-1.2.0-Win64.zip` from the repository. Append `--collaborator` and choose a different output filename for the follower edition. The builder verifies the pinned SHA-256 and includes the Python license. Build only from an unmodified checkout with the public examples.

The preview thumbnails use the public CRC01 and XT344 images included with Mosaic. See [CRC01 credits](../NOTICE.txt) and [XT344 source and attribution](../examples/XT344.md).
