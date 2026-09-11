"""Calibration battery for the track gate (``scripts/natural_alt/gate_track.py``).

Synthetic abstract item: a green disc moves right and rebounds once; a red square is
static; a thin red line (a "beam") must be skipped as untrackable.  Positive control: the
clip re-encoded is ACCEPT.  Negatives: a clip whose disc starts elsewhere (frame-0 failure),
one whose disc takes a different path (mean/max error), one whose disc jitters (reversal
count), one whose disc is shifted by a constant plate offset (must still ACCEPT, because
the plate gate tolerates that offset and it is not motion error).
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

import gate_track as T  # noqa: E402

SIZE = 256
N = 32


def _path(t: int) -> tuple[int, int]:
    """Abstract disc centre: right for 16 frames, then back left (one rebound)."""
    x = 40 + 8 * t if t < 16 else 40 + 8 * 15 - 8 * (t - 15)
    return int(x), 80


def _frame(
    t: int, centre: tuple[int, int] | None = None, offset: tuple[int, int] = (0, 0)
) -> np.ndarray:
    f = np.full((SIZE, SIZE, 3), 255, np.uint8)
    cx, cy = centre or _path(t)
    cx += offset[0]
    cy += offset[1]
    cv2.rectangle(f, (170, 170), (210, 210), (0, 0, 220), -1)  # static red square
    cv2.line(f, (20, 230), (236, 230), (0, 0, 200), 2)  # thin beam: untrackable
    cv2.circle(f, (cx, cy), 12, (0, 160, 0), -1)
    return f


def _write(frames: list[np.ndarray], path: Path, fps: int = 16) -> None:
    h, w = frames[0].shape[:2]
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", "-crf", "12", str(path),
    ]  # fmt: skip
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert p.stdin is not None
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    assert p.wait() == 0


@pytest.fixture(scope="module")
def item(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("track")
    frames = [_frame(t) for t in range(N)]
    _write(frames, root / "ground_truth.mp4")
    plates = root / "plates"
    plates.mkdir()
    cv2.imwrite(str(plates / "plate_first.png"), frames[0])
    cv2.imwrite(str(plates / "plate_final.png"), frames[-1])
    bg = np.full((SIZE, SIZE, 3), 255, np.uint8)
    cv2.rectangle(bg, (170, 170), (210, 210), (0, 0, 220), -1)
    cv2.line(bg, (20, 230), (236, 230), (0, 0, 200), 2)
    cv2.imwrite(str(plates / "plate_ground.png"), bg)
    return root


def _gate(
    item: Path, frames: list[np.ndarray], name: str, plates: Path | None = None
) -> T.TrackReport:
    video = item / f"{name}.mp4"
    _write(frames, video)
    return T.gate(video, item, plates or item / "plates", hold_frames=0)


def _disc(rep: T.TrackReport) -> dict:
    """The green disc's report (the red square is static and reports too)."""
    return [o for o in rep.objects if o["seed_bgr"][1] > 100][0]


def test_reencode_is_accepted_and_beam_is_skipped(item: Path) -> None:
    rep = _gate(item, [_frame(t) for t in range(N)], "same")
    assert rep.verdict == "ACCEPT", rep.to_dict()
    assert any("thin" in s["why"] for s in rep.skipped)
    disc = [o for o in rep.objects if o["flips_abstract"] == 1]
    assert disc and disc[0]["flips_video"] == 1


def test_constant_plate_offset_is_not_motion_error(item: Path) -> None:
    # the plate gate accepts an object up to 60 px from the abstract centroid at 1024 (15 px
    # here); a clip that starts on such a plate and moves as the abstract does is correct
    plates = item / "plates_offset"
    plates.mkdir(exist_ok=True)
    cv2.imwrite(str(plates / "plate_first.png"), _frame(0, offset=(8, 6)))
    cv2.imwrite(str(plates / "plate_final.png"), _frame(N - 1, offset=(8, 6)))
    cv2.imwrite(str(plates / "plate_ground.png"), cv2.imread(str(item / "plates/plate_ground.png")))
    rep = _gate(item, [_frame(t, offset=(8, 6)) for t in range(N)], "offset", plates)
    assert rep.verdict == "ACCEPT", rep.to_dict()
    assert _disc(rep)["frame0_px"] < 10


def test_video_offset_from_the_plate_is_a_wrong_start(item: Path) -> None:
    rep = _gate(item, [_frame(t, offset=(8, 6)) for t in range(N)], "offset_noplate")
    assert rep.verdict == "REJECT"
    assert _disc(rep)["frame0_px"] > T.BARS["frame0_px"]


def test_wrong_start_is_rejected(item: Path) -> None:
    frames = [_frame(t, centre=(_path(t)[0], 200)) for t in range(N)]
    rep = _gate(item, frames, "wrong_start")
    assert rep.verdict == "REJECT"
    assert _disc(rep)["frame0_px"] > T.BARS["frame0_px"]


def test_wrong_path_is_rejected_even_with_right_ends(item: Path) -> None:
    # same start and end, but the disc goes via the bottom of the frame
    def centre(t: int) -> tuple[int, int]:
        x, _ = _path(t)
        y = 80 + int(120 * np.sin(np.pi * t / (N - 1)))
        return x, y

    rep = _gate(item, [_frame(t, centre=centre(t)) for t in range(N)], "wrong_path")
    assert rep.verdict == "REJECT"
    assert any("max error" in r for o in rep.objects for r in o["reasons"])


def test_jitter_is_rejected_by_reversal_count(item: Path) -> None:
    # +-11 px at 256 on an 8 px/frame drift: each backward step retraces 14 px = 56 px at
    # 1024, over the 40 px reversal prominence, while the largest per-frame move (30 px)
    # stays under the tracker's jump cap (4x the abstract's 32 px/frame peak = 32 px here);
    # a larger alternation reads as a lost object, not a vibration
    def centre(t: int) -> tuple[int, int]:
        x, y = _path(t)
        return x + (11 if t % 2 else -11), y

    rep = _gate(item, [_frame(t, centre=centre(t)) for t in range(N)], "jitter")
    assert rep.verdict == "REJECT"
    assert any("reversals" in r for o in rep.objects for r in o["reasons"])


def test_count_flips_on_synthetic_tracks() -> None:
    straight = np.array([[10.0 * t, 0.0] for t in range(20)], dtype=np.float32)
    assert T.count_flips(straight) == 0
    bounce = np.array([[abs(60 - 10.0 * t), 0.0] for t in range(13)], dtype=np.float32)
    assert T.count_flips(bounce) == 1
