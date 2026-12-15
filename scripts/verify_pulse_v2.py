"""Independently validate the exported PULSE v2 files against source observations."""

from collections import Counter, defaultdict
import csv
from datetime import date
from itertools import groupby
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/analysis/pulse-v2"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def reject_constant(value):
    raise ValueError(f"Invalid JSON numeric constant: {value}")


def check_values(value):
    if isinstance(value, list):
        for item in value:
            check_values(item)
    elif isinstance(value, dict):
        for item in value.values():
            check_values(item)
    else:
        check(value is not None and (not isinstance(value, float) or isfinite(value)), "Missing or non-finite JSON value")


def read_json(path):
    value = json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)
    check_values(value)
    return value


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def serialized_table(path, summary, ids):
    payload = read_json(path)
    columns = payload["columns"]
    check(len(set(columns)) == len(columns), f"{path.stem}: duplicate columns")
    check(all(payload[key] == summary[key] for key in ("source_id", "period", "unit")), f"{path.stem}: provenance")
    check(bool(payload["method"]), f"{path.stem}: absent method")
    records = [dict(zip(columns, row, strict=True)) for row in payload["rows"]]
    csv_rows = read_csv(OUTPUT / "csv" / f"{path.stem}.csv")
    for row in csv_rows:
        check(row["evidence_id"] and row["evidence_id"] not in ids, f"{path.stem}: repeated or missing evidence ID")
        ids.add(row["evidence_id"])
        check(all(row[key] == payload[key] for key in ("source_id", "period", "unit"))
              and row["method_id"] == payload["contract_id"], f"{path.stem}: CSV provenance")
    visible = [row for row in csv_rows if int(row["display_order"]) <= 10] if path.stem == "station_ranking" else csv_rows
    for record, row in zip(records, visible, strict=True):
        for field, value in record.items():
            saved = row[field]
            if isinstance(value, list):
                check(saved == " / ".join(value), f"{path.stem}: CSV and JSON name history")
            elif type(value) is float:
                check(isclose(float(saved), value, rel_tol=1e-12), f"{path.stem}: CSV and JSON float")
            else:
                check(saved == str(value), f"{path.stem}: CSV and JSON field {field}")
        if "daily_mean" in record:
            check(isclose(record["daily_mean"], record["group_total"] / record["denominator_days"], rel_tol=1e-12),
                  f"{path.stem}: average denominator")
    return records, csv_rows


def tally(rows, fields):
    values = Counter()
    for row in rows:
        values[tuple(row[key] for key in fields)] += row["group_total"]
    return values


def indexed(rows, fields):
    values = {tuple(row[key] for key in fields): row["group_total"] for row in rows}
    check(len(values) == len(rows) and all(type(value) is int for value in values.values()), f"{fields}: keys and counts")
    return values


