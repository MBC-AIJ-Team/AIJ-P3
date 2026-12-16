"""Read the approved local prototype without publishing its spatial layers."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile


ARCHIVE = "AIJ_P3_PULSE_MAP_v1.2_LOCAL_PREVIEW.zip"
HTML = "PULSE_MAP_GEOGRAPHIC_PREVIEW_v1.3.html"
ARCHIVE_SHA = "6c18b720c8c85667f19652ed39f068c4e5d4d1deda4285575ec1aa64a1ac7b71"
HTML_SHA = "424686261f99a5f03f9dfc7c9f406ce0f44dda9569ef06e438e3585f2bbe3601"
GEOMETRY_URL = "/__pulse_local__/geometry.json"
CUBE_URL = "/__pulse_local__/station_cube.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prepare_preview(folder, analysis):
    archive = folder / ARCHIVE
    html = (folder / HTML).read_bytes()
    require(sha256(archive.read_bytes()).hexdigest() == ARCHIVE_SHA, f"SHA-256 mismatch: {archive}")
    require(sha256(html).hexdigest() == HTML_SHA, f"SHA-256 mismatch: {folder / HTML}")
    with ZipFile(archive) as files:
        require(files.testzip() is None, "Archive CRC mismatch")
        for manifest in ("manifest.json", "preview_manifest.json"):
            for filename, digest in json.loads(files.read(manifest)).items():
                require(sha256(files.read(filename)).hexdigest() == digest, f"Manifest mismatch: {filename}")
        policy = json.loads(files.read("preview_policy.json"))
        content = files.read("station_coordinate_selection.json")
        require(sha256(content).hexdigest() == policy["candidate_sha256"], "Selection policy hash mismatch")
        selection = json.loads(content)
    require(policy["local_preview_allowed"] and not policy["public_allowed"] and
            policy["crs_status"] == "UNCONFIRMED" and policy["assumed_crs"] == "EPSG:4326" and
            not selection["public_allowed"] and not selection["render_allowed"], "Unexpected spatial policy")
    point_fields = ("line", "station_code", "station_name", "preferred_latitude",
                    "preferred_longitude", "preferred_source")
    points = [[row[key] for key in point_fields] for row in selection["stations"]]
    require(len(points) == len({tuple(row[:2]) for row in points}) == 273, "Station coordinate keys")
    sources = Counter(row[-1] for row in points)
    require(sources["GEOM"] == 270 and sum(sources.values()) - sources["GEOM"] == 3, "Coordinate source split")

    prototype = html.decode("utf-8")
    embedded = re.search(r"<script>const rows=(.*?), slots=(\[.*?\]);", prototype)
    require(embedded is not None, "Prototype data block")
    prototype_stations, slots = map(json.loads, embedded.groups())
    require(sorted(row[:6] for row in prototype_stations) == sorted(points), "Prototype coordinate mismatch")

    summary = json.loads((analysis / "explorer_summary.json").read_bytes())
    require(slots == [row["slot"] for row in summary["time_slots"]], "Original time slots")
    cube = (analysis / "station_cube.json").read_bytes()
    table = json.loads(cube)
    rows = [dict(zip(table["columns"], row, strict=True)) for row in table["rows"]]
    counts = {(row["line"], row["station_code"], row["day_type"], row["direction"], row["slot_order"]):
              row["group_total"] for row in rows}
    require(len(counts) == len(rows) == 273 * 20 * 2 * 2, "Station cube unique keys")
    for line, code, *_, series in prototype_stations:
        expected = [[counts[line, code, day, direction, order] for order in range(1, 21)]
                    for day in ("평일", "주말") for direction in ("승차", "하차")]
        require(expected == series, f"Station cube differs from prototype: {line}/{code}")

    boundaries = re.findall(r'<path d="([^"]+)" fill="#1b1b1b"', prototype)
    rivers = re.findall(r'<path d="([^"]+)" fill="#344b59"', prototype)
    require(len(boundaries) == 55 and len(rivers) == 1, "Prototype spatial layers")
    geometry = json.dumps({"points": points, "boundaries": boundaries, "rivers": rivers},
                          ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return {GEOMETRY_URL: geometry, CUBE_URL: cube}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prototype_directory", type=Path)
    args = parser.parse_args()
    prepare_preview(args.prototype_directory, Path(__file__).resolve().parents[1] / "data/analysis/pulse-v2/json")
    print("PASS: prototype checksums, ZIP CRC and manifests, 273 coordinate keys, 21,840 cube cells, 55 + 1 paths")
