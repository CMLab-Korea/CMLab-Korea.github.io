# Design & Content Consistency v1.0 review

Baseline production main was `a60ce78e341f79c5fb8cbce97c57d94bce44d140` with a successful Pages deployment. Open PRs #28 and #70 were outside this review. This report records observed presentation and evidence decisions for the [operating contract](design-content-consistency.md).

| Surface | Date and status | Distinction and metric | Icons and links |
| --- | --- | --- | --- |
| EN Home, recent/full News | Month/year; ISO retained; categories and filtering retained | Shared designation and separate acceptance/selection disclosures | Existing News sprite and source URLs |
| KO Home | Localized month/year; original dates and Selected Work kept | Shared badge and Registry-controlled news | Same sprite and labels in staged markup |
| Publications | Existing lifecycle and year labels retained | Name-only Oral and Highlight, verified selection detail, existing JCR | Conference in the resource row, reached by stable Edition anchor |
| Additional Research Outputs | Day-level ISO format; staged fallback added | Output identifiers and bibliographic dates preserved | Existing Paper, DOI and official resources |
| People | Month ranges and known exact presentations | Common distinction and award badges; historical proportions removed from default text | Existing award, publisher and project links |
| Academic Horizon | Civil/date labels and KST syntax; tracking and exclusive end retained | Existing archive metrics and selection definitions | Existing disclosure and evidence links |
| Projects | Project periods and timeline detail; phase logic preserved | Funding and evidence distinctions retained | Existing links and anchors |
| Research Network | Reviewed coverage and status group labels | Join and aggregation unchanged | Existing export and collaborators |
| Lab Life / Gallery | Day/month precision and explicit inclusive ranges | Existing categories | Existing gallery icons and media links |
| Teaching | Reviewed semester codes; kept in their instructional context | Existing instructor recognition and course notes preserved | Existing course links |
| Join / Collaborate / Research legacy entry | Reviewed informational and recruitment content; no affected dates | No applicable metric changes | Existing calls to action and routes |

## Evidence reconciliation

The Cloud outbound proxy returned HTTP 403 before the organizer servers could respond. This prevented independent inspection of the additional PDFs and rosters. It provides no evidence that the historical figures are wrong. The organizer wording relayed in the review request is attributed below, and the verified award names and existing source links remain visible.

