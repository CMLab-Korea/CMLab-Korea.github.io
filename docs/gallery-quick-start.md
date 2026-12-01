# Gallery Quick Start

Keep original photos in approved private storage. Upload Lab Life photos from a branch based on the latest `main`.

## First setup on Mac

From your Website checkout, check `git status --short`. If it lists local changes, preserve them before switching branches. Then run these commands in order. If a command fails, stop and resolve its error. Switching from the deleted upload branch keeps the local branch intact.

```sh
git fetch --prune origin &&
git switch main &&
git merge --ff-only origin/main &&
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
```

Check `git config --get core.hooksPath` first. If it points to a custom hooks directory, integrate the [supplied hook](../.githooks/pre-push) before replacing the setting. Otherwise run:

```sh
brew install exiftool &&
python3 -m venv "$HOME/.venvs/cmlab-gallery" &&
source "$HOME/.venvs/cmlab-gallery/bin/activate" &&
python3 -m pip install Pillow==12.2.0 &&
git config --local core.hooksPath .githooks &&
test -x .githooks/pre-push
```

If the local `main` branch does not exist, use `git switch --track -c main origin/main` after fetching. Activate the Python environment again in each new terminal.

## Add photos to an existing event

Place photos in a subfolder of your private source folder. Name the subfolder with the event's Catalog Number, such as `L27`, or its exact `media_folder` or event ID from `data/gallery.json`. The same procedure works for an event with no pictures.

```sh
source "$HOME/.venvs/cmlab-gallery/bin/activate" &&
git fetch origin &&
git switch -c "gallery-photos-$(date +%Y%m%d-%H%M%S)" origin/main &&
python3 -B scripts/gallery_photo_guard.py import "/path/to/private/source" --apply --backup-dir "/path/to/new/private/backup"
```

Omit `--apply` for a read-only preview. The import matches events, skips identical files at an existing path, refuses conflicting names, prepares new photos, and verifies the result. Use a new backup directory outside the repository. Stage the intended files and run `python3 -B scripts/gallery_photo_guard.py check` before committing. The hook checks again before push. Pages automatically indexes the event folders.

## Register a new event

Activate the same environment and create a new branch from the latest `origin/main` as above. Add the approved event metadata and its stable ID to `data/gallery.json`. Run:

```sh
python3 -B scripts/index_site_media.py --gallery-only &&
python3 -B scripts/gallery_photo_guard.py import "/path/to/private/source" --apply --backup-dir "/path/to/new/private/backup"
```

The private source needs a subfolder named with the new event's stable ID or the generated folder name. Review the event record and folder changes before staging. The indexer can move folders when a newly registered event changes existing album numbering.

## Other situations

| Situation | What to do |
| --- | --- |
| Existing photo needs correction | Keep its path and filename. Edit a private copy first, preserve appearance and verify the replacement before staging it. The importer refuses to overwrite existing photos. |
| Size or privacy check fails | Keep the originals private. Correct the reported problem and rerun the importer or check. For an unpublished commit that contains sensitive photos, rebuild the branch with clean copies before pushing. |
| Push fails | Read the hook or Git error. Recheck the active environment, remote branch and permissions. If rejected as non-fast-forward, fetch and reconcile the branch. |
| Ready to publish | Give Codex the branch or PR link and ask for the Gallery and Pages checks, merge and deployment. |

The website Gallery policy applies to Lab Life photos. Publication figures follow the separate research media process.
