# PULSE 최종 통합 및 제출 검증

2026년 12월 15일 · STEP 07-2 v1.0 · 발표 목표 2026년 12월 29일

기준 커밋은 `c36bf1910a5102fd8125191bf06b857875d989e4`입니다. 제출용 v1.0은 로컬 웹, 뉴스저널, 영상, 기획·보고·발표 자료를 포함합니다. 공개 배포와 프로젝트 종료는 사용자 승인 이후 진행합니다.

## 영상과 공개 이용 조건

`PULSE_FINAL_v1.0.mp4`는 56,145,741바이트(약 53.5MiB)입니다. 60초·1,440프레임, 1920×1080, 24fps, H.264·yuv420p·BT.709, AAC 스테레오 48kHz, MP4 faststart를 유지합니다. 승인 SHA-256 `ea3f72aebffdfbc8955ee5ec4772c39d46835182917560e78496d9ad3ef1424b`이 로컬 영상·웹 복사본·PPTX 내장 영상에서 일치합니다. 기존 포스터와 저널도 원본 바이트를 재사용합니다.

Google Flow로 생성한 장면 5개와 Google Flow Music 음원을 사용했습니다. Google은 일반 약관에 따라 사용자가 생성한 독창적 콘텐츠에 소유권을 주장하지 않으며, 서비스 이용과 공개에는 해당 약관과 제3자 권리 조건이 적용됩니다. Flow Music 상업 이용 권한 안내는 적격 이용 요금제를 기준으로 하므로 제작 당시 계정·요금제 및 입력 자산의 권한은 공개 승인 전에 제작자가 확인합니다. 영상은 생성 고지와 원본 워터마크를 유지하며, 음악 원본은 배포 대상에서 제외합니다. [Google Flow 도움말](https://support.google.com/flow/answer/16353333) · [Google Flow Music 이용 안내](https://www.flowmusic.app/pricing) · [Google 서비스 약관](https://policies.google.com/terms)

## 검증 결과

| 항목 | 결과 | 확인 내용 |
| --- | --- | --- |
| 영상 무결성 | PASS | 승인 MP4의 길이·스트림과 해시를 확인했습니다. 웹과 PPT에 재인코딩 없이 연결했습니다. |
| 로컬 웹 및 미디어 | PASS | Windows Chrome PC·모바일 에뮬레이션과 Windows Edge PC에서 포스터, 영상 재생·일시정지, 52초 탐색, 음량 제어, 저널 PDF 열람·다운로드를 확인했습니다. PC에서 전체 화면을 확인했고 Chrome에서 원속도 재생이 60초에 종료됐습니다. 바이트 범위와 모바일 모의 `/AIJ-P3/` 상대 경로도 확인했습니다. |
| 기존 웹과 데이터 | PASS | 브라우저마다 60개 RHYTHM 상태, HERO 합계, 차트 3종, 출처, 가로 넘침, 콘솔 및 HTTP 파일 오류를 확인했습니다. 집계 JSON, 저널, 원본·정제 데이터는 기준 커밋 및 로컬 원본을 유지합니다. |
| PowerPoint 구성·글꼴 | PASS | Windows PowerPoint 16.0에서 화면을 확인했습니다. 12장과 발표자 노트 12개를 유지했고, 기존 Noto Sans CJK KR의 공식 Regular·Bold를 현재 Windows 사용자에 설치해 PPTX에 내장했습니다. 슬라이드 11 영상은 외부 파일 링크 없이 들어 있습니다. |
| PowerPoint 재생 | PASS | 실제 슬라이드 쇼에서 60초 내장 영상이 약 59.9초 지점까지 재생됐습니다. 파일에 저장된 미디어 음량은 50%이고 미디어 음소거는 꺼져 있습니다. |
| PowerPoint 실제 음향 | 미확인 | PowerPoint가 내장 48kHz AAC와 음량 설정을 읽었습니다. 활성 Windows 출력 장치 3개에서 슬라이드 쇼의 신호가 측정되지 않아 실제 소리는 최종 발표 장비에서 직접 확인해야 합니다. |
| 최종 문서와 정적 PDF | PASS | DOCX·문서 PDF 각 6종과 발표 PDF 12쪽을 확인했습니다. 분석 보고서는 승인 원본을 그대로 보존했고, 나머지 문서의 핵심 수치를 기준 집계와 대조했습니다. 발표 PDF 11쪽은 정지 화면과 별도 MP4 재생 안내를 포함합니다. |
| 실제 스마트폰·발표 리허설·공개 URL | NOT RUN | 사용자 최종 확인과 공개 승인 이후 진행합니다. |

## Pages 적용 준비

현재 공개 배포는 실행하지 않았습니다. 승인 후 `web/`만 배포하는 기존 GitHub Actions 수동 구성안을 적용합니다. 배포 직전 `web/assets/film/`에 승인된 MP4·PNG만 공급하고 파일 해시·공개 권한을 다시 확인합니다. 저장소 배포 아티팩트에는 `web/` 밖의 원본 데이터, 작업 ZIP, 제출 문서, 폰트, 음원 원본이 포함되지 않습니다. 배포 전까지 MP4·포스터는 로컬 웹과 제출 패키지에만 보관합니다. [수동 배포 구성안](prefinal-integration.md#github-pages-최소-구성안) · [GitHub Pages 워크플로](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)

Windows에서 `.\.venv\Scripts\python.exe -B .\scripts\serve_web.py`로 바이트 범위를 지원하는 로컬 실행을 시작합니다. 공개 승인 이후 활성화할 워크플로는 기존 수동 예시와 같이 액션 업로드 경로를 `web/`로 지정합니다.
