# PULSE Extended Edition · 확장 마스터 기획

2026년 12월 15일 · STEP 08-2·03 · 기준 커밋 bd18cf4c494cf18a068b838d9fe2fee68cd20c68

기존 STORY를 유지하고 다음 단계에서 별도의 EXPLORE 페이지를 추가한다. EXPLORE는 서울교통공사 관할 1~8호선의 2025년 승하차 기록을 호선·역·시간·달력 관점에서 비교한다. 기존 색상과 편집 스타일을 유지하고, 비교 상태는 숫자·레이블과 키보드로도 확인할 수 있게 한다.

| 기능 | 데이터 | 기본 비교 |
| --- | --- | --- |
| HEATMAP | A01 line_hourly | 전체·평일·주말별 8호선×20구간. 일평균 건수와 호선 내부 비중은 단위를 바꾸어 표시한다. |
| RANKING RACE | A08 station_ranking | 유형과 시간대를 직접 선택한다. 유형별 일평균, 공동순위, 표시 10개와 경계 동점 여부를 표시한다. |
| STATION PROFILE | A02 station_hourly, A03 station_profiles, stations | 선택 역의 전체·평일·주말 곡선을 같은 축에서 비교한다. 검색 결과에 호선과 코드를 함께 표시한다. |
| IN & OUT | A06 direction_hourly, A07 station_direction·station_direction_hourly | 전체 또는 선택 역의 승차·하차 시간대별 일평균을 비교한다. |
| CALENDAR | A10 daily_calendar | 일별 총 건수와 동일 요일 중앙값 대비 편차율을 전환한다. 참조 중앙값과 참조 일수를 표시한다. |
| MONTHLY RHYTHM | A04 monthly, A05 weekday | 월별·요일별 일평균을 각각 표시하고 관측 날짜 수를 함께 제공한다. |
| DISTRIBUTION | A09 station_distribution, explorer_summary.distribution.bins | 273개 호선·역번호 조합의 일평균 분포와 중앙값. 구간 폭은 2만 건이며 하한을 포함한다. |
| CONCENTRATION | A09 explorer_summary.distribution.top_k | 상위 1·5·10·20개 역 조합의 연간 합계와 전체 대비 비중을 표시한다. 기존 시간대 집중도는 별도 지표다. |

원본 20구간을 유지한다. 06시 이전과 24시 이후는 각 하나의 구간이다. 평일은 월~금 261일이며 해당 요일의 공휴일을 포함한다. 주말은 토~일 104일이다. 역은 호선과 문자열 역번호로 식별한다. 수치는 게이트 통과 건수이고, 이 자료로 고유 이용자·실제 열차 혼잡도·승객 이동 경로를 추정할 수 없다.

## 정적 웹 데이터 계약

- `data/analysis/pulse-v2/json/`의 `explorer_summary.json`에서 출처, 기간, 시간 구간, 요일 유형 분모를 읽는다. `stations.json`의 역 정보를 호선·문자열 역번호로 연결한다.
- 표의 `columns`가 `rows` 배열의 열 순서를 지정한다. `group_total`은 반올림 전 정수이고, `daily_mean`은 `denominator_days`로 나눈 값이다. 표의 `source_id`와 행의 `evidence_id`를 출처 안내에 사용한다.
- 첫 화면에서 메타데이터와 필요한 표만 읽고, 역별 표는 해당 섹션에서 요청한다. `station_cube`는 추가 필터를 위한 공통 정수 집계다.
- 순위 JSON은 그룹당 10개다. 같은 정수 건수에는 가장 앞의 공동순위를 적용하고 호선과 문자열 역번호 순으로 표시한다. 10번째와 11번째 건수가 같을 때 `top10_boundary_tie`로 안내한다.

PULSE MAP은 공식 좌표계, 노선 연결, 분기·순환·역간 구간 순서를 확인하고 보류 역을 개별 검토한 뒤 개발한다. 이번 단계의 237개 연구 매칭은 좌표의 최종 승인과 구분한다. CITY CLOCK은 보류한다.

[구현 및 검증 보고서](implementation-report.md)
