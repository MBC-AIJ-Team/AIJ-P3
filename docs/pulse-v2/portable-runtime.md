# PULSE v2.0 실행 패키지

Windows에서 ZIP 전체를 새 폴더에 풀고 `00_START/START_PULSE.bat`을 실행한다. 창에 표시된 `http://127.0.0.1:8000/`에서 STORY가 열린다. 설치된 Python 3.12 또는 패키지 루트의 정상적인 `.venv`를 사용한다. 포트가 사용 중이면 `START_PULSE.bat --port 8001`로 다시 실행한다.

시작 스크립트는 웹 자산과 JSON을 `runtime.json`의 해시와 대조한다. 로컬판에서는 승인 지도 ZIP·HTML과 집계 파일도 검사한다. 공개 후보판에서는 역 프로필과 프로젝트 소개를 지도 및 영상 자리에서 열 수 있다. 공개 후보 패키지는 외부 공개 승인 대기 상태다.

## 개발자 검증

- `scripts/package_pulse_v2.py stage <output>`으로 승인 입력의 무결성을 검사하고 두 판의 실행 폴더를 준비한다.
- 최종 로컬 문서의 편집 원본과 렌더링을 반영한 뒤 `scripts/package_pulse_v2.py seal <output>`로 매니페스트와 ZIP을 생성하고 검사한다.
- `tests/explore_browser.mjs`에서 `PULSE_TEST_URL`과 `PULSE_TEST_WEB`, `PULSE_TEST_JOURNAL`을 검증 대상의 서버 주소, 웹 폴더, 승인 PDF 파일명으로 지정한다. 지도 로컬판은 `PULSE_TEST_MAP=1`, 공개 후보판은 `PULSE_TEST_PUBLIC=1`을 추가한다. `PULSE_SKIP_CAPTURES=1`로 기존 캡처를 유지할 수 있다.
