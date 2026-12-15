"""Render the three PULSE motion graphics from approved local design assets."""

import argparse
from functools import cache
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from xml.etree import ElementTree as ET

from fontTools.ttLib import TTFont
from PIL import Image, ImageColor, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
SIZE = (1920, 1080)
FPS = 24
DARK = "#090909"
BG = "#111111"
INK = "#F5F5F5"
MUTED = "#AAAAAA"
ACCENT = "#E84135"
GRID = "#333333"
SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)


@cache
def font(path, size):
    return ImageFont.truetype(str(path), size)


@cache
def glyphs(path):
    with TTFont(path) as face:
        return frozenset(face.getBestCmap())


class Typography:
    def __init__(self, directory):
        windows = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        self.faces = {}
        for key, approved, fallback in (
            ("inter", "Inter-Regular.ttf", "segoeui.ttf"),
            ("inter-bold", "Inter-Bold.ttf", "segoeuib.ttf"),
            ("korean", "PulseKorean-Regular.ttf", "malgun.ttf"),
            ("korean-bold", "PulseKorean-Bold.ttf", "malgunbd.ttf"),
        ):
            path = directory / approved
            self.faces[key] = path if path.is_file() else windows / fallback
        print("Fonts:", ", ".join(path.name for path in self.faces.values()))

    def text(self, draw, at, text, size, face="korean", color=INK, anchor="lt"):
        path = self.faces[face]
        missing = set(map(ord, text)) - glyphs(path)
        if missing:
            raise ValueError(f"{path.name} has no glyphs for {''.join(map(chr, sorted(missing)))!r}")
        chosen_font = font(path, size)
        bounds = draw.textbbox(at, text, font=chosen_font, anchor=anchor)
        if not (72 <= bounds[0] <= bounds[2] <= 1848 and 54 <= bounds[1] <= bounds[3] <= 1026):
            raise ValueError(f"Text outside the safe area: {text!r} {bounds}")
        draw.text(at, text, font=chosen_font, fill=color, anchor=anchor)
        return chosen_font.getlength(text)


def solid(color=BG):
    return Image.new("RGB", SIZE, color)


def ease(value):
    amount = max(0.0, min(value, 1.0))
    return amount * amount * (3 - 2 * amount)


def svg_layer(path, visible_id):
    from resvg_py import svg_to_bytes

    svg = ET.parse(path).getroot()
    for child in list(svg):
        if child.tag != f"{{{SVG_NS}}}defs" and child.get("id") != visible_id:
            svg.remove(child)
    source = ET.tostring(svg, encoding="unicode")
    with Image.open(BytesIO(svg_to_bytes(svg_string=source, width=1147, height=962))) as rendered:
        return rendered.convert("RGBA")


def composite_at(base, overlay, at, opacity=1):
    alpha = overlay.getchannel("A")
    if opacity != 1:
        alpha = alpha.point([round(value * opacity) for value in range(256)])
    base.paste(overlay, at, alpha)


def heartbeat(svg):
    grid = svg_layer(svg, "pulse-grid")
    trace = svg_layer(svg, "pulse-trace")
    center = (960, 540)
    origin = (332 / 620, 256 / 520)
    trace_at = tuple(c - round(p * size) for c, p, size in zip(center, origin, trace.size))
    start, _, end, _ = trace.getchannel("A").getbbox()
    blank = solid(DARK)
    fade_start = round(3.5 * FPS)
    last_frame = 4 * FPS - 1

    def frame(index):
        time = index / FPS
        if time < .5 or index == last_frame:
            return blank
        image = blank.copy()
        if time >= 2:
            expansion = ease((time - 2) / 1.5)
            scale = .84 + .19 * expansion
            size = tuple(round(value * scale) for value in grid.size)
            at = tuple(c - round(p * value) for c, p, value in zip(center, origin, size))
            composite_at(image, grid.resize(size, Image.Resampling.LANCZOS), at, ease((time - 2) / .43))
        edge = start + round((end - start) * ease((time - .5) / 1.5))
        if edge > start:
            composite_at(image, trace.crop((0, 0, edge, trace.height)), trace_at)
        if index >= fade_start:
            return Image.blend(image, blank, ease((index - fade_start) / (last_frame - fade_start)))
        return image

    return frame


