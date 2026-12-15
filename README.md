# AIJ-P3 · PULSE — 도시의 심장박동

**THE RHYTHM OF SEOUL** · 개인 포트폴리오 · 최종 발표 목표 2026년 12월 29일

## 프로젝트 소개

서울 지하철 승하차 기록으로 도시의 이동 리듬을 살펴보는 데이터 저널리즘 프로젝트입니다. 2025년 자료를 분석한 인터랙티브 웹과 8페이지 뉴스저널을 제작했습니다.

## 제작 목적 및 핵심 뉴스 질문

> 서울의 지하철은 언제, 어디에서 가장 활발하게 움직이는가?

역과 시간대에 따라 승차·하차 인원이 어떻게 달라지는지 살펴보고, 독자가 시간과 장소를 직접 비교할 수 있도록 구성합니다.

## Less is more

뉴스 질문을 이해하는 데 필요한 지표, 시각 요소, 인터랙션만 남깁니다. 단위와 비교 기준을 명확히 표시하고, 색과 움직임은 차이를 읽는 데 필요할 때 사용합니다.

## 데이터 출처

2025년 1월 1일부터 12월 31일까지 서울교통공사 관할 1~8호선의 게이트 승차와 하차 기록을 사용했습니다. 두 포털에서 이용허락범위에 제한이 없음을 확인했습니다. [공공데이터포털 15048032](https://www.data.go.kr/data/15048032/fileData.do) · [서울 열린데이터광장 OA-12921](https://data.seoul.go.kr/dataList/OA-12921/S/1/datasetView.do) · [출처 및 검증 기록](docs/reports/데이터_출처_검증_기록.md)

## 기술 스택

| 용도 | 기술 |
| --- | --- |
| 데이터 처리 | Python, Pandas, NumPy, CSV, JSON |
| 시각화 | Matplotlib, Plotly, SVG |
| 웹 및 배포 | HTML, CSS, JavaScript, GitHub Pages |
| 테스트 | pytest |

## 시스템 아키텍처

원본 CSV를 로컬에서 관리하고 Python과 Pandas로 정리·분석합니다. 정적 웹은 `web/data/`의 공개용 JSON을 읽고 Vanilla JavaScript와 SVG로 시각화합니다. 배포 대상은 `web/`이며 GitHub Pages 공개 배포는 PM 검수 후 진행합니다.

```text
원본 CSV → Python 전처리 → 분석 결과 → 공개용 CSV / JSON → 정적 웹 → GitHub Pages
```

## 프로젝트 폴더 구조

```text
AIJ-P3/
├── README.md
├── .gitignore
├── requirements.txt
├── .venv/
├── .vscode/
│   └── settings.json
├── data/
│   ├── raw/
│   ├── processed/
│   └── analysis/
├── scripts/
├── tests/
├── docs/
│   ├── planning/
│   ├── reports/
│   └── presentation/
├── web/
│   ├── index.html
│   ├── styles.css
│   ├── story.js
│   ├── data/
│   └── assets/
│       └── charts/
├── media/
│   ├── images/
│   ├── audio/
│   └── storyboard/
└── outputs/
    ├── film/
    ├── journal/
    └── presentation/
```

## 실행 환경

Windows 11, VS Code, Python **3.12.10**을 사용합니다. 기존 Python 3.12.10의 실행 경로는 `py -0p`로 확인할 수 있습니다.

프로젝트 루트에서 실행합니다. `py -3.12 --version`이 3.12.10을 출력하는지 확인한 뒤 가상환경을 만듭니다. 다른 패치 버전이 나오면 확인한 3.12.10 실행 파일의 전체 경로로 `-m venv .venv`를 실행합니다.

```powershell
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

VS Code에서 프로젝트 루트를 열면 Python 확장에 `.venv`가 기본 인터프리터로 설정됩니다. 다른 인터프리터를 선택한 적이 있다면 명령 팔레트의 `Python: Select Interpreter`에서 `.venv\Scripts\python.exe`를 선택합니다.

### 로컬 웹 실행

```powershell
.\.venv\Scripts\python.exe -B .\scripts\serve_web.py
```

[로컬 미리보기](http://127.0.0.1:8000/)에서 전체·평일·주말과 원본 시간대 20개를 비교하고, FILM에서 영상을 재생하고 JOURNAL에서 뉴스저널을 열거나 내려받을 수 있습니다. 이 로컬 서버는 MP4 탐색에 필요한 HTTP 바이트 범위 요청을 지원합니다. 다른 포트는 `--port 8001`처럼 지정합니다. 웹은 커밋된 집계 JSON을 사용하므로 원본 CSV 없이도 실행됩니다.

FILM 자산은 공개 승인 전까지 저장소와 분리합니다. 제출 ZIP의 `02_INTERACTIVE_WEB/`에는 재생 가능한 `web/assets/film/`이 포함됩니다. 저장소를 새로 내려받은 경우 승인된 `PULSE_FINAL_v1.0.mp4`와 `PULSE_FINAL_POSTER.png`를 같은 상대 경로에 배치합니다.

### 분석과 차트 다시 생성

위 공식 자료 페이지의 2025년 CSV를 `data/raw/`에 놓습니다. 원본 SHA-256은 [Windows 재현 검증](docs/reports/windows-reproduction.md)에 기록했습니다. 다음 명령은 정제 CSV를 `data/processed/`에, 분석 결과를 `data/analysis/`에, 차트 3개를 `web/assets/charts/`에 기록합니다.

```powershell
$raw = Get-ChildItem -LiteralPath .\data\raw -File -Filter '*_20251231.csv'
if (@($raw).Count -ne 1) { throw '2025년 원본 CSV 한 개가 필요합니다.' }
Get-FileHash -Algorithm SHA256 -LiteralPath $raw.FullName
.\.venv\Scripts\python.exe .\scripts\analyze.py --input $raw.FullName
if ($LASTEXITCODE -ne 0) { throw '분석이 완료되지 않았습니다.' }
# 분석이 정상 종료되고 결과를 검토한 뒤 공개용 JSON과 차트를 갱신합니다.
Copy-Item .\data\analysis\pulse_2025.json .\web\data\pulse_2025.json
.\.venv\Scripts\python.exe .\scripts\make_charts.py
.\.venv\Scripts\python.exe .\scripts\make_web_charts.py
```

기존 SVG 세 장은 `web/assets/charts/`에, PULSE 웹 색상과 모바일 라벨을 적용한 별도 SVG 세 장은 `web/assets/charts/editorial/`에 보관합니다.

### STEP 05 뉴스저널

PULSE 뉴스저널 v1.0은 웹의 JOURNAL 섹션에서 열거나 내려받을 수 있습니다. A4 세로 8페이지 PDF와 표지 PNG는 `web/assets/journal/`에 있습니다. 편집용 HTML·CSS, 디자인 및 폰트 자산, 검증 문서, 미리보기는 상대 경로를 유지해 로컬 `outputs/journal/v1.0/`에 보관합니다. [PDF](web/assets/journal/PULSE_JOURNAL.pdf) · [표지](web/assets/journal/PULSE_JOURNAL_COVER.png)

저널의 공공데이터 출처는 PDF에 표시되어 있습니다. Inter와 Noto Sans CJK KR 기반 폰트는 SIL OFL의 문서 내장 조건에 따라 사용했으며, PDF에 포함된 DejaVu Sans Mono의 원문 라이선스 고지는 공개용 파일과 함께 제공합니다. [공공데이터포털](https://www.data.go.kr/data/15048032/fileData.do) · [SIL OFL 문서 내장 안내](https://openfontlicense.org/ofl-faq/#112-so-can-i-embed-ofl-fonts-in-my-document) · [DejaVu 라이선스](web/assets/journal/DEJAVU-LICENSE.txt)

## 최종 산출물

- 서울 지하철의 시간대별·역별 승하차를 탐색하는 인터랙티브 웹
- 도시의 이동 리듬을 담은 시네마틱 영상
- 분석 방법, 주요 발견 및 한계를 담은 뉴스저널

## 개발 진행 현황

현재 **제출용 v1.0**입니다. 웹 v1.1과 뉴스저널 v1.0을 연결했고 60초 영상 v1.0을 로컬 웹과 발표 PPTX에 통합했습니다. 발표 PDF는 정적 대체 자료입니다. 문서, 웹, 영상과 뉴스저널은 로컬 최종 제출 ZIP에 담았습니다. GitHub Pages 공개와 프로젝트 종료는 사용자 승인 이후 진행합니다. [STEP 07-2 통합 검증과 공개 조건](docs/reports/release-integration.md)

## 데이터 및 AI 콘텐츠 이용 원칙

- 데이터의 출처와 기준 연도, 이용 조건을 기록하고, 공개 전 배포 권한을 확인합니다. 원본 데이터는 `data/raw/`에 두고, 이용 권한을 확인 중인 자료는 `data/unreviewed/` 또는 `media/unreviewed/`에서 로컬로 관리합니다.
- 공개하는 결과에는 집계 기준과 분석 방법을 명시합니다. 누락 값과 해석의 한계를 기록합니다.
- AI를 활용한 이미지·음성·영상은 사용 범위를 표시하고 공개 권한을 확인합니다. 실제 기록으로 오해할 수 있는 장면은 AI 생성 또는 재구성임을 밝힙니다.
