# CMLab GitHub Website: Codex Handoff / 개발 인수인계

**Current handoff / 최신 운영 기준**

- 유일한 공식 홈페이지는 https://cmlab-korea.github.io/ 입니다. 이전 대학 도메인의 Google Sites는 폐쇄되었으며 과거 출처는 검토 기록으로 보존합니다.
- Website 저장소는 공식 Publication Catalog, JCR Registry, 뉴스, 인물, 프로젝트, 아카이브, 사이트 디자인과 미디어를 관리합니다.
- Web Assets는 공용 브랜드·연구 이미지와 매니페스트, PI Scholar 통계, 공개 논문 카탈로그 기반 파생 통계를 관리합니다.
- Current deployment and editing instructions are in [SETUP_KO](SETUP_KO.md), [README](README.md) and [AGENTS](AGENTS.md). The [public data interfaces](docs/public-data-interfaces.md) document consumer fields and update policies.

## 3. Website information architecture
Navigation: **Home / Research / Publications / People / Join Us / Collaborate**.
Secondary: **Life at CMLab / Teaching**, plus address and contact in footer.
Theme: near black background, navy `#0D207F`, electric blue, restrained ice blue and violet, polished not overanimated.
Research areas: Pixel-Level Intelligence; Video & Motion Intelligence; 3D/4D World Modeling; Generative & Agentic Visual AI.

## 4. Specific owner decisions
- List ONLY currently directly supervised students, excluding 11 legacy co-supervised students from Prof. Eom's lab. The prior 8 graduate + 3 intern counts are snapshots and should be verified.
- Publications: leftmost badge such as CVPR '26, small real teaser GIF/WebP/MP4/poster, metadata and links to the right. Highlight CMLab student first authors and the PI, preserve first/corresponding marks, and show external collaborators/affiliations accurately.
- Collaborators: readable, affiliation-grouped cards; verified institutional logos if legally and practically appropriate. Do not imply formal institutional agreements.
- Distinct Join Us and Collaborate landing pages.
- Home and Publications count records from the Website Catalog. Home loads PI Scholar metrics from Web Assets. Keep credentials out of website code.
- Manual ongoing research topic count = 8.

## 5. Asset migration policy
- Reuse original visuals and demo video from verified CMLab paper pages, GitHub repositories and original lab media. Keep retired Google Sites captures for historical verification only.
- Keep source provenance, licensing and usable alt text. Optimize PNG/WebP posters and MP4 loops for size. Never show illustrative stock images as real CMLab work.
- Keep asset provenance map in `data/media-migration.json` and mark missing media as TODO rather than inventing.

## 6. Review and release
- Verify official catalog edits, links and media with the current Website repository and approved public sources.
- Check desktop/mobile, both themes, search and filters, Scholar and JCR metrics, and Pages packaging on a PR.

## 7. Future everyday operations
- Add student: modify `data/people.json`, images if authorized, test, PR.
- Publish paper: modify `data/publications.json`, verified venue/year/authorship/teaser/media and links, test, PR.
- Update collaborator: modify `data/collaborators.json`, verify affiliation, test, PR.
- Update media: add source, ensure appropriate rights, optimize and link, test, PR.
- Update theme/layout: CSS and page code on a branch, review desktop/mobile, PR.
- Changes to Web Assets automation and DNS require separate authorization.

## 8. Files
`AGENTS.md` provides durable Codex instructions. `README.md` and `SETUP_KO.md` describe current operations. `data/*.json` contains editable content. `assets/css/style.css` and `assets/js/site.js` control styling and interactions. `.github/workflows/deploy.yml` handles GitHub Pages deployment.

## English quick handoff
Build and maintain a publication-rich dark themed CMLab site, with accurate students/collaborators, verified demo media, transparent Google Scholar metrics, and production-quality GitHub Pages deployment. Use only the official site for CMLab operational links. Use PR-based review and maintain `AGENTS.md` as the repository's standing instructions.
