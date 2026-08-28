#!/usr/bin/env python3
"""Contract post-process for CCNF+ candidates and the VBVR-Bench-layout tree.

For every ``<run-root>/<family>/<arm>/seed_<seed>/`` that holds a Goal Force output
(``candidate_15fps.mp4``, 81 frames at 15 fps) this writes, next to it:

* ``candidate.mp4`` — the same frames relabelled to 16 fps (no resampling; every decoded
  frame is re-encoded once, H.264 yuv420p CRF 12). The 16/15 speed relabel is recorded and
  is not load-bearing: only final-state rules reach ``mean_score``.
* ``first_frame.png`` — frame 0 of ``candidate.mp4``.
* ``postprocess.json`` — provenance, the frame count verified through ffprobe, the frame-0
  PSNR against the fitted plate, and whether frame 0 was spliced to the plate.

Frame 0 is spliced to the fitted plate ONLY when ``--splice`` is given AND the candidate's
gate report says G1 (anchor) passed; the pre-splice PSNR is always recorded first.

Accepted clips (gate verdict ``ACCEPT``, arms selected by ``--bench-arms``) are additionally
written into a VBVR-Bench-layout tree ``<bench-root>/In-Domain_50/<task_dir>/<idx>/`` with
``first_frame.png`` (the fitted plate), ``prompt.txt`` (the unchanged bench prompt) and
``ground_truth.mp4`` (the contract clip). The split folder MUST be ``In-Domain_50``:
``scripts/eval/run_vbvr_bench.py`` hard-codes ``SPLIT_FOLDERS`` and enumerates nothing
under any other name.

The run-tree walker (:func:`iter_seed_dirs`) and the tolerant gate reader
(:func:`read_gate`) live here and are imported by ``report_ccnf.py`` and
``build_ccnf_gallery.py`` so the three tools agree on the on-disk contract.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import cv2
import numpy as np

logger = logging.getLogger(__name__)

SOURCE_FPS = 15
CONTRACT_FPS = 16
CONTRACT_CRF = 12
BENCH_SPLIT = "In-Domain_50"  # run_vbvr_bench.SPLIT_FOLDERS; never any other name.
SOURCE_NAME = "candidate_15fps.mp4"
CONTRACT_NAME = "candidate.mp4"
GATE_NAME = "gate_ccnf.json"
GEN_REPORT_NAME = "gen_report.json"
POST_NAME = "postprocess.json"
PSNR_CAP = 99.0  # identical frames have infinite PSNR, which JSON cannot carry.

ARMS = ("cause", "wrong", "nocause")
# Display/aggregation order for the CCNF arms is ARMS; the endpoint arms are additional
# seed directories that iter_seed_dirs must enumerate (gate_ccnf.gate_run_tree walks
# through it), so sorting uses this wider tuple.  ARMS itself is deliberately NOT
# widened -- report_ccnf/report_passk/build_ccnf_gallery use it as their arm roster and
# report_endpoint.py owns the endpoint-arm reporting.
ARM_SORT_ORDER = ("endpoint", "endpoint_cause") + ARMS
ARM_ALIASES = {
    # The endpoint arms (run_ccnf_smoke.ARMS) pin the answer frame as the last frame. They
    # are ordinary seed directories -- gate_ccnf.gate_run_tree, report_ccnf, report_passk and
    # the gallery all walk through iter_seed_dirs, so leaving them out silently blanks every
    # one of them on an endpoint run.
    "endpoint": "endpoint",
    "endpoint_cause": "endpoint_cause",
    "endpointcause": "endpoint_cause",
    "endpoint-cause": "endpoint_cause",
    "cause": "cause",
    "true": "cause",
    "wrong": "wrong",
    "wrong_cause": "wrong",
    "wrongcause": "wrong",
    "wrong-cause": "wrong",
    "counterfactual": "wrong",
    "nocause": "nocause",
    "no_cause": "nocause",
    "no-cause": "nocause",
    "none": "nocause",
}
# run_ccnf_smoke.py writes ``seed_<n>``, or ``row<i>_seed_<n>`` when a CSV has several rows.
SEED_DIR_RE = re.compile(r"^(?:row\d+_)?seed_(\d+)$")
GATE_NAME_RE = re.compile(r"^(g\d[a-z]?)", re.IGNORECASE)
GATE_ORDER = ("G1", "G2", "G2b", "G2c", "G3", "G4", "G5")
ANSWER_GATES = ("G1", "G2", "G2b", "G2c", "G3", "G4")
VERDICTS = ("ACCEPT", "REJECT", "REVIEW")

# Bench task directories under /outputs/vbvr-bench for the smoke families. Overridable
# with --task-dirs; the family name itself is the last resort (with a warning).
DEFAULT_TASK_DIRS = {
    "O-24": "O-24_domino_chain_gap_analysis",
    "O-32": "O-32_rolling_ball",
    "G-21": "G-21_multiple_occlusions_vertical",
    "O-15": "O-15_ball_bounces_given_time",
}
DEFAULT_BENCH_IDX = "00"
TASK_DIR_RE = re.compile(r"^[GO]-\d+_")


# --------------------------------------------------------------------------------------
# Run-tree contract
# --------------------------------------------------------------------------------------


def canonical_arm(name: str) -> str | None:
    """Map an arm directory name onto ``cause`` / ``wrong`` / ``nocause``.

    Args:
        name: Directory name as written by the generator.

    Returns:
        The canonical arm, or None when the name is not an arm.
    """
    return ARM_ALIASES.get(name.strip().lower())


@dataclass
class SeedDir:
    """One ``<family>/<arm>/seed_<seed>`` directory of a run."""

    family: str
    arm: str
    arm_dir: str
    seed: int
    path: Path

    @property
    def key(self) -> str:
        """Run-relative key ``<family>/<arm_dir>/seed_<seed>``."""
        return f"{self.family}/{self.arm_dir}/{self.path.name}"

    @property
    def source(self) -> Path:
        """The generator's 15 fps output."""
        return self.path / SOURCE_NAME

    @property
    def contract(self) -> Path:
        """The 16 fps contract clip written by this module."""
        return self.path / CONTRACT_NAME

    @property
    def gate(self) -> Path:
        """Gate verdicts written by ``gate_ccnf.py``."""
        return self.path / GATE_NAME

    @property
    def gen_report(self) -> Path:
        """Generation provenance written by ``run_ccnf_smoke.py``."""
        return self.path / GEN_REPORT_NAME

    @property
    def post_report(self) -> Path:
        """This module's report."""
        return self.path / POST_NAME


