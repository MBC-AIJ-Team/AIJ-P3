# PULSE PRE-FINAL 사전 통합 검수

2026년 12월 15일 · STEP 06 인수 및 STEP 07-1 · 발표 목표 2026년 12월 29일

기준 커밋은 `1b01509de71ccfe53addd268908a3aa38d210336`입니다. 웹 v1.1과 뉴스저널 v1.0의 로컬 통합을 확인했습니다. 개인 영상 제작은 보류 중이며 GitHub Pages 공개는 최종 통합 검수 이후 진행합니다.

## 인수 파일과 보관 경로

프로젝트 루트에서 `AIJ_P3_PULSE_STEP06_PREFINAL_v1.0.zip`을 확인했습니다. ZIP SHA-256은 `99ad0c5dc30ed345c7ef3d49538d3a016499736b1b26bb774207a1bc37fd2d11`입니다. 임시 폴더에 압축을 해제한 뒤 파일 30개를 각각 원본과 바이트 단위로 대조했습니다.

| 로컬 보관 위치 | 구성 | 파일 수 |
| --- | --- | ---: |
| `docs/planning/step06-prefinal/` | 통합 기획서 DOCX·PDF | 2 |
| `docs/reports/step06-prefinal/` | 데이터 분석, 디자인 및 콘텐츠, 시스템 구현 및 테스트, PRE-FINAL 최종 결과보고서 각 DOCX·PDF와 산출물 목록·최종 반영 체크리스트·STEP 06 작업 결과보고서 | 11 |
| `docs/presentation/step06-prefinal/` | PRE-FINAL 발표 PPTX·PDF와 발표 대본 DOCX·PDF | 4 |
| `outputs/presentation/v1.0/` | 전체 발표 미리보기 PNG와 `preview/`의 개별 슬라이드 PNG 12장 | 13 |

기존 승인 문서와 STEP 06 인수본은 별도 경로에서 보존합니다. 인수 문서·대본·발표 파일과 미리보기는 로컬에 보관합니다. Git에는 README, 보관 경로 제외 규칙과 이 공개용 검수 기록을 반영합니다.

## 실제 검수 결과

| 항목 | 결과 | 확인 내용 |
| --- | --- | --- |
| 환경과 Git | PASS | Windows의 프로젝트 `.venv`에서 Python 3.12.10, Pandas 2.2.3 및 `requirements.txt`의 5개 라이브러리 버전을 실행 확인했습니다. `pip check`를 통과했습니다. 원격은 `MBC-AIJ-Team/AIJ-P3`, 브랜치는 `main`입니다. |
| 데이터 보존 | PASS | 원본·정제 CSV는 STEP 01·02 ZIP과 바이트가 일치합니다. 분석 JSON과 웹 JSON의 바이트가 일치했고, 기준 커밋의 집계·감사 값과 근거 ID 344개를 확인했습니다. |
| PC·모바일 로컬 웹 | PASS | Windows Chrome의 PC 1440×1000 및 모바일 390×844 뷰포트에서 각각 전체·평일·주말의 20개 구간을 대조했습니다. HERO 3,241,663,605건, 공통 그래프 축, 키보드, SVG 3종, SOURCE의 공식 출처·해석 한계, FILM 제작 예정 표기를 확인했습니다. 콘솔·HTTP 오류와 가로 넘침은 없었습니다. |
| JOURNAL | PASS | 두 뷰포트에서 실제 표지, 브라우저 PDF 뷰어, 다운로드를 실행했습니다. 다운로드 파일은 공개용 8페이지 PDF와 바이트가 일치했습니다. |
| 문서와 발표 구성 | PASS | DOCX 6종의 본문과 문서 PDF 6종을 열었습니다. 문서 PDF의 페이지 수는 파일 번호 01·02·03·04·05·07 순서로 4·4·3·2·2·4쪽입니다. PPTX 12장과 발표자 노트 12개, 발표 PDF 12쪽, 대본, PRE-FINAL 표기와 11번 슬라이드의 MP4 예정 영역을 확인했습니다. |
| 핵심 수치 | PASS | 분석 보고서 DOCX·PDF, PPTX·발표 PDF, 뉴스저널 PDF에서 연간 3,241,663,605건, 두 구간 비중 19.72%, 전체 최고 두 구간 89.6만·85.6만 건, 평일·주말 최고 109.8만·53.8만 건, 2호선·2호선 잠실 일평균 277.6만·15.8만 건을 기준 JSON과 대조했습니다. |
| Windows PowerPoint 레이아웃 | PASS | PowerPoint 16.0에서 PPTX를 읽기 전용으로 열어 12장(960×540pt)을 PDF로 내보내고 제공 PDF와 화면을 대조했습니다. 대체 글꼴 상태에서 12장 모두 큰 요소의 겹침이나 잘림이 보이지 않았습니다. |
| Windows PowerPoint 글꼴 재현 | FAIL | 검수 PC에 지정 글꼴 Noto Sans CJK KR이 없었습니다. PowerPoint 출력에서 맑은 고딕과 Calibri가 사용됐으며, 표지의 PULSE 자간과 연간 합계 슬라이드의 숫자 폭 등이 제공 PDF와 달랐습니다. 제공 발표 PDF는 Noto Sans CJK KR을 포함합니다. 최종 발표 PC에서 지정 글꼴을 확인한 뒤 PPTX를 다시 검수합니다. |
| Pages 하위 경로 모의 | PASS | `web/`만 복사해 로컬 HTTP의 `/AIJ-P3/` 경로에서 실행했습니다. HTML·CSS·JS·JSON·차트·브랜드·저널 등 공개 파일 15개를 HTTP로 대조했고 저장소 루트 README는 이 경로에 포함되지 않았습니다. 빈 폴더 표식 `.gitkeep` 2개는 배포 대상에서 제외합니다. GitHub에 설정된 Pages 사이트가 없음을 확인했습니다. |
| 실기기와 공개 환경 | NOT RUN | 모바일은 브라우저 에뮬레이션으로 확인했습니다. 실제 모바일 기기와 GitHub Pages 공개 URL에서의 검수는 공개 단계에서 수행합니다. |
| 영상과 현장 리허설 | NOT RUN | MP4 제작·삽입·재생, 음량 확인과 전체 발표 리허설은 영상 완성 이후 수행합니다. |

