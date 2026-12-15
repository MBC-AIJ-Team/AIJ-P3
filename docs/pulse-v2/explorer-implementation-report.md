# PULSE Extended Edition · STEP 08-4 구현 및 검증

2026년 12월 15일 · `feature/pulse-v2-explorer` · 기준 커밋 `0745b6fc1d3a4b09f26f552659b4c256256ada8e`

## 구현

EXPLORE는 별도의 정적 페이지다. STORY에는 EXPLORE 이동 링크 한 줄을 추가했다. EXPLORE HERO는 호선 8개의 실제 일평균 승하차 곡선과 검증된 연간 합계, 관측 일수, 역 조합 수, 시간 구간 수를 표시한다.

| 시각화 | 구현 |
| --- | --- |
| HEATMAP | 호선×20개 원본 시간대, 전체·평일·주말, 일평균·호선 내부 비중, 공통 색상 범위, 호선 합계·정점 |
| RANKING RACE | 60개 조합, 실제 일평균 막대, 공동순위·경계 동점 안내, 사용자 시작 재생과 속도, 이전·다음·슬라이더 |
| STATION PROFILE | 역명·관측명·코드 검색, 호선 필터, 연간 최다 역 기본 선택, 세 요일 유형의 공통 축, 시간대 수치와 검증표 |
| IN & OUT | 전체 역 또는 선택 역의 승차·하차를 같은 축에서 비교, 양방향 연간 합계와 20구간 수치 |
| CALENDAR | 월요일 시작 12개월 달력, 365일, 일 합계와 동일 요일 기준 편차, 최대·최소 편차 및 참조 일수 |
| MONTHLY RHYTHM | 12개월 합계·일평균 전환, 7개 요일 일평균, 최고·최저와 날짜 수 |
| DISTRIBUTION | 일평균 2만 건 단위 히스토그램, 중앙값, 실제 역 조합 수, 구간 상세 |
| CONCENTRATION | 273개 사각형의 면적이 정수 건수에 비례. 상위 1·5·10·20개 중 하나를 골라 나머지와 비교 |

발견 문구의 수치는 검증 JSON에서 가져오며 근거 ID와 공식 출처를 연결했다. 월·요일 일평균, 동일 요일 기준 편차, 상위 역 집중도는 관측 사실로 표시했다.

## 웹 데이터

`web/data/explorer/`의 13개 JSON 총 2,548,027바이트를 기존 분석본의 바이트 그대로 배치했다. 첫 요청은 메타데이터와 호선 시간대 자료 44,952바이트이고, 다른 데이터는 해당 섹션에서 접근할 때 요청한다. 선택 역의 방향별 파일은 IN & OUT을 역 모드로 전환할 때 요청한다. `station_cube.json`은 현재 화면이 배포용 파생 표를 사용하므로 웹 폴더에 복사하지 않았다.

| 파일 | 바이트 | 화면 |
| --- | ---: | --- |
| explorer_summary.json | 4,656 | HERO·출처·분포·집중도 |
| line_hourly.json | 40,296 | HERO·HEATMAP |
| station_ranking.json | 56,056 | RANKING RACE |
| stations.json | 21,498 | 순위·프로필·집중도 |
| station_hourly.json | 1,357,894 | STATION PROFILE |
| station_profiles.json | 43,086 | STATION PROFILE |
| direction_hourly.json | 2,769 | IN & OUT 전체 |
| station_direction.json | 43,472 | IN & OUT 역별 |
| station_direction_hourly.json | 918,499 | IN & OUT 역별 |
| daily_calendar.json | 35,614 | CALENDAR |
| monthly.json | 847 | MONTHLY RHYTHM |
| weekday.json | 709 | MONTHLY RHYTHM |
| station_distribution.json | 22,631 | 기본 역·분포·집중도 |

## 실행 및 검증

로컬 실행 주소는 [http://127.0.0.1:8002/explore.html](http://127.0.0.1:8002/explore.html)이다. 기존 Python 3.12.10 가상환경의 서버와 Windows Chrome 158.0.8127.108을 사용했다. Node.js 24는 브라우저 검증에 사용했으며 웹 빌드나 실행에 필요하지 않다.

```powershell
.\.venv\Scripts\python.exe -B scripts/serve_web.py --port 8002
# 다른 터미널에서 실행
node tests/explore_browser.mjs
```

| 상태 | 검증 항목 | 결과 |
| --- | --- | --- |
| PASS | 배포 JSON·로딩 | HTTP로 받은 13개 SHA-256 일치, 첫 로드 두 파일 확인, 의도적으로 실패시킨 요청의 오류 안내와 재시도 성공 |
| PASS | HEATMAP | 요일×단위 6개 상태에서 각 160셀의 실제 수치와 근거 ID 확인 |
| PASS | RANKING RACE | 60개 조합에서 600개 순위 행의 식별자·수치·근거 대조, 재생·일시정지·이전·다음 |
| PASS | STATION PROFILE·IN & OUT | 273개 카탈로그와 시간대·방향 키 일치, 기본 최다 역, 검색·호선 필터·선택 역 연동 및 승하차 20구간 |
| PASS | CALENDAR | 365개 날짜의 순서·표시 및 편차/참조 일수 확인 |
| PASS | MONTHLY RHYTHM | 12개월·7요일, 표시 단위 전환, 4월 946.0만 건·1월 771.2만 건·금요일 1,019.0만 건·일요일 556.6만 건 |
| PASS | DISTRIBUTION·CONCENTRATION | 분포 합계 273개, 실제 구간별 개수, 사각형 273개의 면적 비율 대조, 상위 10개 13.74%·상위 20개 23.20% |
| PASS | 반응형·접근성 | 1920×1080, 1366×768, 768×1024, 390×844, 360×800에서 페이지와 섹션 가로 넘침 검사. 키보드 조작·모바일 터치 에뮬레이션·모션 감소 확인 |
| PASS | STORY 회귀 | 60개 RHYTHM 상태, 저널 표지 및 PDF 응답, 실제 다운로드 바이트 일치, 영상 재생과 29초 탐색, 60초 길이 및 HTTP 범위 응답 |
| PASS | 개발자 로그 | 정상 요청에서 콘솔 오류, HTTP 오류, 미취소 요청 실패 없음 |
| FAIL | 최종 실행 | 실패 없음 |
| NOT RUN | 기기·공개 | 실물 스마트폰, Chrome 이외의 브라우저, GitHub Pages 배포 |

v1 분석 디렉터리, STORY의 스타일·동작 파일, 기존 자산 및 v1 제출 ZIP을 확인했다. 제출 ZIP SHA-256은 `796d8617ff679884db82d8d1da0beaa15640fe52e65e6f8b57269c697fd59509`이다.

## 검수 이미지

`outputs/pulse-v2/preview/`에 로컬로 보존했다. 전체 화면은 `EXPLORE_DESKTOP_1920.png` (1920×10953), `EXPLORE_MOBILE_390.png` (390×10313)이다. 시각화별 캡처는 `HEATMAP.png`, `RANKING.png`, `PROFILE.png`, `DIRECTIONS.png`, `CALENDAR.png`, `MONTHLY.png`, `DISTRIBUTION.png`, `CONCENTRATION.png`이다.

PULSE MAP과 CITY CLOCK은 다음 별도 범위로 보류했다.
