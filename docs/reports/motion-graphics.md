# PULSE 모션그래픽 제작 및 검증

2026년 12월 15일 · STEP 04-6 v1.0 · 기준 커밋 `993218db41cf7a401046dad0190f8dfb3c330cff`

## 편집용 결과

아래 세 파일은 `outputs/film/graphics/`에 있습니다. 편집 위치는 60초 다큐멘터리 타임라인 기준입니다.

| MP4 | 길이 | 프레임 | 편집 위치 |
| --- | ---: | ---: | --- |
| `PULSE_GRAPHIC_01_INTRO.mp4` | 4초 | 96 | 00–04초 |
| `PULSE_GRAPHIC_02_DATA.mp4` | 12초 | 288 | 28–40초 |
| `PULSE_GRAPHIC_03_OUTRO.mp4` | 4초 | 96 | 56–60초 |

각 파일은 1920×1080, 16:9, 24fps, H.264 High Level 4.0, `yuv420p`, 제한 범위 BT.709입니다. 영상 트랙만 포함하며 배경은 불투명합니다. 총 **20초, 480프레임**입니다. 인코딩된 MP4에서 추출한 1920×1080 주요 프레임 PNG 8장과 `PULSE_GRAPHICS_PREVIEW.png` 모아보기를 함께 보관합니다.

## 제작과 재현

Python 3.12.10에서 Pillow 13.0.0으로 프레임을 구성하고, FontTools 4.69.1로 글리프를 확인했습니다. resvg-py 0.5.0으로 웹 HERO SVG의 선과 배경을 각각 래스터화했습니다. 설치돼 있던 FFmpeg와 FFprobe `9.0.2-full_build-www.gyan.dev`를 사용했습니다. FFmpeg에 프레임을 파이프로 전달해 인코딩했으므로 전체 프레임을 디스크에 저장하지 않았습니다.

- 인트로는 기존 웹 HERO에서 사용한 심장박동 SVG의 선을 왼쪽에서 오른쪽으로 드러낸 뒤 원형을 확산합니다. 선은 PULSE 브랜드 그래픽입니다.
- 데이터 영상은 `data/analysis/pulse_2025.json`의 `hourly`와 `concentration`을 읽습니다. 승인된 editorial SVG의 축과 근거 ID 순서를 대조하며 원본 20개 구간을 그대로 사용합니다.
- 아웃트로는 기존 Inter와 Noto Sans CJK KR 기반 Pulse Korean을 사용합니다. Pulse Korean은 승인 뉴스저널의 로컬 편집 자산이며, 클립에는 폰트 파일이 포함되지 않습니다.

프로젝트 루트에서 다음 명령으로 재생성할 수 있습니다. 이 작업에서 추가로 설치한 패키지는 임시 폴더의 resvg-py 0.5.0뿐이며 프로젝트 가상환경과 `requirements.txt`는 그대로 유지했습니다. Pillow와 FontTools는 기존 가상환경에 설치돼 있습니다. FFmpeg와 FFprobe는 PATH에 두거나 스크립트의 `--ffmpeg`, `--ffprobe`에 각각 실행 파일 경로를 지정합니다. 저널 글꼴을 다른 위치에 보관한 경우 `--font-dir`에 해당 폴더를 지정합니다.

```powershell
$renderDeps = Join-Path $env:TEMP 'aij-p3-motion-svg-deps'
.\.venv\Scripts\python.exe -m pip install --target $renderDeps resvg-py==0.5.0
$env:PYTHONPATH = $renderDeps
.\.venv\Scripts\python.exe -B .\scripts\make_motion_graphics.py
```

## 실제 검증

| 항목 | 결과 | 확인 내용 |
| --- | --- | --- |
| 인코딩 | PASS | FFprobe로 파일 3개와 해상도·화면비·프레임 속도·수·길이, H.264 High Level 4.0, `yuv420p`, BT.709 태그 및 오디오 트랙 부재를 확인했습니다. 세 파일 모두 FFmpeg 전체 디코딩 시 오류가 없었고 MP4 헤더가 미디어 데이터 앞에 있습니다. |
| 인트로와 아웃트로 타이밍 | PASS | 디코딩한 프레임에서 인트로의 검은 시작·종료, 선 그리기와 원형 확산, 아웃트로의 첫 1초 등장과 나머지 3초 유지를 확인했습니다. |
| 그래프와 수치 | PASS | 디코딩한 이미지에서 선의 20개 데이터 좌표를 확인했습니다. H-04의 08–09시 85.6만 건과 H-14의 18–19시 89.6만 건은 일평균입니다. C-ALL의 19.72%는 두 구간의 연간 합계 639,259,462건을 전체 연간 합계 3,241,663,605건으로 나눈 비율입니다. 두 단위를 화면에 구분해 표시했습니다. |
| 주요 프레임 | PASS | 주요 프레임 PNG와 모아보기를 렌더링해 큰 글자, 출처·AI 고지, 한글·숫자, 그래프 축 및 화면 여백을 확인했습니다. 글자 잘림이나 겹침이 보이지 않았습니다. |
| CapCut·PowerPoint 직접 가져오기 | NOT RUN | 편집용 인코딩 규격과 전체 디코딩을 확인했습니다. 두 앱에서 직접 가져오거나 재생하는 검증은 수행하지 않았습니다. |

이 단계는 그래픽 MP4 세 편을 제작하는 범위입니다. AI 영상 및 음악과의 합성, 최종 60초 편집, 웹 FILM 및 PPT 연결, 공개 배포는 후속 단계입니다.
