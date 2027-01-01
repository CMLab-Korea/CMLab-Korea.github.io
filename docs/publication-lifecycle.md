# Publication lifecycle

For public dates, distinctions, metrics and resource labels, follow the [Design & Content Consistency contract](design-content-consistency.md).

Use the Publication Catalog in `data/publications.json` for paper metadata and the approved JCR Registry in `data/journals.json` for journal identity, metrics and SCIE evidence. News in `data/news.json` records dated public announcements and acceptance updates. Collaborator and institution registries provide affiliation context. See [public data interfaces](public-data-interfaces.md) for fields, projections and external consumers.

## Transitions

| Change | Data to record | Stable references |
|---|---|---|
| Register a manuscript or preprint | One Catalog record of type `Preprint`. Use confirmed arXiv or project URLs for a public preprint. Use the existing Manuscript label when an entry has no public paper or project page. Keep the separate manuscripts-in-preparation count in Research Output. | Allocate a unique numeric `id`. Card links use `#paper-<id>`. |
| Accept a conference paper | Record PI-confirmed venue and acceptance in a structured Publication news update. Run the Catalog update, which moves the record to Conference, assigns the next C number and recalculates U numbers. | Preserve ID, authors, source evidence and public links. |
| Accept a journal paper | Use the same update with type Journal. The updater assigns the next J number and stores the confirmed `accepted_on`. Verify the journal identity in the JCR Registry. | Preserve ID, links and media. Journal approval does not supply a publisher article record. |
| Publish an accepted record | Verify the publisher record, then update the same Catalog record to Published with the actual publication year and confirmed publisher URL, DOI, volume, issue or article number where available. The acceptance replay preserves final publisher metadata. | Preserve `accepted_on`, ID, C/J number, project and arXiv references, and media URL aliases. |

