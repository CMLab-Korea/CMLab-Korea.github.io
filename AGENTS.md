# CMLab Website: Persistent Instructions for Codex

## Purpose
Maintain the official public website of the Creative Vision & Multimedia Lab (CMLab), operated by its PI at Chung-Ang University. Deliver an attractive, fast, accessible, and maintainable research-lab website that attracts excellent prospective graduate students, academic collaborators, and industry partners.

## Final task reports

- For CMLab Website tasks, write the detailed final report in Korean, including results, changes, tests, unresolved issues, and follow-up actions. End with a concise English Executive Summary.
- Keep code, commit messages, PR titles, and technical documentation in English. Follow the existing bilingual content policy for the website.

## Source of truth and repositories
- Website repository: `CMLab-Korea/CMLab-Korea.github.io`. The sole official website is `https://cmlab-korea.github.io/`.
- Website owns the official `data/publications.json` Catalog, `data/journals.json` JCR Registry, structured news, people, projects and publication archive, site design and publication/gallery media.
- Web Assets (`CMLab-Korea/cmlab-web-assets`) owns shared brand and research images, the Asset Manifest, PI Google Scholar statistics and derived publication statistics. Home and Publications calculate counts from the Website Catalog. Home reads the PI Scholar feed from Web Assets. Maintain public originals in the owning repository and document approved website derivatives. Changes to Web Assets require a separate request.
- The former university-hosted Google Sites website has retired. Keep historical source records and migrated media. Use the official Pages site and [public data interfaces](docs/public-data-interfaces.md) for operations, automation and exports. The old capture tools are archived and excluded from runtime and CI.
- An initial static HTML/CSS/JS website prototype was produced in the companion ZIP. It is a design and content starting point, not a fully verified canonical database.

## Data security

1. Manage data according to the current repository's visibility and access permissions.
2. Store only lab materials approved for public release in a public repository.
3. Keep personal materials, internal strategy documents, evaluation materials, unpublished documents, and access-restricted data out of this repository and its sync workflows.
4. Treat every branch, hidden folder, GitHub Actions artifact, issue, pull request, and commit message in a public repository as potentially public.
5. Before importing data from an external repository, confirm that public release and synchronization are both authorized.
6. Keep API keys, tokens, credentials, and sensitive raw data out of Git commits.
7. Verify the destination repository and its visibility before transferring or pushing data to it.
8. Copy or combine data across workspaces with different access permissions only with explicit authorization.
9. Obtain authorization before deleting existing data or user work or changing repository visibility.
10. If a security issue is suspected, stop automated deployments and pushes and notify the user.

### Journal metrics

- Keep licensed JCR material, S2Journal screenshots, raw exports, and credentials in an approved private environment. Treat public branches, commit history, PRs, issues, Actions logs, and artifacts as public surfaces.
- Use an explicit projection of approved fields for the public registry. Confirm rights for each destination and output, including the website and report exports. Do not access other repositories or personal workspaces for this integration.
- Publish only verified, explicitly approved metrics with a public provenance reference. Keep unknown values absent. Store synthetic test fixtures outside deployed paths and keep fixture values out of Pages artifacts.

## Information architecture
Top level: Home, Research, Publications, People, Join Us, Collaborate.
Secondary content: Lab Life/Gallery and Teaching/Courses. Keep existing contact channels available from appropriate pages and the footer.

## Brand and visual direction
- Dark, modern, high-contrast look, not a direct copy of reference sites.
- Base near-black `#070B17`, CMLab navy `#0D207F`, electric blue `#2962FF`, restrained ice blue `#80A7FF`, occasional accent violet `#8E75FF`.
- Official logo should use the existing brand asset in `cmlab-web-assets/branding/`.
- Preserve fast page loads and provide responsive mobile layouts, keyboard access, readable typography, reduced-motion support, and meaningful alt text.
- Use actual verified CMLab paper teasers, images, GIFs or MP4s. Never depict stock images as real laboratory output. Prioritize poster images and lazy load / pause offscreen video loops.

## Research areas (exact names)
1. Pixel-Level Intelligence
2. Video & Motion Intelligence
3. 3D/4D World Modeling
4. Generative & Agentic Visual AI
Real-World AI Systems and Industry Translation is a cross-cutting application direction.

## People
- Show current directly supervised graduate researchers and research interns only, subject to checking names against up-to-date official records. Previously published count was 8 direct graduate students and 3 interns, but this is a snapshot requiring verification.
- DO NOT reinstate the previously listed 11 co-supervised students from Prof. Eom's lab. The PI explicitly requested their removal because direct co-supervision is no longer active.
- Give individuals correct links, lab roles, and research interests only when verified.
- Collaborators should be grouped by affiliation using verified institutions and people. Institutional logos must not imply formal institutional partnership without supporting evidence.

