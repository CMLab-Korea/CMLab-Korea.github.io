# Academic discoverability

December 13, 2026 baseline: 42e857f868cf30d15b1313243247df460cd25b30 and [successful Pages deployment](https://github.com/CMLab-Korea/CMLab-Korea.github.io/actions/runs/48335133132). Use the commit as the rollback reference. Production publication requires PI approval.

## Technical audit

Home already includes research descriptions and directs Research aliases to appropriate anchors. Join, Collaborate and the PI biography already have public HTML. Paper and project records previously depended on JavaScript. Pages now stages Catalog and Project Registry records, then the existing renderers remove the static lists when interactive views are ready. On load failure the lists remain available.

Pages uses per-route description, canonical and sharing metadata. The Research redirect stays outside the sitemap. Sitemap dates use the latest committed change in each page template and its listed data inputs. The wildcard allow policy remains in place.

## Rollback

Revert dependent PRs in reverse order before reverting the technical packaging PR. Use a revert PR and run the normal Pages checks. Resolve overlapping HTML or workflow edits while retaining subsequent Catalog, roster and Gallery work. Verify the artifact and live pages after rollback. Manage external profile updates, domain ownership and propagation of already indexed search results separately.
