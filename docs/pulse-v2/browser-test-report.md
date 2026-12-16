# PULSE v2.0 브라우저 통합 검증 보고서

2026년 12월 16일 · Windows Chrome 158.0.8127.108 Headless · Node.js 24.21.0 · Python 3.12.14

| 검증 범위 | 확인 결과 |
| --- | --- |
| 시각화 10개 | 두 신규 시각화와 기존 8개를 같은 페이지에서 로드하고 데이터·필터·상세 수치 확인 |
| 챕터와 DATA BREAK | 4개 이동 링크와 현재 챕터 표시, DATA BREAK 3개와 새 시각화 직접 링크 확인 |
| 반응형 | 1920×1080, 1366×768, 768×1024, 390×844, 360×800에서 문서·시각화·DATA BREAK·챕터 메뉴의 가로 넘침 검사 |
| 접근성과 모션 | 키보드로 HEATMAP 셀 및 두 시간 슬라이더 조작, 모바일 터치 에뮬레이션, HERO·CITY CLOCK 애니메이션과 모션 감소, 시각화 3종의 재생·정지 확인 |
| 데이터 로딩 | 최초 JSON 2개만 요청, 지도와 CITY CLOCK 모듈 지연 로딩, 데이터·공간정보 요청을 차단한 뒤 오류 안내와 재시도 성공, 정상 실행의 JS·HTTP 오류 검사 |
| STORY | 60개 시간대 상태, 저널 표지, PDF 응답 및 실제 다운로드의 원본 바이트 일치, 60초 영상 재생·29초 탐색·HTTP 범위 응답 |

실물 모바일 기기, Chrome 이외의 엔진, 스크린 리더는 실행 범위 밖이다.

## 최종 미리보기

로컬 `outputs/pulse-v2/final-preview/`의 이미지 23개다. PC 전체는 1920px, 모바일 전체는 390px 폭으로 저장했다.

| 범위 | 파일 |
| --- | --- |
| 전체 화면과 HERO | `EXPLORE_DESKTOP_1920.png`, `EXPLORE_MOBILE_390.png`, `HERO.png` |
| 시각화 10개 | `CITY-CLOCK.png`, `HEATMAP.png`, `RANKING.png`, `PULSE-MAP.png`, `PROFILE.png`, `DIRECTIONS.png`, `CALENDAR.png`, `MONTHLY.png`, `DISTRIBUTION.png`, `CONCENTRATION.png` |
| DATA BREAK | `DATA_BREAK_WEEKDAY.png`, `DATA_BREAK_CALENDAR.png`, `DATA_BREAK_CONCENTRATION.png` |
| PULSE MAP 주요 시간 | `PULSE_MAP_MORNING.png`, `PULSE_MAP_EVENING.png`, `PULSE_MAP_WEEKEND.png` |
| CITY CLOCK 주요 상태 | `CITY_CLOCK_ALL_PEAK.png`, `CITY_CLOCK_WEEKEND_LATE.png` |
| RANKING RACE 재생 상태 | `RANKING_PLAYING.png`, `RANKING_PAUSED.png` |

## 재현

지도를 활성화한 로컬 서버를 포트 8002에서 실행한 뒤 다른 PowerShell에서 아래 명령을 실행한다. 테스트는 Node.js 24와 Windows Chrome을 사용한다. 포트를 바꾸면 `PULSE_TEST_URL`을 끝에 슬래시가 포함된 주소로 지정한다.

```powershell
$env:PULSE_TEST_MAP = '1'
$env:PULSE_FINAL_PREVIEW = '1'
node tests/explore_browser.mjs
```