| Item | Previous display | v1.0 presentation | Evidence and population |
| --- | --- | --- | --- |
| ICCV 2021 Outstanding Reviewer | top 5% | Award only | [Official reviewer page](https://iccv2021.thecvf.com/outstanding-reviewers); denominator unverified |
| CVPR 2024 Outstanding Reviewer | top 2%, News 2% | Award only | [Program guide, p. 6](https://media.eventhosts.cc/Conferences/CVPR2024/CVPR_main_conf_2024.pdf#page=6). PI relayed “Top 2%” and 9,872 reviewers. Candidate: **CVPR’24 · Top 2%**, pending direct confirmation of guide wording and Jihyong Oh’s name in the award roster. |
| ICCV 2025 Outstanding Reviewer | top 3%, News 3% | Award only | [Program guide, p. 7](https://media.eventhosts.cc/Conferences/ICCV2025/iccv25_main_program.pdf#page=7). PI relayed “Top 3%” and 11,859 reviewers. Candidate: **ICCV’25 · Top 3%**, pending direct confirmation of guide wording and Jihyong Oh’s name in the award roster. |
| CVPR 2026 Outstanding Reviewer | top 6.1%, News 6.1% | Award only | PI relayed 1,545/25,149 (6.1% as displayed) from [p. 3](https://media.eventhosts.cc/Conferences/CVPR2026/CVPR_main_conf_2026_15.pdf#page=3) and 17,491 reviewers from [p. 8](https://media.eventhosts.cc/Conferences/CVPR2026/CVPR_main_conf_2026_15.pdf#page=8). Cohort definitions unresolved. Use a selection share only if the award numerator and its matched denominator are verified. |
| ECCV 2026 Outstanding Reviewer | 6.37% | Award only | 782/12,280 is a nonofficial lead. The [organizer site](https://eccv.ecva.net/Conferences/2026) and [committee page](https://eccv.ecva.net/Conferences/2026/ProgramCommittee) were inaccessible. An organizer program, opening remarks or award source identifying the selected and eligible cohorts is still needed. |
| CVPR 2024 FMA-Net | 0.78% | Oral, selection 0.78% in detail | Main, 90/11,532 submissions; [Registry source](https://cvpr.thecvf.com/media/cvpr-2024/Slides/32147.pdf#page=26) |
| ICCV 2021 XVFI | 3% | Oral, selection 3% in detail | PI-confirmed historical evidence. The [organizer overview](https://iccv2021.thecvf.com/overview) is a public source candidate. No numerator, denominator or Track claim is shown for this rate. |
| ICCV 2019 Deep SR-ITM | 4% | Oral, selection 4.63% in detail | Main, 200/4,323 submissions; [Registry source](https://iccv2019.thecvf.com/files/guides/ICCV_2019_Main_Conference.pdf#page=4); historical Catalog wording retained |
| CVPR 2026 MoRel / EcoSplat | 3.6% | Highlight, selection 3.6% for each paper in detail | PI-confirmed historical evidence. The [organizer material](https://cvpr.thecvf.com/Conferences/2026/News) is a public source candidate. No numerator, denominator or Track claim is shown for this rate. |
| ICCV 2025 DiffPS | 2.35% or Top 2.34% | Highlight, selection 2.34% in detail | Main, 263/11,239 submissions. 263/2,701 accepted papers is a separate population. [Registry source](https://media.eventhosts.cc/Conferences/ICCV2025/iccv25_main_program.pdf#page=3) |

## Historical People dates

All ten historical dates are resolved. The PI supplied eight exact dates. A29 and A30 were resolved by matching the session or paper to the Gallery event interval. The earlier Cloud proxy HTTP 403 prevented independent verification of the linked organizer and newspaper pages.

| ID | People event | Original | MM.DD.YYYY | DD.MM.YYYY | Existing link and corroboration | Final display and ISO date | Evidence status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A30 | KAIA Summer Conference session 2-2, Beyond Recognition: Vision-Language Models for Visual Restoration and Creation | 08.07.2026 | 7 Aug 2026 | 8 Jul 2026 | [Organizer](https://aiassociation.kr/Conference/ConferenceView.asp?AC=0&CODE=CC20260501&CpPage=#CONF); [Gallery L36](../data/gallery.json) identifies session 2-2 within 6–7 Aug | 7 Aug 2026 (`2026-08-07`) | Gallery-confirmed |
| A29 | KCCV 2026 Oral 7, MoRel | 08.05.2026 | 5 Aug 2026 | 8 May 2026 | [Program](https://kcvs.kr/?act=info.workshop&pseq=9&pcode=schedule_2026); [Gallery L35](../data/gallery.json) identifies the MoRel oral, Oral 7 image and 3–5 Aug interval | 5 Aug 2026 (`2026-08-05`) | Gallery-confirmed |
| A20 | SKKU invited talk, AI기반 미디어 화질 복원과 개선 | 04.10.2026 | 10 Apr 2026 | 4 Oct 2026 | [SKKU seminar notice](https://meta.skku.edu/meta/seminar.do?mode=view&articleNo=216226); 10 Apr fits the surrounding February and May entries | 10 Apr 2026 (`2026-04-10`) | PI-confirmed |
| A18 | Beyond the Screen: AI × Metaverse Film Production, second winter intensive program | 02.03.2026 | 3 Feb 2026 | 2 Mar 2026 | People identifies the host without a public event URL; the winter program and adjacent entries favor February | 3 Feb 2026 (`2026-02-03`) | PI-confirmed |
| A13 | Reality to Metaverse + AI, Zhejiang–CAU intensive program | 07.11.2025 | 11 Jul 2025 | 7 Nov 2025 | People identifies the host without a public event URL; 11 Jul fits between A14 (14–15 Jul) and A12 (24 May) | 11 Jul 2025 (`2025-07-11`) | PI-confirmed |
| A3 | IPIU 2024 Young Researcher Session, Handling Real-World Videos in Computer Vision Tasks | 02.01.2024 | 1 Feb 2024 | 2 Jan 2024 | [IPIU program link in People](http://www.ipiu.or.kr/?act=info.page&pcode=sub04); no dated match in News or Gallery | 1 Feb 2024 (`2024-02-01`) | PI-confirmed |
| A2 | SKKU invited talk, Handling Real-World Videos in Computer Vision Tasks | 08.05.2023 | 5 Aug 2023 | 8 May 2023 | [SKKU event notice](https://meta.skku.edu/meta/notice.do?mode=view&articleNo=156104); no dated local match | 8 May 2023 (`2023-05-08`) | PI-confirmed |
| M8 | CAU Newspaper faculty column, What Should We Teach in the Classroom in the Age of AI? | 10.12.2026 | 12 Oct 2026 | 10 Dec 2026 | [CAU Newspaper](https://news.cauon.net/news/articleView.html?idxno=43948); 12 Oct fits between the surrounding May and October entries | 12 Oct 2026 (`2026-10-12`) | PI-confirmed |
| M6 | CAU News coverage of CVPR 2026 | 03.05.2026 | 5 Mar 2026 | 3 May 2026 | [CAU News](https://news.cau.ac.kr/cms/FR_CON/BoardView.do?MENU_ID=10&SITE_NO=5&BOARD_SEQ=1&BBS_SEQ=9377); CMLab's February acceptance announcement is a separate publication | 5 Mar 2026 (`2026-03-05`) | PI-confirmed |
| M3 | CAU News coverage of CVPR 2025 | 03.07.2025 | 7 Mar 2025 | 3 Jul 2025 | [CAU News](https://news.cau.ac.kr/cms/FR_CON/BoardView.do?MENU_ID=10&SITE_NO=5&BOARD_SEQ=1&BBS_SEQ=8584); CMLab's February acceptance announcement is a separate publication | 7 Mar 2025 (`2025-03-07`) | PI-confirmed |

## Academic evidence follow-up

The candidate reviewer presentation pairs the neutral Award badge with a sourced conference-level label. Top wording is reserved for the organizer’s explicit ranking language. A verified selection share uses its named reviewer population. Oral and Highlight retain name-only badges and show a selection share in a detail disclosure when supported. Approve public reviewer percentages after direct source and recipient checks. The five pending Reviewer Award entries remain follow-up candidates. The PI separately confirmed the historical Oral/Highlight percentages above from official conference correspondence or calculations based on it. The approved percentages are recorded as historical evidence. Publicly verified Registry figures retain priority and their existing counts. Preserve the private correspondence outside the public repository.


## v1.0.1 follow-up

- People previously appended a staged per-paper badge to already badged group paragraphs. The generated disclosure and its runtime block wrapper separated the badge from the paper under narrow widths. Grouped compact cards now show one icon per paper distinction group, a paper link, conference year and a directly visible selection rate with its existing evidence. Reviewer recognition has one linked card per edition.
- The 2026-12-20 Cloud attempts to access the ICCV 2021 reviewer roster, CVPR 2024 and 2026 program guides, ICCV 2025 program guide, and ECCV 2026 committee materials all returned HTTP 403 through the proxy. All five remain without public rates. For CVPR 2024 and ICCV 2025, verify the exact official Top language alongside recipient confirmation. For CVPR 2026, determine which reviewer cohort applies. For ECCV 2026, require an official source. Proxy denial does not resolve the evidence.
- The SIGGRAPH 2027 official anonymity page and technical-papers page also returned HTTP 403 on 2026-12-20. The existing Registry evidence describes January 14 through conditional decision and the narrow timestamping-preprint exception. Current wording could not be independently rechecked in Cloud. Follow the [visibility contract](publication-lifecycle.md#public-visibility-and-review-anonymity) at registration.
- The Korean landing page omits Recent Updates in both source and staging. News, including the Korean translation fields, remains intact. EN News behavior is unchanged.
- Home and Publications use all 14 public Preprint-type records, including two public Manuscripts, matching Web Assets. The PI-supplied preparation count is four and remains separate. There are 31 peer-reviewed records (22 conference and nine journal) in the 45-record Catalog. Research Network remains a separate, relation-based count.
