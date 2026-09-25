"""Unit tests for the natural EvalKit on synthetic clips (no dataset needed)."""

from __future__ import annotations

import os
from typing import List

import cv2
import numpy as np
import pytest

from think_gen.natural_evalkit import controls as ctl
from think_gen.natural_evalkit.change import change_mask, components_of, motion_track
from think_gen.natural_evalkit.evaluators import (
    GenericNaturalEvaluator,
    NaturalBallBounceEvaluator,
    NaturalRouteEvaluator,
    count_reversals,
    get_evaluator,
    waypoint_order_score,
)
from think_gen.natural_evalkit.measures import build_reference, measure
from think_gen.natural_evalkit.runner import clustered_bootstrap, collect_videos
from think_gen.natural_evalkit.specs import FAMILY_SPECS, check_specs, family_weights, split_of
from think_gen.natural_evalkit.video import to_lab, to_work

SIZE = 256
RNG = np.random.default_rng(7)
BACKGROUND = np.clip(RNG.normal(120, 25, size=(SIZE, SIZE, 3)), 0, 255).astype(np.uint8)
BACKGROUND = cv2.GaussianBlur(BACKGROUND, (0, 0), 2.0)


def _frame(pos: tuple, marker: tuple | None = None) -> np.ndarray:
    """Background with a dark square at ``pos`` and an optional bright disc marker."""
    f = BACKGROUND.copy()
    x, y = pos
    cv2.rectangle(f, (x - 10, y - 10), (x + 10, y + 10), (30, 40, 200), -1)
    if marker is not None:
        cv2.circle(f, marker, 9, (250, 250, 250), -1)
    return f


def moving_clip(path: List[tuple], n: int = 30) -> List[np.ndarray]:
    """A square travelling along a polyline over ``n`` frames."""
    pts = np.array(path, dtype=float)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    out = []
    for t in np.linspace(0, cum[-1], n):
        i = int(np.searchsorted(cum, t, side="right") - 1)
        i = min(i, len(seg) - 1)
        frac = (t - cum[i]) / seg[i] if seg[i] > 0 else 0.0
        p = pts[i] + frac * (pts[i + 1] - pts[i])
        out.append(_frame((int(p[0]), int(p[1]))))
    return out


def marker_clip(where: tuple, appear_at: int = 10, n: int = 25) -> List[np.ndarray]:
    """A static scene in which a marker appears at frame ``appear_at``."""
    return [_frame((60, 60), where if i >= appear_at else None) for i in range(n)]


def test_specs_sum_to_one_and_cover_100_families() -> None:
    assert len(FAMILY_SPECS) == 100
    assert check_specs() == []
    w = family_weights("O-15")
    assert abs(sum(w.values()) - 1.0) < 1e-9
    assert w["process"] > w["final_state"]
    assert split_of("O-39") == "Out_of_Domain" and split_of("O-15") == "In_Domain"


def test_change_mask_finds_only_the_moved_square() -> None:
    a = to_lab(to_work(_frame((60, 60))))
    b = to_lab(to_work(_frame((160, 160))))
    mask, thr = change_mask(b, a)
    comps = components_of(mask)
    assert thr >= 12.0
    assert 2 <= len(comps) <= 3
    assert mask.mean() < 0.05


def test_motion_track_follows_the_square() -> None:
    clip = moving_clip([(40, 40), (200, 40)], n=20)
    labs = [to_lab(to_work(f)) for f in clip]
    track = motion_track(labs)
    xs = [p[0] for p in track if p is not None]
    assert len(xs) >= 15
    assert xs[-1] > xs[0] + 200  # working-resolution pixels (512/256 scale)


def test_identity_scores_high_and_negatives_low() -> None:
    gt = moving_clip([(40, 40), (200, 40), (200, 200)], n=30)
    ref = build_reference(gt)
    assert ref.dynamic
    m_id = measure(gt, ref)
    m_frozen = measure([gt[0]] * len(gt), ref)
    m_wrong = measure(moving_clip([(40, 40), (40, 200)], n=30), ref)
    assert m_id.final_state > 0.95 and m_id.process > 0.9 and m_id.preservation > 0.9
    assert m_frozen.final_state < 0.05
    assert m_wrong.final_state < 0.4
    assert m_wrong.unexpected > 0.3


def test_partial_credit_is_monotone() -> None:
    gt = moving_clip([(40, 40), (220, 40)], n=40)
    ref = build_reference(gt)
    scores = []
    for k in (10, 20, 30, 39):
        clip = gt[: k + 1] + [gt[k]] * (39 - k)
        scores.append(measure(clip, ref).final_state)
    assert scores == sorted(scores)
    assert scores[0] < 0.5 < scores[-1]


def test_marker_family_detects_wrong_place() -> None:
    gt = marker_clip((180, 180))
    ref = build_reference(gt, dynamic=False)
    assert not ref.start_zone.any()
    ok = measure(gt, ref)
    wrong = measure(marker_clip((80, 180)), ref)
    none = measure(marker_clip((180, 180), appear_at=99), ref)
    assert ok.final_state > 0.95
    assert wrong.final_state < 0.2
    assert none.final_state < 0.05


