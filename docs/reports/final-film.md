# PULSE 60초 영상 1차 완성본 검증

2026년 12월 15일 · STEP 04-7 v1.0 · 기준 커밋 `55eedc0b44ddd00669da6bbc879700015a57f1e0`

## 결과물과 재현

`outputs/film/final/`에 `PULSE_FINAL_v1.0.mp4`, 8씬 모아보기 `PULSE_FINAL_PREVIEW.png`, 52초 야경 프레임을 사용한 `PULSE_FINAL_POSTER.png`, `PULSE_FINAL_TIMELINE.md`, `final_film_report.md`를 보관합니다. 원본 영상·음원과 편집 결과물은 Git에 등록하지 않습니다.

최종 MP4 SHA-256은 `ea3f72aebffdfbc8955ee5ec4772c39d46835182917560e78496d9ad3ef1424b`입니다.

Windows의 Python 3.12.10, Pillow 13.0.0, FontTools 4.69.1, FFmpeg·FFprobe `9.0.2-full_build-www.gyan.dev`로 작업했습니다. 프로젝트 가상환경에 새 라이브러리를 설치하지 않았습니다. 기존 저널의 Inter와 Pulse Korean 글꼴을 사용했습니다.

```powershell
.\.venv\Scripts\python.exe -B .\scripts\assemble_pulse_film.py
```

기본 입력은 `outputs/film/source/`, `outputs/film/graphics/`, `outputs/film/audio/MUSIC B METROPOLITAN MACHINE.mp3`입니다. 다른 위치는 `--sources`, `--graphics`, `--audio`로 지정합니다. FFmpeg·FFprobe가 PATH에 없으면 `--ffmpeg`, `--ffprobe`에 실행 파일을 지정합니다. 뉴스저널 글꼴의 다른 경로는 `--font-dir`로 지정합니다.

## 편집 방식

- Flow 영상 5개는 각각 1280×720, 24fps, 8초·192프레임입니다. 16:9의 전체 화면을 1920×1080으로 변환하고, 우하단 워터마크에서 떨어진 위치에 상단 고지와 장면별 타이포그래피를 배치했습니다. 제목과 수치는 지정 구간에 0.3초에 걸쳐 등장합니다.
- 승인 그래픽 3개는 4초·12초·4초입니다. Flow 영상만 인코딩한 뒤 H.264 구성이 일치하는 8개 씬을 하드컷으로 연결했습니다. 승인 그래픽은 스트림 복사로 삽입했고 원본 9개 파일의 SHA-256을 조립 전후에 대조했습니다.
- 음원은 60.160초, 48kHz 스테레오입니다. 첫 60초를 원속도로 사용했고, 원본 트루 피크 +0.5 dBTP를 기준으로 2.5dB를 낮췄습니다. 59.2초부터 0.8초 페이드아웃을 적용했습니다. 최종 음원은 −17.0 LUFS, −2.1 dBTP였고, 디코딩한 PCM의 최대 샘플은 약 −2.24 dBFS였습니다.

## 검증 결과

| 항목 | 결과 | 확인 내용 |
| --- | --- | --- |
| 입력과 타임라인 | PASS | AI 영상 5개, 그래픽 3개, MP3 1개를 확인했습니다. 00·04·12·20·28·40·48·56초에 시작하는 씬과 60초 끝 경계를 확인했습니다. 최종 프레임 1,440개의 시간표시와 각 씬 프레임 해시가 조립 전 입력 세그먼트와 일치했습니다. |
| 컨테이너와 스트림 | PASS | 정확히 60초, 1920×1080, 16:9, 24fps, H.264 High Level 4.0, yuv420p, 제한 범위 BT.709, AAC 스테레오 48kHz 1트랙, MP4 faststart를 확인했습니다. 영상·오디오 전체 디코딩에서 오류가 없었습니다. |
| 화면과 워터마크 | PASS | 최종본의 8씬 주요 프레임에서 한글, 숫자, 출처와 고지를 확인했습니다. Flow 5개 씬의 고지·자막 전후와 우하단 워터마크 영역을 정규화한 원본과 대조했습니다. 어두운 프레임은 승인 인트로·아웃트로의 페이드 구간과 일치했습니다. |
| 기준 JSON과 수치 | PASS | 평일 D-WD-04의 08:00–09:00 일평균 109.8만 건, 주말 D-WE-12의 16:00–17:00 일평균 53.8만 건, C-ALL 분모와 일치하는 연간 3,241,663,605건을 확인했습니다. 야경의 출처는 서울교통공사 관할 1~8호선으로 표시했습니다. |
| 오디오와 브라우저 | PASS | 최종 AAC의 트루 피크와 PCM 샘플 피크가 모두 0dB 미만이었습니다. Windows Chrome에서 바이트 범위 요청을 지원하는 로컬 HTTP로 완성 MP4를 재생하고 52초 구간 탐색을 확인했습니다. |
| CapCut과 PowerPoint | NOT RUN | 두 앱에서 직접 가져오기와 재생은 수행하지 않았습니다. |

PM과 사용자의 영상 승인 후 최종 통합을 진행합니다. 웹 FILM 연결, PPT 삽입, GitHub Pages 공개는 이번 작업 범위 밖입니다.
