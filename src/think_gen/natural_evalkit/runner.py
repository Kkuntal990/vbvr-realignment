"""Score a directory of generated videos against VBVR-Natural (the ``run_evaluation.py`` twin).

Accepted layouts for ``model_path``:

* EvalKit style: ``<model_path>/{In-Domain_50,Out-of-Domain_50}/<task_dir>/<idx:05d>.mp4``
* natural style: ``<model_path>/<family>/<sample>.mp4`` or
  ``<model_path>/<family>/<sample>/video.mp4`` or
  ``<model_path>/videos/<family>/<sample>/<variant>/video.mp4``

The summary reports ``mean_score`` per split and overall as a flat per-sample
mean, like the EvalKit, and adds a family-clustered bootstrap interval because
the family is the unit of noise on this benchmark.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime
from typing import Dict, List, Optional, Sequence

import numpy as np

from .dataset import NaturalBench, item_key, read_manifest
from .evaluators import evaluator_kind, get_evaluator

SPLIT_FOLDERS = {"In-Domain_50": "In_Domain", "Out-of-Domain_50": "Out_of_Domain"}


def collect_videos(model_path: str) -> List[Dict[str, str]]:
    """Find generated videos and resolve their family and sample id."""
    found: List[Dict[str, str]] = []
    entries = set(os.listdir(model_path))
    if entries & set(SPLIT_FOLDERS):
        for folder in SPLIT_FOLDERS:
            base = os.path.join(model_path, folder)
            if not os.path.isdir(base):
                continue
            for task in sorted(os.listdir(base)):
                task_dir = os.path.join(base, task)
                if not os.path.isdir(task_dir):
                    continue
                fam = task.split("_", 1)[0]
                for name in sorted(os.listdir(task_dir)):
                    if re.fullmatch(r"\d{5}\.mp4", name):
                        found.append(
                            {
                                "family": fam,
                                "sample": name[:-4],
                                "video_path": os.path.join(task_dir, name),
                            }
                        )
        return found
    base = os.path.join(model_path, "videos") if "videos" in entries else model_path
    for fam in sorted(os.listdir(base)):
        fam_dir = os.path.join(base, fam)
        if not os.path.isdir(fam_dir) or not re.fullmatch(r"[GO]-\d+", fam):
            continue
        for name in sorted(os.listdir(fam_dir)):
            path = os.path.join(fam_dir, name)
            if re.fullmatch(r"\d{5}\.mp4", name):
                found.append({"family": fam, "sample": name[:-4], "video_path": path})
            elif os.path.isdir(path) and re.fullmatch(r"\d{5}", name):
                direct = os.path.join(path, "video.mp4")
                if os.path.exists(direct):
                    found.append({"family": fam, "sample": name, "video_path": direct})
                for variant in sorted(os.listdir(path)):
                    vpath = os.path.join(path, variant, "video.mp4")
                    if os.path.exists(vpath):
                        found.append({"family": fam, "sample": name, "video_path": vpath})
    return found


def clustered_bootstrap(
    scores_by_family: Dict[str, Sequence[float]], n_boot: int = 2000, seed: int = 0
) -> Dict[str, float]:
    """Family-clustered bootstrap of the flat per-sample mean.

    Families are resampled with replacement, all of a family's samples travel
    together, and the flat mean is recomputed each draw.
    """
    fams = [f for f in scores_by_family if len(scores_by_family[f])]
    if not fams:
        return {"mean": 0.0, "ci_low": 0.0, "ci_high": 0.0, "se": 0.0}
    rng = np.random.default_rng(seed)
    arrays = [np.asarray(scores_by_family[f], dtype=float) for f in fams]
    means = []
    for _ in range(n_boot):
        pick = rng.integers(0, len(fams), size=len(fams))
        chosen = np.concatenate([arrays[i] for i in pick])
        means.append(float(chosen.mean()))
    means_arr = np.asarray(means)
    flat = float(np.concatenate(arrays).mean())
    return {
        "mean": flat,
        "ci_low": float(np.percentile(means_arr, 2.5)),
        "ci_high": float(np.percentile(means_arr, 97.5)),
        "se": float(means_arr.std(ddof=1)),
    }


def prediction_manifest(path: str) -> List[Dict[str, str]]:
    """Read explicit predictions, resolving relative video paths at the manifest."""
    base = os.path.dirname(os.path.abspath(path))
    out = []
    for key, row in read_manifest(path, allow_empty=True).items():
        video = row.get("video_path", row.get("video"))
        if not isinstance(video, str) or not video:
            raise ValueError(f"prediction has no video_path: {key}")
        fam, sid = key.split("/")
        out.append({"family": fam, "sample": sid, "video_path": os.path.join(base, video)})
    return out


def evaluate_videos(
    videos: Sequence[Dict[str, str]],
    bench: NaturalBench,
    model_name: str = "model",
    model_path: str = "",
    progress: bool = True,
    *,
    expected_ids: Optional[Sequence[str]] = None,
) -> Dict[str, object]:
    """Score a fixed scope, recording missing predictions and measurement failures.

    Omni defaults to every manifest item; legacy Blender callers retain their
    submitted subset unless ``expected_ids`` is explicit. Errors and unsupported
    measurements invalidate the official mean rather than changing its denominator.
    """
    predictions = {}
    for rec in videos:
        key = item_key(rec)
        if key in predictions:
            raise ValueError(f"duplicate prediction: {key}")
        if not isinstance(rec.get("video_path"), str) or not rec["video_path"]:
            raise ValueError(f"prediction has no video_path: {key}")
        predictions[key] = rec
    bench_items = {item.key: item for item in bench.items()}
    if expected_ids is None:
        expected = (
            list(bench_items)
            if any(item.domain == "omni" for item in bench_items.values())
            else list(predictions)
        )
    else:
        expected = list(expected_ids)
        if not expected:
            raise ValueError("expected_ids must be nonempty")
    if len(expected) != len(set(expected)):
        raise ValueError("duplicate expected_ids")
    absent = set(expected) - bench_items.keys()
    if absent:
        raise ValueError(f"expected IDs absent from dataset: {sorted(absent)}")
    unexpected = predictions.keys() - set(expected)
    if unexpected:
        raise ValueError(f"unexpected predictions outside evaluation scope: {sorted(unexpected)}")
    results: Dict[str, object] = {
        "model_name": model_name,
        "model_path": model_path,
        "bench_root": bench.root,
        "manifest_sha256": bench.manifest_sha256,
        "expected_ids": expected,
        "expected_ids_sha256": hashlib.sha256(
            ("\n".join(sorted(expected)) + "\n").encode()
        ).hexdigest(),
        "prompt_revisions": sorted(
            {
                bench_items[key].prompt_revision
                for key in expected
                if bench_items[key].prompt_revision
            }
        ),
        "timestamp": datetime.now().isoformat(),
        "evaluator": "think_gen.natural_evalkit",
        "samples": [],
        "summary": {},
    }
    if any(item.domain == "omni" for item in bench_items.values()):
        # Runtime completeness does not validate the baseline proxy as an Omni task scorer.
        results["semantic_validation"] = "not_established"
        results["score_use"] = "diagnostic_only"
    iterator = expected
    if progress:
        try:
            from tqdm import tqdm  # type: ignore

            iterator = tqdm(expected, desc=f"natural-eval {model_name}")
        except ImportError:  # pragma: no cover
            pass
    for key in iterator:
        item = bench_items[key]
        rec = predictions.get(key)
        sample = {
            "item_id": key,
            "video_path": rec["video_path"] if rec else None,
            "family": item.family,
            "sample": item.sample,
            "sample_id": item.sample_id,
            "task_name": item.task_name,
            "split": item.split,
            "evaluator": evaluator_kind(item.family),
            "prompt_revision": item.prompt_revision,
            "flags": item.flags,
            "score": 0.0,
            "dimensions": {},
            "details": {},
            "error": None,
            "unmeasurable": False,
            "status": "missing_prediction" if rec is None else "scored",
        }
        if rec is not None and not os.path.isfile(rec["video_path"]):
            sample["status"] = "missing_prediction"
            sample["error"] = "declared prediction file is missing"
        elif rec is not None:
            info = item.eval_info()
            info["video_path"] = rec["video_path"]
            try:
                result = get_evaluator(item.family).evaluate(info, task_specific_only=True)
                sample["dimensions"] = result.get("dimensions", {})
                sample["details"] = result.get("details", {})
                sample["error"] = result.get("error")
                meas = (sample["details"].get("task_specific_details") or {}).get(
                    "measurements"
                ) or {}
                sample["unmeasurable"] = (meas.get("details") or {}).get("measurable") is False
                score = float(result["score"])
                if not np.isfinite(score) or not 0 <= score <= 1:
                    raise ValueError(f"invalid evaluator score: {score}")
                if sample["error"]:
                    sample["status"] = "evaluator_error"
                    sample["score"] = None
                elif sample["unmeasurable"]:
                    sample["status"] = "unmeasurable"
                    sample["score"] = None
                    sample["diagnostic_raw_score"] = score
                else:
                    sample["score"] = score
            except (
                Exception
            ) as exc:  # Report a failed evaluator; never count it as a model failure.
                sample["status"] = "evaluator_error"
                sample["score"] = None
                sample["error"] = f"{type(exc).__name__}: {exc}"
        results["samples"].append(sample)
    results["summary"] = _summarize(results["samples"])
    return results


def _summarize(samples: List[dict]) -> dict:
    summary = {}
    for split in ("In_Domain", "Out_of_Domain", "overall"):
        selected = [sample for sample in samples if split == "overall" or sample["split"] == split]
        fam_scores = {}
        for sample in selected:
            if sample["score"] is not None:
                fam_scores.setdefault(sample["family"], []).append(sample["score"])
        coverage = {
            "expected": len(selected),
            "scored": sum(sample["status"] == "scored" for sample in selected),
            "missing_predictions": sum(
                sample["status"] == "missing_prediction" for sample in selected
            ),
            "evaluator_errors": sum(sample["status"] == "evaluator_error" for sample in selected),
            "unmeasurable": sum(sample["status"] == "unmeasurable" for sample in selected),
        }
        coverage["prediction_coverage"] = (
            (len(selected) - coverage["missing_predictions"]) / len(selected) if selected else 0.0
        )
        coverage["measurement_coverage"] = coverage["scored"] / len(selected) if selected else 0.0
        valid = bool(selected) and not (coverage["evaluator_errors"] or coverage["unmeasurable"])
        flat = [score for scores in fam_scores.values() for score in scores]
        partial_mean = float(np.mean(flat)) if flat else None
        by_task = {fam: float(np.mean(scores)) for fam, scores in sorted(fam_scores.items())}
        partial_family_mean = float(np.mean(list(by_task.values()))) if by_task else None
        summary[split] = {
            "valid": valid,
            "mean_score": partial_mean if valid else None,
            "family_weighted_mean_score": partial_family_mean if valid else None,
            "num_samples": len(selected),
            "num_scored_samples": coverage["scored"],
            "coverage": coverage,
            "by_task": {
                fam: value
                if not any(
                    sample["family"] == fam and sample["score"] is None for sample in selected
                )
                else None
                for fam in sorted({sample["family"] for sample in selected})
                for value in [by_task.get(fam)]
            },
            "clustered_bootstrap": clustered_bootstrap(fam_scores) if valid else None,
            "diagnostic_partial_mean_score": partial_mean,
            "diagnostic_partial_family_weighted_mean_score": partial_family_mean,
            "diagnostic_partial_by_task": by_task,
            "diagnostic_partial_num_samples": len(flat),
        }
    for label, status in (
        ("unmeasurable", "unmeasurable"),
        ("evaluator_errors", "evaluator_error"),
        ("missing_predictions", "missing_prediction"),
    ):
        summary[label] = [sample["item_id"] for sample in samples if sample["status"] == status]
    return summary


def evaluate_model(
    model_name: str,
    model_path: str,
    bench: NaturalBench,
    output_dir: str,
    *,
    expected_ids: Optional[Sequence[str]] = None,
    predictions_path: Optional[str] = None,
) -> Dict[str, object]:
    """Score directory or manifest predictions and write a coverage-aware report."""
    videos = (
        prediction_manifest(predictions_path) if predictions_path else collect_videos(model_path)
    )
    results = evaluate_videos(
        videos, bench, model_name=model_name, model_path=model_path, expected_ids=expected_ids
    )
    os.makedirs(output_dir, exist_ok=True)
    out = os.path.join(output_dir, f"{model_name}_natural_results.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2, allow_nan=False)
    results["output_file"] = out
    return results


def print_summary(results: Dict[str, object]) -> None:
    """Print fixed-scope scores, or identify unavailable official means."""
    for split, label in (
        ("In_Domain", "In-Domain"),
        ("Out_of_Domain", "Out-of-Domain"),
        ("overall", "Overall"),
    ):
        row = results["summary"][split]
        coverage = row["coverage"]
        if row["valid"]:
            ci = row["clustered_bootstrap"]
            value = (
                f"{row['mean_score']:.4f}; family mean {row['family_weighted_mean_score']:.4f}; "
                f"family-clustered 95% CI {ci['ci_low']:.4f}-{ci['ci_high']:.4f}"
            )
        else:
            value = f"unavailable; diagnostic partial mean {row['diagnostic_partial_mean_score']}"
        print(f"  {label + ':':<15} {value}")
        print(
            f"    expected={coverage['expected']} scored={coverage['scored']} "
            f"missing={coverage['missing_predictions']} errors={coverage['evaluator_errors']} "
            f"unmeasurable={coverage['unmeasurable']}"
        )
