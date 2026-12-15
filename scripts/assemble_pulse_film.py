"""Assemble PULSE's approved footage, graphics, and music into a 60-second MP4."""

import argparse
from dataclasses import dataclass
from fractions import Fraction
from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw

from make_motion_graphics import ACCENT, FPS, GRID, INK, MUTED, ROOT, SIZE, Typography, font


FILM = ROOT / "outputs/film"
MUSIC = "MUSIC B METROPOLITAN MACHINE.mp3"
OUTPUT_NAME = "PULSE_FINAL_v1.0.mp4"
DELIVERABLES = (OUTPUT_NAME, "PULSE_FINAL_PREVIEW.png", "PULSE_FINAL_POSTER.png", "PULSE_FINAL_TIMELINE.md")
DISCLOSURE = "AI 생성 재구성 영상"
TOTAL = 60


@dataclass(frozen=True)
class Scene:
    stem: str
    start: int
    length: int
    keyframe: int
    caption: str = ""
    caption_end: int = 8

    @property
    def end(self):
        return self.start + self.length


SCENES = (
    Scene("PULSE_GRAPHIC_01_INTRO", 0, 4, 3),
    Scene("PULSE_VIDEO_01_DAWN", 4, 8, 8, "dawn", 7),
    Scene("PULSE_VIDEO_02_TRAIN", 12, 8, 16, "train", 7),
    Scene("PULSE_VIDEO_03_WEEKDAY", 20, 8, 24, "weekday"),
    Scene("PULSE_GRAPHIC_02_DATA", 28, 12, 37),
    Scene("PULSE_VIDEO_04_WEEKEND", 40, 8, 44, "weekend"),
    Scene("PULSE_VIDEO_05_NIGHT", 48, 8, 52, "night"),
    Scene("PULSE_GRAPHIC_03_OUTRO", 56, 4, 58),
)


def run(command):
    return subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace")


def ffmpeg(executable, *options):
    command = [executable, "-hide_banner", "-nostdin", *map(str, options)]
    try:
        return run(command)
    except subprocess.CalledProcessError as failure:
        raise RuntimeError(f"FFmpeg failed:\n{failure.stderr}") from failure


def probe(executable, path):
    result = run([executable, "-v", "error", "-count_frames", "-show_streams", "-show_format",
                  "-show_data_hash", "SHA256", "-of", "json", str(path)])
    return json.loads(result.stdout)


def exact_video(info, duration, size):
    video, = [track for track in info["streams"] if track["codec_type"] == "video"]
    properties = (video["width"], video["height"])
    if (properties != size or Fraction(video["avg_frame_rate"]) != FPS
            or Fraction(video["r_frame_rate"]) != FPS
            or int(video["nb_read_frames"]) != duration * FPS
            or Fraction(video["duration"]) != duration):
        raise ValueError(f"Unexpected video properties: {video}")
    return video


def compatible(video):
    metadata = {
        "codec_name": "h264", "profile": "High", "level": 40, "pix_fmt": "yuv420p",
        "color_space": "bt709", "color_transfer": "bt709", "color_primaries": "bt709",
        "color_range": "tv", "sample_aspect_ratio": "1:1", "display_aspect_ratio": "16:9",
    }
    if any(video.get(key) != value for key, value in metadata.items()):
        raise ValueError(f"Unexpected final video metadata: {video}")


