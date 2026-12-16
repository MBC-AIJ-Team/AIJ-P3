"""Start a packaged PULSE edition from any working directory."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sys

import serve_web


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent
    try:
        profile = json.loads((folder / "runtime.json").read_bytes())
        web = (folder / profile["web"]).resolve()
        for name, expected in profile["assets"].items():
            with (web / name).open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError(f"SHA-256 mismatch: {name}")
    except (OSError, ValueError, KeyError) as error:
        parser.error(f"{error}. Extract the entire ZIP again and retry.")

    sys.argv[1:] = ["--port", str(args.port), "--directory", str(web)]
    if "map" in profile:
        sys.argv.extend(["--pulse-map", str(folder / profile["map"]),
                         "--analysis", str(folder / profile["analysis"])])
    try:
        serve_web.main()
    except OSError as error:
        parser.error(f"{error}. Try START_PULSE.bat --port 8001 if the port is busy.")


if __name__ == "__main__":
    main()
