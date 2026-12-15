"""Reproduce the research match by line and external code without exporting coordinates."""

from collections import Counter
import csv
from decimal import Decimal
import re

from analyze_pulse_v2 import DESTINATION, ROOT, digest, json_file, require

SPATIAL = {
    "SP-01B": (276, "9da58a78b07852906b9b9c75c539770d8a50a16c0cb5b8c21b23383327f85ce6"),
    "SP-02": (279, "45e83a8cad99f70445e386d1f817a3159be679b8f4cba6f83faa5fbc63b47ded"),
    "SP-03": (140, "3699fadb54cb42d7ce6fb17525d609d1f506e6c3ade3d10fa7806b001b80ec09"),
}
MATCH = ("키·역명 일치", "키·표기 정규화 일치", "키·관측 이력명 일치")
CONFLICT = "키 일치·역명 충돌"
MISSING = "좌표키 없음"
EXTRA = "좌표원본만"


def read_rows(path, encoding):
    with path.open(encoding=encoding, newline="") as stream:
        return list(csv.DictReader(stream))


def name_for_comparison(name):
    base = re.sub(r"\([^)]*\)", "", name).strip()
    return "서울" if base == "서울역" else base


def classify(station, point):
    if station is None:
        return EXTRA
    if point is None:
        return MISSING
    observed = point["역명"]
    if observed == station["station_name"]:
        return MATCH[0]
    if observed in station["observed_names"].split(" / "):
        return MATCH[2]
    if name_for_comparison(observed) == name_for_comparison(station["station_name"]):
        return MATCH[1]
    return CONFLICT


def main():
    records = {}
    sources = {}
    for source_id, (count, expected_hash) in SPATIAL.items():
        path, = (ROOT / "data/raw/spatial").glob(f"{source_id}_*.csv")
        sha = digest(path)
        require(sha == expected_hash, f"{source_id}: hash differs from research")
        records[source_id] = read_rows(path, "euc-kr")
        require(len(records[source_id]) == count, f"{source_id}: row count differs")
        sources[source_id] = {"rows": count, "sha256": sha}
    points = {(row["호선"].removesuffix("호선") + "호선", row["고유역번호(외부역코드)"]): row
              for row in records["SP-01B"]}
    require(len(points) == len(records["SP-01B"]), "Duplicate official coordinate keys")
    stations = {(row["line"], row["station_code"]): row for row in
                read_rows(DESTINATION / "csv/stations.csv", "utf-8-sig")}
    research = ROOT / "docs/pulse-v2/research/05_역정보_매칭검토.csv"
    entries = read_rows(research, "utf-8-sig")
    reviewed = {(row["호선"], row["대조 외부역코드"]): row for row in entries}
    require(len(stations) == 273 and points.keys() | stations.keys() == reviewed.keys()
            and len(entries) == len(reviewed), "Research keys differ from the source union")

    statuses = Counter()
    holds = Counter()
    exceptions = []
    for key in sorted(reviewed):
        expected = reviewed[key]
        station, point = stations.get(key), points.get(key)
        status = classify(station, point)
        statuses[status] += 1
        require(status == expected["대조 상태"], f"{key}: {status} != {expected['대조 상태']}")
        if station:
            require(station["station_name"] == expected["2025 대표역명"], f"{key}: representative name differs")
        if point:
            require(point["역명"] == expected["동일 키 좌표 원본 역명"], f"{key}: coordinate name differs")
            for recorded, original in (("원본 위도", "위도"), ("원본 경도", "경도")):
                require(Decimal(expected[recorded]) == Decimal(point[original]), f"{key}: source coordinate differs")
        if status in MATCH:
            require(expected["좌표 사용 상태"] == "연구 매칭", f"{key}: research approval differs")
            for recorded, original in (("연구 매칭 위도", "위도"), ("연구 매칭 경도", "경도")):
                require(Decimal(expected[recorded]) == Decimal(point[original]), f"{key}: matched coordinate differs")
            continue
        require(expected["좌표 사용 상태"] == "사용 보류" and not expected["연구 매칭 위도"]
                and not expected["연구 매칭 경도"], f"{key}: unexpected use of held coordinates")
        if station:
            holds[key[0]] += 1
        exceptions.append(dict(zip(
            ("line", "station_code", "station_name", "same_key_coordinate_name", "status", "evidence_id", "source_id"),
            (*key, station["station_name"] if station else "", point["역명"] if point else "",
             status, f"SP-REVIEW-{key[0][0]}-{key[1]}", "SP-01B"))))
    require(statuses == {MATCH[0]: 182, MATCH[1]: 53, MATCH[2]: 2, CONFLICT: 35, MISSING: 1, EXTRA: 4}
            and holds == {"6호선": 33, "7호선": 2, "8호선": 1}, "Unexpected match totals")
    with (DESTINATION / "csv/spatial_exceptions.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, list(exceptions[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(exceptions)
    json_file(DESTINATION / "spatial_review.json", {
        "checks": {"official_hashes": "PASS", "research_match": "PASS", "coordinate_reference_system": "NOT RUN",
                   "official_route_topology": "NOT RUN", "final_map_approval": "NOT RUN"},
        "sources": sources, "match_status": dict(statuses), "matched": sum(statuses[key] for key in MATCH),
        "held_station_keys": sum(holds.values()), "held_by_line": dict(holds), "coordinate_only": statuses[EXTRA],
        "exception_file": "csv/spatial_exceptions.csv",
    })
    print(f"Spatial research reproduced: 237 matched, {sum(holds.values())} held, {statuses[EXTRA]} coordinate-only")


if __name__ == "__main__":
    main()