def iter_seed_dirs(run_root: Path, families: Iterable[str] | None = None) -> list[SeedDir]:
    """Enumerate every seed directory of a run in family / arm / seed order.

    Args:
        run_root: ``/outputs/natural-alt/runs/<run>`` or a local equivalent.
        families: Optional whitelist of family names.

    Returns:
        Seed directories sorted by family, canonical arm order, then seed. Directories
        that are not ``<family>/<arm>/seed_<n>`` are ignored, so partial runs and stray
        files never break a walk.
    """
    wanted = set(families) if families else None
    found: list[SeedDir] = []
    if not run_root.is_dir():
        return found
    for family_dir in sorted(p for p in run_root.iterdir() if p.is_dir()):
        family = family_dir.name
        if family.startswith((".", "_")) or (wanted and family not in wanted):
            continue
        for arm_dir in sorted(p for p in family_dir.iterdir() if p.is_dir()):
            arm = canonical_arm(arm_dir.name)
            if arm is None:
                continue
            for seed_dir in sorted(p for p in arm_dir.iterdir() if p.is_dir()):
                match = SEED_DIR_RE.match(seed_dir.name)
                if match is None:
                    continue
                found.append(SeedDir(family, arm, arm_dir.name, int(match.group(1)), seed_dir))
    found.sort(key=lambda s: (s.family, ARM_SORT_ORDER.index(s.arm), s.seed))
    return found


