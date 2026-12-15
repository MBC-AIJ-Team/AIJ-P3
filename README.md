# AIJ-P3 · PULSE — 도시의 심장박동

**THE RHYTHM OF SEOUL** · 개인 포트폴리오 · 최종 발표 목표 2026년 12월 29일

## 프로젝트 소개

서울 지하철 승하차 인원으로 도시의 이동 리듬을 살펴보는 데이터 저널리즘 프로젝트입니다. 분석을 바탕으로 인터랙티브 웹, 영상, 뉴스저널을 제작할 예정입니다.

## 제작 목적 및 핵심 뉴스 질문

> 서울의 지하철은 언제, 어디에서 가장 활발하게 움직이는가?

역과 시간대에 따라 승차·하차 인원이 어떻게 달라지는지 살펴보고, 독자가 시간과 장소를 직접 비교할 수 있도록 구성합니다.

## Less is more

뉴스 질문을 이해하는 데 필요한 지표, 시각 요소, 인터랙션만 남깁니다. 단위와 비교 기준을 명확히 표시하고, 색과 움직임은 차이를 읽는 데 필요할 때 사용합니다.

## 예정 데이터 출처

2025년 서울교통공사 역별·일별·시간대별 승하차인원 자료 1종을 사용할 예정입니다. 데이터 확보와 분석은 아직 시작하지 않았습니다. [공공데이터포털 공식 자료 페이지](https://www.data.go.kr/data/15048032/fileData.do)

## 기술 스택

| 용도 | 기술 |
| --- | --- |
| 데이터 처리 | Python, Pandas, NumPy, CSV, JSON |
| 시각화 | Matplotlib, Plotly, SVG |
| 웹 및 배포 | HTML, CSS, JavaScript, GitHub Pages |
| 테스트 | pytest |

## 시스템 아키텍처

원본 CSV를 로컬에서 관리하고 Python과 Pandas로 정리·분석합니다. 공개 가능한 분석 결과를 CSV 또는 JSON으로 내보내고, 정적 웹은 `web/data/`의 공개용 데이터를 읽어 SVG 또는 Plotly로 보여줍니다. 배포는 GitHub Pages를 사용합니다.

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
│   ├── data/
│   └── assets/
├── media/
│   ├── images/
│   ├── audio/
│   └── storyboard/
└── outputs/
    ├── film/
    └── journal/
```

## 실행 환경

Windows 11과 VS Code를 사용합니다. 우선 사용할 버전은 Python 3.12.10이며, 이번 환경 구축은 로컬에 설치된 Python 3.13.16으로 진행했습니다.

프로젝트 루트에서 사용할 Python으로 가상환경을 만든 후 의존성을 설치합니다. 아래 명령에서 `python`은 선택한 Python 실행 파일입니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

VS Code에서 프로젝트 루트를 열면 Python 확장에 `.venv`가 기본 인터프리터로 설정됩니다. 다른 인터프리터를 선택한 적이 있다면 명령 팔레트의 `Python: Select Interpreter`에서 `.venv\Scripts\python.exe`를 선택합니다.

## 최종 산출물

- 서울 지하철의 시간대별·역별 승하차를 탐색하는 인터랙티브 웹
- 도시의 이동 리듬을 담은 시네마틱 영상
- 분석 방법, 주요 발견 및 한계를 담은 뉴스저널

## 개발 진행 현황

STEP 01의 범위는 초기 개발 환경과 폴더 구조입니다. 데이터 확보·분석, 웹사이트 개발, 영상과 뉴스저널 제작은 후속 단계입니다.

## 데이터 및 AI 콘텐츠 이용 원칙

- 데이터의 출처와 기준 연도, 이용 조건을 기록하고, 공개 전 배포 권한을 확인합니다. 원본 데이터는 `data/raw/`에 두고, 이용 권한을 확인 중인 자료는 `data/unreviewed/` 또는 `media/unreviewed/`에서 로컬로 관리합니다.
- 공개하는 결과에는 집계 기준과 분석 방법을 명시합니다. 누락 값과 해석의 한계를 기록합니다.
- AI를 활용한 이미지·음성·영상은 사용 범위를 표시하고 공개 권한을 확인합니다. 실제 기록으로 오해할 수 있는 장면은 AI 생성 또는 재구성임을 밝힙니다.
