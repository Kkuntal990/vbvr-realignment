"""Verify every rendered clip of one bulk shard inside the render pod.

Usage (run by ``bulk_worker.py`` with the verifier wheels on ``PYTHONPATH``)::

    python3 bulk_verify.py <jobs.jsonl> <out dir> <results.json>

``verify.py`` is loaded by file path, so the package ``__init__`` chain (which needs
pyarrow) is never imported in the pod.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import traceback
from pathlib import Path


_MOD = None


def load_verify():  # noqa: ANN201 - module object
    """Import ``verify.py`` next to this file without importing the package (once)."""
    global _MOD  # noqa: PLW0603
    if _MOD is not None:
        return _MOD
    path = Path(__file__).with_name("verify.py")
    spec = importlib.util.spec_from_file_location("bt_verify", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["bt_verify"] = mod
    spec.loader.exec_module(mod)
    mod.cv2.setNumThreads(1)  # one thread per worker: the pod's CPU quota is small
    _MOD = mod
    return mod


def check(args: tuple[str, dict]) -> tuple[str, dict]:
    """Verify one clip directory with its controls."""
    d, rec = Path(args[0]), args[1]
    v = load_verify()
    try:
        r = v.verify_clip(d, rec).to_dict()
        ctl = v.anchor_controls(d, rec)
        ctl["identity_relabel"] = v.identity_control(d, rec)
        r["controls_wrongly_passed"] = [k for k, ok in ctl.items() if ok]
    except Exception:  # noqa: BLE001 - a verifier crash fails the clip, not the shard
        r = {"passed": False, "reasons": ["verifier error: " + traceback.format_exc()[-800:]]}
    return d.name, r


def main() -> None:
    """Write ``{clip: result}`` for every clip that has a manifest and a video."""
    jobs, out, dest = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    todo = []
    for line in jobs.read_text().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)["record"]
        d = out / f"{rec['family']}_{rec['clip_id']}"
        if (d / "video.mp4").exists() and not (d / "error.txt").exists():
            todo.append((str(d), rec))
    if workers > 1:
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(workers) as ex:
            results = dict(ex.map(check, todo))
    else:
        results = dict(map(check, todo))
    dest.write_text(json.dumps(results))


if __name__ == "__main__":
    main()
