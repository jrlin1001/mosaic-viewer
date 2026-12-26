# Saving a Mosaic story

Mosaic Library 0.8.0 and Viewer 2.2.0 keep the viewer, display settings and image tiles in one offline HTML file. Settings include channel groups, saved channel mixes, waypoints, text, ROIs, zoom, rotation, lens, comparison and playback preferences. The display tiles remain the same.

## Save controls in Library 1.1.0 and Viewer 2.5

See [Personal and master settings](Collaboration.md) for the current controls. Ctrl+S saves locally and Ctrl+Shift+S opens Update master. Older Viewer 2.2 files retain their original controls when opened outside Library. Use Open → Upgrade Mosaic HTML to create a new standalone copy. Upgrade older files in Library with Rendering → Upgrade HTML.

## Limits and recovery

- Library accepts self-contained HTML files up to 300 MB including the reserved space. Viewer supports up to 500 MB of source tiles before base64 expansion. Upgrade supports Mosaic HTML with an embedded JSON manifest and separate Mosaic tile blocks. Convert other sources to a standalone HTML first.
- A new story reserves 1 MiB of UTF-8 settings space by default. **Save as** expands this when necessary to 2, 4 or 8 MiB. The total embedded manifest must also fit the 16 MB reader limit. For larger content, reduce annotations or use ZIP.
- Library keeps backups under **Rendering backups** beside the local launcher settings. An upgrade creates a full `.bak` and needs space for both a temporary new story and the backup. Ordinary saves create a small `.settings` file. **Rendering → Restore a rendering backup…** restores the most recent backup for a story, with a new backup of the current state. Keep a separate backup of the image files.
- Library checks the path, file identity, catalog timestamp and settings revision. If another editor saved changes, use **Save as** to preserve your edits, then reopen the latest version. Use one launcher per local catalog. After a crash, start the regular Library with the same catalog. The local SQLite recovery journal can undo an interrupted settings write. If the path or contents no longer match, recovery stops to protect external edits.
- Standalone Save requires a local file and a browser that provides writable file handles. If file permission is unavailable, choose **Save as**. The picker checks story identity, revision and tile index. Two identical copies can share an identity, so verify the path.

## File layout for developers

The inert JSON payload starts with `mosaicSave` and `exhibit`. The versioned save descriptor includes a story ID, revision and byte capacity. ASCII spaces pad this prefix to the capacity, followed by the immutable tile table, block size, and separate base64 blocks. Standard JSON readers ignore the padding. Every successful save issues a fresh revision.

Library records the old and new byte ranges in SQLite before writing. It seeks to the payload start and writes the larger of the old and new used prefix lengths, filling any remainder with spaces. It flushes, verifies the written bytes, then commits the timestamp, backup record and journal removal together. A full upgrade installs the bundled viewer and checks each tile block without re-encoding pixels. A partial save verifies the settings boundary and leaves the existing image data in place. Publishing, exporting a copy and making a full backup are separate operations.