# --------------------------------------------------------------------------------------
# Tolerant gate reader
# --------------------------------------------------------------------------------------


@dataclass
class GateSummary:
    """The parts of a ``gate_ccnf.json`` the downstream tools rely on."""

    verdict: str
    statuses: dict[str, str] = field(default_factory=dict)
    numbers: dict[str, float] = field(default_factory=dict)
    freeze_commit: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def first_failure(self) -> str | None:
        """The first gate in canonical order that reads FAIL, if any."""
        for gate in GATE_ORDER:
            if self.statuses.get(gate) == "FAIL":
                return gate
        for gate, status in self.statuses.items():
            if status == "FAIL":
                return gate
        return None

    def status(self, gate: str) -> str | None:
        """Status of one gate (``PASS`` / ``FAIL`` / ``REVIEW`` / ...), or None."""
        return self.statuses.get(gate)

    def to_dict(self) -> dict[str, Any]:
        """Serialise for reports."""
        return {
            "verdict": self.verdict,
            "statuses": dict(self.statuses),
            "first_failure": self.first_failure,
            "numbers": dict(self.numbers),
            "freeze_commit": self.freeze_commit,
        }


def canonical_gate_name(key: str) -> str:
    """Normalise ``g1_anchor`` / ``G2b camera`` / ``G3`` to ``G1`` / ``G2b`` / ``G3``.

    Args:
        key: Gate key as written by the gate script.

    Returns:
        The canonical short name when the key starts with one, else the key unchanged.
    """
    match = GATE_NAME_RE.match(key.strip())
    if match is None:
        return key.strip()
    short = match.group(1)
    return short[0].upper() + short[1:].lower()


def _collect_numbers(node: Any, prefix: str, out: dict[str, float]) -> None:
    """Collect scalar residual-like numbers from a nested gate payload."""
    if isinstance(node, dict):
        for key, value in node.items():
            name = f"{prefix}{key}" if not prefix else f"{prefix}.{key}"
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)):
                lowered = key.lower()
                # outside_fraction: how much of the frame a background gate actually judged
                # (G-21's declared tube leaves 7.7 %); surfaced so the verdict is read as
                # near-vacuous where it is.
                if lowered == "outside_fraction" or any(
                    tag in lowered for tag in ("residual", "err", "psnr", "score", "rate")
                ):
                    out[name] = float(value)
            elif isinstance(value, dict):
                _collect_numbers(value, name, out)


def summarise_gate(data: dict[str, Any]) -> GateSummary:
    """Build a :class:`GateSummary` from a parsed ``gate_ccnf.json``.

    The gate script is authored separately; this reader accepts ``gates`` as a mapping
    (``{"G1": {"status": "PASS"}}``) or a list (``[{"gate": "G1", "status": "PASS"}]``),
    keys with descriptive suffixes (``G2b_camera``), and derives a verdict when the file
    carries none: all answer gates PASS => ACCEPT, any FAIL => REJECT, else REVIEW.

    Args:
        data: Parsed JSON.

    Returns:
        The summary.
    """
    statuses: dict[str, str] = {}
    numbers: dict[str, float] = {}
    gates = data.get("gates", {})
    entries: list[tuple[str, Any]] = []
    if isinstance(gates, dict):
        entries = list(gates.items())
    elif isinstance(gates, list):
        for item in gates:
            if isinstance(item, dict):
                entries.append((str(item.get("gate") or item.get("name") or "?"), item))
    for key, value in entries:
        name = canonical_gate_name(key)
        if isinstance(value, dict):
            status = value.get("status", value.get("verdict", "UNKNOWN"))
            _collect_numbers(value, name, numbers)
        else:
            status = value
        statuses[name] = str(status).upper()
    for extra in ("readout", "residuals"):
        if isinstance(data.get(extra), dict):
            _collect_numbers(data[extra], "G3" if extra == "readout" else extra, numbers)

    verdict = str(data.get("verdict") or data.get("status") or "").upper()
    if verdict not in VERDICTS:
        answer = [statuses.get(gate) for gate in ANSWER_GATES]
        if any(status == "FAIL" for status in answer):
            verdict = "REJECT"
        elif all(status == "PASS" for status in answer):
            verdict = "ACCEPT"
        elif statuses:
            verdict = "REVIEW"
        else:
            verdict = "UNKNOWN"
    freeze = data.get("freeze_commit") or data.get("threshold_freeze_commit")
    return GateSummary(
        verdict=verdict,
        statuses=statuses,
        numbers=numbers,
        freeze_commit=str(freeze) if freeze else None,
        raw=data,
    )


