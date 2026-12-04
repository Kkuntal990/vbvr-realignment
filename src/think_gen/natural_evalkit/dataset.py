"""Load Blender CSV snapshots and explicit Omni evaluation manifests.

Omni membership comes from ``eval_items.jsonl`` (or an explicitly supplied
manifest). ``data.jsonl`` supplies provenance, never additional evaluation IDs.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from .specs import FAMILY_SPECS, split_of

SPLIT_DIRS = {"In_Domain": "In-Domain_50", "Out_of_Domain": "Out-of-Domain_50"}
SPLIT_ALIASES = {**{k: k for k in SPLIT_DIRS}, **{v: k for k, v in SPLIT_DIRS.items()}}


def item_key(row: dict) -> str:
    """Resolve either sample spelling and reject inconsistent manifest identities."""
    key = row.get("item_id")
    family = row.get("family")
    sample = row.get("sample_id", row.get("sample"))
    if key:
        if not isinstance(key, str) or not re.fullmatch(r"[GO]-\d+/\d{5}", key):
            raise ValueError(f"invalid item_id: {key!r}")
        key_family, key_sample = key.split("/")
        family = family or key_family
        sample = sample if sample is not None else key_sample
    if not isinstance(family, str) or family not in FAMILY_SPECS:
        raise ValueError(f"unknown family: {family!r}")
    if not isinstance(sample, str) or not re.fullmatch(r"\d{5}", sample):
        raise ValueError(f"sample must be a five-digit string: {sample!r}")
    resolved = f"{family}/{sample}"
    if key and key != resolved:
        raise ValueError(f"inconsistent identity: {key!r} != {resolved!r}")
    if "sample" in row and row["sample"] != sample:
        raise ValueError(f"inconsistent sample and sample_id for {resolved}")
    return resolved


def read_manifest(path: str | Path, *, allow_empty: bool = False) -> Dict[str, dict]:
    """Read JSONL without silently losing duplicate IDs."""
    rows = {}
    with open(path, encoding="utf-8") as fh:
        for line_number, line in enumerate(fh, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_number}: expected an object")
            key = item_key(row)
            if key in rows:
                raise ValueError(f"duplicate item_id in {path}: {key}")
            rows[key] = row
    if not rows and not allow_empty:
        raise ValueError(f"empty manifest: {path}")
    return rows


def _snapshot_path(root: str, relative: str) -> str:
    """Keep dataset paths within the chosen snapshot."""
    base = Path(root).resolve()
    # Hub cache snapshots use symlinks to blobs outside the snapshot directory.
    # Check lexical membership while allowing those standard cache symlinks.
    path = Path(os.path.abspath(base / relative))
    if Path(relative).is_absolute() or not path.is_relative_to(base):
        raise ValueError(f"dataset path escapes snapshot: {relative!r}")
    return str(path)


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


@dataclass
class NaturalItem:
    """One natural clip and everything an evaluator may consult."""

    family: str
    sample: str
    video_path: str
    prompt: str
    source_prompt: str
    fps: float
    frames: int
    video_sha256: str
    source_sha256: str
    camera: Dict[str, object] = field(default_factory=dict)
    render_flags: List[Dict[str, str]] = field(default_factory=list)
    state_path: Optional[str] = None
    abstract_dir: Optional[str] = None
    task_name: Optional[str] = None
    first_frame_path: Optional[str] = None
    prompt_revision: Optional[str] = None
    bench_split: Optional[str] = None
    domain: str = "blender"
    source: Optional[str] = None
    flags: List[Dict[str, str]] = field(default_factory=list)
    domain_edits: List[Dict[str, str]] = field(default_factory=list)
    provenance: Dict[str, object] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.family}/{self.sample}"

    @property
    def sample_id(self) -> str:
        """Omni manifest spelling, with the legacy ``sample`` still supported."""
        return self.sample

    @property
    def split(self) -> str:
        return SPLIT_ALIASES[self.bench_split] if self.bench_split else split_of(self.family)

    @property
    def index(self) -> int:
        return int(self.sample)

    def state(self) -> Optional[Dict[str, object]]:
        if not self.state_path or not os.path.exists(self.state_path):
            return None
        return _load_json(self.state_path)

    def is_dynamic(self) -> Optional[bool]:
        state = self.state()
        if not state:
            return None
        objects = state.get("objects") or []
        for obj in objects:
            path = obj.get("path") if isinstance(obj, dict) else None
            if path and len({tuple(p) for p in path}) > 1:
                return True
        return False

    def eval_info(self) -> Dict[str, object]:
        info: Dict[str, object] = {
            "task_name": self.task_name or self.family,
            "item_id": self.key,
            "family": self.family,
            "sample": self.sample,
            "sample_id": self.sample,
            "split": self.split,
            "gt_video_path": self.video_path,
            "gt_video_sha256": self.video_sha256,
            "gt_first_frame": self.first_frame_path,
            "gt_final_frame": None,
            "prompt": self.prompt,
            "prompt_revision": self.prompt_revision,
            "domain": self.domain,
            "flags": self.flags,
            "domain_edits": self.domain_edits,
            "state_path": self.state_path,
            "dynamic": self.is_dynamic(),
            "fps": self.fps,
            "frames": self.frames,
        }
        if self.abstract_dir:
            info["abstract_dir"] = self.abstract_dir
        return info


@lru_cache(maxsize=1024)
def _load_json(path: str) -> Dict[str, object]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _abstract_task_dirs(abstract_root: Optional[str]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not abstract_root or not os.path.isdir(abstract_root):
        return out
    for split_dir in SPLIT_DIRS.values():
        base = os.path.join(abstract_root, split_dir)
        if not os.path.isdir(base):
            continue
        for name in os.listdir(base):
            fam = name.split("_", 1)[0]
            if os.path.isdir(os.path.join(base, name)):
                out[fam] = name
    return out


class NaturalBench:
    """Natural snapshots indexed by explicit family and sample identities."""

    def __init__(
        self,
        root: str,
        state_root: Optional[str] = None,
        abstract_root: Optional[str] = None,
        *,
        manifest: Optional[str] = None,
        expected_ids: Optional[Iterable[str]] = None,
        verify_hashes: bool = False,
    ) -> None:
        self.root = str(root)
        self.state_root = state_root
        self.abstract_root = abstract_root
        self._items: Dict[str, NaturalItem] = {}
        self.manifest_path: Optional[str] = None
        self.manifest_sha256: Optional[str] = None
        self.release = {}
        release_path = Path(root) / "release.json"
        if release_path.exists():
            self.release = json.loads(release_path.read_text())
        if manifest is None:
            for name in ("eval_items.jsonl", "data.jsonl"):
                if (Path(root) / name).exists():
                    manifest = str(Path(root) / name)
                    break
        if manifest:
            self._load_manifest(manifest, verify_hashes)
        else:
            self._load_csv()
        if expected_ids is not None:
            ids = list(expected_ids)
            if not ids or len(ids) != len(set(ids)):
                raise ValueError("expected_ids must be nonempty and unique")
            unknown = set(ids) - self._items.keys()
            if unknown:
                raise ValueError(f"expected IDs absent from dataset: {sorted(unknown)}")
            self._items = {key: self._items[key] for key in ids}

    def _load_manifest(self, manifest: str, verify_hashes: bool) -> None:
        path = Path(manifest)
        if not path.exists():
            path = Path(self.root) / manifest
        self.manifest_path = str(path.resolve())
        self.manifest_sha256 = file_sha256(path)
        rows = read_manifest(path)
        data_path = Path(self.root) / "data.jsonl"
        metadata = read_manifest(data_path) if data_path.exists() else {}
        for key, row in rows.items():
            meta = metadata.get(key, {})
            if metadata and not meta:
                raise ValueError(f"manifest item absent from data.jsonl: {key}")
            for field_name in ("prompt", "first_frame", "bench_split", "prompt_revision"):
                if field_name in row and field_name in meta and row[field_name] != meta[field_name]:
                    raise ValueError(f"manifest/data mismatch for {key}: {field_name}")
            video = row.get("gt_video", row.get("video", meta.get("video")))
            sha = row.get("gt_video_sha256", row.get("video_sha256", meta.get("video_sha256")))
            if meta.get("video") and video != meta["video"]:
                raise ValueError(f"manifest/data video mismatch for {key}")
            if meta.get("video_sha256") and sha != meta["video_sha256"]:
                raise ValueError(f"manifest/data hash mismatch for {key}")
            merged = {**meta, **row}
            prompt = merged.get("prompt")
            if not isinstance(prompt, str) or not prompt.strip():
                raise ValueError(f"missing revised prompt for {key}")
            revision = merged.get("prompt_revision", self.release.get("prompt_revision"))
            if not revision:
                raise ValueError(f"missing prompt_revision for {key}")
            if self.release.get("prompt_revision") not in (None, revision):
                raise ValueError(f"prompt revision differs from release for {key}")
            split = merged.get("bench_split")
            if split not in SPLIT_ALIASES:
                raise ValueError(f"missing or invalid bench_split for {key}: {split!r}")
            if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise ValueError(f"missing or invalid video hash for {key}")
            if not video or not merged.get("first_frame"):
                raise ValueError(f"missing reference video/first frame for {key}")
            video_path = _snapshot_path(self.root, video)
            first_frame = _snapshot_path(self.root, merged["first_frame"])
            for media in (video_path, first_frame):
                if not os.path.isfile(media):
                    raise ValueError(f"missing dataset media for {key}: {media}")
            if verify_hashes and file_sha256(video_path) != sha:
                raise ValueError(f"reference video hash mismatch for {key}")
            fam, sid = key.split("/")
            self._items[key] = NaturalItem(
                family=fam,
                sample=sid,
                video_path=video_path,
                prompt=prompt,
                source_prompt=merged.get("source_prompt", merged.get("source_task", "")),
                fps=float(merged.get("fps") or 0.0),
                frames=int(merged.get("frames") or 0),
                video_sha256=sha,
                source_sha256=merged.get("blender_video_sha256", ""),
                first_frame_path=first_frame,
                prompt_revision=revision,
                bench_split=split,
                domain="omni",
                source=merged.get("source"),
                flags=list(merged.get("flags") or []),
                domain_edits=list(merged.get("domain_edits") or []),
                provenance={
                    "manifest_sha256": self.manifest_sha256,
                    "source_release_manifest_sha256": self.release.get(
                        "source_release_manifest_sha256"
                    ),
                    "selection_snapshot_sha256": self.release.get("snapshot_sha256"),
                    "run": merged.get("run"),
                },
            )

    def _load_csv(self) -> None:
        task_dirs = _abstract_task_dirs(self.abstract_root)
        meta = self._read_meta()
        with open(os.path.join(self.root, "metadata.csv"), newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                key = item_key(row)
                if key in self._items:
                    raise ValueError(f"duplicate item_id in metadata.csv: {key}")
                fam, sid = key.split("/")
                m = meta.get((fam, sid), {})
                state_path = None
                if self.state_root:
                    cand = os.path.join(self.state_root, fam, sid, "input.json")
                    state_path = cand if os.path.exists(cand) else None
                abstract_dir = None
                task_name = task_dirs.get(fam)
                if self.abstract_root and task_name:
                    cand = os.path.join(
                        self.abstract_root, SPLIT_DIRS[split_of(fam)], task_name, sid
                    )
                    abstract_dir = cand if os.path.isdir(cand) else None
                self._items[key] = NaturalItem(
                    family=fam,
                    sample=sid,
                    video_path=os.path.join(self.root, row["video"]),
                    prompt=row.get("prompt", ""),
                    source_prompt=row.get("source_prompt", ""),
                    fps=float(row.get("fps") or 0.0),
                    frames=int(float(row.get("frames") or 0)),
                    video_sha256=row.get("video_sha256", ""),
                    source_sha256=row.get("source_sha256", ""),
                    camera=dict((m.get("provenance") or {}).get("camera") or {}),
                    render_flags=list(m.get("render_flags") or []),
                    state_path=state_path,
                    abstract_dir=abstract_dir,
                    task_name=task_name,
                )

    def _read_meta(self) -> Dict[tuple, Dict[str, object]]:
        out: Dict[tuple, Dict[str, object]] = {}
        meta_dir = os.path.join(self.root, "meta")
        if not os.path.isdir(meta_dir):
            return out
        for name in os.listdir(meta_dir):
            if not name.endswith(".jsonl"):
                continue
            for key, row in read_manifest(os.path.join(meta_dir, name)).items():
                out[tuple(key.split("/"))] = row
        return out

    def items(self, families: Optional[Iterable[str]] = None) -> List[NaturalItem]:
        wanted = set(families) if families is not None else None
        out = [it for it in self._items.values() if wanted is None or it.family in wanted]
        return sorted(out, key=lambda it: (it.family[0], int(it.family.split("-")[1]), it.sample))

    def get(self, family: str, sample: str) -> NaturalItem:
        return self._items[f"{family}/{sample}"]

    def families(self) -> List[str]:
        present = {it.family for it in self._items.values()}
        return [f for f in FAMILY_SPECS if f in present]

    def __len__(self) -> int:
        return len(self._items)
