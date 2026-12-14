"""Dev entrypoint for the NanoPro Web Studio.

    python -m webstudio.run                # http://localhost:8510
    python -m webstudio.run --port 9001 --host 0.0.0.0
"""
from __future__ import annotations

import argparse

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="NanoPro Reel Maker v2.4 — Web Studio")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8510)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()
    uvicorn.run("webstudio.server:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