def read_gate(path: Path) -> GateSummary | None:
    """Read and summarise a gate report, or return None when absent/unreadable."""
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        logger.warning("unreadable gate report %s: %s", path, exc)
        return None
    if not isinstance(data, dict):
        return None
    return summarise_gate(data)


def read_json(path: Path) -> dict[str, Any] | None:
    """Read a JSON object, or None when absent/unreadable/not an object."""
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        logger.warning("unreadable JSON %s: %s", path, exc)
        return None
    return data if isinstance(data, dict) else None


# --------------------------------------------------------------------------------------
# Video helpers
# --------------------------------------------------------------------------------------


def decode_frames(path: Path) -> list[np.ndarray]:
    """Decode every frame of a clip as BGR uint8 arrays.

    Args:
        path: Video file.

    Returns:
        Frames in order (empty when the file cannot be opened).
    """
    capture = cv2.VideoCapture(str(path))
    frames: list[np.ndarray] = []
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            frames.append(frame)
    finally:
        capture.release()
    return frames


def encode_frames(
    frames: list[np.ndarray], path: Path, fps: int = CONTRACT_FPS, crf: int = CONTRACT_CRF
) -> None:
    """Encode BGR frames to H.264 yuv420p through an ffmpeg rawvideo pipe.

    Every frame is written exactly once at the requested rate, so the frame count is
    preserved by construction (a relabel, never a resample).

    Args:
        frames: BGR uint8 arrays of identical shape.
        path: Destination ``.mp4``.
        fps: Container / stream frame rate.
        crf: libx264 constant-rate factor.
    """
    if not frames:
        raise ValueError("no frames to encode")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise FileNotFoundError("ffmpeg was not found on PATH")
    height, width = frames[0].shape[:2]
    if width % 2 or height % 2:
        raise ValueError(f"yuv420p needs even dimensions, got {width}x{height}")
    path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{width}x{height}",
        "-framerate",
        str(fps),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(path),
    ]
    chunks = []
    for frame in frames:
        if frame.shape[:2] != (height, width):
            raise ValueError("frames differ in size")
        chunks.append(np.ascontiguousarray(frame, dtype=np.uint8).tobytes())
    # 81 x 832 x 480 x 3 bytes is ~97 MB: one in-memory payload is fine and avoids the
    # pipe-close / communicate() ordering trap.
    completed = subprocess.run(command, input=b"".join(chunks), capture_output=True)
    if completed.returncode != 0:
        raise RuntimeError(
            f"ffmpeg failed ({completed.returncode}): {completed.stderr.decode(errors='replace')}"
        )


