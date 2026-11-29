# CMLab 홈페이지 미리보기 및 배포

## 로컬 실행

저장소 루트에서 `python3 -m http.server 8000`을 실행한 뒤 브라우저에서 `http://localhost:8000`을 엽니다. 별도 라이브러리 설치나 빌드는 필요하지 않습니다.

## 검토

데스크톱과 모바일에서 메뉴, 논문 검색과 필터, 연구 이미지와 영상, 링크를 확인합니다. [검토 기록](REVIEW.md)에 남은 논문, 구성원, 협력자, 뉴스의 출처 확인을 완료한 뒤 게시를 결정합니다. People에는 현재 직접 지도 중인 대학원생과 인턴을 기록합니다.

## 승인 후 배포

1. 승인된 변경을 사이트 저장소 `main`에 반영합니다.
2. Pages의 배포 소스를 아직 설정하지 않았다면 사이트 저장소의 **Settings → Pages → Build and deployment**에서 **GitHub Actions**를 선택합니다.
3. `main` 반영으로 시작한 워크플로를 확인합니다. 초기 설정 순서에 따라 다시 실행해야 하는 경우 **Actions → Deploy CMLab website to GitHub Pages**에서 `main`을 선택해 수동 실행합니다.
4. `https://cmlab-korea.github.io/`에서 홈페이지의 논문 집계, JCR 및 Google Scholar 표기를 확인합니다.

유일한 공식 홈페이지는 [CMLab GitHub Pages](https://cmlab-korea.github.io/)입니다. Website에서 공식 논문·JCR·기타 공개 카탈로그를 관리합니다. Web Assets는 공용 이미지, 매니페스트, Scholar 통계와 논문 파생 통계를 관리합니다. 이전 Google Sites는 폐쇄됐으며 수집 도구는 이력으로 보존합니다. 데이터와 미디어 편집은 [README](README.md), 자동화와 외부 자료 생성은 [공개 데이터 인터페이스](docs/public-data-interfaces.md), 상시 운영 원칙은 [AGENTS](AGENTS.md)를 참고하세요.
