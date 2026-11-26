"""Check the G-17 route and timing rules against tracked source clips (``g14_fit.py``).

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g17_fit.py \
        --source outputs/blender-train-1m/source --workers 8 [--out PATH]

Same tracker and report as ``g14_fit.py --family G-17`` (yellow agent; all 24 BFS
neighbour orders scored against the tracked routes). Run it through ``cluster_run.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g14_fit  # noqa: E402

if __name__ == "__main__":
    sys.argv[1:1] = ["--family", "G-17"]
    g14_fit.main()
