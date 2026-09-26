"""Re-measure and re-review existing draws under the current gates and review (no video spend).

Usage:
    python -m think_gen.omni_photoreal.rescore --run smoke-20260925 --arm-prefix transfer:
"""

import argparse
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from think_gen.omni_photoreal import client, gates, review
from think_gen.omni_photoreal.run import RUN_ROOT

logger = logging.getLogger(__name__)
TASK_ROLES = ("moves", "changes", "marker")


def task_kinds(item_dir: Path) -> list[str]:
    """Task object kinds: the design's moving/changing/marker objects, else the scene list."""
    design = item_dir / "design" / "design.json"
    if design.exists():
        objects = json.loads(design.read_text())["objects"]
        return [
            f"{o['real_object']} (in the guide: {o['rendered_as']})"
            for o in objects
            if o["role"] in TASK_ROLES
        ]
    return review.kinds_from_scene(json.loads((item_dir / "scene.json").read_text()))


def rescore(attempt: Path, key: client.Key) -> dict[str, Any]:
    """Gates + review v2 for one attempt."""
    record = json.loads((attempt / "result.json").read_text())
    measured = gates.measure_attempt(attempt)
    guide = attempt.parent / (
        record["guide"] if isinstance(record.get("guide"), str) else "guide/guide.mp4"
    )
    reviewed = review.review_v2(
        guide, attempt / "omni.mp4", task_kinds(attempt.parent), attempt, key
    )
    return {
        "attempt": f"{record['item']}/{attempt.name}",
        "arm": record.get("arm"),
        "gates": measured["flags"],
        "review": reviewed["flags"],
        "realism": reviewed["realism"],
    }


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True)
    parser.add_argument("--arm-prefix", default="", help="only attempts whose arm starts with this")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    keys = client.load_keys()
    attempts = []
    for result_path in sorted((RUN_ROOT / args.run).glob("*/*/attempt-*/result.json")):
        record = json.loads(result_path.read_text())
        if record.get("status") == "ok" and str(record.get("arm", "")).startswith(args.arm_prefix):
            attempts.append(result_path.parent)
    logger.info("rescoring %d attempts", len(attempts))
    with ThreadPoolExecutor(max_workers=len(keys)) as pool:
        futures = [pool.submit(rescore, a, keys[i % len(keys)]) for i, a in enumerate(attempts)]
        for future in futures:
            try:
                print(json.dumps(future.result()), flush=True)
            except (client.GoogleApiError, client.UnknownOutcomeError) as exc:
                logger.error("review failed: %s", exc)


if __name__ == "__main__":
    main()