def slot_label(slot):
    return slot.replace("-", "–").replace("시간대", "시").replace("시이", "시 이")


def approved_inputs():
    payload = json.loads((ROOT / "data/analysis/pulse_2025.json").read_text(encoding="utf-8"))
    tables = payload["tables"]
    hourly = sorted(tables["hourly"], key=lambda row: row["slot_order"])
    share = next(row for row in tables["concentration"] if row["day_type"] == "전체")
    chart = ET.parse(ROOT / "web/assets/charts/editorial/01_hourly.svg")
    svg_rows = chart.findall(f".//{{{SVG_NS}}}circle")
    if len(hourly) != 20 or [row["evidence_id"] for row in hourly] != [point.get("data-evidence-id") for point in svg_rows]:
        raise ValueError("Approved hourly JSON and editorial SVG use different observations")
    ticks = sorted(int(node.text) for node in chart.findall(f".//{{{SVG_NS}}}text") if node.text and node.text.isdecimal())
    if len(ticks) < 2 or ticks[0] != 0 or max(row["daily_mean"] for row in hourly) > ticks[-1] * 10_000:
        raise ValueError("Approved chart axis does not cover the hourly data")
    selected = {share["first_slot"], share["second_slot"]}
    peaks = [index for index, row in enumerate(hourly) if row["slot"] in selected]
    if len(peaks) != 2:
        raise ValueError("Expected both concentration slots in the hourly series")
    agency = hourly[0]["conditions"].split()[0]
    scope = re.search(r"\d+~\d+호선", hourly[0]["conditions"]).group()
    source = f"{agency} · {payload['period'][:4]}년 관할 {scope}"
    return hourly, share, peaks, ticks, source


