"""2025년 서울교통공사 관할 지하철 게이트 승하차 집계."""
import argparse
import csv
from hashlib import file_digest
import json
from pathlib import Path
import platform

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "SRC-01"
SOURCE_URL = "https://www.data.go.kr/data/15048032/fileData.do"
DOWNLOAD_PAGE = "https://data.seoul.go.kr/dataList/OA-12921/S/1/datasetView.do"
KEYS = ["수송일자", "호선", "역번호", "승하차구분"]
IDENTITY = ["연번", "수송일자", "호선", "역번호", "역명", "승하차구분"]
SLOTS = ["06시이전", *(f"{hour:02d}-{hour+1:02d}시간대" for hour in range(6, 24)), "24시이후"]
DAYS = pd.date_range("2025-01-01", "2025-12-31")
PERIOD = "2025-01-01~2025-12-31"
GENERAL = "서울교통공사 제공 구간 1~8호선, 게이트 승차+하차, 원본 20구간 유지"
FORMULAS = {
    "H": "해당 시간대 승차·하차 합계 ÷ 365",
    "D": "해당 요일 유형의 시간대별 승차·하차 합계 ÷ 해당 유형 날짜 수",
    "L": "해당 호선의 전 시간대 승차·하차 합계 ÷ 365",
    "S": "해당 호선·역번호의 전 시간대 승차·하차 합계 ÷ 365",
    "C": "해당 범위 상위 2개 시간대 승차·하차 합계 ÷ 동일 범위 20개 시간대 합계 × 100",
}
CONDITIONS = {
    "H": GENERAL + ", 연간 전체 날짜",
    "D": GENERAL + ", 월~금 / 토~일, 공휴일 별도 보정 없음",
    "L": GENERAL + ", 운영 구간 규모 차이 미보정",
    "S": GENERAL + ", 환승역은 호선·역번호 단위로 구분",
    "C": GENERAL + ", 동일 합계인 경우 원본 시간대 순서로 선정",
}


def load_raw(path):
    for encoding in ("utf-8-sig", "euc-kr", "cp949"):
        try:
            with path.open(encoding=encoding, newline="") as handle:
                header = next(csv.reader(handle))
            raw = pd.read_csv(path, encoding=encoding, dtype="string", keep_default_na=False)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("CSV 문자 인코딩을 확인할 수 없습니다.")
    if header != IDENTITY + SLOTS:
        raise ValueError(f"공식 26열 구조와 다릅니다. 실제 헤더: {header}")
    return raw, encoding


def int_column(series):
    if not series.str.fullmatch(r"[0-9]+").all():
        raise ValueError(f"{series.name} 열에 음수, 소수 또는 숫자가 아닌 값이 있습니다.")
    return series.astype("int64")


def clean_raw(raw):
    values = raw.apply(lambda column: column.str.strip()).replace("", pd.NA)
    clean = values.dropna(how="all").copy()
    audit = {
        "source_rows": len(raw),
        "source_columns": len(raw.columns),
        "missing_cells_by_column": values.isna().sum().to_dict(),
        "fully_blank_rows_removed": len(raw) - len(clean),
        "exact_duplicate_rows_including_blank_extra": int(raw.duplicated().sum()),
        "exact_duplicate_nonblank_rows_extra": int(raw.loc[clean.index].duplicated().sum()),
        "partial_missing_rows": int(clean.isna().any(axis=1).sum()),
    }
    if audit["partial_missing_rows"]:
        raise ValueError(f"부분 결측을 조사해야 합니다. {audit}")
    for name in ["연번", *SLOTS]:
        clean[name] = int_column(clean[name])
    clean["수송일자"] = pd.to_datetime(clean["수송일자"], format="%Y-%m-%d", errors="raise")
    if not pd.DatetimeIndex(clean["수송일자"].unique()).sort_values().equals(DAYS):
        raise ValueError("수송일자가 2025년의 365일과 일치하지 않습니다.")
    if set(clean["승하차구분"]) != {"승차", "하차"}:
        raise ValueError("승하차구분 값을 확인해야 합니다.")
    if set(clean["호선"]) != {f"{i}호선" for i in range(1, 9)}:
        raise ValueError("호선 범위가 공식 설명과 다릅니다.")
    if not clean["역번호"].str.fullmatch(r"[0-9]+").all():
        raise ValueError("역번호 형식을 확인해야 합니다.")
    audit["duplicate_observation_keys_extra"] = int(clean.duplicated(KEYS).sum())
    audit["duplicate_serials_extra"] = int(clean["연번"].duplicated().sum())
    audit["unpaired_station_days"] = int(clean.groupby(KEYS[:-1]).size().ne(2).sum())
    if audit["duplicate_observation_keys_extra"] or audit["unpaired_station_days"]:
        raise ValueError(f"관측 중복 또는 승하차 짝 누락을 조사해야 합니다. {audit}")
    stations = clean.groupby(["호선", "역번호"])
    variants = stations["역명"].nunique()
    audit["station_name_variant_keys"] = [
        {"line": line, "station_code": code, "names": sorted(stations.get_group((line, code))["역명"].unique())}
        for line, code in variants[variants.gt(1)].index
    ]
    audit["station_date_counts"] = {str(days): int(count) for days, count in
                                    stations["수송일자"].nunique().value_counts().sort_index().items()}
    clean["요일유형"] = clean["수송일자"].dt.dayofweek.ge(5).map({False: "평일", True: "주말"})
    clean["일합계"] = clean[SLOTS].sum(axis=1)
    audit.update(clean_rows=len(clean), clean_columns=len(clean.columns),
                 min_date=clean["수송일자"].min().date().isoformat(),
                 max_date=clean["수송일자"].max().date().isoformat(),
                 station_line_keys=len(variants), clean_dtype={k: str(v) for k, v in clean.dtypes.items()})
    return clean, audit


