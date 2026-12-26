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

## Gallery content and presentation

- Use the verified English event name and a Korean title. Keep established names and abbreviations when there is no conventional Korean translation. Provide a factual English summary and an equivalent Korean summary. Aim for one or two sentences and about 20–40 English words when the source supports that detail. A shorter summary is appropriate when only the event and venue are verified.
- Keep descriptions in the detail view. The listing shows the cover, category, catalog number, English title, date, location and media count. The viewer keeps full titles and venue names, with Korean text marked as Korean and separated from the English content.
- Use ISO dates (year and month alone when the day is unconfirmed), with an inclusive end date for a confirmed multi-day event. Write venue and city consistently, preserving official venue names. Reuse Conference, Seminar, Lab gathering, Milestone or Outreach. Keep existing catalog numbers stable and list newest events first.
- Use the first media file as the cover. Preserve established order. For new media use descriptive names with numeric prefixes, optimize only when needed, preserve aspect ratios, and run the privacy guard for EXIF, GPS and other identifying metadata.
- Verify facts against the event record or an official source before adding them. Send conflicting details or uncertain outcomes to the PI. Keep existing links and do not infer attendee names, presentations or awards.
- Before review, run Python and Node tests, the Gallery photo guard and Pages packaging. The deployment index checks required bilingual fields, unique IDs and catalog numbers, dates and existing media references. Check the listing and detail viewer on desktop and mobile.

### Bilingual audit of L1–L44

The audit filled missing titles and summaries from the existing event name, venue, and confirmed notes. For events without activity details, the summary states only the supported event and venue. L44 uses the PI-approved wording. L6 and L9 need PI confirmation of legacy notes: L6 (KCCV 2024) previously said “The 2024 technology exchange was listed as CIMF 2024.” L9 (Membership Day) previously said “The workshop theme was ‘To the Real 3D Space.’” Those notes remain recorded here pending confirmation of the correct event. Neither claim is attributed to another event.
