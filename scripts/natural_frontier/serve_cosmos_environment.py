#!/usr/bin/env python3
"""Serve only the public Cosmos installation to another task pod, bypassing slow PVC writes.

Run on the CPU setup pod after CLI import validation. No data, credentials,
Hugging Face cache, or arbitrary filesystem paths are exposed by this handler.
"""

import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path("/workspace/cosmos-framework")


class EnvironmentHandler(BaseHTTPRequestHandler):
    """Stream a fixed, compressed installation bundle over the internal pod network."""

    def do_GET(self) -> None:
        if self.path != "/environment.tar.zst":
            self.send_error(404)
            return
        if not (ROOT / ".venv/bin/python").exists():
            self.send_error(503, "Environment missing")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/zstd")
        self.end_headers()
        tar = subprocess.Popen(
            [
                "tar",
                "-C",
                "/workspace",
                "--exclude=cosmos-framework/.git",
                "-cf",
                "-",
                "cosmos-framework",
            ],
            stdout=subprocess.PIPE,
        )
        assert tar.stdout is not None
        compressor = subprocess.Popen(
            ["zstd", "-T2", "-1", "-c"],
            stdin=tar.stdout,
            stdout=subprocess.PIPE,
        )
        tar.stdout.close()
        assert compressor.stdout is not None
        try:
            while chunk := compressor.stdout.read(1024 * 1024):
                self.wfile.write(chunk)
        finally:
            compressor.stdout.close()
            if compressor.poll() is None:
                compressor.terminate()
            if tar.poll() is None:
                tar.terminate()
            compressor.wait()
            tar.wait()


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), EnvironmentHandler).serve_forever()
