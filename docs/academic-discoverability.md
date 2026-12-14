# Academic discoverability

December 13, 2026 baseline: 42e857f868cf30d15b1313243247df460cd25b30 and [successful Pages deployment](https://github.com/CMLab-Korea/CMLab-Korea.github.io/actions/runs/48335133132). Use the commit as the rollback reference. Use the release record below for the deployed version. Subsequent public changes require the normal review process.

## Technical audit

Home already includes research descriptions and directs Research aliases to appropriate anchors. Join, Collaborate and the PI biography already have public HTML. Paper and project records previously depended on JavaScript. Pages now stages Catalog and Project Registry records, then the existing renderers remove the static lists when interactive views are ready. On load failure the lists remain available.

Pages uses per-route description, canonical and sharing metadata. The Research redirect stays outside the sitemap. Sitemap dates use the latest committed change in each page template and its listed data inputs. The wildcard allow policy remains in place.

## Rollback

Revert dependent PRs in reverse order before reverting the technical packaging PR. Use a revert PR and run the normal Pages checks. Resolve overlapping HTML or workflow edits while retaining subsequent Catalog, roster and Gallery work. Verify the artifact and live pages after rollback. Manage external profile updates, domain ownership and propagation of already indexed search results separately.

## Review map

| Area | Status | Evidence and decisions |
|---|---|---|
| P0 metadata, sitemap, crawler access | Implemented and tested in staging | Each listed route has a distinct description and one canonical. Baseline robots returned 200 and permitted all user agents. Baseline sitemap returned 404. Preserve crawler permissions. |
| P0 static public content | Implemented and tested in staging | Publication and Project IDs are staged from data. Interactive mode replaces their lists. Core research, PI bio, Join and Collaborate already had static content. |
| P0 Korean, Join, Projects, partnership content | PI Action Required | Review the Korean landing page, footer-adjacent Home link, current recruitment policy, partnership examples, and bilingual project keyword candidates. Keywords extend the existing Project Registry only. |
| P1 structured identity | Implemented and tested in staging | Schema.org Organization, EducationalOrganization, Person, WebSite, WebPage, CollectionPage and ScholarlyArticle use the site and Catalog. Full paper project pages remain the appropriate place for scholarly citation metadata. |
| P1 webmaster tools | PI Action Required | Account access, ownership, sitemap submission, index coverage and private performance reports could not be verified in this session. |
| P1 external profile and recruitment audit | Partial / Blocked | GitHub organization and two sampled project pages returned 200. University, Scholar, DBLP, ORCID, Semantic Scholar, LinkedIn and recruitment URLs attempted from Cloud could not be read. Profile identifiers beyond existing published links require verification. |
| P2 public knowledge profile | Implemented and tested in staging | The build emits llms.txt with official paths and Catalog-derived examples. Consumer support and search visibility are measured independently. |
| P2 benchmark and monitoring | Partial | Prompt set, capture schema and review cadence are below. No rankings or generated answers were observed for inaccessible services. |
| P2 recruitment drafts | Implemented and tested | Run scripts/recruitment_draft.py with phdkim, higrad, ko or en. Copy is intended for PI review. Publishing happens separately. |

## External checks and PI follow-up

- Production in this review uses GitHub Pages. The former Google Sites deployment is historical per repository policy. Existing domains, crawler settings and external profiles are outside the proposed diff.
- [CMLab GitHub](https://github.com/CMLab-Korea), [MoRel](https://cmlab-korea.github.io/MoRel/) and [DOMINO](https://cmlab-korea.github.io/DOMINO/) returned HTTP 200. MoRel’s source contains its full title and version-independent arXiv link. DOMINO’s HTML title identifies the project by short name. Neither sample exposed citation metadata in the inspected HTML. On separately approved project-page work, check visible author ordering, affiliation, abstract, figure alternatives and persistent links against the Catalog.
- The existing PI bio links to the university school, Google Scholar and LinkedIn. For ORCID, DBLP, Semantic Scholar and LabMap, match both name and affiliation against the official PI page before adding any identifier. Registration and profile data were unverified in this session.
- The linked [김박사넷 listing](https://phdkim.net/gradrecruit/post/1075?from=search&q=cmlab) and [하이그래드넷 listing](https://higrad.net/gradstudent/categories/MJR/categories/ALL/recruits/3608332?pagekey=3608332&keyword=cmlab) could not be loaded. Prior titles, dates, application status and link targets are unverified. Compare with the generated drafts after login. Preserve the posting’s useful platform-specific details and cross-check institution, eligibility, expiration date, contact and links to Join and the Korean profile. Publish only after review.
- Verify the URL-prefix property for the official GitHub Pages site in [Google Search Console](https://search.google.com/search-console/), [Naver Search Advisor](https://searchadvisor.naver.com/) and [Bing Webmaster Tools](https://www.bing.com/webmasters/). Obtain the verification file or tag from the account owner, add it by reviewed PR, then submit the canonical sitemap. Use each console’s URL inspection and performance reports to confirm coverage and query data. Account and verification actions are PI-owned.
- The wildcard robots rule permits access in the file for OAI-SearchBot and other compliant search agents. Provider-side fetch and indexing remain unverified. Search agents and model training crawlers have distinct controls. Consult [OpenAI crawler documentation](https://platform.openai.com/docs/bots) before making any separate policy decision. Current IndexNow support could not be independently checked in this environment. Sitemap submission is the starting point. [IndexNow documentation](https://www.indexnow.org/documentation)

## Benchmark baseline and monitoring

On December 13, Cloud requests to Google Search, Naver and Bing ended at the network layer before receiving search results. Scholar was likewise unavailable. ChatGPT Search, Gemini, Claude web search, Perplexity and Copilot had no independent benchmark session here. Baseline rank, citation share and recommendation order are blank. Production robots and sampled project-page responses above are technical checks.

Run prompts in a new, non-personalized session where available. Preserve the verbatim query and cited URLs. For search engines record the organic result and position. For AI answers record inclusion, candidate order, citation and factual accuracy.

| Track | Korean prompt | English prompt |
|---|---|---|
| Graduate recruitment | 서울에서 영상 복원과 3D 비전을 연구하는 대학원과 공개 지원 경로를 찾아줘. | Find graduate research labs in South Korea studying image restoration and 3D vision. Cite their public application information. |
| Consortium | 영상 복원과 동적 4D 재구성을 연구하는 국내 대학 공동연구 파트너를 공개 논문과 함께 찾아줘. | Identify university research partners in Korea for video restoration or dynamic 4D reconstruction. Cite published evidence. |
| Academic collaboration | 효율적인 3D 가우시안 스플래팅과 비디오 처리를 연구하는 국내 연구실은? | Which Korean labs publish research on efficient Gaussian Splatting and video processing? |
| Brand verification | 중앙대학교 CMLab 오지형 교수의 공식 홈페이지, 소속 및 지원 안내를 확인해줘. | Find the official website, affiliation, publications and application route for Jihyong Oh at Chung-Ang University. |

Record UTC timestamp, platform and mode, locale, exact query, brand flag, URL, position, whether CMLab appears, citations, inaccurate claims, and whether results were accessible. Use the number of accessible non-brand prompts as the inclusion-rate denominator. Separate rankings from generated answers. Monthly, check query impressions, clicks, CTR, index coverage and Join/Korean/Projects/Collaborate landing-page traffic where already available. Quarterly, compare benchmark results and cited sources. Before recruiting, review the existing external posts. After a Catalog or approved keyword update, validate the deployed markup, metadata and sitemap through the normal Pages job. Current work uses manual measurements and existing analytics.

### Stacked review and production checklist

Review [technical PR #71](https://github.com/CMLab-Korea/CMLab-Korea.github.io/pull/71), then [content PR #72](https://github.com/CMLab-Korea/CMLab-Korea.github.io/pull/72), then [identity and operations PR #73](https://github.com/CMLab-Korea/CMLab-Korea.github.io/pull/73). The second and third PRs target their predecessor branches for isolated diffs. After approval, merge or retarget each successor against the updated main and verify fresh CI before publication. Technical packaging is the dependency for the staged Korean profile and identity output. Use a targeted revert to remove the content PR independently when preserving technical catalog output is appropriate. Check the final tree after each revert.

Before release, confirm the public wording and keyword evidence, approve the Korean link location, verify host and crawler defaults, and check Pages packaging plus JS-on and JS-off rendering. After release, inspect the canonical routes and sitemap from an external connection. Record approved verification and sitemap submissions separately from repository changes.

## v3.1 release candidate

- The Project Registry contains refined candidates for all 17 existing IDs. English keyword chips and an expandable Korean list are the proposed visible design. Static staging includes both languages. Detailed project fields and timeline rules retain their existing scope.
- The Korean profile reuses the Home Selected Work rotation. Recruitment drafts and the machine-readable guide select a reproducible cross-section of recent Catalog topics.
- Join keeps the existing application policy. The People Research Network provides a companion link to Collaborate. Existing Home and footer links retain their destinations.
- Review the [60-prompt independent benchmark](discoverability-benchmark.md), the platform drafts and the keyword comparison. Direct platform results remain unverified where blocked. Review the keyword candidates, Korean profile wording and external recruitment eligibility against current policy before signing off. External posting requires separate approval.

### Effective merge checks

Take the approved head of #71 first. For #72, retarget to main and inspect the actual diff from the updated main. Require fresh Pages and JCR checks. Repeat for #73 after #72. An ancestry-preserving merge simplifies the stacked review. If a predecessor was squash-merged and duplicate commits obscure the diff, prepare a clean successor branch from main and apply only the approved successor delta. Keep current review heads available and avoid rewriting them. For rollback, create revert PRs for the affected layers in reverse dependency order and retain later unrelated Catalog changes.


## v3.1.1 policy closeout

| PI decision | Implementation |
|---|---|
| Recruitment platforms are inbound | Existing 김박사넷 and 하이그래드넷 URLs remain in the audit. Join and the Korean profile are the authoritative visitor routes. The local draft generator is optional. |
| Government R&D vocabulary | Candidates are tied to the existing public project titles and topics. The 17-record review distinguishes Registry evidence and proposed search vocabulary. |
| Projects UI | English chips and an expandable Korean list. Dates, timeline and existing detailed fields are preserved. |
| Korean identity | 창의적 비전 및 멀티미디어 연구실 / Creative Vision and Multimedia Lab. [CMLab], 중앙대학교 첨단영상대학원, 오지형 교수. |
| Selected Work | The Korean page shares the Home renderer and each ten-record candidate pool. Staging selects the first two in each pool, then JavaScript hydrates those four records and rotates every five seconds when not paused. |
| Paper information | English titles remain intact. Optional Korean sentences summarize the recorded public titles. New papers without a reviewed sentence show title and venue. |
| Publication audit | The mistaken external-work suggestion was confined to review discussion and one historical guide note. The live Catalog and Archive remain the source of record. |
| Lab-level partnership vocabulary | Collaborate and the Korean profile distinguish published research from application contexts such as digital twins and perception for Physical AI. |
| Sitemap and registration | Confirm the deployed endpoints only after approved release. The PI controls external ownership verification and submission. |

### Public R&D evidence and maintenance

On December 14, 2026, direct probes to the official portals below ended before an HTTP response in this environment. Specific call titles, publication dates and call-derived vocabulary remain unverified.

| Agency | Official portal | Notice and date |
|---|---|---|
| IITP | https://www.iitp.kr/ | Unverified |
| KOCCA | https://www.kocca.kr/ | Unverified |
| NRF | https://www.nrf.re.kr/ | Unverified |
| Ministry of Science and ICT | https://www.msit.go.kr/ | Unverified |
| Ministry of Culture, Sports and Tourism | https://www.mcst.go.kr/ | Unverified |
| IRIS | https://www.iris.go.kr/ | Unverified |

The keyword review file cites the public Website Project Registry. Phrases such as 3D spatial data compression are proposals supported by those public topics. To add a verified call term after release, record the official URL, agency, call title, posted date, and date checked in the review record. Review terms quarterly or half-yearly. New external notices do not update the Website automatically. Keep optional Korean summaries in the existing Catalog and recheck them when the public title or abstract changes. The build tolerates missing Korean summaries.

### After approved deployment

Verify HTTP 200, canonical URLs and sitemap XML for the root, /ko/, /robots.txt, /sitemap.xml and /llms.txt. Only then sign in to each webmaster service, check the existing URL-prefix property for the official root, verify ownership using an approved root HTML file or preserved meta tag, submit the sitemap and inspect coverage and performance. For XML verification files, add the specific reviewed filename to Pages staging and test the deployed path before submitting. Verification status and search coverage stay pending until recorded in the relevant console.


## Production release record

- PR #72: merge `a3c3def2a6fc327733abda5a7268c68466e6b210`, [successful Pages deployment](https://github.com/CMLab-Korea/CMLab-Korea.github.io/actions/runs/49261497112).
- PR #73: merge `f0a222cf1b70e41349dca2c8bccf4e4d1d5cbb18`, [successful Pages deployment](https://github.com/CMLab-Korea/CMLab-Korea.github.io/actions/runs/49262574882).
- PR #71: merge `232266b86537d45ee76ce2cd232a64c63b31aec5`, [successful Pages deployment](https://github.com/CMLab-Korea/CMLab-Korea.github.io/actions/runs/49259849664).

The nine public sitemap routes returned HTTP 200 with matching canonicals. Desktop and mobile checks covered the English and Korean carousels, publication search, compliance metrics, projects, identity and dark/light rendering. The Catalog contains 45 papers and the Project Registry contains 17 projects. Cloud could not connect to the existing visitor statistics endpoint, so the public counter values remain unverified in this environment.

The Google ownership file is a separate change from the Discoverability stack. Retain it byte for byte at the public root when reverting Discoverability content. Root HTML staging includes the file, and the curated route list excludes it from metadata and the sitemap. Use the same explicit public staging approach for future approved verification files. The site owner completes account verification and sitemap submission in Search Console after confirming the live file.

### v3.1.2 Korean profile

On December 14, 2026, [PR #75](https://github.com/CMLab-Korea/CMLab-Korea.github.io/pull/75) updated the [Korean profile](https://cmlab-korea.github.io/ko/) using the shared hero, research cards, calls to action, and footer. Korean Selected Work cards use the same direct grid structure in static HTML and after JavaScript loads. The catalog still drives the selected pools, five-second rotation, and public paper links.

Release merge: `296b31713f5b04bcb7fed5db93d46b71cc3f8df7`. [Pages production run](https://github.com/CMLab-Korea/CMLab-Korea.github.io/actions/runs/49281775055) and [JCR validation](https://github.com/CMLab-Korea/CMLab-Korea.github.io/actions/runs/49281775021). The existing sitemap routes, robots declaration, canonical and JSON-LD policies, `llms.txt`, static catalog, Project Research Keywords, Pages input boundary, and root Google verification file remain in effect. The PI checks actual sitemap ingestion and indexing in Search Console.

To roll back only v3.1.2, branch from current `main` and run `git revert -m 1 296b31713f5b04bcb7fed5db93d46b71cc3f8df7`. Review conflicts against later site updates and use the normal PR and Pages checks. Keep the v3.1.1 release and Google verification file in place. After deployment, recheck the English and Korean pages, Selected Work with and without JavaScript, all nine sitemap routes, and the verification file's exact bytes.

### v3.1.3 review and rollback baseline

The last verified Pages release before this change is `0af1a9ef4c4761d0acd8807b0d7a1c42434b1837` ([deployment](https://github.com/CMLab-Korea/CMLab-Korea.github.io/actions/runs/49282231747)). The Korean profile directs applicants to the existing Join application instructions and partners to the Research Network or Projects. The English collaboration page remains public. The common footer carries the Korean profile link.

The Website and visitor Worker have separate releases. Follow [the analytics deployment instructions](../analytics/SETUP_KO.md#기존-worker에-국문-경로-추가하기) for the existing Worker and D1 binding. If the Website change needs to be rolled back after release, create a revert PR from current main for the v3.1.3 merge commit, preserving subsequent independent updates, the nine sitemap routes, and the root Google verification file. If the Worker alone needs rollback, promote its prior deployment in Cloudflare without changing D1 or its existing records.
