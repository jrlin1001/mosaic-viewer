# Personal and master settings

Mosaic Library 1.1.0 and Viewer 2.6 separate your personal display from the official settings in each HTML. You can test every step with the XT344 example before sharing a project.

## Set up a team

1. Install Library 1.1.0 on every computer. Back up the publisher’s catalog and extract each ZIP outside Dropbox. Keep one local catalog per user. The publisher manages projects and datasets. Contributors can use the Collaborator edition.
2. On the publisher’s computer, select older embedded HTML files in **My library** and choose **Rendering → Upgrade HTML…**. Review the paths and confirm. This operation makes a full local backup. Files with the 2.2 settings area already work in Library.
3. Open **Shared library**. Choose a dedicated synced folder, enable publishing and select projects. On an existing share, use **Manage sync**. For editing, check **Allow contributors to update master settings** and confirm sharing. Read-only publishing remains the default. Changing an existing share to editable requires Library 1.1.0 on all participating computers.
4. Wait for Dropbox to finish. Give trusted editors write access to the team folder. Use view-only access for readers. Each contributor selects the synced folder containing `mosaic-shared.json`, chooses **Follow library** and keeps the files available offline. Display names identify contributions but do not authenticate users. A person with folder write access can also change files outside Mosaic.
5. **Everyone, including the publisher, opens the team story from Shared library.** The master is seeded once from the publisher’s local HTML. The original in My library is separate. Routine publication updates the hierarchy and leaves the team’s settings intact. New linked stories in the selected projects are added on the next sync.

## Work with a story

| Control | Effect |
| --- | --- |
| **Local** | Start with master defaults or resume personal settings for this image. Changes save automatically while you work. Press Ctrl+S before closing and wait for the saved indication. |
| **Master** | Inspect the latest available HTML settings without replacing your local work. Exploration in this mode is temporary. Return to Local to edit. |
| **Mix** | Check categories to take from Local. Unchecked categories come from Master. For a pathology review, uncheck Annotations and ROIs to see shared marks with your own display. The preview is temporary. |
| **Compare** | Show the current local waypoint on the left and its master counterpart on the right. Both use the local camera, orientation and zoom for alignment. Primary channel mixes and annotations are compared. Choose Local to return. |
| **Options** | Set a display name, reset Local to the latest master, or load a previous master backup from this computer into Local. None of these actions changes the master. |
| **Update master** | Press Ctrl+Shift+S, enter a display name, select categories and confirm. This changes the embedded HTML for everyone. |
| **Save as** | Make a separate export of the active view. A recipient can open a single embedded HTML offline. |

Use Command on macOS. Local and Master mode preferences are remembered per story. Library uses the local SQLite catalog. Personal settings are included in catalog backups and cleared on a catalog reset. Keep backups private. Opening a standalone 2.5 HTML directly uses browser storage for that path and story ID. Moving the file, changing browsers or clearing site data can lose those local overrides. Only the embedded master travels with the HTML. In a standalone browser, updating the master requires write permission for the same file and the browser may make a temporary full copy. Use **Save as** if access is unavailable.

## Review before publishing

Categories are replaced as a unit across the story. For example, selecting **Annotations & ROIs** replaces the master’s annotation set, including arrows, labels and colors. It does not merge two reviewers’ annotations. To combine independent ROI sets, export the additional areas, reset Local to the latest master and import the areas into the appropriate waypoint before publishing. Keep a copy before resetting.

- **Channel groups** controls names, order and marker membership. Select **Rendering & lens** too for new group colors and gains. Rendering includes saved waypoint mixes, group selections and comparison settings.
- **Waypoints & text** controls titles, descriptions, camera positions and opening waypoint. For an added or deleted waypoint, review both versions and select all categories to replace the structure. Mosaic blocks incompatible combinations.
- **Orientation** (rotation and both flips) and **Playback** can each be updated separately. Changing a category leaves unrelated master settings in place.
- If another person has updated the story, switch to Master to review it. **Overwrite selected** deliberately replaces the checked categories using the latest synchronized file. Two offline computers can still produce Dropbox conflicts. Coordinate updates to the same category, let Dropbox finish and resolve any conflicted copies before editing again.
- Master writes use a bounded settings region. Library backs up the prior settings beside the local launcher preferences. Use **Options → Load previous master into Local…** to inspect your most recent backup and **Update master** to reapply it. The standalone browser has no automatic file backup. Keep independent backups of your original images.

## Folder contents and limits

The shared folder holds the hierarchy in `mosaic-shared.json`, one active editable HTML per story under `Stories/<record-id>.html`, and managed previews or older read-only publications in `Mosaic.assets`. Keep these directories together. The stable filenames protect dataset links when titles change. There are no per-user files in the team folder. Existing read-only publications and removed masters stay on disk so existing links can be recovered. Turning off editing retains the master files and blocks updates in Mosaic. Update Dropbox permissions separately.

Library supports standalone HTML up to 300 MB. The existing 2.2 partial-save layout is compatible. To refresh the embedded viewer itself, use **Open → Upgrade Mosaic HTML** in standalone Viewer 2.6 and use the downloaded copy as the new source before sharing. No migration is performed automatically. A master edit changes only settings bytes in Library. Dropbox controls how much it transfers. Library checks the shared hierarchy about every 30 seconds and open viewers check revisions about every 12 seconds while visible. Sync is asynchronous.