def verify_source(summary, tables):
    totals, cube = Counter(), defaultdict(lambda: [0] * 20)
    keys, dates = set(), set()
    slots = [entry["slot"] for entry in summary["time_slots"]]
    check(len(set(slots)) == len(slots) == 20
          and [entry["slot_order"] for entry in summary["time_slots"]] == list(range(1, 21)), "Slot catalog")
    for row in read_csv(ROOT / "data/processed/subway_2025_clean.csv"):
        day = date.fromisoformat(row["수송일자"])
        line, code, direction = row["호선"], row["역번호"], row["승하차구분"]
        key = (day, line, code, direction)
        check(key not in keys, "Duplicate source observation")
        keys.add(key)
        dates.add(day)
        scope = "평일" if day.weekday() < 5 else "주말"
        values = [int(row[slot]) for slot in slots]
        bucket = cube[line, code, scope, direction]
        for index, value in enumerate(values):
            bucket[index] += value
        totals[day] += sum(values)
    check(len(keys) == 199290 and len(dates) == 365 and sum(totals.values()) == 3241663605, "Clean input dimensions")
    cube_keys = ("line", "station_code", "day_type", "direction", "slot_order")
    expected = {(*key, index): value for key, values in cube.items() for index, value in enumerate(values, 1)}
    check(indexed(tables["station_cube"], cube_keys) == expected, "Cube totals vs clean input")
    weekdays = "월화수목금토일"
    monthly_counts, weekday_counts = Counter(day.month for day in dates), Counter(day.weekday() for day in dates)
    month_totals, weekday_totals = Counter(), Counter()
    for day, total in totals.items():
        month_totals[day.month] += total
        weekday_totals[day.weekday()] += total
    for row in tables["monthly"]:
        month = row["month"]
        check(row["group_total"] == month_totals[month] and row["denominator_days"] == monthly_counts[month], "Monthly")
    for row in tables["weekday"]:
        day = weekdays.index(row["weekday"])
        check(row["group_total"] == weekday_totals[day] and row["denominator_days"] == weekday_counts[day], "Weekday")
    days = tables["daily_calendar"]
    check(len({row["date"] for row in days}) == len(dates) == len(days), "Calendar keys")
    for row in days:
        day = date.fromisoformat(row["date"])
        peers = [value for other, value in totals.items() if other != day and other.weekday() == day.weekday()]
        center = median(peers)
        delta = totals[day] - center
        check(row["group_total"] == totals[day] and row["weekday"] == weekdays[day.weekday()]
              and row["reference_days"] == len(peers) and row["peer_median"] == center and row["deviation"] == delta
              and isclose(row["deviation_percent"], delta * 100 / center), f"Calendar peers for {day}")


def verify_projections(summary, tables, ranking):
    station = ("line", "station_code")
    slot = ("slot_order",)
    scope = ("day_type",)
    direction = ("direction",)
    cube = tables["station_cube"]
    groups = [*cube, *(dict(row, day_type="전체") for row in cube)]
    for name, fields, base in (
        ("line_hourly", ("line",) + scope + slot, groups),
        ("station_hourly", station + scope + slot, groups),
        ("station_profiles", station + scope, cube),
        ("direction_hourly", direction + slot, cube),
        ("station_direction", station + direction, cube),
        ("station_direction_hourly", station + direction + slot, cube),
        ("station_distribution", station, cube),
    ):
        check(indexed(tables[name], fields) == tally(base, fields), f"{name}: recomposition")
    by_hour = tables["station_hourly"]
    v1 = read_json(ROOT / "data/analysis/pulse_2025.json")["tables"]
    full = [row for row in by_hour if row["day_type"] == "전체"]
    filtered = [row for row in by_hour if row["day_type"] != "전체"]
    for name, fields, base in (("hourly", slot, full), ("day_type", scope + slot, filtered),
                               ("lines", ("line",), full), ("stations", station, full)):
        expected = {tuple(row[key] for key in fields): row["total"] for row in v1[name]}
        check(tally(base, fields) == expected, f"{name}: v1 counts")
    station_ids = {tuple(row[key] for key in station): row["evidence_id"] for row in v1["stations"]}
    check({tuple(row[key] for key in station): row["v1_evidence_id"] for row in tables["stations"]} == station_ids
          and len(station_ids) == 273, "Station catalog evidence links")
    check(summary["v1_time_concentration"] == v1["concentration"], "v1 concentration evidence")
    check(summary["time_slots"] == [
        {"slot_order": row["slot_order"], "slot": row["slot"], "v1_evidence_id": row["evidence_id"]}
        for row in v1["hourly"]], "Original slot labels and evidence")
    check(tally(cube, direction) == {("승차",): 1620478867, ("하차",): 1621184738}, "Direction totals")
    for name in ("station_cube", "line_hourly", "station_hourly", "station_profiles", "station_ranking"):
        for row in tables[name]:
            check(row["denominator_days"] == row["observed_days"] == summary["day_counts"][row["day_type"]],
                  f"{name}: scope denominator")
    line_totals = tally(groups, ("line",) + scope)
    for row in tables["line_hourly"]:
        check(row["line_scope_total"] == line_totals[row["line"], row["day_type"]], "Line base")
    dist = sorted((row["group_total"] for row in tables["station_distribution"]), reverse=True)
    check(sum(dist) == summary["annual_total"] and median(dist) / 365 == summary["distribution"]["median_daily_mean"],
          "Distribution median and total")
    for bucket in summary["distribution"]["bins"]:
        check(bucket["station_count"] == sum(bucket["start"] * 365 <= n < bucket["end_exclusive"] * 365 for n in dist),
              "Distribution bin")
    for item in summary["distribution"]["top_k"]:
        total = sum(dist[:item["k"]])
        check(total == item["group_total"] and item["base_total"] == sum(dist)
              and isclose(100 * total / sum(dist), item["share_percent"]), "Top-K share")
    candidates = indexed(by_hour, scope + slot + station)
    rank_groups = 0
    for (day_type, slot_order), group in groupby(ranking, key=lambda row: (row["day_type"], int(row["slot_order"]))):
        rows = list(group)
        expected = sorted(((-total, line, code) for (kind, hour, line, code), total in candidates.items()
                           if kind == day_type and hour == slot_order))
        boundary = expected[9][0] == expected[10][0]
        first_rank = {}
        check(len(rows) == len(expected) == 273, "Ranking group size")
        for i, (row, (negative, line, code)) in enumerate(zip(rows, expected, strict=True), 1):
            first_rank.setdefault(negative, i)
            check((row["line"], row["station_code"], int(row["group_total"])) == (line, code, -negative)
                  and int(row["display_order"]) == i and int(row["rank"]) == first_rank[negative]
                  and row["top10_boundary_tie"] == str(boundary), "Ranking order or tie")
        rank_groups += 1
    check(rank_groups == 60, "Ranking filter / slot coverage")


