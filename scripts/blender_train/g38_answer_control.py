"""Family wrong-answer controls for G-38: the G-37 symmetry controls run on G-38.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/blender_train/g38_answer_control.py \
        --source outputs/blender-train-1m/source --limit 200 [--workers 2]
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.argv[1:1] = ["--family", "G-38"]
    runpy.run_path(str(Path(__file__).with_name("g37_answer_control.py")), run_name="__main__")