def double_pulse(typeface, hourly, share, peaks, ticks, source):
    page = solid()
    draw = ImageDraw.Draw(page)
    typeface.text(draw, (118, 92), "THE DOUBLE PULSE", 92, "inter-bold")
    typeface.text(draw, (122, 213), "두 시간대에 집중된 연간 승하차 기록", 43, "korean-bold")
    typeface.text(draw, (122, 327), "일평균 승하차 · 만 건", 33, color=MUTED)
    draw.line((1207, 329, 1207, 862), fill=GRID, width=2)
    typeface.text(draw, (1294, 327), "시간대별 일평균", 33, color=MUTED)

    left, right, top, bottom = 204, 1139, 397, 817
    axis_max = ticks[-1] * 10_000
    points = [
        (round(left + index * (right - left) / (len(hourly) - 1)),
         round(bottom - row["daily_mean"] / axis_max * (bottom - top)))
        for index, row in enumerate(hourly)
    ]
    for tick in ticks:
        y = round(bottom - tick * 10_000 / axis_max * (bottom - top))
        draw.line((left, y, right, y), fill=GRID, width=2)
        typeface.text(draw, (181, y), str(tick), 30, "inter", MUTED, "rm")
    for index in (0, 5, 9, 14, len(hourly) - 1):
        slot = hourly[index]["slot"]
        label = slot_label(slot) if index in (0, len(hourly) - 1) else f"{slot[:2]}시"
        typeface.text(draw, (points[index][0], 854), label, 30, color=MUTED, anchor="mt")
    draw.line((122, 929, 1798, 929), fill=GRID, width=2)
    typeface.text(draw, (122, 966), source.replace("년 관할", "년 · 관할"), 32, color=MUTED)

    def show_peak(target, index, at):
        painter = ImageDraw.Draw(target)
        x, y = points[index]
        painter.line((x, y + 12, x, bottom), fill="#7A3934", width=2)
        painter.ellipse((x - 11, y - 11, x + 11, y + 11), fill=BG, outline=ACCENT, width=4)
        row = hourly[index]
        typeface.text(painter, (1294, at), slot_label(row["slot"]), 36, "korean-bold")
        value = f"{row['daily_mean'] / 10_000:.1f}"
        width = typeface.text(painter, (1291, at + 44), value, 74, "inter-bold")
        typeface.text(painter, (1305 + width, at + 76), "만 건", 32, "korean-bold")

    # Render each post-reveal state once, including the labels derived from JSON.
    curve = page.copy()
    ImageDraw.Draw(curve).line(points, fill=ACCENT, width=6, joint="curve")
    morning = curve.copy()
    show_peak(morning, peaks[0], 390)
    evening = morning.copy()
    show_peak(evening, peaks[1], 522)
    final = evening.copy()
    final_draw = ImageDraw.Draw(final)
    final_draw.line((1294, 660, 1795, 660), fill=GRID, width=2)
    typeface.text(final_draw, (1294, 690), "두 시간대의 연간 비중", 33, color=MUTED)
    typeface.text(final_draw, (1289, 737), f"{share['share_percent']:.2f}%", 98, "inter-bold", ACCENT)
    typeface.text(final_draw, (1294, 854), "두 시간대 연간 합계 ÷ 전체 연간 승하차", 30, color=MUTED)

    def frame(index):
        time = index / FPS
        if time < 3:
            cursor = time / 3 * (len(points) - 1)
            whole = int(cursor)
            fraction = cursor - whole
            x, y = points[whole]
            next_x, next_y = points[whole + 1]
            partial = (round(x + fraction * (next_x - x)), round(y + fraction * (next_y - y)))
            image = page.copy()
            ImageDraw.Draw(image).line([*points[:whole + 1], partial], fill=ACCENT, width=6, joint="curve")
            return image
        if time < 5:
            return morning
        if time < 7:
            return evening
        if time < 8:
            return Image.blend(evening, final, ease(time - 7))
        return final

    return frame


def finale(typeface, source):
    page = solid()
    draw = ImageDraw.Draw(page)
    width = typeface.text(draw, (172, 373), "PULSE", 225, "inter-bold", anchor="ls")
    typeface.text(draw, (177 + width, 373), ".", 225, "inter-bold", ACCENT, anchor="ls")
    typeface.text(draw, (181, 465), "THE RHYTHM OF SEOUL", 58, "inter-bold")
    typeface.text(draw, (181, 570), "도시의 리듬은 매일 같지 않다.", 55, "korean-bold")
    draw.line((181, 730, 1738, 730), fill=GRID, width=2)
    typeface.text(draw, (181, 777), "DATA :", 39, "inter-bold", ACCENT)
    typeface.text(draw, (326, 777), source, 39)
    typeface.text(draw, (181, 852), "AI 생성 영상 및 음악 사용", 39, color=MUTED)
    blank = solid()

    def frame(index):
        return page if index >= FPS else Image.blend(blank, page, ease(index / FPS))

    return frame


def encode(ffmpeg, destination, length, render):
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", "1920x1080",
        "-framerate", str(FPS), "-i", "pipe:0", "-an",
        "-vf", "scale=out_color_matrix=bt709:out_range=limited,setsar=1,format=yuv420p,"
        "setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-profile:v", "high", "-level:v", "4.0",
        "-color_range", "tv", "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709",
        "-movflags", "+faststart+write_colr", str(destination),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        try:
            for index in range(length * FPS):
                encoder.stdin.write(render(index).tobytes())
        finally:
            encoder.stdin.close()
        if encoder.wait() != 0:
            raise RuntimeError(f"FFmpeg encoding failed: {destination.name}")