def probe_video(path: Path) -> dict[str, Any]:
    """Return ``{"frames", "fps", "width", "height"}`` via ffprobe (packet count).

    Args:
        path: Video file.

    Returns:
        Probe results; ``frames`` is the raw packet count exactly as ``run_vbvr_bench.py``
        measures a ground-truth clip.
    """
    ffprobe = shutil.which("ffprobe")
    if ffprobe is None:
        raise FileNotFoundError("ffprobe was not found on PATH")
    out = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_packets",
            "-show_entries",
            "stream=nb_read_packets,r_frame_rate,width,height",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    stream = json.loads(out)["streams"][0]
    num, den = stream["r_frame_rate"].split("/")
    return {
        "frames": int(stream["nb_read_packets"]),
        "fps": float(num) / float(den),
        "width": int(stream["width"]),
        "height": int(stream["height"]),
    }


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    """Peak signal-to-noise ratio between two uint8 images, capped at ``PSNR_CAP``."""
    if a.shape != b.shape:
        raise ValueError(f"shape mismatch {a.shape} vs {b.shape}")
    mse = float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))
    if mse <= 0.0:
        return PSNR_CAP
    return min(PSNR_CAP, 10.0 * np.log10(255.0**2 / mse))


# --------------------------------------------------------------------------------------
# Per-seed post-process
# --------------------------------------------------------------------------------------


@dataclass
class PostResult:
    """What happened to one seed directory."""

    family: str
    arm: str
    seed: int
    status: str  # "ok" | "missing_source" | "decode_failed" | "error"
    frames: int = 0
    encoded_frames: int | None = None
    fps: int = CONTRACT_FPS
    source_fps: int = SOURCE_FPS
    spliced: bool = False
    g1_status: str | None = None
    verdict: str | None = None
    frame0_psnr_vs_plate: float | None = None
    pre_splice_frame0_psnr: float | None = None
    plate: str | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def speed_relabel(self) -> float:
        """Playback speed factor introduced by the relabel (16/15)."""
        return self.fps / self.source_fps

    def to_dict(self) -> dict[str, Any]:
        """Serialise for ``postprocess.json``."""
        return {
            "family": self.family,
            "arm": self.arm,
            "seed": self.seed,
            "status": self.status,
            "source": SOURCE_NAME,
            "contract": CONTRACT_NAME,
            "frames": self.frames,
            "encoded_frames": self.encoded_frames,
            "source_fps": self.source_fps,
            "fps": self.fps,
            "speed_relabel": round(self.speed_relabel, 6),
            "crf": CONTRACT_CRF,
            "pix_fmt": "yuv420p",
            "spliced": self.spliced,
            "g1_status": self.g1_status,
            "verdict": self.verdict,
            "plate": self.plate,
            "frame0_psnr_vs_plate": self.frame0_psnr_vs_plate,
            "pre_splice_frame0_psnr": self.pre_splice_frame0_psnr,
            "notes": list(self.notes),
        }


def load_plate(input_root: Path | None, family: str) -> tuple[Path | None, np.ndarray | None]:
    """Load ``<input-root>/<family>/images/plate.png`` when present."""
    if input_root is None:
        return None, None
    path = input_root / family / "images" / "plate.png"
    if not path.is_file():
        return None, None
    plate = cv2.imread(str(path), cv2.IMREAD_COLOR)
    return path, plate


def gate_for(seed: SeedDir, aggregate: dict[str, Any] | None) -> GateSummary | None:
    """Gate summary for a seed: the per-seed file first, else the aggregate report."""
    summary = read_gate(seed.gate)
    if summary is not None or aggregate is None:
        return summary
    entry = aggregate.get(seed.key) or aggregate.get(seed.key.replace(seed.arm_dir, seed.arm))
    if entry is None and isinstance(aggregate.get("candidates"), dict):
        entry = aggregate["candidates"].get(seed.key)
    if entry is None and isinstance(aggregate.get("candidates"), list):
        for item in aggregate["candidates"]:
            if isinstance(item, dict) and item.get("key") == seed.key:
                entry = item
                break
    return summarise_gate(entry) if isinstance(entry, dict) else None