def media_digest(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def statistics():
    path = ROOT / "data/analysis/pulse_2025.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    tables = data["tables"]
    annual = sum(row["total"] for row in tables["hourly"])
    concentration = next(row for row in tables["concentration"] if row["day_type"] == "전체")
    if annual != concentration["base_total"]:
        raise ValueError("Annual total and concentration denominator differ")
    peaks = {
        key: max((row for row in tables["day_type"] if row["day_type"] == value), key=lambda row: row["daily_mean"])
        for key, value in (("weekday", "평일"), ("weekend", "주말"))
    }
    conditions = tables["hourly"][0]["conditions"]
    scope = re.search(r"\d+~\d+호선", conditions).group()
    return annual, concentration["evidence_id"], peaks, data["period"][:4], f"{conditions.split()[0]} 관할 {scope}"


def overlay_image(draw_text, destination, padding, opacity):
    text = Image.new("RGBA", SIZE)
    draw_text(ImageDraw.Draw(text))
    left, top, right, bottom = text.getbbox()
    x, y = padding
    bounds = (left - x, top - y, right + x, bottom + y)
    if not (54 <= bounds[0] < bounds[2] <= 1870 and 42 <= bounds[1] < bounds[3] < 820):
        raise ValueError(f"Overlay leaves the safe region or approaches the source watermark: {bounds}")
    backing = Image.new("RGBA", SIZE)
    ImageDraw.Draw(backing).rectangle(bounds, fill=(9, 9, 9, opacity))
    Image.alpha_composite(backing, text).save(destination)


def time_interval(slot):
    start, end = slot.removesuffix("시간대").split("-")
    return f"{start}:00 – {end}:00"


def caption_text(typeface, draw, scene, dataset):
    annual, _, peaks, year, scope = dataset
    key = scene.caption
    if key in ("dawn", "train"):
        text = "도시에도 심장이 있다." if key == "dawn" else "서울 지하철, 도시의 심장박동."
        typeface.text(draw, (122, 186), text, 61, "korean-bold")
    elif key in peaks:
        row = peaks[key]
        name = "평일" if key == "weekday" else "주말"
        typeface.text(draw, (124, 251), key.upper(), 35, "inter-bold", ACCENT)
        typeface.text(draw, (122, 308), time_interval(row["slot"]), 51, "inter-bold")
        width = typeface.text(draw, (116, 451), f"{row['daily_mean'] / 10_000:.1f}", 102, "inter-bold", anchor="ls")
        typeface.text(draw, (131 + width, 451), "만 건", 43, "korean-bold", anchor="ls")
        typeface.text(draw, (124, 479), f"{name} 최고 이용 시간대 · 일평균 승하차", 32, color=INK)
    else:
        typeface.text(draw, (770, 169), f"SEOUL / {year}", 35, "inter-bold", ACCENT)
        typeface.text(draw, (762, 228), f"{annual:,}", 99, "inter-bold")
        typeface.text(draw, (770, 348), "연간 승하차 건수", 43, "korean-bold")
        typeface.text(draw, (770, 408), scope, 32, color=INK)


def render_ai(executable, source, notice, caption, destination, end):
    filters = (
        "[0:v]colorspace=all=bt709:range=tv:format=yuv420p,"
        "scale=1920:1080:flags=lanczos,setsar=1[base];"
        "[1:v]scale=out_color_matrix=bt709:out_range=limited,format=yuva420p[notice];"
        "[2:v]format=rgba,fade=t=in:st=1:d=0.3:alpha=1,"
        "scale=out_color_matrix=bt709:out_range=limited,format=yuva420p[caption];"
        "[base][notice]overlay=shortest=1:alpha=straight[tagged];"
        f"[tagged][caption]overlay=shortest=1:alpha=straight:enable='gte(t,1)*lt(t,{end})',"
        "setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709[video]"
    )
    ffmpeg(executable, "-v", "error", "-y", "-filter_complex_threads", 4, "-i", source,
           "-loop", 1, "-framerate", FPS, "-i", notice, "-loop", 1, "-framerate", FPS, "-i", caption,
           "-filter_complex", filters, "-map", "[video]", "-an", "-frames:v", 8 * FPS,
           "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-profile:v", "high", "-level:v", "4.0",
           "-color_range", "tv", "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709",
           "-video_track_timescale", 12288, "-movflags", "+faststart+write_colr", destination)


def loudness(executable, path):
    result = ffmpeg(executable, "-nostats", "-i", path, "-map", "0:a:0", "-vn", "-t", TOTAL,
                    "-af", "atrim=end=60,ebur128=peak=true", "-f", "null", "-")
    summary = result.stderr.rsplit("Summary:", 1)[-1]
    integrated = re.search(r"\bI:\s*(-?[\d.]+) LUFS", summary)
    peak = re.search(r"\bPeak:\s*(-?[\d.]+) dBFS", summary)
    if not integrated or not peak:
        raise ValueError(f"Could not measure the real audio track: {path}")
    return float(integrated.group(1)), float(peak.group(1))


def mux(executable, playlist, music, gain, output):
    samples = TOTAL * 48_000
    audio = f"atrim=end_sample={samples},asetpts=N/SR/TB,volume={gain:.2f}dB,afade=t=out:st=59.2:d=0.8"
    ffmpeg(executable, "-v", "error", "-y", "-f", "concat", "-safe", 1, "-i", playlist, "-i", music,
           "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-af", audio,
           "-c:a", "aac", "-b:a", "192k", "-ar", 48_000, "-ac", 2,
           "-movflags", "+faststart+write_colr", output)


def frame_hashes(executable, path):
    output = ffmpeg(executable, "-v", "error", "-xerror", "-i", path, "-map", "0:v:0",
                    "-pix_fmt", "yuv420p", "-f", "framemd5", "-")
    return [line.rsplit(",", 1)[-1].strip() for line in output.stdout.splitlines() if not line.startswith("#")]


def verify(executable, ffprobe, output, parts):
    info = probe(ffprobe, output)
    video = exact_video(info, TOTAL, SIZE)
    compatible(video)
    audio, = [stream for stream in info["streams"] if stream["codec_type"] == "audio"]
    expected = audio["codec_name"] == "aac" and audio["sample_rate"] == "48000" and audio["channels"] == 2
    if (not expected or len(info["streams"]) != 2 or Fraction(info["format"]["duration"]) != TOTAL
            or Fraction(audio["duration"]) != TOTAL
            or any(Fraction(track["start_time"]) != 0 for track in (video, audio))):
        raise ValueError("Unexpected muxed audio, streams, or duration")
    result = run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_frames",
                  "-show_entries", "frame=best_effort_timestamp", "-of", "json", str(output)])
    timestamps = [Fraction(frame["best_effort_timestamp"]) * Fraction(video["time_base"])
                  for frame in json.loads(result.stdout)["frames"]]
    if timestamps != [Fraction(index, FPS) for index in range(TOTAL * FPS)]:
        raise ValueError("Final video has an unexpected frame timestamp")
    ffmpeg(executable, "-v", "error", "-xerror", "-i", output, "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-")
    final_hashes = frame_hashes(executable, output)
    for scene, part in zip(SCENES, parts):
        if final_hashes[scene.start * FPS:scene.end * FPS] != frame_hashes(executable, part):
            raise ValueError(f"Final frames differ from the approved segment: {scene.stem}")
    header = output.read_bytes()
    if header[4:8] != b"ftyp" or not 0 < header.find(b"moov") < header.find(b"mdat"):
        raise ValueError("Expected the MP4 header before media data")
    integrated, peak = loudness(executable, output)
    if peak > -1.0:
        raise ValueError(f"Final true peak is too high: {peak:.1f} dBTP")
    print(f"Verified 1440 aligned frames, exact segment matches, all tracks decode, {integrated:.1f} LUFS / {peak:.1f} dBTP")
    return integrated, peak


