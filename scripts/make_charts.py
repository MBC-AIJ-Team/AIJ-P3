"""공통 JSON에서 세 가지 SVG 차트를 다시 생성한다."""
import argparse
from html import escape
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INK = "#172947"
MUTED = "#465972"
GRID = "#DCE4EF"
BLUE = "#244AAC"
TEAL = "#00776D"


def label(x, y, value, size=16, fill=INK, anchor="start", weight=400):
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(value))}</text>')


def line(x1, y1, x2, y2, color=GRID, width=1, dash=""):
    return (f'<line x1="{x1}" x2="{x2}" y1="{y1}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{width}" stroke-dasharray="{dash}"/>')


def svg(title, description, elements):
    return "\n".join([
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="640" viewBox="0 0 1200 640" '
        'role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(description)}</desc>',
        '<rect width="1200" height="640" fill="#FFFFFF"/>',
        '<g font-family="Noto Sans CJK KR, Malgun Gothic, sans-serif">',
        label(58, 59, title, 34, weight=700),
        label(58, 94, "2025년 서울교통공사 관할 1~8호선  |  승차 + 하차", 17, MUTED),
        *elements, line(58, 550, 1142, 550), label(58, 577, description, 16, MUTED),
        label(58, 606, "자료  서울교통공사 · 서울 열린데이터광장 OA-12921  |  PULSE", 15, MUTED),
        "</g></svg>\n",
    ])


def slot_label(slot):
    return (slot.replace("시간대", "").replace("-", "–")
            .replace("시이전", "시 이전").replace("시이후", "시 이후"))


def line_chart(title, groups, max_tick, step, note):
    x_at = lambda index: round(114 + index * 54, 1)
    y_at = lambda value: round(450 - value / (max_tick * 10000) * 308, 1)
    content = [label(58, 123, "일평균 승하차 (만 건)", 16, MUTED)]
    for tick in range(0, max_tick + 1, step):
        y = y_at(tick * 10000)
        content += [line(114, y, 1140, y), label(101, y + 6, tick, 14, MUTED, "end")]
    for _, rows, _, _ in groups[:1]:
        for index, row in enumerate(rows):
            x = x_at(index)
            content += [line(x, 450, x, 456), label(x, 479, slot_label(row["slot"]), 13, MUTED, "middle")]
    for name, rows, color, dash in groups:
        coords = [(x_at(i), y_at(row["daily_mean"])) for i, row in enumerate(rows)]
        points = " ".join(f"{x},{y}" for x, y in coords)
        content.append(f'<polyline fill="none" stroke="{color}" stroke-width="4.5" '
                       f'stroke-dasharray="{dash}" stroke-linejoin="round" points="{points}"/>')
        for row, (x, y) in zip(rows, coords):
            content.append(f'<circle cx="{x}" cy="{y}" r="3.5" fill="{color}">'
                           f'<title>{escape(name)} {escape(row["slot"])} {row["daily_mean"]:,.0f}건</title></circle>')
    for index, (name, _, color, dash) in enumerate(groups):
        x = 110 + index * 235
        content += [line(x, 517, x + 28, 517, color, 4, dash), label(x + 37, 523, name, 17)]
    return svg(title, note, content)


def bar_chart(rows):
    x_at = lambda value: round(147 + value / 3000000 * 885, 1)
    parts = [label(58, 125, "일평균 승하차 (만 건)", 16, MUTED)]
    for tick in range(0, 301, 50):
        x = x_at(tick * 10000)
        parts += [line(x, 146, x, 490), label(x, 516, tick, 14, MUTED, "middle")]
    for i, row in enumerate(rows):
        y = 154 + 42 * i
        x = x_at(row["daily_mean"])
        color = BLUE if i == 0 else "#6582BA"
        parts += [label(119, y + 22, row["line"], 17, INK, "end", 600),
                  f'<rect x="147" y="{y}" width="{x-147:.1f}" height="27" rx="3" fill="{color}"/>',
                  label(x + 14, y + 21, f'{row["daily_mean"]/10000:.1f}', 16, INK, weight=600)]
    return svg("호선별 하루 평균 승하차", "각 호선의 제공 구간 합계 ÷ 365일 · 역 수 및 구간 길이 차이는 보정하지 않음", parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "analysis" / "pulse_2025.json")
    parser.add_argument("--output", type=Path, default=ROOT / "web" / "assets" / "charts")
    args = parser.parse_args()
    tables = json.loads(args.input.read_text(encoding="utf-8"))["tables"]
    hourly = tables["hourly"]
    types = tables["day_type"]
    args.output.mkdir(parents=True, exist_ok=True)
    visuals = {
        "01_hourly.svg": line_chart("하루 시간대별 평균 승하차",
                                    [("전체 · 365일", hourly, BLUE, "")], 100, 20,
                                    "시간대별 연간 합계 ÷ 365일 · 양 끝은 원본의 통합 시간대"),
        "02_weekday_weekend.svg": line_chart("평일과 주말의 승하차 패턴",
                                            [("평일 · 월~금 261일", [r for r in types if r["day_type"] == "평일"], BLUE, ""),
                                             ("주말 · 토~일 104일", [r for r in types if r["day_type"] == "주말"], TEAL, "9 5")],
                                            120, 20, "각 요일 유형의 시간대별 합계 ÷ 해당 날짜 수 · 공휴일은 달력 요일로 분류"),
        "03_lines.svg": bar_chart(tables["lines"]),
    }
    for name, content in visuals.items():
        (args.output / name).write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