def summarize(clean):
    daily = clean.groupby(["수송일자", "요일유형"], sort=True)[SLOTS].sum()
    frames = {}
    overall = daily.sum()
    day_count = len(daily)
    frames["hourly"] = pd.DataFrame([
        {"evidence_id": f"H-{i:02d}", "slot": slot, "slot_order": i,
         "total": int(overall[slot]), "day_count": day_count, "daily_mean": int(overall[slot]) / day_count}
        for i, slot in enumerate(SLOTS, 1)
    ])
    groups = {"전체": overall}
    by_day = []
    for day_type, prefix in [("평일", "WD"), ("주말", "WE")]:
        subset = daily.xs(day_type, level="요일유형")
        groups[day_type] = subset.sum()
        for i, slot in enumerate(SLOTS, 1):
            total = int(groups[day_type][slot])
            by_day.append({"evidence_id": f"D-{prefix}-{i:02d}", "day_type": day_type,
                           "slot": slot, "slot_order": i, "total": total,
                           "day_count": len(subset), "daily_mean": total / len(subset)})
    frames["day_type"] = pd.DataFrame(by_day)

    lines = clean.groupby("호선", as_index=False)["일합계"].sum()
    lines.columns = ["line", "total"]
    lines["evidence_id"] = "L-" + lines["line"].str.replace("호선", "", regex=False).str.zfill(2)
    last_names = (clean.sort_values(["수송일자", "연번"])
                  .drop_duplicates(["호선", "역번호"], keep="last")
                  .set_index(["호선", "역번호"])["역명"])
    stations = (clean.groupby(["호선", "역번호"])
                .agg(total=("일합계", "sum"), observed_days=("수송일자", "nunique"))
                .assign(station_name=last_names).reset_index()
                .rename(columns={"호선": "line", "역번호": "station_code"}))
    stations["evidence_id"] = ("S-" + stations["line"].str.replace("호선", "", regex=False).str.zfill(2)
                               + "-" + stations["station_code"])
    for name, table, stable_keys in [("lines", lines, ["line"]),
                                      ("stations", stations, ["line", "station_code"])]:
        table["day_count"] = day_count
        table["daily_mean"] = table["total"] / day_count
        table.sort_values(["total", *stable_keys], ascending=[False, *([True] * len(stable_keys))], inplace=True)
        table["rank"] = table["total"].rank(method="min", ascending=False).astype(int)
        frames[name] = table.reset_index(drop=True)

    concentration = []
    for (group, totals), suffix in zip(groups.items(), ["ALL", "WD", "WE"]):
        top = totals.sort_values(ascending=False, kind="stable").iloc[:2]
        numerator, denominator = int(top.sum()), int(totals.sum())
        concentration.append({"evidence_id": f"C-{suffix}", "day_type": group,
                              "first_slot": top.index[0], "second_slot": top.index[1],
                              "total": numerator, "base_total": denominator,
                              "share_percent": 100 * numerator / denominator})
    frames["concentration"] = pd.DataFrame(concentration)
    for table in frames.values():
        family = table["evidence_id"].str.split("-").str[0]
        table["source_id"] = SOURCE
        table["period"] = PERIOD
        table["formula"] = family.map(FORMULAS)
        table["conditions"] = family.map(CONDITIONS)

    expected = int(clean["일합계"].sum())
    assert expected > 0
    assert all(int(frames[name]["total"].sum()) == expected
               for name in ("hourly", "day_type", "lines", "stations"))
    types = frames["day_type"].groupby("day_type")["day_count"].first().to_dict()
    assert types == {"주말": 104, "평일": 261}
    ids = pd.concat([table["evidence_id"] for table in frames.values()])
    assert ids.is_unique
    return frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="공식 2025년 원본 CSV 경로")
    parser.add_argument("--output", type=Path, default=ROOT, help="프로젝트 구조로 결과를 저장할 루트 폴더")
    args = parser.parse_args()
    with args.input.open("rb") as handle:
        source_hash = file_digest(handle, "sha256").hexdigest()
    raw, encoding = load_raw(args.input)
    clean, audit = clean_raw(raw)
    frames = summarize(clean)
    audit.update(source_id=SOURCE, source_url=SOURCE_URL, download_page=DOWNLOAD_PAGE, source_filename=args.input.name,
                 source_bytes=args.input.stat().st_size, sha256=source_hash, encoding=encoding,
                 year_total=int(clean["일합계"].sum()), python=platform.python_version(),
                 pandas=pd.__version__)
    result_dir = args.output / "data" / "analysis"
    clean_dir = args.output / "data" / "processed"
    for folder in (result_dir, clean_dir):
        folder.mkdir(parents=True, exist_ok=True)
    clean.to_csv(clean_dir / "subway_2025_clean.csv", index=False, encoding="utf-8-sig",
                 date_format="%Y-%m-%d", lineterminator="\n")
    payload = {"source": {"id": SOURCE, "url": SOURCE_URL, "download_page": DOWNLOAD_PAGE, "sha256": source_hash},
               "period": PERIOD, "unit": "승하차 건", "tables": {}}
    for name, table in frames.items():
        table.to_csv(result_dir / f"{name}.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
        payload["tables"][name] = table.to_dict(orient="records")
    for name, content in [("pulse_2025.json", payload), ("data_audit.json", audit)]:
        (result_dir / name).write_text(json.dumps(content, ensure_ascii=False, indent=2, allow_nan=False)
                                      + "\n", encoding="utf-8")
    print(f"완료: 원본 {len(raw):,}행, 정제 {len(clean):,}행, 결과 {len(frames)}개 표")


if __name__ == "__main__":
    main()
