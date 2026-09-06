"""Calibration battery for the abstract-state / compositor / object-gate chain.

A synthetic abstract clip stands in for VBVR: white ground, thin grey grid lines, a green
disc that moves, a red square that never moves, a purple diamond that vanishes, and an
orange agent that starts ON the green disc's neighbour.  The chain must:

* recover exactly those objects and their fates (the tracker, incl. hue splitting);
* rebuild the clip from its own frames as plates to within codec noise (the compositor);
* accept that rebuild and a re-encode, and reject an added object, a lingering object and a
  missing mover (the gate).

These are the controls that were run by hand on 2026-09-05 before any plate was paid for;
a change that breaks one of them breaks the whole guarantee.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "natural_alt"))

import abstract_state as A  # noqa: E402
import compose_deterministic as C  # noqa: E402
import gate_objects as G  # noqa: E402

SIZE = 256
N = 24


def _frame(t: int) -> np.ndarray:
    """One synthetic abstract frame."""
    f = np.full((SIZE, SIZE, 3), 255, np.uint8)
    for k in range(0, SIZE, 32):  # thin grey grid, static structure
        cv2.line(f, (k, 0), (k, SIZE - 1), (200, 200, 200), 1)
        cv2.line(f, (0, k), (SIZE - 1, k), (200, 200, 200), 1)
    cv2.rectangle(f, (170, 170), (210, 210), (0, 0, 220), -1)  # red square, static
    if t < 10:  # purple diamond, vanishes at frame 10
        pts = np.array([[60, 190], [75, 205], [60, 220], [45, 205]])
        cv2.fillPoly(f, [pts], (200, 60, 200))
    x = 40 + 6 * t  # green disc moves right
    cv2.circle(f, (x, 60), 14, (0, 160, 0), -1)
    cv2.circle(f, (x - 20, 60), 6, (0, 140, 255), -1)  # orange agent riding beside it
    return f


def _write(frames: list[np.ndarray], path: Path, fps: int = 16) -> None:
    h, w = frames[0].shape[:2]
    p = subprocess.Popen(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{w}x{h}",
            "-r",
            str(fps),
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "12",
            str(path),
        ],  # fmt: skip
        stdin=subprocess.PIPE,
    )
    assert p.stdin is not None
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    assert p.wait() == 0


@pytest.fixture(scope="module")
def item(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A synthetic abstract item dir with clip, first/final frames, and stand-in plates."""
    root = tmp_path_factory.mktemp("item")
    frames = [_frame(t) for t in range(N)]
    _write(frames, root / "ground_truth.mp4")
    cv2.imwrite(str(root / "first_frame.png"), frames[0])
    cv2.imwrite(str(root / "final_frame.png"), frames[-1])
    plates = root / "plates"
    plates.mkdir()
    cv2.imwrite(str(plates / "plate_first.png"), frames[0])
    cv2.imwrite(str(plates / "plate_final.png"), frames[-1])
    cv2.imwrite(str(plates / "plate_bg.png"), A.background_source(frames[0]))
    return root


def test_state_recovers_the_objects_and_their_fates(item: Path) -> None:
    """Four objects; the diamond vanishes at 10; the disc moves; the square does not."""
    st = A.analyse(item / "ground_truth.mp4")
    starters = [t for t in st.tracks if t.present_at_start]
    assert len(starters) == 4, [(t.hue, t.areas[0]) for t in starters]
    by_area = sorted(starters, key=lambda t: -t.areas[0])
    square, disc = by_area[0], by_area[1]
    assert square.last_frame == N - 1
    assert disc.last_frame == N - 1
    dx = disc.centroids[-1][0] - disc.centroids[0][0]  # type: ignore[index]
    assert dx > 100
    vanished = [t for t in starters if t.last_frame < N - 1]
    assert len(vanished) == 1
    assert vanished[0].last_frame == 9


def test_touching_objects_of_different_hue_are_separate(item: Path) -> None:
    """The orange agent rides against the green disc; hue splitting keeps them apart."""
    comps = A.components(cv2.imread(str(item / "first_frame.png")))
    hues = sorted(round(c.hue) for c in comps)
    assert len(comps) == 4, hues


def test_composite_reproduces_the_clip_and_passes_the_gate(item: Path) -> None:
    """Positive control: rebuild from its own frames -> codec-noise error, gate ACCEPT."""
    out = item / "composite.mp4"
    C.compose(item / "plates", item, out)
    src, _ = A.read_frames(item / "ground_truth.mp4")
    got, _ = A.read_frames(out)
    errs = []
    for i in range(0, N, 4):
        m = A.object_mask(src[i])
        errs.append(np.abs(got[i].astype(int) - src[i].astype(int))[m].mean())
    assert max(errs) < 40, errs
    rep = G.gate(out, item, item / "plates")
    assert rep.verdict == "ACCEPT", rep.worst


def test_gate_accepts_a_null_reencode(item: Path) -> None:
    """Codec noise alone must not fail a clip."""
    src, _ = A.read_frames(item / "ground_truth.mp4")
    out = item / "null.mp4"
    _write(src, out)
    assert G.gate(out, item, item / "plates").verdict == "ACCEPT"


def test_gate_rejects_an_added_object(item: Path) -> None:
    """A grey disc appearing in a quiet corner is 'extra'."""
    src, _ = A.read_frames(item / "ground_truth.mp4")
    bad = [f.copy() for f in src]
    for i in range(8, N):
        cv2.circle(bad[i], (220, 40), 12, (90, 90, 90), -1)
    out = item / "extra.mp4"
    _write(bad, out)
    rep = G.gate(out, item, item / "plates")
    assert rep.verdict == "REJECT"
    assert rep.worst["extra_blobs"] >= 1


def test_gate_rejects_a_lingering_object(item: Path) -> None:
    """Keeping the diamond drawn after frame 10 is 'lingering'."""
    src, _ = A.read_frames(item / "ground_truth.mp4")
    bad = [f.copy() for f in src]
    pts = np.array([[60, 190], [75, 205], [60, 220], [45, 205]])
    for i in range(10, N):
        cv2.fillPoly(bad[i], [pts], (200, 60, 200))
    out = item / "linger.mp4"
    _write(bad, out)
    rep = G.gate(out, item, item / "plates")
    assert rep.verdict == "REJECT"
    assert any(f["lingering"] for f in rep.frames)


def test_gate_rejects_a_missing_mover(item: Path) -> None:
    """Erasing the disc for a stretch is 'missing'."""
    src, _ = A.read_frames(item / "ground_truth.mp4")
    bg = cv2.imread(str(item / "plates" / "plate_bg.png"))
    bad = [f.copy() for f in src]
    for i in range(8, 16):
        bad[i] = bg.copy()
    out = item / "missing.mp4"
    _write(bad, out)
    rep = G.gate(out, item, item / "plates")
    assert rep.verdict == "REJECT"
    assert any(f["missing"] for f in rep.frames)
