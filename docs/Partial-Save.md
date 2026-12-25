# Saving a Mosaic story

Mosaic Library 0.8.0 and Viewer 2.2.0 keep the viewer, display settings and image tiles in one offline HTML file. Settings include channel groups, saved channel mixes, waypoints, text, ROIs, zoom, rotation, lens, comparison and playback preferences. The display tiles remain the same.

## Which command should I use?

| Starting point | Action | Result |
| --- | --- | --- |
| A local Library HTML | Open in Mosaic, then **Save** or **Ctrl+S** | Update the same file. Every dataset link sees the change. |
| An older Library HTML | Confirm **Upgrade and save** | Library backs up the original and replaces it once. |
| Several older stories | Select them in **My library → Rendering → Upgrade HTML…** | Review paths and confirm. Already upgraded and protected files are skipped. |
| An older standalone HTML | In Viewer 2.2 select **Open → Upgrade Mosaic HTML** | Download a separate upgraded HTML. Open the new file for future edits. |
| A downloaded Viewer 2.2 HTML | **Save**, confirm settings and grant access to that same file | A supported browser updates the settings. The browser may internally copy the whole file. |
| A web preview, shared story, new project, ZIP or linked exhibit | **Save as** or **Ctrl+Shift+S** | Export a separate copy. To embed tiles in linked projects, open the extracted folder first. |
| A published project | Edit the publisher’s local original in Library | The publisher creates a complete shared copy. Allow time for Dropbox sync. |

Use Command in place of Ctrl on macOS. Only open trusted HTML. Use the regular Library edition for local editing and publishing. Keep the catalog, launcher and originals outside the configured Dropbox folder. The shared view is read-only. Editing an indexed original outside Library changes its timestamp and may require **Check files → Relink file**.

## Save a channel mix

1. Adjust brightness, color and visibility. Use the pencil to update a waypoint before navigating away.
2. Choose **Save**. Leave **Update this waypoint with the current view** checked to include your current mix, position and annotations. Clear it to retain that waypoint’s previously saved view.
3. Check **Open at this waypoint** to start here on the next open. Clear it for the first waypoint.
4. Confirm the save, then reopen the same HTML to verify it. Use **Save as** first if you want a separate version. Standalone Viewer does not create automatic backups.
5. To reuse settings, choose **Copy to Library**, select local destinations in Library, and choose **Apply rendering…**. Review the matches. Upgraded originals use partial saves. A legacy destination still requires a full file rewrite until upgraded.

## Limits and recovery

- Library accepts self-contained HTML files up to 300 MB including the reserved space. Viewer supports up to 500 MB of source tiles before base64 expansion. Upgrade supports Mosaic HTML with an embedded JSON manifest and separate Mosaic tile blocks. Convert other sources to a standalone HTML first.
- A new story reserves 1 MiB of UTF-8 settings space by default. **Save as** expands this when necessary to 2, 4 or 8 MiB. The total embedded manifest must also fit the 16 MB reader limit. For larger content, reduce annotations or use ZIP.
- Library keeps backups under **Rendering backups** beside the local launcher settings. An upgrade creates a full `.bak` and needs space for both a temporary new story and the backup. Ordinary saves create a small `.settings` file. **Rendering → Restore a rendering backup…** restores the most recent backup for a story, with a new backup of the current state. Keep a separate backup of the image files.
- Library checks the path, file identity, catalog timestamp and settings revision. If another editor saved changes, use **Save as** to preserve your edits, then reopen the latest version. Use one launcher per local catalog. After a crash, start the regular Library with the same catalog. The local SQLite recovery journal can undo an interrupted settings write. If the path or contents no longer match, recovery stops to protect external edits.
- Standalone Save requires a local file and a browser that provides writable file handles. If file permission is unavailable, choose **Save as**. The picker checks story identity, revision and tile index. Two identical copies can share an identity, so verify the path.

## File layout for developers

The inert JSON payload starts with `mosaicSave` and `exhibit`. The versioned save descriptor includes a story ID, revision and byte capacity. ASCII spaces pad this prefix to the capacity, followed by the immutable tile table, block size, and separate base64 blocks. Standard JSON readers ignore the padding. Every successful save issues a fresh revision.

Library records the old and new byte ranges in SQLite before writing. It seeks to the payload start and writes the larger of the old and new used prefix lengths, filling any remainder with spaces. It flushes, verifies the written bytes, then commits the timestamp, backup record and journal removal together. A full upgrade installs the bundled viewer and checks each tile block without re-encoding pixels. A partial save verifies the settings boundary and leaves the existing image data in place. Publishing, exporting a copy and making a full backup are separate operations.
