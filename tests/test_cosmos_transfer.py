"""Tests for the Cosmos-Transfer input pipeline and its answer gate.

The gate decides what ships out of a generative route, so the property that matters is
DISCRIMINATION -- it has to accept a restyle and reject a moved answer. A gate that
accepts everything is worse than no gate, because it launders a wrong clip as verified.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

THEMES = Path(__file__).resolve().parents[1] / "scripts" / "themes"


def _load(name: str):
    """Import a themes script by path; they are scripts, not an installed package."""
    if str(THEMES) not in sys.path:
        sys.path.insert(0, str(THEMES))
    spec = importlib.util.spec_from_file_location(name, THEMES / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


prepare = _load("prepare_cosmos_transfer")
gate = _load("gate_cosmos_output")


def _moving_clip(count: int = 12, offset: int = 0) -> list[np.ndarray]:
    """A clip with one object translating across a static ground."""
    out = []
    for index in range(count):
        frame = np.full((200, 300, 3), 40, np.uint8)
        left = 30 + index * 15 + offset
        frame[90:110, left : left + 20] = (200, 50, 50)
        out.append(frame)
    return out


def test_every_clip_targets_exactly_one_chunk() -> None:
    # Rounding UP sent O-39 (96 frames) and O-24 (99) to 186 -- double the cost, and
    # longer than the distilled checkpoint accepts at all.
    for native in (80, 93, 96, 99, 120):
        assert prepare.hold_target(native) == prepare.COSMOS_CHUNK


def test_fit_frames_preserves_the_outcome_in_both_directions() -> None:
    short = [np.full((2, 2, 3), i, np.uint8) for i in range(80)]
    grown = prepare.fit_frames(short, 93)
    assert len(grown) == 93
    # The final state is the answer, so it must survive and the tail must be a hold.
    assert int(grown[-1][0, 0, 0]) == 79
    assert np.array_equal(grown[-1], grown[85])

    long = [np.full((2, 2, 3), i, np.uint8) for i in range(99)]
    shrunk = prepare.fit_frames(long, 93)
    assert len(shrunk) == 93
    assert int(shrunk[0][0, 0, 0]) == 0
    assert int(shrunk[-1][0, 0, 0]) == 98  # nothing truncates the outcome


def test_index_colours_are_distinct_and_never_background() -> None:
    colours = {prepare.index_colour(i) for i in range(1, 40)}
    assert len(colours) == 39
    assert all(min(c) >= 40 for c in colours)  # 0 is the background convention


def test_seg_and_edge_come_from_the_index_pass() -> None:
    index = np.zeros((8, 8), np.float32)
    index[2:5, 2:5] = 1
    index[5:7, 1:4] = 2
    seg = prepare.seg_from_index([index])[0]
    assert len(np.unique(seg.reshape(-1, 3), axis=0)) == 3  # two objects + background
    assert (seg[0, 0] == 0).all()
    assert (prepare.edge_from_index([index])[0][:, :, 0] > 0).sum() > 0


def test_gate_accepts_a_restyle_that_kept_its_geometry() -> None:
    reference = _moving_clip()
    footprint = gate.answer_footprint(reference)
    # A brightness shift is exactly what a successful restyle looks like.
    restyled = [np.clip(f.astype(int) + 25, 0, 255).astype(np.uint8) for f in _moving_clip()]
    _, reasons = gate.compare_footprints(reference, restyled, footprint)
    assert reasons == []


# Offsets are chosen to keep the object fully in frame. At -40 it clips the left edge,
# and the measured shift drops to 32.5 -- correctly, since a clipped object's centroid
# really has moved less. The metric is not wrong there; the displacement simply is not
# what the offset says any more.
@pytest.mark.parametrize("offset", [40, -20])
def test_gate_rejects_a_moved_answer(offset: int) -> None:
    reference = _moving_clip()
    footprint = gate.answer_footprint(reference)
    metrics, reasons = gate.compare_footprints(reference, _moving_clip(offset=offset), footprint)
    assert reasons, "a displaced answer must not pass"
    assert metrics["centroid_shift_px"] == pytest.approx(abs(offset), abs=1.0)


def test_gate_rejects_a_clip_with_no_motion() -> None:
    reference = _moving_clip()
    footprint = gate.answer_footprint(reference)
    frozen = [reference[0]] * len(reference)
    _, reasons = gate.compare_footprints(reference, frozen, footprint)
    assert any("no moving content" in r for r in reasons)


def test_restore_is_byte_exact_inside_and_untouched_outside() -> None:
    # O-17's mixed colour is non-physical, so a realism prior erases it. The restore has
    # to bring back the exact value, not an average of it with generated paper.
    #
    # The mask is PER FRAME, not the clip-wide footprint: for a moving answer the union
    # of every position is the swept path, and restoring through it pastes a ragged band
    # of the reference across a correctly restyled clip. Measured on the real O-17 output,
    # where that union was 12.6% of the frame.
    reference = _moving_clip()
    footprint = gate.answer_footprint(reference)
    destroyed = [np.full_like(f, 243) for f in reference]
    restored = gate.restore_region(reference, destroyed, footprint)
    masks = gate.per_frame_masks(reference)
    for out, ref, gen, mask in zip(restored, reference, destroyed, masks):
        assert np.array_equal(out[mask], ref[mask])
        assert np.array_equal(out[~mask], gen[~mask])


def test_per_frame_mask_is_smaller_than_the_swept_path() -> None:
    # The whole point: one frame's answer is a fraction of everywhere it ever goes.
    reference = _moving_clip()
    swept = gate.answer_footprint(reference).sum()
    largest = max(int(m.sum()) for m in gate.per_frame_masks(reference))
    assert largest < swept, "a per-frame mask must be tighter than the clip-wide union"


def test_families_are_split_by_whether_their_answer_can_be_restored() -> None:
    # A distributed answer cannot be pasted back -- "restoring" a trajectory would mean
    # pasting the whole scene, which is just discarding the generation.
    assert gate.RESTORABLE.isdisjoint(gate.VERIFY_ONLY)
    assert "O-17" in gate.RESTORABLE  # localised colour patch
    assert "O-24" in gate.VERIFY_ONLY  # which dominoes fell
