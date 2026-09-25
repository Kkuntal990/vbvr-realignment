"""Private Google key file, hidden-input setup, and project-balanced request routing."""

from __future__ import annotations

import argparse
import fcntl
import getpass
import hashlib
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_FILE = Path.home() / ".config/vbvr/google-keys.json"
UNKNOWN_PROJECT = "unknown"
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\Z")


@dataclass(frozen=True)
class Credential:
    name: str
    project: str
    api_key: str = field(repr=False)

    @property
    def identifier(self) -> str:
        return hashlib.sha256(self.api_key.encode()).hexdigest()

    def provenance(self) -> dict:
        return {
            "credential_id": self.identifier,
            "credential_name": self.name,
            "credential_project": self.project,
        }


def validate(value: dict) -> list[Credential]:
    if not isinstance(value, dict) or value.get("version") != 1:
        raise ValueError("Expected a version 1 Google key file")
    rows = value.get("keys")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Add at least one Google key")
    result = []
    names, identifiers = set(), set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"name", "project", "api_key"}:
            raise ValueError("Each key needs exactly name, project, and api_key fields")
        if any(
            not isinstance(row[k], str) or not LABEL.fullmatch(row[k]) for k in ("name", "project")
        ):
            raise ValueError("Key names and project IDs must be short alphanumeric labels")
        key = row["api_key"]
        if not isinstance(key, str) or len(key) < 20 or any(c.isspace() for c in key):
            raise ValueError("An API key is empty, too short, or contains whitespace")
        entry = Credential(row["name"], row["project"], key)
        if entry.name in names or entry.identifier in identifiers:
            raise ValueError("Duplicate key name or API key")
        names.add(entry.name)
        identifiers.add(entry.identifier)
        result.append(entry)
    return result


def read_credentials(path: Path) -> list[Credential]:
    if path.stat().st_mode & 0o077:
        raise ValueError("Google key file must be private; run chmod 600 on it")
    try:
        value = json.loads(path.read_text())
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError("Invalid JSON in Google key file; contents are not logged") from None
    return validate(value)


def select_credential(
    path: Path,
    request_identity: str,
    prior: dict | None = None,
    avoid_identifier: str | None = None,
) -> Credential:
    """Pin GET/download resumes; distribute new requests across projects first.

    Selection performs no API call and no retry. Existing campaign concurrency,
    retry bounds, and quota backoff still apply. Extra keys in a project do not
    give that project a greater share of requests.
    """
    entries = read_credentials(path)
    if prior is not None:
        matches = [e for e in entries if e.identifier == prior.get("credential_id")]
        if len(matches) != 1 or matches[0].project != prior.get("credential_project"):
            raise ValueError("Saved interaction credential is unavailable; restore its key/project")
        return matches[0]
    alternatives = [e for e in entries if e.identifier != avoid_identifier]
    if alternatives:
        entries = alternatives
    projects = sorted({e.project for e in entries})
    number = int(hashlib.sha256(request_identity.encode()).hexdigest(), 16)
    project = projects[number % len(projects)]
    candidates = sorted((e for e in entries if e.project == project), key=lambda e: e.name)
    return candidates[(number // len(projects)) % len(candidates)]


def add_credential(path: Path, project: str | None, name: str | None, key: str) -> Credential:
    # Group unassigned keys together; do not infer separate quota from each key.
    project = project or UNKNOWN_PROJECT
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock_path = path.with_suffix(".lock")
    descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(descriptor, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        entries = read_credentials(path) if path.exists() else []
        if name is None:
            index = 1
            while f"key-{index:02d}" in {e.name for e in entries}:
                index += 1
            name = f"key-{index:02d}"
        value = {
            "version": 1,
            "keys": [{"name": e.name, "project": e.project, "api_key": e.api_key} for e in entries]
            + [{"name": name, "project": project, "api_key": key.strip()}],
        }
        validated = validate(value)
        descriptor, temporary = tempfile.mkstemp(prefix=".google-keys-", dir=path.parent)
        try:
            with os.fdopen(descriptor, "w") as output:
                json.dump(value, output, indent=2)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return validated[-1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["add", "list", "check"])
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--project", help="Optional Google Cloud project ID, if known")
    parser.add_argument("--name", help="Optional local label; default key-01, key-02, ...")
    args = parser.parse_args()
    try:
        if args.command == "add":
            if not sys.stdin.isatty():
                raise ValueError("Run add in an interactive terminal for hidden key entry")
            key = getpass.getpass("Google API key (hidden): ")
            entry = add_credential(args.file, args.project, args.name, key)
            print(f"Saved {entry.name} in {args.file}")
        else:
            entries = read_credentials(args.file)
            if args.command == "list":
                for entry in entries:
                    print(f"{entry.name}\t{entry.project}")
            known_projects = {e.project for e in entries if e.project != UNKNOWN_PROJECT}
            unassigned = sum(e.project == UNKNOWN_PROJECT for e in entries)
            print(f"Valid local format: {len(entries)} keys, {len(known_projects)} known projects, "
                  f"{unassigned} keys without project IDs. No Google API calls made.")
    except (ValueError, OSError, EOFError):
        # Never echo input values, JSON parser excerpts, or credential-bearing errors.
        raise SystemExit(
            "Key setup failed. Check the project/name, private file permissions, "
            "JSON format, and duplicate entries; no key values are displayed."
        ) from None


if __name__ == "__main__":
    main()
