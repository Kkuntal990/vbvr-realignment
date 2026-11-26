"""O-37 light sequence: a row of N lamps fades from ``initial_states`` to ``final_states``.

Parameters give the whole task: ``num_lights`` (4, 6, 8, 10), ``color`` (the lit colour, 10
values), ``initial_states`` / ``final_states`` (1 = lit, lamp 0 leftmost) and the rule
(``task_type`` 1-6 with ``task_type_params``). A rule solver reproduces ``final_states`` on all
10,000 clips (:func:`solve`); the record uses ``final_states``.

Drawing, measured 2026-11-22 on staged frames (1024^2, 35 frames, 10 fps):

* lamp pitch = 819.2 / N; lamp k is centred at x = 102.4 + (k + 0.5) * pitch - 0.5,
  y = 511.5 (the row spans 0.1-0.9 of the canvas width for every N);
* lamp radius = pitch / 4 (N=10: 20.5 px, N=4: 51.2 px) with a dark rim of about
  max(2, 0.1 R) px; unlit fill about RGB 124,126,123 (grey 128), lit fill = ``color``;
* a lit lamp has a halo out to about 1.22 R in ``color`` blended 30 % over white
  (orange 255,152,0 -> 255,224,178; green 40,167,69 -> 190,229,199);
* background about RGB 250,252,248.

Timing (staged clips): every lamp whose state changes fades linearly, fill colour and halo
together, from frame 5 to frame 29 (24 frames at 10 fps); all changing lamps fade at once;
unchanged lamps hold.

Source register: 168 of 10,000 clips have ``initial_states == final_states`` (no visible
change); policy: follow the clip, flag ``no_visible_change``. Every first frame has at least
one lit lamp (min lit count 1), so the lit colour is visible in frame.
"""

from __future__ import annotations

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, state

FAMILY = "O-37"
FRAMES, FPS = 35, 10.0
FADE_START, FADE_END = 5, 29
OFF_RGB = (128, 128, 128)
BACKGROUND = (250, 252, 248)
ROW_Y = 511.5
HALO_R, HALO_ALPHA = 1.22, 0.30
AGREE_TOL = 20.0


def solve(p: dict) -> list[int]:
    """Required final states from the rule parameters (matches ``final_states`` 10,000/10,000)."""
    n, q = p["num_lights"], p["task_type_params"]
    if "pattern" in q:
        return [int((i + 1) % 2 == (0 if q["pattern"] == "even" else 1)) for i in range(n)]
    if "range" in q:
        return [int((i >= n // 2) == (q["range"] == "right")) for i in range(n)]
    if "side" in q:
        if q["side"] == "left":
            return [int(i < q["count"]) for i in range(n)]
        return [int(i >= n - q["count"]) for i in range(n)]
    if "positions" in q:
        return [int(i + 1 in q["positions"]) for i in range(n)]
    if "start" in q:
        return [int(q["start"] <= i + 1 <= q["end"]) for i in range(n)]
    raise ValueError(f"unknown O-37 rule {q}")


def lamp_x(k: int, n: int) -> float:
    """Canvas x of lamp ``k`` of ``n``."""
    return 102.4 + (k + 0.5) * 819.2 / n - 0.5


def lit_share(a: int, b: int, f: int) -> float:
    """How lit a lamp going from state ``a`` to ``b`` is on frame ``f`` (0 = off, 1 = lit)."""
    u = min(max((f - FADE_START) / (FADE_END - FADE_START), 0.0), 1.0)
    return a + (b - a) * u


def _mix(c0: tuple[int, ...], c1: tuple[int, ...], u: float) -> list[int]:
    return [int(round(x + (y - x) * u)) for x, y in zip(c0, c1)]


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-37 record."""
    p = clip.parameters
    n = int(p["num_lights"])
    lit = tuple(int(v) for v in p["color"])
    a, b = p["initial_states"], p["final_states"]
    if solve(p) != list(b):
        raise ValueError(f"{clip.clip_id}: final_states {b} differ from the rule {solve(p)}")
    r = 819.2 / n / 4
    halos, lamps = [], []
    for k in range(n):
        x = lamp_x(k, n)
        shares = [lit_share(a[k], b[k], f) for f in range(FRAMES)]
        halos.append(
            Entity(
                f"halo_{k}",
                "lamp_halo",
                "static",
                Geom("circle", {"r": r * HALO_R}),
                None,
                [
                    state(x, ROW_Y, visible=u > 0, color=_mix((255, 255, 255), lit, HALO_ALPHA * u))
                    for u in shares
                ],
                attrs={"g1_explain_only": True, "part_of": f"lamp_{k}"},
            )
        )
        lamps.append(
            Entity(
                f"lamp_{k}",
                "lamp",
                "task",
                Geom("circle", {"r": r}),
                lit,
                [state(x, ROW_Y, color=_mix(OFF_RGB, lit, u), lit=round(u, 4)) for u in shares],
                answer_dependent=a[k] != b[k],
                attrs={"index": k, "initial": a[k], "final": b[k]},
            )
        )
    flags = ["no_visible_change"] if list(a) == list(b) else []
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=FRAMES,
        fps=FPS,
        prompt=clip.prompt,
        entities=halos + lamps,
        answer={"final_states": list(b), "rule": p["task_type_params"]},
        background=BACKGROUND,
        scene={
            "num_lights": n,
            "lit_rgb": list(lit),
            "lamp_r_px": r,
            # Flat fills measured within ~5 RGB of the record; at the default 60 the late
            # control passed (a 7-frame delay of the 24-frame fade is only 31-64 RGB).
            "g1_agree_tol": AGREE_TOL,
        },
        events=[
            {"frame": FADE_START, "type": "fade_start"},
            {"frame": FADE_END, "type": "fade_end"},
        ],
        flags=flags,
    )
