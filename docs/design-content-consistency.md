# Design & Content Consistency

Apply this contract to new and updated papers, news, awards, talks, projects and gallery entries. Catalog, Conference and Journal registries, News, People and Project data remain authoritative for their respective records. Presentation never changes IDs, lifecycle values, original bibliographic text, historical evidence or calendar eligibility.

## Dates and periods

Keep ISO values and the recorded precision in data and machine-readable markup. English uses 15 Dec 2026, Dec 2026, 2026, Mar 2019 – Feb 2023, and Sep 2023 – Present. Korean uses 2026. 12. 15., 2026년 12월, 2026년, 2019년 3월 – 2023년 2월, and 2023년 9월 – 현재. Use 24-hour time with a middle dot after the date. Apply a timezone only when known. Compress same-month ranges as 20–24 Jun 2027. Preserve month-only EN News display and exact-date sort order. Keep Korean headline data available and omit the Recent Updates section from the independent Korean landing page. Timeline axes may retain their compact labels. Treat AoE dates as date labels and keep exclusive end dates in the underlying ranges. Do not run formatters over official titles, identifiers, semesters, paths or ambiguous historical prose. Check existing numeric dates against organizer records, News and Gallery before choosing an interpretation. Chronological position can suggest a date for review. Record whether an exact historical date came from the PI or from independently corroborated evidence. People entries use the English date standard; CI rejects dotted or slashed day/month dates in those records.

JavaScript `assets/js/presentation.js` and Python `scripts/presentation.py` format civil values without interpreting a partial value as an instant. Use the same policy in runtime and staging. Where People entries are authored in HTML, use explicit ISO datetime attributes when the original date is established.

## Distinctions and metrics

Use the shared Publications badge and SVG sprite. Oral uses the gold trophy, Highlight the purple award ribbon, and Reviewer Award and Cum Laude the neutral award ribbon. News distinction tokens are explicit. Generic News highlighting does not imply a publication distinction. People shows selection percentages on compact achievement cards beneath one group icon and label. Publications and EN News keep name-only badges with selection percentages in their disclosures. Academic Horizon retains the conference-level statistics and evidence. Reviewer cards show a percentage only after validation of the official source, the recipient, and either the exact official Top wording or the matched population and selection count.

Keep academic badges compact and baseline-aligned in static and enhanced News. Oral, Highlight and Outstanding Reviewer use the same shared typography, icon size, padding and border regardless of whether the badge appears in a link, native disclosure or enhanced button. Keep the existing JCR metric badge at its compact scale and preserve its touch target. Headline link and emphasis styles apply to prose. Page-specific People achievement cards retain their own sizing.

Acceptance Rate uses the Registry track and submission denominator at one decimal. Distinction selection rates use their named population at two decimals. Do not describe a selection share as a rank. Preserve JCR display precision and the existing S2Journal IF(%) definition. Use Top only for a verified ranking or the approved JCR metric. Match edition, track and distinction before showing a reviewed rate. A verified distinction may appear without a rate. Keep reviewer awards separate from paper counts, and withhold a percentage when its population or methodology cannot be verified. Keep original figures and citation history in the [evidence audit](design-content-consistency-audit.md#evidence-reconciliation). Revisit pending figures in a focused evidence update once the official source and the relevant recipient or paper can be confirmed.

For named Oral and Highlight papers, a PI-confirmed historical rate may be shown when the public Registry does not supply a verified selection rate. Record the approved percentage and evidence class in the paper’s `historical_distinction_rate` field. Keep private correspondence and personal information outside this repository. Keep the original precision and omit unverified counts, denominator definitions and Track claims from the disclosure. Use the paper ID to reference the same detail from related News. If a corresponding public source is later verified, add it to the Registry and prefer the verified Registry rate. Reviewer Award percentages retain their separate public evidence requirement.

Reuse native disclosure for static details and the existing metric popover for enhanced keyboard, pointer and touch interaction. Keep evidence links and the verification date accessible.

## Status and links

Keep Accepted, Published, Preprint and Manuscript separate from event/project phases and evidence status. Render each in its existing context and avoid redundant badges. Use Paper, Project, Code, Conference, Official Site, Policy, Guidelines, Statistics, Source and DOI for their respective destinations. Conference links inside Publications lead to a real Edition anchor. Keep external link semantics and target behavior.

## Verification

Run Python and Node regressions, registry validation, JCR validation, Pages Input Boundary and Pages packaging. Verify static and dynamic English/Korean labels, responsive themes, keyboard and touch interaction, hidden-paper and edition anchors, and JavaScript-disabled navigation. Verify Safari or WebKit independently when available. Keep QA captures outside Pages inputs. Source-policy, Calendar and automation changes require their existing operational approvals.