def verify_boundary_tie():
    import pandas as pd

    from analyze_pulse_v2 import rank_stations

    frame = pd.DataFrame({
        "day_type": ["전체"] * 12, "slot_order": [1] * 12,
        "line": ["2호선"] * 10 + ["1호선"] * 2,
        "station_code": [str(code) for code in range(101, 110)] + ["202", "11", "9"],
        "group_total": list(range(20, 11, -1)) + [10, 10, 10],
    })
    ranked = rank_stations(frame)
    check(ranked["top10_boundary_tie"].all()
          and ranked["rank"].tolist()[-3:] == [10, 10, 10]
          and ranked["station_code"].tolist()[-3:] == ["11", "9", "202"]
          and ranked.loc[ranked["display_order"].le(10), "station_code"].iloc[-1] == "11",
          "Synthetic boundary tie")


def main():
    summary = read_json(OUTPUT / "json/explorer_summary.json")
    audit = read_json(OUTPUT / "expansion_audit.json")
    spatial = read_json(OUTPUT / "spatial_review.json")
    ids, tables = set(), {}
    for name, counts in audit["rows"].items():
        records, csv_rows = serialized_table(OUTPUT / "json" / f"{name}.json", summary, ids)
        check((len(records), len(csv_rows)) == (counts["json"], counts["csv"]), f"{name}: inventory")
        tables[name] = records
    verify_source(summary, tables)
    verify_projections(summary, tables, read_csv(OUTPUT / "csv/station_ranking.csv"))
    verify_boundary_tie()
    check(len(read_csv(OUTPUT / spatial["exception_file"])) == 40 and spatial["held_station_keys"] == 36
          and spatial["matched"] == 237 and spatial["coordinate_only"] == 4, "Spatial review inventory")
    print("PASS: independent clean-source recomposition, CSV and JSON parity, v1 evidence, 365 peer medians, 60 ranking groups")


if __name__ == "__main__":
    main()