def process_seed(
    seed: SeedDir,
    plate: np.ndarray | None,
    plate_path: Path | None,
    gate: GateSummary | None,
    splice: bool,
) -> PostResult:
    """Post-process one seed directory.

    Args:
        seed: Seed directory.
        plate: Fitted 832x480 plate (BGR) or None.
        plate_path: Where the plate came from, for the report.
        gate: Gate summary or None when the candidate is ungated.
        splice: Whether frame-0 splicing is enabled (still requires G1 PASS).

    Returns:
        The result, also written to ``postprocess.json``.
    """
    result = PostResult(
        family=seed.family,
        arm=seed.arm,
        seed=seed.seed,
        status="ok",
        plate=str(plate_path) if plate_path else None,
        g1_status=gate.status("G1") if gate else None,
        verdict=gate.verdict if gate else None,
    )
    if not seed.source.is_file():
        result.status = "missing_source"
        result.notes.append(f"{SOURCE_NAME} absent")
        return result
    frames = decode_frames(seed.source)
    if not frames:
        result.status = "decode_failed"
        result.notes.append(f"{SOURCE_NAME} decoded to zero frames")
        seed.post_report.write_text(json.dumps(result.to_dict(), indent=2))
        return result
    result.frames = len(frames)

    if plate is not None:
        if plate.shape == frames[0].shape:
            result.frame0_psnr_vs_plate = round(psnr(frames[0], plate), 3)
        else:
            result.notes.append(f"plate {plate.shape[1]}x{plate.shape[0]} != candidate size")
    if gate is None:
        result.notes.append("ungated: no gate_ccnf.json; frame 0 left as generated")
    if splice:
        if result.g1_status == "PASS" and plate is not None and plate.shape == frames[0].shape:
            result.pre_splice_frame0_psnr = result.frame0_psnr_vs_plate
            frames[0] = plate.copy()
            result.spliced = True
        elif result.g1_status != "PASS":
            result.notes.append(f"splice skipped: G1 status {result.g1_status}")
        else:
            result.notes.append("splice skipped: plate unavailable or size mismatch")

    encode_frames(frames, seed.contract, fps=CONTRACT_FPS, crf=CONTRACT_CRF)
    probe = probe_video(seed.contract)
    result.encoded_frames = probe["frames"]
    if probe["frames"] != len(frames):
        result.status = "error"
        result.notes.append(f"encoded {probe['frames']} frames, expected {len(frames)}")
    if abs(probe["fps"] - CONTRACT_FPS) > 1e-6:
        result.status = "error"
        result.notes.append(f"encoded fps {probe['fps']}, expected {CONTRACT_FPS}")
    cv2.imwrite(str(seed.path / "first_frame.png"), frames[0])
    seed.post_report.write_text(json.dumps(result.to_dict(), indent=2))
    return result


# --------------------------------------------------------------------------------------
# Bench tree
# --------------------------------------------------------------------------------------


def resolve_task_dir(
    family: str, input_root: Path | None, overrides: dict[str, Any]
) -> tuple[str, str]:
    """Resolve the bench ``<task_dir>`` and ``<idx>`` for a family.

    Precedence: ``--task-dirs`` entry > ``task_dir`` in the input ``layout.json`` /
    ``fit.json`` > the abstract source directory name when it looks like a bench task
    directory > :data:`DEFAULT_TASK_DIRS` > the family name (with a warning).

    Args:
        family: Family id such as ``O-24``.
        input_root: Prepared-inputs root, or None.
        overrides: Parsed ``--task-dirs`` mapping.

    Returns:
        ``(task_dir, idx)``.
    """
    idx = DEFAULT_BENCH_IDX
    entry = overrides.get(family)
    if isinstance(entry, str) and entry:
        return entry, idx
    if isinstance(entry, dict):
        idx = str(entry.get("idx", idx))
        if entry.get("task_dir"):
            return str(entry["task_dir"]), idx
    if input_root is not None:
        for name in ("layout.json", "fit.json"):
            data = read_json(input_root / family / name)
            if data and data.get("task_dir"):
                return str(data["task_dir"]), str(data.get("bench_idx", idx))
        abstract = input_root / family / "abstract"
        if abstract.exists():
            for candidate in (abstract.resolve(), *abstract.resolve().parents):
                if TASK_DIR_RE.match(candidate.name):
                    return candidate.name, idx
    if family in DEFAULT_TASK_DIRS:
        return DEFAULT_TASK_DIRS[family], idx
    logger.warning("no bench task dir known for %s; using the family name", family)
    return family, idx


