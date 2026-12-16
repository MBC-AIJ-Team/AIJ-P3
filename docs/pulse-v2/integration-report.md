# PULSE v2.0 통합 개발 보고서

2026년 12월 16일 · `feature/pulse-v2-explorer`

| 챕터 | 시각화 |
| --- | --- |
| TIME | CITY CLOCK, HEATMAP, RANKING RACE |
| PLACE | PULSE MAP, STATION PROFILE, IN & OUT |
| DAYS | CALENDAR, MONTHLY RHYTHM |
| BALANCE | DISTRIBUTION, CONCENTRATION |

기존 STEP 08-5 작업 트리를 이어서 검증했다. HERO에 8개 호선의 실제 일평균 곡선과 연간 합계 등장 효과를 적용했다. 4개 챕터 이동 메뉴와 현재 위치 표시를 연결하고 기존 8개 시각화의 앵커 ID를 유지했다. DATA BREAK 3개는 검증 JSON에서 수치를 읽거나 계산한다.

통합 테스트에서 앞쪽 패널의 지연 로딩이 직접 링크의 위치를 밀어내는 문제를 확인했다. 첫 진입에서는 레이아웃이 바뀔 때 링크 위치를 유지하고, 사용자가 페이지를 조작하면 위치 고정을 해제하도록 수정했다.

PULSE MAP은 승인된 v1.3의 행정구역·하천 도형, v1.2의 좌표 후보, 기존 `station_cube.json`으로 구성했다. 로컬 서버가 입력 파일을 검증한 뒤 공간 레이어와 집계 파일을 제공하며, 화면은 지도 섹션에 접근할 때 해당 데이터를 불러온다. CITY CLOCK은 기존 `line_hourly.json`의 정수 집계를 호선과 요일 유형으로 묶고 실제 관측 일수로 나눈다. 20개 시간 구간에 동일한 각도를 배정하고 모든 상태에 공통 척도를 적용했다. 두 시각화의 재생은 사용자가 시작하며, 다른 탭으로 이동하면 멈춘다.

| 단계 | 커밋 |
| --- | --- |
| 08-5 디자인 폴리싱 | `eb9ead6` |
| 08-6 PULSE MAP | `da5f69a` |
| 08-7 CITY CLOCK | `cf99d13` |
| 08-8 통합 검증 | 이 문서를 포함한 통합 검증 커밋 |

## 실행

Windows PowerShell에서 Python 3.12 실행 파일을 사용할 수 있는 상태로 실행한다. `--pulse-map` 디렉터리에는 v1.2 ZIP과 v1.3 HTML 두 파일이 필요하다.

```powershell
python scripts/serve_web.py --port 8002 --pulse-map "research/pulse-map/01 prototype 필수 파일 2개"
```

브라우저에서 [로컬 EXPLORE](http://127.0.0.1:8002/explore.html)를 연다. `--pulse-map`을 생략하면 지도 섹션에 로컬 미리보기 안내가 표시된다. [데이터 검증](data-validation-report.md) · [브라우저 검증 및 캡처](browser-test-report.md) · [지도 출처 및 범위](map-sources.md)

## 변경 파일

| 파일 | 변경 |
| --- | --- |
| `web/explore.html`, `web/explore.css`, `web/explore.js` | 챕터, HERO, DATA BREAK, 새 시각화 배치와 지연 로딩 |
| `web/explore-ui.js`, `web/explore-rhythm.js`, `web/explore-calendar.js` | 기존 8개 시각화의 모션, 표기, 조작 개선 |
| `web/explore-map.js`, `web/explore-clock.js`, `web/explore-playback.js` | 지도, 원형 막대그래프, 시간대 조작 |
| `scripts/serve_web.py`, `scripts/pulse_map_preview.py`, `.gitignore` | 로컬 공간정보 확인·제공, 연구 자료와 캡처의 추적 제외 |
| `tests/explore_browser.mjs`, `docs/pulse-v2/*-report.md`, `docs/pulse-v2/map-sources.md` | 회귀 및 통합 검증과 결과 기록 |

## 미해결 사항

- 역사 좌표계 기관 확인과 공간정보 외부 공개 이용 조건 확인이 남아 있다. 지도와 지도 포함 미리보기는 로컬 검수 범위다.
- 실물 모바일 기기, Chrome 외 브라우저, 스크린 리더는 이번 실행 범위 밖이다. 뉴스저널·PPT 최종 통합과 공개는 별도 승인 범위다.
