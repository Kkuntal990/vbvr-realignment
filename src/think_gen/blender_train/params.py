"""Read per-clip generator parameters from VBVR's ``metadata.parquet``.

The parquet has one row per clip for all 100 training families (10,000 each). Columns used:
``generator``, ``sample_id``, ``prompt``, ``metadata_json`` (``{"parameters": {...}}``) and
``ground_truth_video_path``.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import pyarrow.compute as pc
import pyarrow.parquet as pq

DEFAULT_PARQUET = Path("outputs/vbvr-1m/inputs/vbvr_data_metadata.parquet")
# Current de-leaked prompts for all 1M clips (v8 rule chain, HF xvreason/vbvr-thinkgen-1m).
DEFAULT_PROMPTS = Path("outputs/vbvr-1m/hf/metadata.csv")


@dataclass
class SourceClip:
    """One VBVR training clip as stored in the parquet."""

    family: str
    clip_id: str
    video: str
    prompt: str
    parameters: dict[str, Any]
    raw_prompt: str = ""


def clip_id_from_video(video: str) -> str:
    """``O-53_clock.../clock_task/clock_00000097/ground_truth.mp4`` -> ``00000097``."""
    return Path(video).parent.name.rsplit("_", 1)[-1]


@lru_cache(maxsize=2)
def _v8_prompts(path: str, family: str) -> dict[str, str]:
    """``video -> prompt`` for one family from the v8 metadata CSV.

    Reading the 1M-row CSV takes about a minute, so each family's slice is cached next to
    it (``<csv>.by-family/<family>.json``) keyed by the CSV's size and mtime.
    """
    import pandas as pd

    src = Path(path)
    st = src.stat()
    cache = src.parent / f"{src.name}.by-family" / f"{family}.json"
    stamp = f"{st.st_size}:{int(st.st_mtime)}"
    if cache.exists():
        data = json.loads(cache.read_text())
        if data.get("stamp") == stamp:
            return data["prompts"]
    out: dict[str, str] = {}
    for chunk in pd.read_csv(path, chunksize=200_000):
        sub = chunk[chunk["video"].str.startswith(family + "_")]
        out.update(zip(sub["video"], sub["prompt"]))
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"stamp": stamp, "prompts": out}))
    return out


@lru_cache(maxsize=4)
def _table(parquet: str) -> Any:
    return pq.read_table(
        parquet,
        columns=["generator", "prompt", "metadata_json", "ground_truth_video_path"],
    )


def _family_table(parquet: str, family: str) -> Any:
    """One family's rows, cached as ``<parquet>.by-family/<family>.parquet``.

    The full table (1M rows with a large JSON column) takes about a minute to load; a
    family slice loads in well under a second.
    """
    src = Path(parquet)
    st = src.stat()
    cache = src.parent / f"{src.name}.by-family" / f"{family}.{st.st_size}.parquet"
    if cache.exists():
        return pq.read_table(cache)
    t = _table(parquet)
    sub = t.filter(pc.starts_with(t.column("generator"), family + "_"))
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_suffix(".tmp")
    pq.write_table(sub, tmp)
    tmp.replace(cache)
    return sub


def iter_family(
    family: str,
    parquet: Path = DEFAULT_PARQUET,
    ids: set[str] | None = None,
    prompts: Path | None = DEFAULT_PROMPTS,
) -> Iterator[SourceClip]:
    """Yield the clips of one family in parquet order, optionally restricted to ``ids``.

    ``prompt`` is the current de-leaked (v8) prompt when ``prompts`` is given; the raw VBVR
    prompt, which often states the answer, is kept only as ``raw_prompt``.
    """
    v8 = _v8_prompts(str(prompts), family) if prompts is not None else {}
    sub = _family_table(str(parquet), family)
    videos = sub.column("ground_truth_video_path").to_pylist()
    raw = sub.column("prompt").to_pylist()
    metas = sub.column("metadata_json")
    for i, video in enumerate(videos):
        cid = clip_id_from_video(video)
        if ids is not None and cid not in ids:
            continue
        yield SourceClip(
            family=family,
            clip_id=cid,
            video=video,
            prompt=v8.get(video, raw[i]) if v8 else raw[i],
            parameters=json.loads(metas[i].as_py())["parameters"],
            raw_prompt=raw[i],
        )