## GitHub Pages 최소 구성안

최종 승인 뒤 저장소의 **Settings → Pages → Source**를 **GitHub Actions**로 설정하고 아래 수동 실행 구성을 검토합니다. 브랜치 게시 방식이 허용하는 루트와 `/docs` 대신 Actions의 업로드 경로를 `web/`로 지정하면 HTML·정적 자산만 전달됩니다. 저장소 하위 주소에서도 `./data/`와 `./assets/` 상대 경로를 그대로 사용합니다. 아래 예시는 문서에 보관하며 실행 워크플로 파일과 Pages 설정은 이 단계에서 추가하지 않았습니다. [게시 소스 선택](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [GitHub Pages 사용자 지정 워크플로](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)

```yaml
name: Deploy PULSE to GitHub Pages
on:
  workflow_dispatch:
permissions:
  contents: read
  pages: write
  id-token: write
jobs:
  deploy:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - uses: actions/checkout@v6
      - uses: actions/configure-pages@v5
      - uses: actions/upload-pages-artifact@v4
        with:
          path: web/
      - id: deployment
        uses: actions/deploy-pages@v4
```

## 최종 제출 체크리스트

- [ ] 개인 영상의 약 60초 MP4를 완성합니다. 이미지·음원·음성·폰트의 이용 조건과 AI 생성·재구성 표시를 확인합니다.
- [ ] 웹 FILM과 PPTX 11번 슬라이드를 실제 영상으로 연결합니다. 발표 PC에서 지정 글꼴, 슬라이드 배치, 전체 화면 재생 및 음량을 확인합니다. 제공 발표 PDF는 영상 없이 진행할 때의 대체 자료로 보관합니다.
- [ ] 제작서·최종 결과보고서·발표 대본·산출물 목록에 영상 제목, 길이, 자산 정보와 진행 상태를 반영합니다. 웹·저널·PPT·영상의 집계 기간, 단위, 반올림 및 근거 ID를 대조합니다.
- [ ] 공개 승인 후 Pages를 배포합니다. PC와 실제 모바일에서 URL, 터치·키보드, 상대 경로, 저널 열람·다운로드, 영상 재생 및 출처 링크를 확인하고 배포 SHA와 URL을 남깁니다.
- [ ] 발표 대본·슬라이드에 공개 URL을 반영하고, 시연과 상영을 포함해 리허설합니다. 오프라인 대체 자료와 제출용 파일 구성을 확인한 후 PRE-FINAL 표기와 최종 제출 패키지를 갱신합니다.
