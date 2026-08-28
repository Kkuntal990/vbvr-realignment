"""Tests for the VBVR-EvalKit static evaluator audit.

Each test builds a synthetic evaluator package in ``tmp_path`` exercising one frame-access
idiom, colour idiom or return shape found in the real EvalKit, and asserts the analyser
labels it the way a human reading that code would.  The idioms are copied in shape from the
real corpus: ``video_frames[-1]``, ``for frame in video_frames``,
``video_frames[::max(1, len(video_frames) // 10)]``, ``range(1, min(len(video_frames), 30))``,
``np.linspace(0, len(frames) - 1, n)`` index sets, ``enumerate(video_frames)``, HSV
``inRange`` bounds, named-colour dictionaries and the
``sum(scores[k] * self.TASK_WEIGHTS[k] ...)`` return.
"""

from __future__ import annotations

import sys
from pathlib import Path
from textwrap import dedent, indent

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "natural_alt"))

from audit_evaluators import (  # noqa: E402
    SCHEMA,
    ColourAndToleranceScanner,
    analyse_evaluators,
    parse_registry,
)

HEADER = dedent(
    """
    import numpy as np
    import cv2
    from typing import Dict, Any, List, Optional, Tuple
    from .base_evaluator import BaseEvaluator


    """
).lstrip()

SIGNATURE = indent(
    dedent(
        """
        def _evaluate_task_specific(
            self,
            video_frames: List[np.ndarray],
            gt_frames: List[np.ndarray],
            gt_first_frame: Optional[np.ndarray],
            gt_final_frame: Optional[np.ndarray],
            eval_info: Dict
        ) -> float:
        """
    ).strip("\n"),
    " " * 4,
)


def _evaluator(name: str, body: str, extra: str = "", weights: str = "") -> str:
    """Compose one synthetic evaluator class.

    Args:
        name: Class name.
        body: Body of ``_evaluate_task_specific``, indented eight spaces.
        extra: Optional additional methods, indented four spaces.
        weights: Optional ``TASK_WEIGHTS`` assignment, indented four spaces.

    Returns:
        The class source.
    """
    body_src = indent(dedent(body).strip("\n"), " " * 8)
    extra_src = indent(dedent(extra).strip("\n"), " " * 4) if extra.strip() else ""
    return (
        f"class {name}(BaseEvaluator):\n"
        f'    """Synthetic evaluator."""\n\n'
        f"{weights}"
        f"{SIGNATURE}\n"
        f"{body_src}\n\n"
        f"{extra_src}\n"
    )


def _write_pkg(tmp_path: Path, classes: dict[str, str]) -> Path:
    """Write a minimal EvalKit tree containing the given evaluator classes.

    Args:
        tmp_path: Directory to build the tree in.
        classes: Task directory name to evaluator source.

    Returns:
        The EvalKit root path.
    """
    pkg = tmp_path / "vbvr_bench" / "evaluators"
    pkg.mkdir(parents=True)
    (pkg / "base_evaluator.py").write_text(
        dedent(
            """
            class BaseEvaluator:
                def _evaluate_task_specific(self, video_frames, gt_frames,
                                            gt_first_frame, gt_final_frame, eval_info):
                    return 0.0
            """
        ).lstrip(),
        encoding="utf-8",
    )

    part = HEADER + "\n\n".join(classes.values())
    (pkg / "In_Domain_50_part1.py").write_text(part, encoding="utf-8")

    names = [src.split("(")[0].removeprefix("class ") for src in classes.values()]
    lines = [
        "from .base_evaluator import BaseEvaluator",
        "from .In_Domain_50_part1 import (",
        *[f"    {n} as InDomain{n}," for n in names],
        ")",
        "",
        "TASK_EVALUATOR_MAP = {",
        *[f"    {task!r}: InDomain{name}," for task, name in zip(classes, names)],
        "}",
        "",
        "TASK_CATEGORY_MAP = {",
        *[f"    {task!r}: 'Synthetic'," for task in classes],
        "}",
        "",
        "OUT_OF_DOMAIN_PREFIXES = ['O-99_']",
        "",
    ]
    (pkg / "__init__.py").write_text("\n".join(lines), encoding="utf-8")
    return tmp_path


