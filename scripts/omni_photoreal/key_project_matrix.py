"""Check whether the pooled Gemini API keys belong to one Google Cloud project.

Google rate-limits per project, not per key, so the key pool adds capacity only if its keys sit in
different projects. The Gemini Files API stores files per project, so a file uploaded with one key
is visible to every other key of the same project. Each key uploads a 6-byte text file, every key
lists and directly fetches every file, and all files are deleted afterwards. The calls are free.

A clean diagonal (each key sees only its own file) means isolated file stores, i.e. very likely
separate projects. It does not prove separate *quota*; a cross-key 429 check does that.

Key values are never printed. Keys come from the pool file written by the Codex
``credentials.py add`` command (``~/.config/vbvr/google-keys.json``).

Usage:
    python scripts/omni_photoreal/key_project_matrix.py [--keys-file PATH]
"""

import argparse
import json
import logging
import os
import urllib.error
import urllib.request
import uuid
from typing import Any

logger = logging.getLogger(__name__)

API = "https://generativelanguage.googleapis.com"
DEFAULT_KEYS_FILE = "~/.config/vbvr/google-keys.json"


def call(
    method: str,
    url: str,
    key: str,
    body: dict[str, Any] | bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], Any]:
    """Make one Gemini REST call with the key in the ``x-goog-api-key`` header.

    Args:
        method: HTTP method.
        url: Full request URL.
        key: API key (sent as a header, never in the URL).
        body: JSON-serialisable dict, raw bytes, or None.
        headers: Extra request headers.

    Returns:
        (status, lower-cased response headers, parsed JSON body or error text).
    """
    merged = {"x-goog-api-key": key, **(headers or {})}
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    if data is not None and "Content-Type" not in merged:
        merged["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=merged, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            response_headers = {k.lower(): v for k, v in response.headers.items()}
            return response.status, response_headers, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, {}, exc.read().decode(errors="replace")


def upload_probe(key: str) -> str:
    """Upload a 6-byte text file with ``key`` and return its ``files/<id>`` name."""
    status, headers, _ = call(
        "POST",
        f"{API}/upload/v1beta/files",
        key,
        {"file": {"display_name": f"project-probe-{uuid.uuid4().hex[:6]}"}},
        {
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": "6",
            "X-Goog-Upload-Header-Content-Type": "text/plain",
        },
    )
    if status != 200 or "x-goog-upload-url" not in headers:
        raise RuntimeError(f"upload start failed: HTTP {status}")
    status, _, body = call(
        "POST",
        headers["x-goog-upload-url"],
        key,
        b"probe\n",
        {
            "X-Goog-Upload-Command": "upload, finalize",
            "X-Goog-Upload-Offset": "0",
            "Content-Type": "text/plain",
        },
    )
    if status != 200:
        raise RuntimeError(f"upload finalize failed: HTTP {status}")
    return body["file"]["name"]


def listed_files(key: str) -> set[str]:
    """Return the names of every file the key can list (one page of 100 is plenty here)."""
    status, _, body = call("GET", f"{API}/v1beta/files?pageSize=100", key)
    return {f["name"] for f in body.get("files", [])} if status == 200 else set()


def run(keys: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    """Build the reader-by-uploader visibility matrix, always deleting the probe files.

    Args:
        keys: Pool entries with ``name`` and ``api_key``.

    Returns:
        ``matrix[reader][uploader]`` = ``"L"`` listed, ``"G"`` direct GET 200, both, or ``"."``.
    """
    files: dict[str, str] = {}
    matrix: dict[str, dict[str, str]] = {}
    try:
        for entry in keys:
            files[entry["name"]] = upload_probe(entry["api_key"])
        for reader in keys:
            visible = listed_files(reader["api_key"])
            row: dict[str, str] = {}
            for uploader in keys:
                name = files[uploader["name"]]
                got = call("GET", f"{API}/v1beta/{name}", reader["api_key"])[0] == 200
                row[uploader["name"]] = ("L" if name in visible else "") + (
                    "G" if got else ""
                ) or "."
            matrix[reader["name"]] = row
    finally:
        for entry in keys:
            if entry["name"] in files:
                status = call("DELETE", f"{API}/v1beta/{files[entry['name']]}", entry["api_key"])[0]
                logger.info("cleanup %s: delete HTTP %d", entry["name"], status)
    return matrix


def main() -> None:
    """Print the visibility matrix and a one-line verdict."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--keys-file", default=DEFAULT_KEYS_FILE)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    with open(os.path.expanduser(args.keys_file)) as handle:
        keys = json.load(handle)["keys"]
    matrix = run(keys)
    names = [entry["name"] for entry in keys]
    print("rows = reader, cols = uploader;  L = listed, G = direct GET 200, . = neither")
    print("        " + "  ".join(name[-2:] for name in names))
    for reader in names:
        print(f"{reader}  " + "  ".join(matrix[reader][u].ljust(2) for u in names))
    diagonal = all((matrix[r][u] != ".") == (r == u) for r in names for u in names)
    print(
        "verdict: isolated file stores (very likely separate projects)"
        if diagonal
        else "verdict: some keys share a file store (same project)"
    )


if __name__ == "__main__":
    main()
