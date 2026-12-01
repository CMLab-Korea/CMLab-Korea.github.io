# Prepare and publish Lab Life photos

Use a fresh branch from the current `main`. Keep private originals in an approved lab or PI location. Copy only photos approved for public use to the exact existing `media_folder` under `assets/img/gallery/`. For a new event, add its verified metadata to `data/gallery.json` and run `python3 -B scripts/index_site_media.py --gallery-only` to create the folder. An empty folder keeps its event card visible. Use numbered filenames for album order. Existing photos and their URLs remain in place.

## Mac setup, once per checkout

```sh
python3 -m venv "$HOME/.venvs/cmlab-gallery"
source "$HOME/.venvs/cmlab-gallery/bin/activate"
python3 -m pip install Pillow==12.2.0
brew install exiftool
git config --local core.hooksPath .githooks
```

Check for any existing custom Git hooks before changing `core.hooksPath` and integrate the supplied pre-push check if needed. The hook needs the activated Python environment. It checks unpublished Gallery changes before transfer, including earlier commits on the branch. The Pages package job also checks added and modified photos. Local hooks require setup on each checkout.

## Each upload

1. Copy approved photos to their event folder. Prefer WebP and retain supported JPG, JPEG and PNG filenames. The existing Gallery also renders other media. New image formats outside the photo guard require review. macOS sidecars and system folders are ignored.
2. Run `python3 -B scripts/gallery_photo_guard.py prepare` for a dry run. If cleanup is needed, run `python3 -B scripts/gallery_photo_guard.py prepare --apply --backup-dir /absolute/private/new-backup-folder`. The tool works on untracked photos and preserves any files it modifies in the private backup. The backup directory must be outside the repository and must be new.
3. Review the cleaned files and stage only the intended photos and event metadata. Run `python3 -B scripts/gallery_photo_guard.py check` before committing. Push the new branch and open a PR after the checks pass.
4. Pages indexes photos from the existing event folders at package time. For a local registry preview run `python3 -B scripts/index_site_media.py --gallery-only`, then check Lab Life in desktop and mobile widths. Keep the event ID and descriptive fields intact.

Every photo is scanned regardless of dimensions. When required, the tool applies EXIF rotation and caps the long edge at 2,560 px without enlarging. Metadata-only cleanup uses ExifTool to avoid recompression. Already safe photos are unchanged. The guard preserves color profiles and checks the result again. EXIF, XMP, IPTC, GPS, other ancillary metadata, NFC/NFD filename collisions and identical file contents in changed photos can fail validation. Resolve blockers in a local copy and recheck before pushing. Do not use a follow-up commit to clean an unpublished commit that contains sensitive photos. Rebuild the branch from clean images without that commit in its history.

Run `python3 -B scripts/gallery_photo_guard.py audit` for aggregate metadata findings in the existing tracked Gallery. The audit is read-only. Leave precision publication figures and research result images in the separate publication workflow.

For the short upload procedure, see [Gallery Quick Start](gallery-quick-start.md).
