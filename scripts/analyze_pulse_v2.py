"""Build the PULSE v2 explorer datasets from the preserved clean CSV."""

import argparse
from calendar import monthrange
from hashlib import file_digest
import json
from pathlib import Path
import platform
import shutil
import tempfile

import pandas as pd

from analyze import DAYS, KEYS, PERIOD, ROOT, SLOTS, SOURCE

DESTINATION = ROOT / "data/analysis/pulse-v2"
RAW_SHA = "99591265daf498015499f03913cd3253a57c3ff976ae182f9c4af89fcca4e5ba"
CLEAN_SHA = "e8952d10f859a096131ea88531431a1dd3c16d5985c96a0631787c1469132b21"
TOTAL = 3_241_663_605
DIRECTION_TOTALS = {"승차": 1_620_478_867, "하차": 1_621_184_738}
GROUP_DAYS = {"전체": 365, "평일": 261, "주말": 104}
WEEKDAYS = dict(zip("월화수목금토일", [52, 52, 53, 52, 52, 52, 52]))
STATION = ["line", "station_code"]
VALUE = "group_total"
UNIT = "게이트 승하차 건"
SLOT_ID = {slot: index for index, slot in enumerate(SLOTS, 1)}
DAY_ID = {"전체": "ALL", "평일": "WD", "주말": "WE"}
DIRECTION_ID = {"승차": "IN", "하차": "OUT"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def load_inputs():
    raw, = (ROOT / "data/raw").glob("*.csv")
    clean = ROOT / "data/processed/subway_2025_clean.csv"
    require(digest(raw) == RAW_SHA and digest(clean) == CLEAN_SHA, "v1 input SHA-256 mismatch")
    analysis = (ROOT / "data/analysis/pulse_2025.json").read_bytes()
    require(analysis == (ROOT / "web/data/pulse_2025.json").read_bytes(), "v1 JSON copies differ")
    data = pd.read_csv(clean, dtype={"역번호": str, **dict.fromkeys(SLOTS + ["일합계"], "int64")})
    require(data.shape == (199_290, 28) and not data.isna().any().any(), "Unexpected clean CSV dimensions or nulls")
    data["수송일자"] = pd.to_datetime(data["수송일자"], format="%Y-%m-%d", errors="raise")
    require(pd.DatetimeIndex(sorted(data["수송일자"].unique())).equals(DAYS), "Unexpected observed dates")
    require(not data.duplicated(KEYS).any(), "Duplicate observation key")
    require(data["역번호"].str.fullmatch(r"[0-9]+").all() and set(data["승하차구분"]) == set(DIRECTION_ID),
            "Unexpected station code or direction")
    require(data["요일유형"].eq(data["수송일자"].dt.dayofweek.lt(5).map({True: "평일", False: "주말"})).all(),
            "Weekday classification mismatch")
    require(data.drop_duplicates("수송일자")["요일유형"].value_counts().to_dict() == {"평일": 261, "주말": 104},
            "Incorrect day-type denominators")
    require(data[SLOTS].ge(0).all().all() and data[SLOTS].sum(axis=1).eq(data["일합계"]).all(), "Invalid slot counts")
    require(data.groupby(["호선", "역번호", "승하차구분"]).size().eq(len(DAYS)).all(), "Incomplete station-direction dates")
    require(data.groupby("승하차구분")["일합계"].sum().to_dict() == DIRECTION_TOTALS, "Direction totals differ")
    return data.rename(columns={"호선": "line", "역번호": "station_code", "승하차구분": "direction",
                                "수송일자": "date", "요일유형": "day_type", "일합계": VALUE}), json.loads(analysis)


def sum_counts(frame, keys):
    return frame.groupby(keys, observed=True, as_index=False)[VALUE].sum()


def station_cube(data):
    keys = [*STATION, "day_type", "direction"]
    frame = data.groupby(keys)[SLOTS].sum().reset_index().melt(
        id_vars=keys, var_name="slot_order", value_name=VALUE)
    frame["slot_order"] = frame["slot_order"].map(SLOT_ID)
    return frame


def rank_stations(frame):
    result = frame.sort_values(["day_type", "slot_order", VALUE, *STATION],
                               ascending=[True, True, False, True, True]).copy()
    groups = result.groupby(["day_type", "slot_order"], observed=True)[VALUE]
    result["rank"] = groups.rank(method="min", ascending=False).astype(int)
    result["display_order"] = groups.cumcount() + 1
    result["top10_boundary_tie"] = groups.transform(
        lambda values: len(values) > 10 and values.iloc[9] == values.iloc[10]
    )
    return result


def daily_calendar(daily):
    result = daily.copy()
    result["weekday"] = result["date"].dt.dayofweek.map(dict(enumerate(WEEKDAYS)))
    medians = []
    for _, group in result.groupby("weekday"):
        counts = group[VALUE]
        medians.append(pd.Series([counts.drop(index).median() for index in counts.index], index=counts.index))
    result["peer_median"] = pd.concat(medians).sort_index()
    result["reference_days"] = result.groupby("weekday")[VALUE].transform("size") - 1
    result["deviation"] = result[VALUE] - result["peer_median"]
    result["deviation_percent"] = 100 * result["deviation"] / result["peer_median"]
    result["date"] = result["date"].dt.strftime("%Y-%m-%d")
    return result


def stations_metadata(data, baseline):
    latest = data.sort_values(["date", "연번"]).drop_duplicates(STATION, keep="last")[STATION + ["역명"]]
    names = data.groupby(STATION)["역명"].agg(lambda values: sorted(set(values)))
    prior = pd.DataFrame(baseline["tables"]["stations"])[STATION + ["station_name", "evidence_id"]]
    frame = (latest.rename(columns={"역명": "station_name"})
             .merge(names.rename("observed_names").reset_index(), on=STATION, validate="one_to_one")
             .merge(prior, on=STATION + ["station_name"], validate="one_to_one")
             .rename(columns={"evidence_id": "v1_evidence_id"}))
    require(len(frame) == len(names) == 273, "Station keys or names differ from v1")
    frame["evidence_id"] = "V2-" + frame["v1_evidence_id"]
    return frame.sort_values(STATION)


def counts_contract(frame, contract):
    frame = frame.copy()
    if "day_type" in frame:
        frame["denominator_days"] = frame["day_type"].map(GROUP_DAYS)
    elif "month" in frame:
        frame["denominator_days"] = frame["month"].map({month: monthrange(2025, month)[1] for month in range(1, 13)})
    elif "weekday" in frame and "date" not in frame:
        frame["denominator_days"] = frame["weekday"].map(WEEKDAYS)
    else:
        frame["denominator_days"] = 1 if "date" in frame else len(DAYS)
    frame["observed_days"] = frame["denominator_days"]
    normalized = {"line": lambda value: value.str.removesuffix("호선").str.zfill(2),
                  "day_type": lambda value: value.map(DAY_ID), "direction": lambda value: value.map(DIRECTION_ID)}
    parts = []
    for key in ("day_type", "month", "weekday", "date", *STATION, "direction", "slot_order"):
        if key not in frame:
            continue
        column = frame[key]
        if key in normalized:
            column = normalized[key](column)
        label = column.astype(str)
        parts.append(label.str.zfill(2) if key in ("month", "slot_order") else label)
    frame["evidence_id"] = contract + "-" + pd.concat(parts, axis=1).agg("-".join, axis=1)
    if "date" not in frame:
        frame["daily_mean"] = frame[VALUE] / frame["denominator_days"]
    return frame


METHODS = {
    "line_hourly": ("A01", "호선·시간대 두 방향 합계 ÷ 유형 날짜 수. 내부 비중은 group_total ÷ line_scope_total."),
    "station_hourly": ("A02", "역·시간대 두 방향 합계 ÷ 유형 날짜 수. 평일·주말 행은 A03 시간대 확장에 사용."),
    "station_profiles": ("A03", "역·요일 유형의 20구간과 두 방향 합계 ÷ 해당 날짜 수."),
    "monthly": ("A04", "월 두 방향 합계 ÷ 해당 월 관측 날짜 수."),
    "weekday": ("A05", "요일별 두 방향 합계 ÷ 해당 요일 관측 날짜 수."),
    "direction_hourly": ("A06", "시간대·방향 합계 ÷ 365일."),
    "station_direction": ("A07", "역·방향 20구간 합계 ÷ 365일."),
    "station_ranking": ("A08", "유형·시간대별 정수 내림차순 최소 공동순위. 동점 표시 순서는 호선·문자열 코드. JSON은 엄격히 10개."),
    "station_distribution": ("A09", "역별 연간 합계와 365일 일평균. 비중은 group_total ÷ annual_base_total."),
    "daily_calendar": ("A10", "대상일을 제외한 동요일 연간 중앙값 대비 일별 편차. 편차율은 편차 ÷ 중앙값 × 100."),
    "station_cube": ("CUBE", "역·요일 유형·방향·시간대의 서로 겹치지 않는 정수 집계."),
    "station_direction_hourly": ("A07H", "역·방향·시간대의 평일과 주말 합계 ÷ 365일."),
    "stations": ("STATIONS", "역번호는 문자열. 대표 역명은 마지막 관측일과 연번 순으로 선택."),
}


def build(data, baseline):
    cube = station_cube(data)
    by_type = sum_counts(cube, [*STATION, "day_type", "slot_order"])
    hourly = pd.concat([sum_counts(by_type, [*STATION, "slot_order"]).assign(day_type="전체"), by_type],
                       ignore_index=True)
    line_hourly = sum_counts(hourly, ["line", "day_type", "slot_order"])
    line_hourly["line_scope_total"] = line_hourly.groupby(["day_type", "line"])[VALUE].transform("sum")
    daily = sum_counts(data, ["date"])
    weekday = sum_counts(daily.assign(weekday=daily["date"].dt.dayofweek.map(dict(enumerate(WEEKDAYS)))), ["weekday"])
    weekday["weekday_order"] = weekday["weekday"].map({name: i for i, name in enumerate(WEEKDAYS, 1)})
    distribution = sum_counts(cube, STATION).sort_values([VALUE, *STATION], ascending=[False, True, True])
    distribution["rank"] = distribution[VALUE].rank(method="min", ascending=False).astype(int)
    distribution["annual_base_total"] = TOTAL
    tables = {
        "line_hourly": line_hourly,
        "station_hourly": hourly,
        "station_profiles": sum_counts(by_type, [*STATION, "day_type"]),
        "monthly": sum_counts(daily.assign(month=daily["date"].dt.month), ["month"]),
        "weekday": weekday.sort_values("weekday_order"),
        "direction_hourly": sum_counts(cube, ["direction", "slot_order"]),
        "station_direction": sum_counts(cube, [*STATION, "direction"]),
        "station_ranking": rank_stations(hourly),
        "station_distribution": distribution,
        "daily_calendar": daily_calendar(daily),
        "station_cube": cube,
        "station_direction_hourly": sum_counts(cube, [*STATION, "direction", "slot_order"]),
    }
    return {**{name: counts_contract(frame, METHODS[name][0]) for name, frame in tables.items()},
            "stations": stations_metadata(data, baseline)}


def validate(frames, baseline):
    counts = (480, 16380, 546, 12, 7, 40, 546, 16380, 273, 365, 21840, 10920, 273)
    ids = pd.concat([frame["evidence_id"] for frame in frames.values()])
    require(ids.is_unique, "Duplicate evidence ID across tables")
    for (name, frame), count in zip(frames.items(), counts, strict=True):
        require(len(frame) == count and not frame.isna().any().any(), f"{name}: incorrect rows or nulls")
        if VALUE in frame:
            disjoint = frame[~frame["day_type"].eq("전체")] if "day_type" in frame else frame
            require(int(disjoint[VALUE].sum()) == TOTAL, f"{name}: cannot restore annual total")
        if "direction" in frame:
            require(frame.groupby("direction")[VALUE].sum().to_dict() == DIRECTION_TOTALS, f"{name}: direction totals differ")
    require(frames["monthly"]["denominator_days"].tolist() == [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31],
            "Monthly denominators differ")
    require(frames["weekday"]["denominator_days"].tolist() == list(WEEKDAYS.values()), "Weekday denominators differ")
    hourly = frames["station_hourly"]
    overall = hourly[hourly["day_type"].eq("전체")]
    projections = {
        "hourly": (overall, ["slot_order"]),
        "day_type": (hourly[~hourly["day_type"].eq("전체")], ["day_type", "slot_order"]),
        "lines": (overall, ["line"]),
        "stations": (overall, STATION),
    }
    for name, (frame, keys) in projections.items():
        expected = pd.DataFrame(baseline["tables"][name]).rename(columns={"total": VALUE})
        actual = sum_counts(frame, keys)
        columns = keys + [VALUE]
        require(sorted(actual[columns].itertuples(index=False, name=None)) ==
                sorted(expected[columns].itertuples(index=False, name=None)), f"v1 {name} mismatch")
    return {name: len(baseline["tables"][name]) for name in projections}


def json_file(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n",
                    encoding="utf-8", newline="\n")


def summary(frames, baseline):
    counts = frames["station_distribution"][VALUE]
    step = 20_000 * len(DAYS)
    bins = (counts // step).value_counts()
    return {
        "schema_version": "2.0", "source": baseline["source"], "source_id": SOURCE, "period": PERIOD, "unit": UNIT,
        "annual_total": TOTAL, "direction_totals": DIRECTION_TOTALS, "day_counts": GROUP_DAYS,
        "station_count": 273, "station_key": STATION,
        "time_slots": [{"slot_order": i, "slot": slot, "v1_evidence_id": f"H-{i:02d}"} for slot, i in SLOT_ID.items()],
        "distribution": {
            "method": "A09. 왼쪽 포함·오른쪽 제외. 일평균 구간 경계 × 365와 연간 정수 합계를 비교.",
            "median_daily_mean": float(counts.median() / len(DAYS)),
            "bins": [{"start": i * 20_000, "end_exclusive": (i + 1) * 20_000, "station_count": int(bins.get(i, 0))}
                     for i in range(int(counts.max()) // step + 1)],
            "top_k": [{"evidence_id": f"A09-K{k:02d}", "k": k, "group_total": int(counts.iloc[:k].sum()),
                       "base_total": TOTAL, "share_percent": float(100 * counts.iloc[:k].sum() / TOTAL)}
                      for k in (1, 5, 10, 20)]},
        "v1_time_concentration": baseline["tables"]["concentration"],
        "ranking": {"display_limit": 10, "tie_order": STATION, "boundary_flag": "top10_boundary_tie"},
    }


def export(output, frames, baseline, checks):
    (output / "csv").mkdir()
    (output / "json").mkdir()
    inventory = {}
    for name, frame in frames.items():
        contract, method = METHODS[name]
        csv = frame.assign(source_id=SOURCE, period=PERIOD, unit=UNIT, method_id=contract)
        if "observed_names" in csv:
            csv["observed_names"] = csv["observed_names"].map(lambda names: " / ".join(names))
        csv.to_csv(output / "csv" / f"{name}.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
        web = frame[frame["display_order"].le(10)] if name == "station_ranking" else frame
        json_file(output / "json" / f"{name}.json", {
            "schema_version": "2.0", "contract_id": contract, "source_id": SOURCE, "period": PERIOD,
            "unit": UNIT, "method": method, "columns": list(web), "rows": list(web.itertuples(index=False, name=None))})
        inventory[name] = {"csv": len(frame), "json": len(web)}
    json_file(output / "json/explorer_summary.json", summary(frames, baseline))
    fields = [
        ("evidence_id / v1_evidence_id", "v2 고유 근거 ID / 기존 v1 근거 ID"),
        ("line / station_code", "역 복합키. station_code는 문자열"),
        ("station_name / observed_names", "마지막 관측의 대표 역명 / 원본 역명 이력"),
        ("slot_order", "원본 시간대 순서 1–20. 이름은 explorer_summary.time_slots 참조"),
        ("month / weekday / weekday_order / date", "월 1–12 / 요일 월~일 / 요일 순서 1–7 / ISO 날짜"),
        ("day_type / direction", "전체·평일·주말 / 승차·하차. 전체 행은 평일·주말과 중복"),
        ("group_total / daily_mean", "정수 건수 / group_total ÷ denominator_days"),
        ("denominator_days / observed_days", "일평균 계산 분모 / 실제 관측 날짜 수"),
        ("line_scope_total / annual_base_total", "호선 내부 비중 분모 / 동일 관할 전체 연간 비중 분모"),
        ("rank / display_order / top10_boundary_tie", "최소 공동순위 / 1기반 표시 위치 / 10위 경계 동점 여부"),
        ("peer_median / reference_days", "대상 날짜를 뺀 동일 요일 중앙값 / 해당 참조 날짜 수"),
        ("deviation / deviation_percent", "대상 일합계 − 중앙값 / 편차 ÷ 중앙값 × 100"),
        ("source_id / period / unit / method_id", "출처 ID / 기간 / 단위 / 계약 ID. 산식은 대응 JSON 메타데이터에 저장"),
    ]
    pd.DataFrame(fields, columns=["field", "description"]).to_csv(
        output / "csv/data_dictionary.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
    json_file(output / "expansion_audit.json", {
        "checks": {"input_hashes": "PASS", "annual_reconstruction": "PASS", "direction_totals": "PASS",
                   "denominators": "PASS", "missing": "PASS", "v1_integer_comparisons": checks},
        "environment": {"python": platform.python_version(), "pandas": pd.__version__},
        "raw_sha256": RAW_SHA, "clean_sha256": CLEAN_SHA, "clean_rows": 199290, "station_keys": 273,
        "dates": len(DAYS), "slots": len(SLOTS), "annual_total": TOTAL, "direction_totals": DIRECTION_TOTALS,
        "day_counts": GROUP_DAYS, "rows": inventory,
    })


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    data, baseline = load_inputs()
    frames = build(data, baseline)
    checks = validate(frames, baseline)
    DESTINATION.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pulse-v2-") as folder:
        temporary = Path(folder)
        export(temporary, frames, baseline, checks)
        for source in temporary.rglob("*"):
            if source.is_file():
                target = DESTINATION / source.relative_to(temporary)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
    print(f"PULSE v2: {len(frames)} datasets, {TOTAL:,} gate events, v1 integer comparisons {checks}")


if __name__ == "__main__":
    main()