## Publications
- Use the checked-in publication catalog as the current source. The legacy Publications page and its captures are historical references. Verify the catalog before quoting counts.
- Venue at left (e.g. CVPR '26); small verified teaser/poster/MP4 at center; title, authors, venue distinction, year, Paper/Project/Code links, optional collaboration affiliation chips at right.
- Highlight CMLab student first/co-first authors and the PI based on verified authorship. Preserve equal-contribution and corresponding-author symbols where known. Do not infer co-authorship roles.
- Prefer 'SCIE-indexed Journal Papers' only when all included journals are verified to meet that definition. Otherwise use 'Journal Papers'.
- Search, year/venue/research-area filters, load performance, structured JSON content and accurate metadata are priorities.

## Metrics
- Preserve existing public Publications metric sync and Scholar metric sync.
- PI citations/h-index are career-wide, not lab-only; add subtle attribution without bulky duplicate cards.
- Ongoing Research Projects manually supplied as 8, graduate student number subject to active roster verification.
- Do not manufacture numerical values or change definitions without owner review.

## Collaboration / student recruitment
- Student-facing Join Us: opportunities, expectations, research mentoring, publications and application instructions. No promises of acceptance, scholarships or publication outcomes.
- Collaborate: practical CV capabilities, demonstrated projects, verified collaborations and an obvious contact path.

## Engineering & change management
- University DNS and domain configuration changes require separate explicit approval.
- Develop in a feature branch and open a PR by default. Verify the changes and applicable checks, then merge and confirm deployment without waiting for owner review unless the owner asks to preview or hold the change. In the final update, link directly to the affected live page.
- Do not overwrite the old assets repo and its GitHub Actions. Keep publication URLs and old paths working during migration planning.
- Treat user-provided initial v1.1 archive as preliminary. Check every publication, collaborator, student and link before production launch.
- For small future data updates, change the relevant structured data entry only and follow the same verification and publication workflow.
- Follow the [People academic status transition procedure](docs/public-data-interfaces.md#people-academic-status-transitions) for PI-confirmed role and degree changes. Keep future academic changes in Draft until the confirmed effective time, roster checks, CI and PI final approval. Mark uncertain degree completion Review Required and keep it out of Alumni display.
- For new Projects records and changes, use the [Project Registry registration rules](docs/public-data-interfaces.md#register-a-new-project) and the shared card, timeline and Pages fallback.
- When adding a paper or Lab Life event, run `python3 scripts/index_site_media.py --sync-folders` and commit the generated stable upload folder with the catalog record. Keep existing media folder names across display and lifecycle changes. See [Pages media and size reporting](docs/pages-media-size.md).
- Use the existing Gallery importer and privacy guard for Lab Life photo batches. Follow the [Quick Start](docs/gallery-quick-start.md) and [operations record](docs/gallery-operations-record.md).
- Confirm release permission and the edition/track anonymity policy before committing manuscript information. Follow the [Publication Lifecycle contract](docs/publication-lifecycle.md) for every new or changed Catalog record, JCR review and post-deploy verification.
- When the owner announces a paper acceptance or public release, match it to its existing publication ID and add a `publication_updates` entry to the news record with the verified venue and public links available at the time. Run `python3 scripts/sync_publications.py` and include the catalog update in the same PR. Preserve the assigned `media_folder`, existing media references, and historical URLs. Limit acceptance changes to catalog metadata, status, display identifiers, and verified publication information unless an explicit media relocation has been separately approved. Confirm the new catalog number, status and live paper link after deployment.
- For new News and Catalog updates, follow the [news registration and publication venue policy](docs/public-data-interfaces.md#news-registration-and-publication-venue-policy). Preserve confirmed dates in the data. EN Home News displays month and year. Keep the Korean landing page independent and preserve the original News translations.
- Follow the [Academic Service registration rules](docs/public-data-interfaces.md#academic-service-registration) for PI appointments and service news.
- Follow the [Academic Horizon calendar activation contract](docs/academic-calendar-activation.md) for official schedule verification, Registry changes, read-only reconciliation and separate PI approval before publication or Calendar writes. Follow the [Horizon release checks](docs/academic-horizon-rc-evidence.md#production-timeline-and-operations) for Edition registration, Timeline staging and production verification.
- Use precise date in update logs; do not silently rewrite existing people, paper or recruitment facts.

Follow the [Design & Content Consistency contract](docs/design-content-consistency.md) for new and updated public content. Keep date precision, shared distinctions, verified metrics, statuses and links consistent across static and dynamic output.

## Basic local checks
The v1.1 prototype is static: `python3 -m http.server 8000`, then test desktop and mobile, navigation, publication filters, visible media, page errors, and external links. Build/deployment is via `.github/workflows/deploy.yml` for GitHub Pages.
