"""Serve the static PULSE site on localhost, including byte ranges for MP4 seeks."""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re


class StaticHandler(SimpleHTTPRequestHandler):
    def send_head(self):
        self.remaining = None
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parents[1] / "web")
    args = parser.parse_args()
    directory = args.directory.resolve()
    if not directory.is_dir():
        parser.error(f"Directory does not exist: {directory}")
    handler = partial(StaticHandler, directory=directory)
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"PULSE preview: http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