def bench_rank(gate: GateSummary | None, seed: int) -> tuple[float, int]:
    """Sort key for choosing the shipped seed: highest G5 read first, then lowest seed."""
    score = 0.0
    if gate is not None:
        for key, value in gate.numbers.items():
            if key.startswith("G5"):
                score = max(score, value)
    return (-score, seed)


def write_bench_item(
    seed: SeedDir,
    bench_root: Path,
    task_dir: str,
    idx: str,
    plate_path: Path | None,
    prompt_path: Path | None,
    run_name: str,
) -> Path:
    """Write one accepted clip into the VBVR-Bench-layout tree.

    Args:
        seed: The accepted seed directory (its ``candidate.mp4`` must exist).
        bench_root: Root of the natural bench tree.
        task_dir: Bench task directory name.
        idx: Bench sample directory name.
        plate_path: Fitted plate (becomes ``first_frame.png``).
        prompt_path: Unchanged bench prompt (becomes ``prompt.txt``).
        run_name: Recorded in ``provenance.json``.

    Returns:
        The sample directory written.
    """
    item = bench_root / BENCH_SPLIT / task_dir / idx
    item.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(seed.contract, item / "ground_truth.mp4")
    if plate_path is not None and plate_path.is_file():
        shutil.copyfile(plate_path, item / "first_frame.png")
    else:
        shutil.copyfile(seed.path / "first_frame.png", item / "first_frame.png")
    if prompt_path is not None and prompt_path.is_file():
        shutil.copyfile(prompt_path, item / "prompt.txt")
    else:
        logger.warning("%s: no bench prompt available; prompt.txt not written", seed.key)
    provenance = {
        "run": run_name,
        "family": seed.family,
        "arm": seed.arm,
        "seed": seed.seed,
        "source": seed.key,
        "split": BENCH_SPLIT,
        "task_dir": task_dir,
        "idx": idx,
        "note": "natural twin for FINAL-STATE evaluators only; timing/trajectory not preserved",
    }
    (item / "provenance.json").write_text(json.dumps(provenance, indent=2))
    return item


# --------------------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------------------


