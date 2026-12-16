"""Serve the static PULSE site on localhost, including byte ranges for MP4 seeks."""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
from urllib.parse import urlsplit

from pulse_map_preview import CUBE_URL, GEOMETRY_URL, prepare_preview


class StaticHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, pulse_map, **kwargs):
        self.pulse_map = pulse_map
        super().__init__(*args, **kwargs)

    def send_head(self):
        self.remaining = None
        request_path = urlsplit(self.path).path
        if request_path in (GEOMETRY_URL, CUBE_URL):
            from io import BytesIO

            content = self.pulse_map.get(request_path, b"null")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            return BytesIO(content)
        requested = self.headers.get("Range")
        path = Path(self.translate_path(self.path))
        if requested is None or path.suffix.lower() != ".mp4" or not path.is_file():
            return super().send_head()

        size = path.stat().st_size
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", requested)
        if not match or not any(match.groups()) or not size:
            return self.unsatisfiable(size)
        first, last = match.groups()
        if first:
            start = int(first)
            end = min(int(last), size - 1) if last else size - 1
        else:
            start = max(0, size - int(last))
            end = size - 1
        if start > end:
            return self.unsatisfiable(size)
        try:
            stream = path.open("rb")
        except OSError:
            self.send_error(404)
            return None
        stream.seek(start)
        self.remaining = end - start + 1
        self.send_response(206)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(self.remaining))
        self.end_headers()
        return stream

    def unsatisfiable(self, size):
        self.send_response(416)
        self.send_header("Content-Range", f"bytes */{size}")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return None

    def copyfile(self, source, output):
        try:
            if self.remaining is None:
                super().copyfile(source, output)
            else:
                remaining = self.remaining
                while remaining and (chunk := source.read(min(remaining, 65536))):
                    output.write(chunk)
                    remaining -= len(chunk)
        except ConnectionError:
            pass  # The browser may cancel an active range when seeking.


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--directory", type=Path, default=root / "web")
    parser.add_argument("--analysis", type=Path, default=root / "data/analysis/pulse-v2/json",
                        help="directory containing the approved map aggregation JSON")
    parser.add_argument("--pulse-map", type=Path, metavar="PROTOTYPE_DIRECTORY",
                        help="enable approved local spatial preview from the v1.2 ZIP and v1.3 HTML")
    args = parser.parse_args()
    directory = args.directory.resolve()
    if not directory.is_dir():
        parser.error(f"Directory does not exist: {directory}")
    try:
        pulse_map = prepare_preview(args.pulse_map, args.analysis) if args.pulse_map else {}
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    handler = partial(StaticHandler, directory=directory, pulse_map=pulse_map)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"PULSE preview: http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