An official publisher URL and DOI may be registered while the record stays Accepted. Use `publisher_release.stage` and `publisher_release.available_online` for separately verified pre-proof, in-press or early-access evidence. Preserve `accepted_on`, the existing year and media paths until final bibliographic evidence supports a change. Follow [Publisher tracking](publication-release-discovery.md#publisher-tracking) for proposed updates. A DOI or online date alone does not establish a Version of Record or SCIE at Publication.

Catalog Numbers are display identifiers. The U series can change when a paper is accepted. Join and link by stable ID. For ordinary updates use the existing Catalog and media tools. Keep the assigned media folder across lifecycle and ordering changes. A new paper without an assigned folder uses its stable numeric ID in `paper-<id>`. Review the [media URL contract](pages-media-size.md) before any intentional relocation. Keep archive records and source labels as historical evidence of their original content.

Use a two-digit venue year in conference short labels, such as `CVPR'26`. Use a yearless official journal name or established alias, such as `Neurocomputing` or `IEEE TPAMI`. See [venue and news policy](public-data-interfaces.md#news-registration-and-publication-venue-policy). Approval dates stay in `accepted_on`. Accepted entries may carry a provisional catalog year while the final year is pending.

## Update an existing demo in GitHub Desktop

1. Fetch the latest changes in GitHub Desktop and locate the paper by its stable ID or current catalog number in `data/publications.json`. Open its assigned `media_folder` under `assets/media/publications/`.
2. Add or replace approved public media in that folder. Replace a file in place to keep its public URL. To switch from image to video or video to image, remove the old optional preview if its URL may be retired. Keep an image alongside a video to use it as a poster. Optional names `teaser.jpg` and `preview.mp4` make the intended choices clear.
3. Review the media diff, commit, and push. Check Pages packaging and the journal/regression checks in GitHub Actions. After main deploys, open the Publications card and check the poster and playback.

Images support JPEG, PNG, WebP, GIF and AVIF. Videos support MP4 and WebM, plus MOV, M4V, MKV, AVI, MPG, MPEG, OGV and WMV for staged conversion. Pages retains a browser-compatible MP4 and can generate a poster or convert a preview GIF. Media metadata and content must be approved for public release.

The resolver handles images and videos independently. A valid external reference stays explicit. A supported `teaser` image or `preview` video takes precedence in the assigned folder. Among multiple preferred files, an existing explicit selection resolves the tie. Without a preferred file, keep a valid explicit selection or use the sole candidate. If a previously selected file in the assigned folder is absent, an unambiguous replacement is automatic, and optional media can resolve to empty. A missing explicit file outside the assigned folder is an error. Generated previews and historical alias copies do not compete as new source files.

Routine unambiguous changes need no terminal commands or JSON edit. For an ambiguity, keep one preferred candidate or ask a maintainer to record an explicit selection. For invalid media, replace the reported file with a supported, readable copy. Preserve registered historical URLs. A removal or rename that would break one requires separate PI approval and a reviewed compatibility update. Preserve the assigned folder even when the paper changes type or display order. See the [Pages media contract](pages-media-size.md).

## Common JCR, historical metrics and SCIE

The existing Registry matcher uses explicit journal ID, ISSN/eISSN, then official name and aliases. Ambiguous and unmatched identities require review. Accepted and Published Journal records are eligible once per stable ID. Overview uses that denominator. The same verified, public, complete current Edition record supplies the card badge, popover and Overview row. The lowest verified S2Journal IF(%) category supplies Top %. A registered journal can have no verified metric. Its paper displays normally and validation reports the missing Edition.

Keep historical years and revisions in the Registry. Historical and as-of selection use the requested evidence date or edition. Publication-year lookup requires the final publisher year. SCIE at Publication requires a Published record and verified, publicly authorized evidence for that year. Earlier reports, the acceptance year and common Edition do not establish publication-year coverage. See the [JCR entry guide](jcr-metrics-input.md) and [SCIE evidence review](jcr-publication-review.md).

## Outputs and owners

| Output | Source and check |
|---|---|
| English and Korean news | Use structured linked headlines and `headline_ko` for a Korean entry. Connect acceptance to a stable ID. Display month/year and preserve the confirmed day for sorting and `datetime`. Journal IF in structured news uses the approved common Edition. |
| Home and Publications | Count from the Catalog and Research Output. Display eligible common JCR on journal badges and in Overview. Selected Work draws from existing early and peer-reviewed pools. Dynamic and static Publications venue labels show the venue and paper type for Accepted and Published Conference and Journal papers. Keep distinctions and eligible JCR badges visible. Preserve the actual status in the Catalog and JSON-LD. Recheck both languages after a transition. |
| Research Network | Recompute from the Catalog, Collaborator and Institution Registries. The same ID moves from early-stage to Accepted / Published and deduplicates across institutions. Verify affected collaborator links, filters and exports. |
| Academic Horizon and Calendar | Preserve verified past records in Horizon and Archive. Calendar projects only verified, approved future and ongoing milestones. Verify official evidence and the shared Timeline, mobile and fallback views during staging. Protect existing manual and expired managed events, and review dry-run conflicts before writes under the [Calendar activation contract](academic-calendar-activation.md#future-only-scope). |
| Archive and media | Preserve historical entries and their links. Confirm the active card and old media URL aliases during staging and after publication. The Pages build indexes existing media before rendering static HTML, so a source video can provide a generated poster and MP4 without committing generated files or changing the source Catalog teaser. |
| Static HTML and SEO | Stage the same authoritative data for fallback counters, news, cards and verified JCR text. JSON-LD carries acceptance/publication status and emits DOI only when supported by the published record. |
| Web Assets and CMLab OS | The existing Web Assets workflow derives publication statistics from deployed public JSON. It can lag the website, and its preprint count includes the Catalog type. CMLab OS joins on the numeric publication ID. Deployment of the website does not require editing either external system. |
| Release Discovery | The [existing discovery workflow](publication-release-discovery.md) produces evidence-backed candidates. PI acceptance and the final publisher record still need editorial verification. |

## Public visibility and review anonymity

Preprints / Under Review counts every public Catalog entry typed Preprint, including permission-cleared Manuscripts without arXiv links. Adding an arXiv URL to the same record leaves the count unchanged. Changing the type at Conference or Journal acceptance moves that record into Peer-reviewed. Keep the stable ID. Maintain Manuscripts in Preparation separately in `data/research-output.json` from PI-supplied aggregate counts for work without individual Catalog records. An acceptance or metadata change never adjusts that aggregate automatically.

Publication status and permission to publish are independent. Confirm PI authorization and the current edition and track policy before placing a title, authors, abstract, media, demo, project page, repository metadata, preprint, news, or submission-related material on any public surface. An absent arXiv URL says nothing about permission. Use the [SIGGRAPH 2027 anonymity policy](https://s2027.siggraph.org/anonymity-policy/) and [Technical Papers instructions](https://s2027.siggraph.org/program/technical-papers/) for that edition. The Conference Registry's existing SIGGRAPH 2027 evidence records a restriction from January 14 until conditional decision on identified web listings, repositories and promotion, with a limited preprint timestamping exception that preserves the submission's anonymity. Recheck the official source before a real registration. Use the exception only as expressly defined. Keep restricted work and submission metadata entirely out of the public repository and Git history, HTML, JSON, JavaScript, feeds, SEO, sitemap, images, News, Network and Web Assets. Keep general preparation counts separate from venue submissions.

## Verification and recovery

Before approval, verify the source and permissible public fields. Inspect the exact Catalog and News changes, including stable IDs, numbering, media and links. Existing entries follow the same venue and evidence checks as new entries. Keep fixtures and private source evidence outside Pages inputs.

Run the Python and Node suites, Catalog/JCR validation and Pages Input Boundary. Pages Packaging and JCR Validation exercise structured transitions and browser behavior with local fixture data. Verify that Conference links reach the intended Edition. Check that distinction badges show the award name and that detailed disclosures show Registry-verified rates with their defined populations or a labeled PI-confirmed historical rate under the Design & Content Consistency contract. Review missing Edition diagnostics. An unmatched or ambiguous identity must be resolved in the Registry. Registry fetch/evaluation failures preserve basic cards and log a distinct browser diagnostic.

After merge, verify the Pages run and the public JSON, card anchor, badge and popover, Overview, both homepages, Research Network and static fallback. If browser infrastructure times out, inspect the job and retry the same checks. If data or output differ, correct the source and rerun the relevant CI before deploying the correction. Keep the last successful deployment as the verification baseline until the public result matches.

### Close out external publication statistics

When a Catalog change affects the [Publication Statistics snapshot](public-data-interfaces.md), complete this check as part of the approved publication work without waiting for a separate PI instruction.

1. Confirm that Website Pages deployed successfully and that the live Catalog yields the expected counts under the existing type-based policy.
2. Compare those counts with both `data/publication-stats.js` on Web Assets `main` and the public JS feed. If both already match, no refresh is needed.
3. If the Web Assets snapshot is stale and no sync has started since the Website deployment, the feed is waiting for its scheduled refresh. Run the existing [Sync CMLab publication statistics workflow](https://github.com/CMLab-Korea/cmlab-web-assets/actions/workflows/update-publication-stats.yml) manually on `main`. If a post-deployment run is already in progress, wait for its result. The six-hour schedule remains in place.
4. If sync fails, inspect the run logs, address the recorded cause within the approved scope and retry the existing workflow. A successful run with stale repository data calls for checking the Catalog served at fetch time and the workflow's count output. If only the public feed is stale, check the Web Assets Pages build for the updated snapshot commit and wait for the published response.
5. Close the lifecycle once the live Website Catalog, Web Assets `main` and public feed agree. Record the Website deployment completion, the sync and Web Assets Pages run links when applicable, and the UTC time the live feed was verified.

If permissions or a service outage block sync or verification, keep the successful Website deployment in place. Report external synchronization as pending with the observed failure and the steps to resume from the last verified stage.