def test_nuisance_edits_keep_the_score() -> None:
    gt = moving_clip([(40, 40), (200, 40), (200, 200)], n=30)
    ref = build_reference(gt)
    base = measure(gt, ref).final_state
    bright = [np.clip(f.astype(np.float32) * 1.15 + 8, 0, 255).astype(np.uint8) for f in gt]
    blurred = [cv2.GaussianBlur(f, (0, 0), 1.0) for f in gt]
    assert measure(bright, ref).final_state > base - 0.1
    assert measure(blurred, ref).final_state > base - 0.1


def test_route_evaluator_scores_waypoint_order() -> None:
    gt = moving_clip([(40, 40), (200, 40), (200, 200)], n=30)
    ev = NaturalRouteEvaluator("G-18")
    info = {"gt_video_path": "synthetic-route", "dynamic": True}
    good = ev.score_frames(gt, gt, info)["score"]
    # an equally short alternative route is a valid shortest path under the EvalKit's rule
    alternative = ev.score_frames(moving_clip([(40, 40), (40, 200), (200, 200)], n=30), gt, info)[
        "score"
    ]
    # a longer route is not
    detour = ev.score_frames(
        moving_clip([(40, 40), (200, 40), (200, 120), (100, 120), (100, 200), (200, 200)], n=30),
        gt,
        info,
    )["score"]
    frozen = ev.score_frames([gt[0]] * 30, gt, info)["score"]
    assert good > 0.9
    assert alternative > detour
    assert detour < good - 0.15
    assert frozen < 0.3


def test_bounce_evaluator_counts_reversals() -> None:
    gt = moving_clip([(40, 128), (220, 128), (40, 128), (220, 128)], n=45)
    ev = NaturalBallBounceEvaluator("O-15")
    info = {"gt_video_path": "synthetic-bounce", "dynamic": True}
    res = ev.score_frames(gt, gt, info)
    assert res["score"] > 0.9
    assert res["details"]["task_specific_details"]["bounces"]["gt"] == 2
    one_pass = moving_clip([(40, 128), (220, 128)], n=45)
    assert ev.score_frames(one_pass, gt, info)["score"] < res["score"] - 0.2


def test_count_reversals_and_waypoints() -> None:
    track = [(0.0, 0.0), (10.0, 0.0), (20.0, 0.0), (10.0, 0.0), (0.0, 0.0)]
    assert count_reversals(track, min_step=1.0) == 1
    assert waypoint_order_score(track, track, radius=2.0) == 1.0
    assert waypoint_order_score(track[:2], track, radius=2.0) < 1.0


def test_controls_have_expected_shapes() -> None:
    gt = moving_clip([(40, 40), (200, 40)], n=20)
    ref = build_reference(gt)
    battery = ctl.make_controls(gt, ref, moving_clip([(40, 40), (40, 200)], n=20))
    names = {c.name for c in battery}
    assert {
        "identity",
        "frozen",
        "reversed",
        "shuffled",
        "partial_25",
        "wrong_instance",
        "wrong_splice",
    } <= names
    by_name = {c.name: c for c in battery}
    assert len(by_name["frozen"].frames) == 20
    assert len(by_name["speed_fast"].frames) == 16
    assert len(by_name["hold_end"].frames) == 24
    if "shifted_two" in by_name:
        assert by_name["shifted_two"].params["object_width_px"] > 0


def test_get_evaluator_routes_families() -> None:
    assert isinstance(get_evaluator("O-15"), NaturalBallBounceEvaluator)
    assert isinstance(get_evaluator("G-18"), NaturalRouteEvaluator)
    assert isinstance(get_evaluator("G-167"), GenericNaturalEvaluator)
    with pytest.raises(KeyError):
        get_evaluator("Z-1")


def test_collect_videos_accepts_both_layouts(tmp_path) -> None:
    ek = tmp_path / "ek" / "In-Domain_50" / "O-15_ball_bounces_given_time_data-generator"
    ek.mkdir(parents=True)
    (ek / "00001.mp4").write_bytes(b"")
    nat = tmp_path / "nat" / "videos" / "G-18" / "00002" / "revised"
    nat.mkdir(parents=True)
    (nat / "video.mp4").write_bytes(b"")
    a = collect_videos(str(tmp_path / "ek"))
    b = collect_videos(str(tmp_path / "nat"))
    assert a == [{"family": "O-15", "sample": "00001", "video_path": str(ek / "00001.mp4")}]
    assert b[0]["family"] == "G-18" and b[0]["sample"] == "00002"


def test_clustered_bootstrap_brackets_the_mean() -> None:
    fams = {f"G-{i}": [0.5 + 0.01 * i] * 5 for i in range(10)}
    ci = clustered_bootstrap(fams, n_boot=200)
    assert ci["ci_low"] <= ci["mean"] <= ci["ci_high"]


@pytest.mark.skipif(
    not os.path.exists("outputs/natural-eval/hf-8fe736e/metadata.csv"),
    reason="dataset snapshot not present",
)
def test_real_item_identity_scores_near_one() -> None:
    from think_gen.natural_evalkit.dataset import NaturalBench
    from think_gen.natural_evalkit.video import read_frames

    bench = NaturalBench(
        "outputs/natural-eval/hf-8fe736e", state_root="outputs/selected-renders-20260921/input"
    )
    item = bench.get("O-15", "00000")
    frames = read_frames(item.video_path)
    res = get_evaluator("O-15").score_frames(frames, frames, item.eval_info())
    assert res["score"] > 0.9