def extract_frame(executable, film, time, destination):
    ffmpeg(executable, "-v", "error", "-y", "-ss", str(time), "-i", film,
           "-frames:v", 1, "-update", 1, destination)


def previews(executable, film, folder, typeface):
    width, height, gap, margin, label = 448, 252, 20, 26, 43
    sheet = Image.new("RGB", (4 * width + 3 * gap + 2 * margin, 2 * (height + label) + gap + 2 * margin), GRID)
    draw = ImageDraw.Draw(sheet)
    for index, scene in enumerate(SCENES):
        frame = folder / "frame.png"
        extract_frame(executable, film, scene.keyframe, frame)
        row, col = divmod(index, 4)
        x, y = margin + col * (width + gap), margin + row * (height + label + gap)
        with Image.open(frame) as image:
            sheet.paste(image.resize((width, height), Image.Resampling.LANCZOS), (x, y))
        name = scene.stem.split("_", 3)[-1]
        draw.text((x, y + height + 7), f"{index + 1:02d}   {name}   {scene.keyframe:02d}s",
                  fill=INK, font=font(typeface.faces["inter"], 20), anchor="lt")
        frame.unlink()
    sheet.save(folder / "PULSE_FINAL_PREVIEW.png")
    extract_frame(executable, film, 52, folder / "PULSE_FINAL_POSTER.png")


