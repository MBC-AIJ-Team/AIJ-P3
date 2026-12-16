"""Stage and seal PULSE v2 local and public-candidate deliverables."""

import argparse
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "0aef927fc89c9b5dd7b2de9aad0760db2612e091"
REQUIRED_SHA = "293ed2cfc4b515b6ffede6a633598bd541602f21ab78f927e8c93de70080b8e2"
FILM_SHA = "ea3f72aebffdfbc8955ee5ec4772c39d46835182917560e78496d9ad3ef1424b"
WEB = Path("02_프로젝트3_추가산출물/01_인터랙티브웹/web")
START = Path("00_START")
PRESENTATION = Path("03_발표자료")
DATA = Path("04_데이터및소스코드")
ANALYSIS = DATA / "data/analysis/pulse-v2/json"
REPORTS = Path("05_최종보고및검증")
SOURCES = Path("06_연구및편집원본")
MAP = SOURCES / "공간데이터_연구/로컬_입력"
PREVIEWS = Path("07_미리보기")


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)


def write_json(path, content):
    write(path, json.dumps(content, ensure_ascii=False, indent=2) + "\n")


def copy(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def input_archive(directory, name, suffix=".zip"):
    matches = sorted(path for path in directory.rglob(name + "*" + suffix)
                     if re.fullmatch(re.escape(name) + r"(?: \(\d+\))?" + re.escape(suffix), path.name))
    if not matches:
        raise ValueError(f"Missing input: {name}{suffix}")
    if len({digest(path) for path in matches}) != 1:
        raise ValueError(f"Conflicting copies: {matches}")
    return matches[0]


def check_archive(archive, manifest_name, count=None):
    names = archive.namelist()
    if count is not None and len(names) != count:
        raise ValueError(f"Unexpected number of files: {archive.filename}")
    if len(names) != len(set(names)) or archive.testzip():
        raise ValueError(f"Invalid ZIP: {archive.filename}")
    manifest = json.loads(archive.read(manifest_name))
    entries = manifest.get("files", manifest)
    if isinstance(entries, list):
        entries = {entry["filename"]: entry for entry in entries}
    if set(entries) != set(names) - {manifest_name}:
        raise ValueError(f"Manifest does not cover payload: {archive.filename}")
    for name, entry in entries.items():
        raw = archive.read(name)
        if isinstance(entry, str):
            entry = {"sha256": entry, "bytes": len(raw)}
        if sha256(raw).hexdigest() != entry["sha256"].lower() or len(raw) != entry.get("bytes", len(raw)):
            raise ValueError(f"Manifest mismatch: {name}")
    return manifest


def extract_one(archive, member, target):
    write(target, archive.read(member))


def check_deck(data, local):
    with ZipFile(BytesIO(data)) as deck:
        if deck.testzip():
            raise ValueError("PPTX CRC error")
        files = deck.namelist()
        slides = [name for name in files if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)]
        notes = [name for name in files if re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", name)]
        size = ET.fromstring(deck.read("ppt/presentation.xml")).find("{*}sldSz")
        if len(slides) != 14 or len(notes) != 14 or int(size.get("cx")) * 9 != int(size.get("cy")) * 16:
            raise ValueError("Expected 14 slides, 14 notes and 16:9")
        videos = [name for name in files if name.lower().endswith((".mp4", ".mov", ".wmv", ".avi", ".webm"))]
        if local:
            if len(videos) != 1 or sha256(deck.read(videos[0])).hexdigest() != FILM_SHA:
                raise ValueError("Wrong embedded MP4")
            relationships = ET.fromstring(deck.read("ppt/slides/_rels/slide13.xml.rels"))
            if not any(rel.get("Target") == "../media/" + Path(videos[0]).name for rel in relationships):
                raise ValueError("Slide 13 does not link the embedded video")
        elif videos or any(b"videoFile" in deck.read(name) for name in slides):
            raise ValueError("Video present in public deck")


def stage_web(target, edition, editorial, previews):
    local = edition == "LOCAL"
    web = target / WEB
    for source in (ROOT / "web").rglob("*"):
        name = source.relative_to(ROOT / "web")
        if not source.is_file():
            continue
        page_code = len(name.parts) == 1 and source.suffix in {".html", ".css", ".js"}
        web_art = source.suffix == ".svg" and (name.parts[:2] == ("assets", "charts")
                                                or name.as_posix() in {"assets/pulse-signal.svg", "assets/pulse-mark.svg"})
        published_summary = name.as_posix() == "data/pulse_2025.json" or (
            name.parts[:2] == ("data", "explorer") and source.suffix == ".json")
        if page_code or web_art or published_summary:
            copy(source, web / name)
    for page in ("index.html", "explore.html"):
        path = web / page
        write(path, path.read_text(encoding="utf-8").replace(
            "</head>", '  <link rel="icon" href="./assets/pulse-mark.svg" type="image/svg+xml">\n</head>'))

    journal = f"{'01' if local else '02'}_PULSE_V2_JOURNAL_{edition}_16P.pdf"
    cover = (web / "assets/journal/PULSE_V2_JOURNAL_COVER.png")
    extract_one(editorial, journal, cover.with_name(journal))
    extract_one(previews, f"JOURNAL_{edition}/01.png", cover)
    from struct import unpack
    width, height = unpack(">II", cover.read_bytes()[16:24])
    index = (web / "index.html").read_text(encoding="utf-8")
    index = (index.replace("<strong>v1.0</strong><span>8페이지", "<strong>v2.0</strong><span>16페이지")
             .replace("PULSE_JOURNAL.pdf", journal)
             .replace("PULSE_JOURNAL_COVER.png", cover.name)
             .replace('width="1365" height="1930"', f'width="{width}" height="{height}"')
             .replace('PULSE 뉴스저널 표지. 검은 바탕 위에 흰색 PULSE 제목과 붉은 심장박동선이 놓여 있습니다.',
                      'PULSE v2.0 뉴스저널 표지. ONE CITY. MANY RHYTHMS.'))
    if local:
        film = ROOT / "web/assets/film/PULSE_FINAL_v1.0.mp4"
        if digest(film) != FILM_SHA:
            raise ValueError("Standalone MP4 SHA-256 mismatch")
        copy(film, web / "assets/film" / film.name)
        copy(film.with_name("PULSE_FINAL_POSTER.png"), web / "assets/film/PULSE_FINAL_POSTER.png")
    else:
        index, count = re.subn(
            r"<video\b.*?</video>",
            '<p class="section-deck">ONE CITY. MANY RHYTHMS. — 서울 지하철의 시간을 읽다. '
            '웹에서는 시간과 역을 고르고, 저널에서는 한 페이지에 한 가지 질문을 정리했습니다.</p>',
            index, flags=re.S)
        if count != 1:
            raise ValueError("Expected one film player")
        map_script = web / "explore-map.js"
        fallback = 'element("p", { class: "ex-note" }, "공간정보가 포함된 PULSE MAP은 로컬 미리보기에서 열 수 있습니다.")'
        code = map_script.read_text(encoding="utf-8")
        if code.count(fallback) != 1:
            raise ValueError("Expected one local map fallback")
        write(map_script, code.replace(fallback, fallback + ',\n      element("a", { class: "text-link", href: "#profile" }, "역 프로필 열기")'))
    write(web / "index.html", index)
    for name in ("START_PULSE.bat", "start_pulse.py", "serve_web.py", "pulse_map_preview.py"):
        copy(ROOT / "scripts" / name, target / START / name)
    profile = {"web": (Path("..") / WEB).as_posix(),
               "assets": {file.relative_to(web).as_posix(): digest(file)
                          for file in sorted(web.rglob("*")) if file.is_file()}}
    if local:
        profile.update(map=(Path("..") / MAP).as_posix(), analysis=(Path("..") / ANALYSIS).as_posix())
    write_json(target / START / "runtime.json", profile)


def stage_local(target, required, editorial, previews, research):
    for name in required.namelist():
        if name.startswith("01_필수산출물/"):
            extract_one(required, name, target / name)
        elif name.startswith("02_최종보고및검증/"):
            extract_one(required, name, target / REPORTS / Path(name).name[3:])
        elif name.startswith("03_편집원본/확정화면_로컬검수용/"):
            extract_one(required, name, target / PREVIEWS / "확정_웹_화면" / Path(name).name)
        elif name.startswith("03_편집원본/") and not name.endswith("03_WBS.xlsx"):
            extract_one(required, name, target / SOURCES / "필수_문서_편집_원본" / Path(name).relative_to("03_편집원본"))
        elif name.startswith("04_검증자료/"):
            extract_one(required, name, target / REPORTS / "STEP_12-1_12-2_검증자료" / Path(name).relative_to("04_검증자료"))
    for name in editorial.namelist():
        if name.startswith(("05_", "06_", "07_")):
            extract_one(editorial, name, target / PRESENTATION / Path(name).name[3:])
        if name.startswith(("08_", "09_")):
            extract_one(editorial, name, target / REPORTS / Path(name).name[3:])
    for name in previews.namelist():
        extract_one(previews, name, target / PREVIEWS / "저널_PPT" / name)
    for name in research.namelist():
        extract_one(research, name, target / SOURCES / "콘텐츠_연구" / name)
    for name in ("AIJ_P3_PULSE_MAP_v1.2_LOCAL_PREVIEW", "PULSE_MAP_GEOGRAPHIC_PREVIEW_v1.3"):
        suffix = ".html" if name.endswith("1.3") else ".zip"
        copy(input_archive(ROOT / "research/pulse-map", name, suffix), target / MAP / (name + suffix))
    for folder in (ROOT / "research/pulse-map").iterdir():
        if folder.is_dir():
            for archive in folder.glob("*.zip"):
                if archive.name.startswith(("AIJ_P3_PULSE_MAP_SELECTION", "AIJ_P3_PULSE_MAP_REVIEW")):
                    copy(archive, target / SOURCES / "공간데이터_연구" / archive.name)
    for pattern in ("data/raw/*.csv", "data/processed/*.csv", "data/analysis/**/*", "scripts/*.py", "tests/*.mjs"):
        for source in ROOT.glob(pattern):
            if source.is_file() and not source.name.startswith("."):
                copy(source, target / DATA / source.relative_to(ROOT))
    for name in ("requirements.txt", "docs/reports/데이터_사전.csv", "docs/reports/데이터_출처_검증_기록.md"):
        copy(ROOT / name, target / DATA / name)
    for name in ("map-sources.md", "data-validation-report.md", "browser-test-report.md"):
        copy(ROOT / "docs/pulse-v2" / name, target / REPORTS / "STEP_08_기록" / name)
    write(target / DATA / "GitHub.md", f"# GitHub\n\nhttps://github.com/MBC-AIJ-Team/AIJ-P3\n\n"
          f"`feature/pulse-v2-explorer` · 승인 웹 기준 `{BASELINE}`\n")


def stage(output):
    required_file = input_archive(ROOT / "research", "AIJ_P3_PULSE_V2_REQUIRED_DOCUMENTS_v1.0")
    editorial_file = input_archive(ROOT / "research", "AIJ_P3_PULSE_V2_EDITORIAL_FINAL_v1.0")
    preview_file = input_archive(ROOT / "research", "AIJ_P3_PULSE_V2_EDITORIAL_PREVIEWS_v1.0")
    source_file = input_archive(ROOT / "research", "AIJ_P3_PULSE_V2_EDITORIAL_SOURCE_v1.0")
    research_file = input_archive(ROOT, "AIJ_P3_PULSE_V2_WORK_RESEARCH_v1.1")
    if digest(required_file) != REQUIRED_SHA:
        raise ValueError("Required documents ZIP SHA-256 mismatch")
    with (ZipFile(required_file) as required, ZipFile(editorial_file) as editorial, ZipFile(preview_file) as previews,
          ZipFile(source_file) as sources, ZipFile(research_file) as research):
        check_archive(required, "manifest.json", 79)
        editorial_manifest = check_archive(editorial, "11_manifest.json", 11)
        check_archive(previews, "SHA256_manifest.json", 65)
        check_archive(sources, "SHA256_manifest.json", 32)
        check_archive(research, "11_manifest.json", 11)
        for companion in (preview_file, source_file):
            original_name = re.sub(r" \(\d+\)(?=\.zip$)", "", companion.name)
            if editorial_manifest["companion_archives"][original_name]["sha256"] != digest(companion):
                raise ValueError(f"Wrong editorial companion: {companion}")
        for edition in ("LOCAL", "PUBLIC_CANDIDATE"):
            local = edition == "LOCAL"
            target = output / edition
            target.mkdir(parents=True, exist_ok=False)
            stage_web(target, edition, editorial, previews)
            deck = f"{'03' if local else '04'}_PULSE_V2_PRESENTATION_{edition}_14S.pptx"
            check_deck(editorial.read(deck), local)
            extract_one(editorial, deck, target / PRESENTATION / "발표자료.pptx")
            if local:
                stage_local(target, required, editorial, previews, research)
                for name in sources.namelist():
                    extract_one(sources, name, target / SOURCES / "저널_PPT_제작_원본" / name)
            write(target / "README.md", f"# PULSE v2.0 · {edition}\n\n"
                  "PULSE — THE RHYTHM OF SEOUL · ONE CITY. MANY RHYTHMS.\n\n"
                  "개인 포트폴리오. Windows에서 ZIP 전체를 푼 뒤 `00_START/START_PULSE.bat`를 실행하고 "
                  "`http://127.0.0.1:8000/`을 연다. Python 3.12가 필요하며 pip 설치는 필요 없다. "
                  "포트가 사용 중이면 `START_PULSE.bat --port 8001`을 실행한다. 종료는 Ctrl+C.\n\n"
                  + ("로컬 검수용. 공간정보·영상·포스터의 외부 공개 이용 조건은 미확인이다. 공식 좌표계 미확인, WGS84 가정.\n"
                     if local else "공개 후보 검수용. 외부 공개 승인은 별도로 필요하다.\n"))


def seal(output, edition):
    target = output / edition
    profile = json.loads((target / START / "runtime.json").read_bytes())
    actual_assets = {path.relative_to(target / WEB).as_posix(): digest(path)
                     for path in (target / WEB).rglob("*") if path.is_file()}
    if profile["assets"] != actual_assets:
        raise ValueError(f"{edition}: the start profile does not match the staged web assets")
    files = {path.relative_to(target).as_posix(): path for path in sorted(target.rglob("*"))
             if path.is_file() and path != target / "manifest.json"}
    manifest = {"edition": edition, "baseline": BASELINE, "hash_scope": "All payload files; excludes manifest.json",
                "files": {name: {"bytes": path.stat().st_size, "sha256": digest(path)} for name, path in files.items()}}
    write_json(target / "manifest.json", manifest)
    name = f"AIJ_P3_PULSE_FINAL_v2.0_{edition}.zip"
    destination = output / name
    with ZipFile(destination, "x", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for member, path in files.items():
            archive.write(path, member)
        archive.write(target / "manifest.json", "manifest.json")
    with ZipFile(destination) as archive:
        check_archive(archive, "manifest.json", len(files) + 1)
    print(f"{name}\t{len(files) + 1}\t{destination.stat().st_size}\t{digest(destination)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["stage", "seal"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.phase == "stage":
        stage(args.output.resolve())
    else:
        for edition in ("LOCAL", "PUBLIC_CANDIDATE"):
            seal(args.output.resolve(), edition)


if __name__ == "__main__":
    main()
