# Gallery Quick Start

Keep original photos in approved private storage. Upload Lab Life photos from a branch based on the latest `main`.

## First setup on Mac

Install ExifTool with `brew install exiftool` and set up the Python environment and [pre-push hook](gallery-photo-workflow.md#mac-setup-once-per-checkout). Before each session, activate the environment with `source "$HOME/.venvs/cmlab-gallery/bin/activate"`. The importer checks the hook and active environment before copying photos.

## Add photos to an existing event

Place photos in a subfolder of your private source folder. Name the subfolder with the event's Catalog Number, such as `L27`, or its exact `media_folder` or event ID from `data/gallery.json`. The same procedure works for an event with no pictures.

```sh
python3 -B scripts/gallery_photo_guard.py import "/path/to/private/source" --apply --backup-dir "/path/to/new/private/backup"
```

Omit `--apply` for a read-only preview. The import matches events, skips identical files at an existing path, refuses conflicting names, prepares new photos, and verifies the result. Use a new backup directory outside the repository. Stage the intended files and run `python3 -B scripts/gallery_photo_guard.py check` before committing. The hook checks again before push. Pages automatically indexes the event folders.

## Other situations

| Situation | What to do |
| --- | --- |
| New event | Add the event to `data/gallery.json` and run `python3 -B scripts/index_site_media.py --gallery-only`. Then import photos to the generated event folder. |
| Existing photo needs correction | Keep its path and filename. Edit a private copy first, preserve appearance and verify the replacement before staging it. The importer refuses to overwrite existing photos. |
| Size or privacy check fails | Keep the originals private. Correct the reported problem and rerun the importer or check. For an unpublished commit that contains sensitive photos, rebuild the branch with clean copies before pushing. |
| Push fails | Read the hook or Git error. Recheck the active environment, remote branch and permissions. If rejected as non-fast-forward, fetch and reconcile the branch. |
| Ready to publish | Give Codex the branch or PR link and ask for the Gallery and Pages checks, merge and deployment. |

The website Gallery policy applies to Lab Life photos. Publication figures follow the separate research media process.