def run(
    run_root: Path,
    input_root: Path | None,
    bench_root: Path | None,
    task_dirs: dict[str, Any],
    splice: bool,
    bench_arms: Iterable[str],
    gate_report: Path | None,
    families: Iterable[str] | None,
) -> dict[str, Any]:
    """Post-process a whole run and (optionally) populate the bench tree.

    Args:
        run_root: Run directory.
        input_root: Prepared-inputs root (plates, abstract prompts).
        bench_root: Where to write the VBVR-Bench-layout tree, or None to skip.
        task_dirs: ``--task-dirs`` overrides.
        splice: Enable the gated frame-0 splice.
        bench_arms: Arms whose ACCEPTed clips may ship as bench items.
        gate_report: Optional aggregate gate report keyed by seed key.
        families: Optional family whitelist.

    Returns:
        A summary dict (also written to ``<run_root>/postprocess_summary.json``).
    """
    aggregate = read_json(gate_report) if gate_report else None
    ship_arms = {canonical_arm(a) or a for a in bench_arms}
    seeds = iter_seed_dirs(run_root, families)
    results: list[PostResult] = []
    accepted: dict[str, list[tuple[SeedDir, GateSummary | None]]] = {}
    plates: dict[str, tuple[Path | None, np.ndarray | None]] = {}
    for seed in seeds:
        if seed.family not in plates:
            plates[seed.family] = load_plate(input_root, seed.family)
        plate_path, plate = plates[seed.family]
        gate = gate_for(seed, aggregate)
        try:
            result = process_seed(seed, plate, plate_path, gate, splice)
        except Exception as exc:  # one broken clip must not stop the batch
            logger.exception("%s failed", seed.key)
            result = PostResult(seed.family, seed.arm, seed.seed, "error", notes=[str(exc)])
        results.append(result)
        logger.info(
            "%s: %s frames=%d spliced=%s verdict=%s",
            seed.key,
            result.status,
            result.frames,
            result.spliced,
            result.verdict,
        )
        if (
            result.status == "ok"
            and gate is not None
            and gate.verdict == "ACCEPT"
            and seed.arm in ship_arms
        ):
            accepted.setdefault(seed.family, []).append((seed, gate))

    bench_items: dict[str, Any] = {}
    if bench_root is not None:
        for family, candidates in sorted(accepted.items()):
            candidates.sort(key=lambda pair: bench_rank(pair[1], pair[0].seed))
            seed, _ = candidates[0]
            task_dir, idx = resolve_task_dir(family, input_root, task_dirs)
            plate_path = plates[family][0]
            prompt_path = input_root / family / "abstract" / "prompt.txt" if input_root else None
            item = write_bench_item(
                seed, bench_root, task_dir, idx, plate_path, prompt_path, run_root.name
            )
            bench_items[family] = {
                "path": str(item),
                "seed": seed.seed,
                "arm": seed.arm,
                "accepted_seeds": [s.seed for s, _ in candidates],
            }
            logger.info("bench item %s <- %s", item, seed.key)

    summary = {
        "run": run_root.name,
        "run_root": str(run_root),
        "input_root": str(input_root) if input_root else None,
        "bench_root": str(bench_root) if bench_root else None,
        "bench_split": BENCH_SPLIT,
        "splice": splice,
        "bench_arms": sorted(ship_arms),
        "n_seed_dirs": len(seeds),
        "n_ok": sum(r.status == "ok" for r in results),
        "n_spliced": sum(r.spliced for r in results),
        "results": [r.to_dict() for r in results],
        "bench_items": bench_items,
    }
    if run_root.is_dir():
        (run_root / "postprocess_summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run-root", type=Path, required=True, help="runs/<run> directory")
    parser.add_argument("--input-root", type=Path, default=None, help="natural-alt/input root")
    parser.add_argument("--bench-root", type=Path, default=None, help="VBVR-Bench-layout root")
    parser.add_argument(
        "--task-dirs",
        type=Path,
        default=None,
        help='JSON {"O-24": "O-24_domino_chain_gap_analysis" | {"task_dir":..,"idx":".."}}',
    )
    parser.add_argument(
        "--gate-report",
        type=Path,
        default=None,
        help="aggregate gate JSON keyed by <family>/<arm>/seed_<n> (per-seed files win)",
    )
    parser.add_argument("--splice", action="store_true", help="splice frame 0 when G1 PASS")
    parser.add_argument("--bench-arms", nargs="*", default=["cause"])
    parser.add_argument("--families", nargs="*", default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    task_dirs = read_json(args.task_dirs) or {} if args.task_dirs else {}
    summary = run(
        run_root=args.run_root,
        input_root=args.input_root,
        bench_root=args.bench_root,
        task_dirs=task_dirs,
        splice=args.splice,
        bench_arms=args.bench_arms,
        gate_report=args.gate_report,
        families=args.families,
    )
    logger.info(
        "post-processed %d/%d seed dirs (%d spliced); bench items: %s",
        summary["n_ok"],
        summary["n_seed_dirs"],
        summary["n_spliced"],
        ", ".join(summary["bench_items"]) or "none",
    )


if __name__ == "__main__":
    main()
