"""검증된 PULSE 집계 JSON에서 웹용 SVG 세 장을 생성한다."""
import argparse
from html import escape
import json
from pathlib import Path

from make_charts import ROOT, label, line, slot_label

INK = "#F5F5F5"
MUTED = "#AAAAAA"
ACCENT = "#E84135"
GRID = "#303030"
BG = "#111111"


def chart(title, period, note, height, elements):
    description = f"{period} 서울교통공사 관할 1~8호선, 일평균 승하차(만 건). {note}"
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="400" height="{height}" viewBox="0 0 400 {height}" '
        'role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(description)}</desc>',
        f'<rect width="400" height="{height}" fill="{BG}"/>',
        '<g font-family="Pretendard, Inter, Segoe UI, Malgun Gothic, sans-serif">',
        label(0, 18, title, 18, INK, weight=750),
        label(0, 40, f"{period} · 서울교통공사 관할 1~8호선", 13, MUTED),
        label(0, 62, "일평균 승하차 · 만 건", 13, MUTED),
        *elements,
        label(0, height - 7, "자료  서울교통공사 · 서울 열린데이터광장 OA-12921", 13, MUTED),
        "</g>",
        "</svg>\n",
    ])


def time_chart(title, period, groups, axis_max, highlighted_ids, note):
    rows = groups[0][1]
    left, right, top, baseline = 43, 387, 79, 211

    def x_at(index):
        return round(left + index * (right - left) / (len(rows) - 1), 2)

    def y_at(value):
        return round(baseline - value / (axis_max * 10000) * (baseline - top), 2)

    parts = []
    for tick in range(0, axis_max + 1, 20):
        y = y_at(tick * 10000)
        parts.extend([line(left, y, right, y, GRID), label(34, y + 5, tick, 15, MUTED, "end")])

    for index in (0, 5, 9, 14, len(rows) - 1):
        anchor = "middle"
        value = f'{rows[index]["slot"][:2]}시'
        if index == 0 or index == len(rows) - 1:
            anchor = "start" if index == 0 else "end"
            value = slot_label(rows[index]["slot"])
        parts.append(label(x_at(index), 232, value, 15, MUTED, anchor))

    for series_index, (name, series, color, dash) in enumerate(groups):
        coords = [(x_at(index), y_at(row["daily_mean"])) for index, row in enumerate(series)]
        points = " ".join(f"{x},{y}" for x, y in coords)
        parts.append(
            f'<polyline fill="none" stroke="{color}" stroke-width="2.5" '
            f'stroke-dasharray="{dash}" stroke-linejoin="round" points="{points}"/>'
        )
        for row, (x, y) in zip(series, coords):
            evidence = escape(row["evidence_id"])
            highlighted = row["evidence_id"] in highlighted_ids
            radius, fill = (4, BG) if highlighted else (1.35, color)
            description = f'{name} · {slot_label(row["slot"])} · {row["daily_mean"]:,.0f}건 · {row["evidence_id"]}'
            parts.append(
                f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{fill}" stroke="{color}" '
                f'data-evidence-id="{evidence}"><title>{escape(description)}</title></circle>'
            )
        key_x = series_index * 185
        key = f'{name} · {series[0]["day_count"]}일'
        parts.extend([line(key_x, 254, key_x + 25, 254, color, 2.5, dash),
                      label(key_x + 33, 258, key, 15, INK)])
    return chart(title, period, note, 290, parts)


def line_totals_chart(period, rows):
    left, right, axis_max = 49, 351, 300

    def x_at(value):
        return round(left + value / (axis_max * 10000) * (right - left), 2)

    parts = []
    for tick in range(0, axis_max + 1, 50):
        x = x_at(tick * 10000)
        parts.extend([line(x, 75, x, 300, GRID), label(x, 320, tick, 15, MUTED, "middle")])
    for index, row in enumerate(rows):
        y = 81 + index * 27
        x = x_at(row["daily_mean"])
        color = ACCENT if row["rank"] == 1 else "#7B7B7B"
        value = f'{row["daily_mean"] / 10000:.1f}'
        evidence = escape(row["evidence_id"])
        description = f'{row["line"]} · {row["daily_mean"]:,.0f}건 · {row["evidence_id"]}'
        parts.extend([
            label(42, y + 12, row["line"], 15, INK, "end", 650),
            f'<rect x="{left}" y="{y}" width="{x - left:.2f}" height="15" fill="{color}" '
            f'data-evidence-id="{evidence}"><title>{escape(description)}</title></rect>',
            label(x + 7, y + 12, value, 15, INK, weight=700),
        ])
    note = "각 호선의 제공 구간 합계 ÷ 365일. 역 수와 구간 길이 차이는 보정하지 않음."
    return chart("호선별 하루 평균 승하차", period, note, 352, parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "web" / "data" / "pulse_2025.json")
    parser.add_argument("--output", type=Path, default=ROOT / "web" / "assets" / "charts" / "editorial")
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    period = data["period"].replace("-", ".").replace("~", "–")
    tables = data["tables"]
    hourly = tables["hourly"]
    combined = next(row for row in tables["concentration"] if row["day_type"] == "전체")
    top_slots = {combined["first_slot"], combined["second_slot"]}
    weekdays = [row for row in tables["day_type"] if row["day_type"] == "평일"]
    weekends = [row for row in tables["day_type"] if row["day_type"] == "주말"]
    weekday_peak = max(weekdays, key=lambda row: row["daily_mean"])
    weekend_peak = max(weekends, key=lambda row: row["daily_mean"])
    visuals = {
        "01_hourly.svg": time_chart(
            "하루 시간대별 평균 승하차", period, [("전체", hourly, ACCENT, "")], 100,
            {row["evidence_id"] for row in hourly if row["slot"] in top_slots},
            "시간대별 연간 합계 ÷ 365일. 양 끝은 원본의 통합 구간.",
        ),
        "02_weekday_weekend.svg": time_chart(
            "평일과 주말의 승하차 패턴", period,
            [("평일", weekdays, ACCENT, ""), ("주말", weekends, INK, "6 4")], 120,
            {weekday_peak["evidence_id"], weekend_peak["evidence_id"]},
            "각 요일 유형의 시간대별 합계 ÷ 해당 날짜 수. 공휴일은 달력 요일로 분류.",
        ),
        "03_lines.svg": line_totals_chart(period, tables["lines"]),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    for filename, content in visuals.items():
        (args.output / filename).write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
