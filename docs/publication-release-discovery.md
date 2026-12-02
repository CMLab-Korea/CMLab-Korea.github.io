# Publication release discovery

`scripts/sync_publications.py` already applies editor-supplied news updates, assigns catalog numbers and moves local media on approved acceptance. Release discovery is a separate upstream step for public links. It updates an existing publication by ID, uses the same catalog rule to display Manuscript or Preprint and leaves acceptance, news and media promotion to the existing workflow. See the [CMLab OS join](public-data-interfaces.md#cmlab-os-publication-join).

Run a read-only scan with:

```sh
python3 -B scripts/discover_publication_releases.py --report /tmp/publication-release-discovery.json
```

On main, **Discover public publication releases** runs at 06:23 KST daily. Its manual dispatch defaults to dry run. The run summary and seven-day artifact hold only candidate public URLs, corresponding evidence URLs, publication IDs and provider error status. Review Required candidates are excluded from catalog proposals. Review candidates and upstream gaps in the Actions summary.

- A public CMLab-Korea Pages project needs the complete catalog title and authors on the page or on a matching public organization README linking to the live page. Short names guide search. A code proposal additionally needs author/institution evidence, an implementation claim, implementation files and a project connection. Placeholder or ambiguous repositories remain in review.
- arXiv searches title terms from existing preprints and manuscripts, including matched external collaborations already in the Catalog. It checks the full normalized title and ordered author names before proposing changes. An arXiv-declared GitHub Pages project needs corroborating title, authors and a backlink to the same arXiv ID. Unavailable or unclear pages remain Review Required. Version updates stay on the same arXiv record. Hugging Face paper matches require the verified arXiv ID. Linked models and datasets require review. Crossref title and authors can suggest a DOI for venue review. Publication discovery never supplies an acceptance decision.
- The scan is restricted to public sources and excludes private, archived and fork repositories. HTTP responses are reused within the run. arXiv requests are batched and spaced at least three seconds apart. Transient server errors and short rate limits receive a bounded retry. A partial run reports unreachable sources and preserves existing data.
- When verified changes exist, the workflow proposes one review PR. A stable fingerprint of publication ID, field and URL suppresses repeated candidates even when a later batch also contains new links or the previous PR has been closed. A pending discovery PR holds new batches until resolved. The job needs repository Actions permission to create PRs. Depending on the repository's GitHub policy, a bot-created PR may need a maintainer to approve or trigger its checks. The job does not merge.
- To confirm a review candidate, use the normal Catalog or publication-news edit. Continue using explicitly approved publication news entries for acceptance and media promotion. Existing URLs and unavailable URL annotations are preserved.
