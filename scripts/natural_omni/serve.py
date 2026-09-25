"""Serve local galleries and MP4s with HTTP byte ranges for browser playback."""

from __future__ import annotations

import argparse
from pathlib import Path

from aiohttp import web


def create_app(directory: Path) -> web.Application:
    root = directory.resolve()

    async def file_response(request: web.Request) -> web.StreamResponse:
        target = (root / request.match_info["path"]).resolve()
        if not target.is_relative_to(root):
            raise web.HTTPNotFound()
        if target.is_dir():
            if not request.path.endswith("/"):
                raise web.HTTPPermanentRedirect(
                    location=str(request.rel_url.with_path(request.path + "/"))
                )
            target = target / "index.html"
        if not target.is_file() or not target.resolve().is_relative_to(root):
            raise web.HTTPNotFound()
        headers = {"Cache-Control": "no-cache"} if target.suffix == ".html" else {}
        return web.FileResponse(target, headers=headers)

    app = web.Application()
    app.router.add_get("/{path:.*}", file_response)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--port", type=int, default=8781)
    args = parser.parse_args()
    web.run_app(create_app(args.directory), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