def timeline(folder, dataset):
    annual, annual_id, peaks, _, _ = dataset
    captions = {
        "dawn": "도시에도 심장이 있다.", "train": "서울 지하철, 도시의 심장박동.",
        "night": f"{annual:,}건 · {annual_id}",
    }
    for key, row in peaks.items():
        captions[key] = f"{time_interval(row['slot'])} · {row['daily_mean'] / 10_000:.1f}만 건 · {row['evidence_id']}"
    lines = [
        "# PULSE 60초 편집 타임라인", "", "24fps · 종료 경계는 포함하지 않습니다.", "",
        "| 최종 구간 | 프레임 구간 | 소스 | 타이포그래피 |",
        "| --- | --- | --- | --- |",
    ]
    for scene in SCENES:
        title = f"{scene.start + 1:02d}–{scene.start + scene.caption_end:02d}초 · {captions[scene.caption]}" if scene.caption else "승인 그래픽 원본"
        lines.append(f"| {scene.start:02d}–{scene.end:02d}초 | {scene.start * FPS:04d}–{scene.end * FPS - 1:04d} | "
                     f"`{scene.stem}.mp4` | {title} |")
    lines.extend(["", "Flow 5개 씬의 전체 구간에 AI 생성 재구성 영상 고지를 표시합니다.",
                  "음악은 00–60초 전체에 원속도로 배치하고 59.2초부터 페이드아웃합니다.", ""])
    (folder / "PULSE_FINAL_TIMELINE.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def publish(source, destination):
    # A file moved out of a private Windows temp directory can keep its restricted ACL.
    with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".publish-", delete=False) as target:
        pending = Path(target.name)
    try:
        shutil.copyfile(source, pending)
        pending.replace(destination)
    finally:
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, default=FILM / "source")
    parser.add_argument("--graphics", type=Path, default=FILM / "graphics")
    parser.add_argument("--audio", type=Path, default=FILM / "audio" / MUSIC)
    parser.add_argument("--output", type=Path, default=FILM / "final")
    parser.add_argument("--font-dir", type=Path, default=ROOT / "outputs/journal/v1.0/assets/fonts")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    args = parser.parse_args()
    for command in (args.ffmpeg, args.ffprobe):
        if shutil.which(command) is None:
            parser.error(f"Executable not found: {command}")
    paths = [(args.sources if scene.caption else args.graphics) / f"{scene.stem}.mp4" for scene in SCENES]
    targets = {(args.output / name).resolve() for name in DELIVERABLES}
    if targets.intersection(path.resolve() for path in [*paths, args.audio]):
        parser.error("An output path would overwrite an input file")
    signatures = {path: media_digest(path) for path in [*paths, args.audio]}
    for scene, path in zip(SCENES, paths):
        info = probe(args.ffprobe, path)
        video = exact_video(info, scene.length, (1280, 720) if scene.caption else SIZE)
        if not scene.caption:
            compatible(video)
        print(f"Input {path.name}: {video['duration']}s / {video['nb_read_frames']} frames", flush=True)
    music, = [stream for stream in probe(args.ffprobe, args.audio)["streams"] if stream["codec_type"] == "audio"]
    if Fraction(music["duration"]) < TOTAL or music["sample_rate"] != "48000" or music["channels"] != 2:
        raise ValueError("Expected at least 60 seconds of 48 kHz stereo source music")
    before, source_peak = loudness(args.ffmpeg, args.audio)
    gain = min(0.0, -2.0 - source_peak)
    print(f"Music {music['duration']}s; {before:.1f} LUFS / {source_peak:.1f} dBTP; applying {gain:.1f} dB", flush=True)

    typeface = Typography(args.font_dir)
    dataset = statistics()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="assembly-", dir=args.output) as scratch:
        folder = Path(scratch)
        notice = folder / "notice.png"
        overlay_image(lambda draw: typeface.text(draw, (122, 71), DISCLOSURE, 32, "korean-bold"),
                      notice, (18, 11), 184)
        parts = []
        hashes = set()
        for index, (scene, path) in enumerate(zip(SCENES, paths), 1):
            part = folder / f"scene-{index:02d}.mp4"
            if scene.caption:
                title = folder / "caption.png"
                overlay_image(lambda draw: caption_text(typeface, draw, scene, dataset), title, (23, 17), 180)
                print(f"Rendering overlays for {scene.stem}", flush=True)
                render_ai(args.ffmpeg, path, notice, title, part, scene.caption_end)
            else:
                shutil.copyfile(path, part)
            video = exact_video(probe(args.ffprobe, part), scene.length, SIZE)
            compatible(video)
            hashes.add(video["extradata_hash"])
            parts.append(part)
        if len(hashes) != 1:
            raise ValueError("H.264 decoder configuration differs across segments; refusing to stream-copy")
        playlist = folder / "timeline.ffconcat"
        playlist.write_text("ffconcat version 1.0\n" + "".join(
            f"file '{part.name}'\nduration {scene.length}\n" for scene, part in zip(SCENES, parts)),
            encoding="ascii", newline="\n")
        output = folder / OUTPUT_NAME
        mux(args.ffmpeg, playlist, args.audio, gain, output)
        verify(args.ffmpeg, args.ffprobe, output, parts)
        if any(media_digest(path) != digest for path, digest in signatures.items()):
            raise ValueError("An input media file changed during the assembly")
        previews(args.ffmpeg, output, folder, typeface)
        timeline(folder, dataset)
        for name in DELIVERABLES:
            publish(folder / name, args.output / name)


if __name__ == "__main__":
    main()