def verify(ffmpeg, ffprobe, path, length):
    result = subprocess.run([
        ffprobe, "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path),
    ], check=True, capture_output=True, text=True)
    info = json.loads(result.stdout)
    video, = info["streams"]
    expected = {
        "codec_type": "video", "codec_name": "h264", "width": SIZE[0], "height": SIZE[1],
        "pix_fmt": "yuv420p", "sample_aspect_ratio": "1:1", "display_aspect_ratio": "16:9",
        "avg_frame_rate": f"{FPS}/1", "r_frame_rate": f"{FPS}/1",
        "nb_read_frames": str(length * FPS), "color_range": "tv", "color_space": "bt709",
        "color_transfer": "bt709", "color_primaries": "bt709",
    }
    differences = {name: (value, video.get(name)) for name, value in expected.items() if video.get(name) != value}
    if differences or float(info["format"]["duration"]) != length or float(video["duration"]) != length:
        raise ValueError(f"Unexpected MP4 properties for {path.name}: {differences or info['format']['duration']}")
    subprocess.run([ffmpeg, "-v", "error", "-xerror", "-i", str(path), "-map", "0:v:0", "-f", "null", "-"], check=True)
    print(f"Verified {path.name}: {length:.0f}s / {length * FPS} frames, H.264, yuv420p, BT.709, video only")


def previews(ffmpeg, video, times):
    for seconds in times:
        label = f"{seconds:05.2f}s"
        path = video.with_name(f"{video.stem}_{label}.png")
        subprocess.run([
            ffmpeg, "-v", "error", "-y", "-ss", str(seconds), "-i", str(video), "-frames:v", "1",
            "-update", "1", str(path),
        ], check=True)
        yield path, f"{video.stem.removeprefix('PULSE_GRAPHIC_')} / {label}"


def contact_sheet(path, frames, typeface):
    cell_width, cell_height = 448, 252
    margin, gap, label_space = 26, 18, 48
    image = Image.new("RGB", (2 * margin + 4 * cell_width + 3 * gap, 2 * margin + 2 * (cell_height + label_space) + gap), GRID)
    draw = ImageDraw.Draw(image)
    for index, (frame, label) in enumerate(frames):
        row, col = divmod(index, 4)
        x = margin + col * (cell_width + gap)
        y = margin + row * (cell_height + label_space + gap)
        with Image.open(frame) as source:
            image.paste(source.resize((cell_width, cell_height), Image.Resampling.LANCZOS), (x, y))
        draw.text((x, y + cell_height + 9), label, fill=INK, font=font(typeface.faces["inter"], 20), anchor="lt")
    image.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/film/graphics")
    parser.add_argument("--font-dir", type=Path, default=ROOT / "outputs/journal/v1.0/assets/fonts")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    args = parser.parse_args()
    for executable in (args.ffmpeg, args.ffprobe):
        if shutil.which(executable) is None:
            parser.error(f"{executable} was not found; pass its executable path")
    typeface = Typography(args.font_dir)
    hourly, share, peaks, ticks, source = approved_inputs()
    specifications = (
        ("PULSE_GRAPHIC_01_INTRO", 4, heartbeat(ROOT / "web/assets/pulse-signal.svg"), (1.25, 3)),
        ("PULSE_GRAPHIC_02_DATA", 12, double_pulse(typeface, hourly, share, peaks, ticks, source), (2, 4, 6, 9)),
        ("PULSE_GRAPHIC_03_OUTRO", 4, finale(typeface, source), (.5, 2)),
    )
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="render-", dir=args.output) as temporary:
        folder = Path(temporary)
        frames = []
        for name, length, render, times in specifications:
            path = folder / f"{name}.mp4"
            print(f"Rendering {name}", flush=True)
            encode(args.ffmpeg, path, length, render)
            verify(args.ffmpeg, args.ffprobe, path, length)
            frames.extend(previews(args.ffmpeg, path, times))
        contact_sheet(folder / "PULSE_GRAPHICS_PREVIEW.png", frames, typeface)
        for path in folder.iterdir():
            path.replace(args.output / path.name)


if __name__ == "__main__":
    main()
