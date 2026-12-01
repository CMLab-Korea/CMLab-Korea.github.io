# Gallery operations record

Gallery implementation and rollout are complete as of 2026-12-01 KST. The verified production snapshot had **43 events and 154 photos**. These figures record the closeout check. Pages generates the public gallery index from the event registry and album folders on every package build.

- [PR #52](https://github.com/CMLab-Korea/CMLab-Korea.github.io/pull/52) added 88 privacy-checked photos and upload validation. [Deployment](https://github.com/CMLab-Korea/CMLab-Korea.github.io/actions/runs/46629246885)
- [PR #53](https://github.com/CMLab-Korea/CMLab-Korea.github.io/pull/53) cleaned 40 existing photos, enabled full Gallery privacy validation in Pages CI and added the folder importer. All 154 photo URLs responded successfully, and the 40 deployed replacements matched their cleaned files. [Deployment](https://github.com/CMLab-Korea/CMLab-Korea.github.io/actions/runs/46630279201)
- To count current events and images, read the deployed [Gallery index](https://cmlab-korea.github.io/data/gallery.json). Count the event records and sum their image entries in `media`. Exclude video entries from the photo count. The checked-in registry describes events; Pages updates the media lists during packaging.

## Ownership and stable references

CMLab Handbook and CMLab OS can link to the Website repository's [Quick Start](gallery-quick-start.md) and [detailed photo workflow](gallery-photo-workflow.md). Keep these document paths stable. The Website repository owns the published Gallery registry. Use the event `id` for integrations, and the current Catalog Number or event folder name for Mac imports.

The assigned student checks the event and publication approval, keeps originals in approved private storage, imports and validates the photos, then hands the branch or PR to the Website maintainer for Pages review and deployment. Reuse the existing importer and privacy guard for later batches.

## Historical privacy follow-up

PR #51 is closed and its upload branch was deleted after backup verification. Historical commits, PR references, and cached or downloaded copies may remain reachable. The PI owns any private GitHub Support follow-up. Keep temporary Cloud backups private and out of other repositories until long-term private originals are confirmed. Do not rewrite history or force-push while awaiting Support's response. Any such remediation requires separate PI authorization after the response.
