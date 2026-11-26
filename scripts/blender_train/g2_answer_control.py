"""G-2 wrong-answer controls (wrong pair, mirrored ordinals, no swap).

One script serves G-1 and G-2: this runs ``g1_answer_control.py`` with ``--family G-2``.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g2_answer_control.py \
        --source outputs/blender-train-1m/source --limit 40 [--workers 8]
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    if "--family" not in sys.argv:
        sys.argv += ["--family", "G-2"]
    runpy.run_path(str(Path(__file__).with_name("g1_answer_control.py")), run_name="__main__")