def _audit_one(tmp_path: Path, task: str, source: str) -> dict:
    """Audit a single synthetic evaluator and return its family record.

    Args:
        tmp_path: Directory to build the tree in.
        task: Task directory name.
        source: Evaluator class source.

    Returns:
        The family audit record.
    """
    root = _write_pkg(tmp_path, {task: source})
    report = analyse_evaluators(root)
    assert report["schema"] == SCHEMA
    assert len(report["families"]) == 1
    return report["families"][0]


# -- frame-access classification ----------------------------------------------------


def test_final_frame_only(tmp_path: Path) -> None:
    """A family touching only the last frame and the GT final frame is final_frame_only."""
    src = _evaluator(
        "FinalOnlyEvaluator",
        dedent(
            """
                last = video_frames[-1]
                gt = gt_final_frame
                if last is None or gt is None:
                    return 0.0
                return float(np.mean(np.abs(last - gt)))
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-1_final_only_data-generator", src)
    assert fam["frame_class"] == "final_frame_only"
    assert fam["gt_inputs_read"] == ["gt_final_frame"]
    assert "index_final" in {a["kind"] for a in fam["frame_evidence"]}


def test_first_and_final(tmp_path: Path) -> None:
    """Reading both endpoints and nothing else is first_and_final."""
    src = _evaluator(
        "EndpointsEvaluator",
        dedent(
            """
                first = video_frames[0]
                last = video_frames[-1]
                return 1.0 if first.shape == last.shape else 0.0
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-2_endpoints_data-generator", src)
    assert fam["frame_class"] == "first_and_final"


def test_first_frame_only(tmp_path: Path) -> None:
    """Reading only frame zero is reported as first_frame_only, not first_and_final."""
    src = _evaluator(
        "FirstOnlyEvaluator",
        dedent(
            """
                first = video_frames[0]
                return float(np.mean(first))
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-3_first_only_data-generator", src)
    assert fam["frame_class"] == "first_frame_only"


def test_all_frames_via_iteration(tmp_path: Path) -> None:
    """``for frame in video_frames`` covers the whole clip."""
    src = _evaluator(
        "IterateEvaluator",
        dedent(
            """
                total = 0.0
                for frame in video_frames:
                    total += float(np.mean(frame))
                return total
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-4_iterate_data-generator", src)
    assert fam["frame_class"] == "all_frames"


def test_all_frames_via_full_range(tmp_path: Path) -> None:
    """``range(1, len(video_frames))`` with ``video_frames[i]`` covers the whole clip."""
    src = _evaluator(
        "RangeEvaluator",
        dedent(
            """
                diffs = []
                for i in range(1, len(video_frames)):
                    diffs.append(np.mean(np.abs(
                        video_frames[i].astype(float) - video_frames[i-1].astype(float)
                    )))
                return float(np.mean(diffs))
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-5_range_data-generator", src)
    assert fam["frame_class"] == "all_frames"


def test_capped_range_is_sampled_not_all(tmp_path: Path) -> None:
    """``range(1, min(len(video_frames), 30))`` reads a prefix, so it is sampled."""
    src = _evaluator(
        "CappedRangeEvaluator",
        dedent(
            """
                diffs = []
                for i in range(1, min(len(video_frames), 30)):
                    diffs.append(np.mean(np.abs(
                        video_frames[i].astype(float) - video_frames[i-1].astype(float)
                    )))
                return float(np.var(diffs))
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-6_capped_data-generator", src)
    assert fam["frame_class"] == "sampled_frames"


def test_strided_slice_is_sampled(tmp_path: Path) -> None:
    """A strided slice of the clip is sampled, not all frames."""
    src = _evaluator(
        "StridedEvaluator",
        dedent(
            """
                sizes = []
                for frame in video_frames[::max(1, len(video_frames)//10)]:
                    sizes.append(float(np.mean(frame)))
                return float(np.mean(sizes))
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-7_strided_data-generator", src)
    assert fam["frame_class"] == "sampled_frames"
    assert "slice_strided" in {a["kind"] for a in fam["frame_evidence"]}


def test_partial_slice_is_sampled(tmp_path: Path) -> None:
    """A tail slice of the clip is sampled."""
    src = _evaluator(
        "TailEvaluator",
        dedent(
            """
                vals = []
                for frame in video_frames[len(video_frames)//2:]:
                    vals.append(float(np.mean(frame)))
                return float(np.mean(vals))
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-8_tail_data-generator", src)
    assert fam["frame_class"] == "sampled_frames"


def test_linspace_index_set_is_sampled(tmp_path: Path) -> None:
    """An ``np.linspace`` index set over the clip length is a sampled read."""
    src = _evaluator(
        "LinspaceEvaluator",
        dedent(
            """
                n_samples = min(20, len(video_frames))
                sample_indices = np.linspace(0, len(video_frames) - 1, n_samples, dtype=int)
                vals = []
                for idx in sample_indices:
                    vals.append(float(np.mean(video_frames[idx])))
                return float(np.mean(vals))
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-9_linspace_data-generator", src)
    assert fam["frame_class"] == "sampled_frames"


def test_computed_index_list_is_sampled(tmp_path: Path) -> None:
    """A literal list of computed indices is a sampled read."""
    src = _evaluator(
        "IndexListEvaluator",
        dedent(
            """
                sample_indices = [0, len(video_frames)//2, len(video_frames)-1]
                sample_indices = [min(i, len(video_frames)-1) for i in sample_indices]
                vals = []
                for idx in sample_indices:
                    vals.append(float(np.mean(video_frames[idx])))
                return float(np.mean(vals))
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-10_indexlist_data-generator", src)
    assert fam["frame_class"] == "sampled_frames"


def test_enumerate_covers_all_frames(tmp_path: Path) -> None:
    """``enumerate(video_frames)`` covers the whole clip."""
    src = _evaluator(
        "EnumerateEvaluator",
        dedent(
            """
                best = 0.0
                for i, frame in enumerate(video_frames):
                    if float(np.mean(frame)) > best:
                        best = float(np.mean(frame))
                return best
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-11_enumerate_data-generator", src)
    assert fam["frame_class"] == "all_frames"


def test_helper_call_is_resolved_one_level_deep(tmp_path: Path) -> None:
    """A helper receiving the whole clip is walked, not treated as opaque."""
    src = _evaluator(
        "HelperEvaluator",
        dedent(
            """
                return self._evaluate_motion(video_frames)
            """
        ).rstrip(),
        extra=dedent(
            """
                def _evaluate_motion(self, frames: List[np.ndarray]) -> float:
                    total = 0.0
                    for frame in frames:
                        total += float(np.mean(frame))
                    return total
            """
        ).rstrip("\n"),
    )
    fam = _audit_one(tmp_path, "G-12_helper_data-generator", src)
    assert fam["frame_class"] == "all_frames"
    assert "_evaluate_motion" in fam["reachable_methods"]
    assert fam["unresolved_calls"] == []


def test_detector_on_subscripted_frame_is_attributed_to_that_frame(tmp_path: Path) -> None:
    """A detector called on ``video_frames[-1]`` stays a final-frame read."""
    src = _evaluator(
        "DetectorEvaluator",
        dedent(
            """
                last_frame = video_frames[-1]
                marks = self._detect_red_markings(last_frame)
                return min(1.0, len(marks) / 5.0)
            """
        ).rstrip(),
        extra=dedent(
            """
                def _detect_red_markings(self, frame: np.ndarray) -> List[Tuple[int, int]]:
                    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                    lower_red = np.array([0, 100, 100])
                    upper_red = np.array([10, 255, 255])
                    mask = cv2.inRange(hsv, lower_red, upper_red)
                    return [(1, 1)] if mask.any() else []
            """
        ).rstrip("\n"),
    )
    fam = _audit_one(tmp_path, "G-13_detector_data-generator", src)
    assert fam["frame_class"] == "final_frame_only"
    assert "_detect_red_markings" in fam["reachable_methods"]


def test_unresolved_call_forces_unknown(tmp_path: Path) -> None:
    """Handing the whole clip to an opaque call must yield ``unknown``, not a guess."""
    src = _evaluator(
        "OpaqueEvaluator",
        dedent(
            """
                return float(external_library.score_everything(video_frames))
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-14_opaque_data-generator", src)
    assert fam["frame_class"] == "unknown"
    assert fam["unresolved_calls"]
    assert fam["unresolved_calls"][0]["call"] == "external_library.score_everything"


def test_no_frame_access_is_unknown(tmp_path: Path) -> None:
    """A score that never touches a frame is reported as unknown, not as an endpoint read."""
    src = _evaluator(
        "ConstantEvaluator",
        dedent(
            """
                return 0.5
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-15_constant_data-generator", src)
    assert fam["frame_class"] == "unknown"


def test_dead_helper_is_not_reachable(tmp_path: Path) -> None:
    """Colour code only a retired method reaches must not count against the live score."""
    src = _evaluator(
        "DeadHelperEvaluator",
        dedent(
            """
                last = video_frames[-1]
                gt = gt_final_frame
                return 1.0 if np.abs(last.astype(float) - gt.astype(float)).mean() < 10 else 0.0
            """
        ).rstrip(),
        extra=dedent(
            """
                def _evaluate_task_specific_old(self, video_frames, gt_frames,
                                                gt_first_frame, gt_final_frame, eval_info):
                    return self._detect_gold(video_frames[-1])

                def _detect_gold(self, frame: np.ndarray) -> int:
                    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                    return int(cv2.inRange(hsv, np.array([15, 50, 50]),
                                           np.array([45, 255, 255])).sum())
            """
        ).rstrip("\n"),
    )
    fam = _audit_one(tmp_path, "G-16_dead_data-generator", src)
    assert "_detect_gold" not in fam["reachable_methods"]
    assert fam["hardcodes_colour"] is False
    assert fam["hardcodes_colour_anywhere_in_class"] is True


def test_none_guard_is_not_a_gt_read(tmp_path: Path) -> None:
    """``gt_first_frame is None`` is a liveness guard, not a read of that frame."""
    src = _evaluator(
        "GuardEvaluator",
        dedent(
            """
                if not video_frames or gt_final_frame is None or gt_first_frame is None:
                    return 0.0
                return float(np.mean(video_frames[-1] - gt_final_frame))
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-17_guard_data-generator", src)
    assert fam["gt_inputs_read"] == ["gt_final_frame"]
    assert fam["frame_class"] == "final_frame_only"
    assert fam["frame_class_including_gt"] == "final_frame_only"


# -- pixel identity ------------------------------------------------------------------


def test_pixel_identity_compare_is_flagged(tmp_path: Path) -> None:
    """Differencing the generated final frame against GT is flagged as a pixel test."""
    src = _evaluator(
        "PixelEvaluator",
        dedent(
            """
                gen_final = video_frames[-1]
                gt_final = gt_final_frame
                final_diff = np.abs(gen_final.astype(float) - gt_final.astype(float)).mean()
                return 1.0 if final_diff < 10 else 0.0
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-18_pixel_data-generator", src)
    assert fam["compares_whole_frame_pixels"] is True
    assert fam["pixel_compares"][0]["generated"] == ["video_frames"]
    assert fam["pixel_compares"][0]["reference"] == ["gt_final_frame"]
    assert "pixel identity" in fam["answer_bearing_surface"]


def test_absdiff_compare_is_flagged(tmp_path: Path) -> None:
    """``cv2.absdiff`` between generated and GT frames is the same pixel test."""
    src = _evaluator(
        "AbsdiffEvaluator",
        dedent(
            """
                final = video_frames[-1]
                gt_final = gt_final_frame
                diff = cv2.absdiff(final, gt_final)
                return 1.0 if float(np.mean(diff)) < 5 else 0.0
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-19_absdiff_data-generator", src)
    assert fam["compares_whole_frame_pixels"] is True


def test_frames_differenced_against_each_other_is_not_a_pixel_test(tmp_path: Path) -> None:
    """Differencing two generated frames is motion analysis, not a GT identity test."""
    src = _evaluator(
        "MotionEvaluator",
        dedent(
            """
                first = video_frames[0]
                last = video_frames[-1]
                return float(np.mean(np.abs(last.astype(float) - first.astype(float))))
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-20_motion_data-generator", src)
    assert fam["compares_whole_frame_pixels"] is False


# -- colour idioms -------------------------------------------------------------------


def test_hsv_inrange_bounds_are_extracted(tmp_path: Path) -> None:
    """HSV ``inRange`` bounds are recovered as literal values with their colour space."""
    src = _evaluator(
        "InRangeEvaluator",
        dedent(
            """
                frame = video_frames[-1]
                hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                lower_red = np.array([0, 100, 100])
                upper_red = np.array([10, 255, 255])
                mask = cv2.inRange(hsv, lower_red, upper_red)
                return float(mask.mean())
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-21_inrange_data-generator", src)
    assert fam["hardcodes_colour"] is True
    assert fam["colour_dependence"] == "hardcoded_colour"
    assert "HSV" in fam["colour_spaces"]
    inrange = [c for c in fam["colour_uses"] if c["kind"] == "hsv_inrange"]
    assert inrange
    assert [0, 100, 100] in inrange[0]["values"]
    assert [10, 255, 255] in inrange[0]["values"]


def test_named_colour_map_is_extracted(tmp_path: Path) -> None:
    """A named-colour dictionary is recorded with the colour names it binds."""
    src = _evaluator(
        "NamedColourEvaluator",
        dedent(
            """
                frame = video_frames[-1]
                ranges = {
                    'red': ([0, 100, 100], [10, 255, 255]),
                    'blue': ([100, 100, 100], [130, 255, 255]),
                }
                return float(len(ranges) + np.mean(frame) * 0)
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-22_named_data-generator", src)
    assert fam["hardcodes_colour"] is True
    assert set(fam["colour_names"]) >= {"red", "blue"}
    assert any(c["kind"] == "named_colour_map" for c in fam["colour_uses"])


def test_grayscale_only_is_not_colour_dependence(tmp_path: Path) -> None:
    """A grayscale-and-geometry evaluator is not colour dependent."""
    src = _evaluator(
        "GrayEvaluator",
        dedent(
            """
                frame = video_frames[-1]
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                edges = cv2.Canny(gray, 50, 150)
                return float(edges.mean())
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-23_gray_data-generator", src)
    assert fam["hardcodes_colour"] is False
    assert fam["colour_dependence"] == "grayscale_only"
    assert fam["colour_spaces"] == ["GRAY"]


def test_relative_colour_is_distinguished_from_hardcoded(tmp_path: Path) -> None:
    """Comparing hues without naming one is relative colour, not hardcoded colour."""
    src = _evaluator(
        "RelativeColourEvaluator",
        dedent(
            """
                frame = video_frames[-1]
                hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                mask = hsv[:, :, 1] > 30
                return float(mask.mean())
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-24_relative_data-generator", src)
    assert fam["hardcodes_colour"] is False
    assert fam["colour_dependence"] == "relative_colour"


def test_colour_scanner_resolves_bounds_through_locals() -> None:
    """The scanner resolves ``inRange`` bounds bound to locals, not only inline literals."""
    import ast

    source = dedent(
        """
        class X:
            def _evaluate_task_specific(self, video_frames, gt_frames,
                                        gt_first_frame, gt_final_frame, eval_info):
                hsv = cv2.cvtColor(video_frames[-1], cv2.COLOR_BGR2HSV)
                lo = np.array([35, 40, 40])
                hi = np.array([85, 255, 255])
                return float(cv2.inRange(hsv, lo, hi).mean())
        """
    )
    cls = ast.parse(source).body[0]
    methods = {m.name: m for m in cls.body if isinstance(m, ast.FunctionDef)}
    scanner = ColourAndToleranceScanner(methods, set(methods))
    scanner.run()
    values = [c.values for c in scanner.colour_uses if c.kind == "hsv_inrange"]
    assert values
    assert (35, 40, 40) in values[0]
    assert (85, 255, 255) in values[0]


# -- tolerances and return path ------------------------------------------------------


def test_tolerances_are_extracted_with_context(tmp_path: Path) -> None:
    """Comparison literals are recorded with the expression and a bucket."""
    src = _evaluator(
        "ToleranceEvaluator",
        dedent(
            """
                frame = video_frames[-1]
                distance = float(np.mean(frame))
                if distance < 25:
                    return 1.0
                if distance < 50:
                    return 0.5
                return 0.0
            """
        ).rstrip(),
    )
    fam = _audit_one(tmp_path, "G-25_tolerance_data-generator", src)
    values = {t["value"] for t in fam["tolerances"]}
    assert {25.0, 50.0} <= values
    assert all(t["expr"] for t in fam["tolerances"])
    assert any(t["bucket"] == "distance" for t in fam["tolerances"])


def test_weighted_sum_return_path(tmp_path: Path) -> None:
    """The weighted-sum return is recognised with its components and weights."""
    src = _evaluator(
        "WeightedEvaluator",
        dedent(
            """
                scores = {}
                frame = video_frames[-1]
                scores['identification'] = float(np.mean(frame)) / 255.0
                scores['completeness'] = 0.5
                return sum(scores[k] * self.TASK_WEIGHTS[k] for k in self.TASK_WEIGHTS)
            """
        ).rstrip(),
        weights="    TASK_WEIGHTS = {'identification': 0.6, 'completeness': 0.4}\n\n",
    )
    fam = _audit_one(tmp_path, "G-26_weighted_data-generator", src)
    ret = fam["return_path"]
    assert ret["kind"] == "weighted_sum"
    assert ret["weight_attr"] == "TASK_WEIGHTS"
    assert ret["weights"] == {"identification": 0.6, "completeness": 0.4}
    assert ret["weight_sum"] == pytest.approx(1.0)


def test_constant_capped_component_cannot_reach_one(tmp_path: Path) -> None:
    """A sub-score only ever assigned constants below 1.0 caps the whole family."""
    src = _evaluator(
        "CappedEvaluator",
        dedent(
            """
                scores = {}
                frame = video_frames[-1]
                scores['identification'] = float(np.mean(frame)) / 255.0
                scores['completeness'] = 0.5
                return sum(scores[k] * self.TASK_WEIGHTS[k] for k in self.TASK_WEIGHTS)
            """
        ).rstrip(),
        weights="    TASK_WEIGHTS = {'identification': 0.6, 'completeness': 0.4}\n\n",
    )
    fam = _audit_one(tmp_path, "G-27_capped_data-generator", src)
    ret = fam["return_path"]
    assert ret["can_reach_one"] is False
    assert ret["statically_capped_components"] == ["completeness"]
    assert ret["static_max_score"] == pytest.approx(0.8)
    assert "Cannot reach 1.0" in fam["answer_bearing_surface"]


def test_dynamic_component_can_reach_one(tmp_path: Path) -> None:
    """A sub-score with a computed assignment is not treated as capped."""
    src = _evaluator(
        "UncappedEvaluator",
        dedent(
            """
                scores = {}
                frame = video_frames[-1]
                scores['identification'] = float(np.mean(frame)) / 255.0
                scores['completeness'] = float(np.max(frame)) / 255.0
                return sum(scores[k] * self.TASK_WEIGHTS[k] for k in self.TASK_WEIGHTS)
            """
        ).rstrip(),
        weights="    TASK_WEIGHTS = {'identification': 0.6, 'completeness': 0.4}\n\n",
    )
    fam = _audit_one(tmp_path, "G-28_uncapped_data-generator", src)
    assert fam["return_path"]["can_reach_one"] is True


# -- registry, report shape and corpus ------------------------------------------------


def test_registry_parsing_resolves_import_aliases(tmp_path: Path) -> None:
    """The registry maps task directories through the ``as`` aliases to real classes."""
    src = _evaluator(
        "AliasEvaluator",
        dedent(
            """
                return float(np.mean(video_frames[-1]))
            """
        ).rstrip(),
    )
    root = _write_pkg(tmp_path, {"G-29_alias_data-generator": src})
    registry = parse_registry(root / "vbvr_bench" / "evaluators" / "__init__.py")
    assert registry["task_to_alias"]["G-29_alias_data-generator"] == "InDomainAliasEvaluator"
    assert registry["alias_to_class"]["InDomainAliasEvaluator"] == "AliasEvaluator"


def test_orig_file_is_skipped_and_reported(tmp_path: Path) -> None:
    """A ``.py.orig`` sibling is excluded from the audit but named in the report."""
    src = _evaluator(
        "OrigEvaluator",
        dedent(
            """
                return float(np.mean(video_frames[-1]))
            """
        ).rstrip(),
    )
    root = _write_pkg(tmp_path, {"G-30_orig_data-generator": src})
    pkg = root / "vbvr_bench" / "evaluators"
    (pkg / "In_Domain_50_part1.py.orig").write_text("garbage not python <<<", encoding="utf-8")

    report = analyse_evaluators(root)
    skipped = report["generated_from"]["skipped_files"]
    assert [s["file"] for s in skipped] == ["In_Domain_50_part1.py.orig"]
    assert skipped[0]["sha256"]
    assert len(report["families"]) == 1


def test_report_records_identity_and_file_hashes(tmp_path: Path) -> None:
    """Every family carries its identity, and the report hashes what it read."""
    src = _evaluator(
        "IdentityEvaluator",
        dedent(
            """
                return float(np.mean(video_frames[-1]))
            """
        ).rstrip(),
    )
    root = _write_pkg(tmp_path, {"O-99_identity_data-generator": src})
    report = analyse_evaluators(root)
    fam = report["families"][0]
    assert fam["family"] == "O-99"
    assert fam["task_dir"] == "O-99_identity_data-generator"
    assert fam["evaluator_class"] == "IdentityEvaluator"
    assert fam["part_file"] == "In_Domain_50_part1.py"
    assert fam["line_span"][0] < fam["line_span"][1]
    assert fam["split"] == "Out_of_Domain"
    assert fam["category"] == "Synthetic"
    hashes = report["generated_from"]["file_sha256"]
    assert "In_Domain_50_part1.py" in hashes
    assert "__init__.py" in hashes


def test_bench_cross_reference_counts_samples(tmp_path: Path) -> None:
    """Bench task directories are matched to the registry and their samples counted."""
    src = _evaluator(
        "BenchEvaluator",
        dedent(
            """
                return float(np.mean(video_frames[-1]))
            """
        ).rstrip(),
    )
    root = _write_pkg(tmp_path, {"G-31_bench_data-generator": src})
    bench = tmp_path / "bench" / "In-Domain_50" / "G-31_bench_data-generator"
    for idx in range(3):
        (bench / str(idx)).mkdir(parents=True)
    (tmp_path / "bench" / "In-Domain_50" / "G-99_absent_data-generator").mkdir()
    (tmp_path / "bench" / "In-Domain_50" / "vlm_cache").mkdir()

    report = analyse_evaluators(root, bench_root=tmp_path / "bench")
    fam = report["families"][0]
    assert fam["bench_present"] is True
    assert fam["bench_samples"] == 3
    xref = report["corpus"]["registry_vs_bench"]
    assert xref["on_disk_not_in_registry"] == ["G-99_absent_data-generator"]
    assert xref["total_bench_samples"] == 3


def test_corpus_counts_are_consistent(tmp_path: Path) -> None:
    """Corpus counts partition the families exactly."""
    classes = {
        "G-40_a_data-generator": _evaluator(
            "AEvaluator", "            return float(np.mean(video_frames[-1]))"
        ),
        "G-41_b_data-generator": _evaluator(
            "BEvaluator",
            dedent(
                """
                    total = 0.0
                    for frame in video_frames:
                        total += float(np.mean(frame))
                    return total
                """
            ).rstrip(),
        ),
    }
    root = _write_pkg(tmp_path, classes)
    report = analyse_evaluators(root)
    corpus = report["corpus"]
    assert corpus["n_families"] == 2
    assert sum(corpus["frame_class_counts"].values()) == 2
    assert corpus["frame_class_counts"]["final_frame_only"] == 1
    assert corpus["frame_class_counts"]["all_frames"] == 1
    assert corpus["colour_claim_check"]["measured_total"] == 2


def test_missing_evaluators_package_raises(tmp_path: Path) -> None:
    """A root without an evaluators package fails loudly rather than returning nothing."""
    with pytest.raises(FileNotFoundError):
        analyse_evaluators(tmp_path)
