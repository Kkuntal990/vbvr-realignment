"""O-52 traffic lights: 2-4 signals at a crossroad run independent countdown cycles.

Parameters give the whole task: ``time_elapsed`` (1-6 s), ``objects`` (one per direction
north/south/east/west; inactive ones carry ``None`` states and are not drawn), each with
``initial_state`` / ``initial_countdown`` and the stored ``final_state`` /
``final_countdown``. ``task_type`` (1-4) and ``enable_yellow_light`` (always true) change
nothing that is drawn.

Rule (:func:`simulate`, reproduces ``final_state`` and ``final_countdown`` on 10,000 of
10,000 clips, checked 2026-11-22): every second each countdown drops by one; when it reaches
0 the light switches to the next colour and the countdown restarts at 4. The cycle is red ->
yellow -> green -> yellow -> red, and a light that *starts* yellow is in the yellow that
leads to red (the v8 prompt says so: "A light that is yellow now turns red next"). A
countdown of 0 is never shown; displayed values are 1-4.

Timing (staged clips, 2 fps): frames = 2 + 2 * time_elapsed; frame f shows the state at
second floor(f / 2), so every state is held for two frames and the clip ends on the final
state (two frames).

Drawing, measured 2026-11-22 on staged frames (1024^2):

* light centres: north (512, 220), west (220, 512), east (804, 512), south (512, 804),
  i.e. 292 px from the canvas centre; filled circle radius 65 with a ~2 px black rim;
  red (251, 0, 0), yellow (253, 199, 0), green (0, 198, 0);
* a white (251, 253, 250) box with a 2 px black outline under each light, x = cx-47..cx+48,
  y = cy+71..cy+170 (the bottom edge moves 1-2 px with the glyph);
* the countdown digit: DejaVu Sans Bold, 102 px, anchor "ms" (centre, baseline) at
  (cx, cy + 178) - the glyph overhangs the box bottom by ~7 px (fit over 16 digit/direction
  pairs, 72 px mismatch per glyph, anti-aliasing only);
* two 256 px roads (56, 58, 55) crossing at the centre, x/y = 384..640, with thin white
  dashed centre lines (within 30 RGB of the background, so they need no entity);
  background (235, 238, 230).

Source register: none found. Every active light changes countdown every second, so no clip
is static; lights that change colour are ``answer_dependent``.
"""

from __future__ import annotations

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import Entity, Geom, TaskRecord, constant_track, state

FAMILY = "O-52"
FPS = 2.0
PERIOD = 4
DIRECTIONS = ("north", "west", "east", "south")
POS = {"north": (512.0, 220.0), "west": (220.0, 512.0), "east": (804.0, 512.0),
       "south": (512.0, 804.0)}  # fmt: skip
LAMP_R = 65.0
COLORS = {"red": (251, 0, 0), "yellow": (253, 199, 0), "green": (0, 198, 0)}
BOX = {"dx": 0.5, "dy": 120.5, "w": 95.0, "h": 99.0, "color": (251, 253, 250)}
DIGIT = {"size": 102.0, "dy": 178.0, "font": "DejaVuSans-Bold.ttf", "anchor": "ms"}
ROAD = {"half": 128.0, "color": (56, 58, 55)}
BACKGROUND = (235, 238, 230)
GLYPH_MAX_PX = 40
_NEXT = {"red": "yellow_g", "yellow_g": "green", "green": "yellow_r", "yellow_r": "red"}
_SHOWN = {"red": "red", "yellow_g": "yellow", "green": "green", "yellow_r": "yellow"}


def simulate(initial: str, countdown: int, seconds: int) -> list[tuple[str, int]]:
    """``(colour, countdown)`` shown at seconds 0..``seconds`` for one light."""
    phase = "yellow_r" if initial == "yellow" else initial
    out = [(_SHOWN[phase], countdown)]
    for _ in range(seconds):
        countdown -= 1
        if countdown == 0:
            phase, countdown = _NEXT[phase], PERIOD
        out.append((_SHOWN[phase], countdown))
    return out


def frame_count(seconds: int) -> int:
    """Frames in a clip that simulates ``seconds``."""
    return 2 + 2 * seconds


def second_of(frame: int) -> int:
    """Simulated second shown on ``frame``."""
    return frame // 2


def build(clip: SourceClip) -> TaskRecord:
    """Build the O-52 record."""
    p = clip.parameters
    t = int(p["time_elapsed"])
    frames = frame_count(t)
    by_dir = {o["direction"]: o for o in p["objects"]}
    roads = [
        Entity("road_ew", "road", "static", Geom("rect", {"w": 1024.0, "h": 2 * ROAD["half"]}),
               ROAD["color"], constant_track(frames, x=512.0, y=512.0)),
        Entity("road_ns", "road", "static", Geom("rect", {"w": 2 * ROAD["half"], "h": 1024.0}),
               ROAD["color"], constant_track(frames, x=512.0, y=512.0)),
    ]  # fmt: skip
    lamps, boxes, digits = [], [], []
    lights: dict[str, dict] = {}
    events: list[dict] = []
    for d in DIRECTIONS:
        o = by_dir.get(d)
        if o is None or not o["is_active"]:
            continue
        seq = simulate(o["initial_state"], int(o["initial_countdown"]), t)
        if seq[-1] != (o["final_state"], int(o["final_countdown"])):
            raise ValueError(f"{clip.clip_id}: {d} simulates to {seq[-1]}, parameters say "
                             f"{(o['final_state'], o['final_countdown'])}")  # fmt: skip
        cx, cy = POS[d]
        per_frame = [seq[second_of(f)] for f in range(frames)]
        lamps.append(
            Entity(
                f"light_{d}",
                "signal_lamp",
                "task",
                Geom("circle", {"r": LAMP_R}),
                COLORS[seq[0][0]],
                [state(cx, cy, color=list(COLORS[c]), lamp=c, countdown=n) for c, n in per_frame],
                answer_dependent=seq[0][0] != seq[-1][0],
                attrs={"direction": d},
            )
        )
        boxes.append(
            Entity(f"display_{d}", "countdown_display", "static",
                   Geom("rect", {"w": BOX["w"], "h": BOX["h"]}), BOX["color"],
                   constant_track(frames, x=cx + BOX["dx"], y=cy + BOX["dy"]),
                   attrs={"part_of": f"light_{d}"})
        )  # fmt: skip
        for v in range(1, PERIOD + 1):
            if not any(n == v for _, n in per_frame):
                continue
            digits.append(
                Entity(
                    f"count_{d}_{v}",
                    "countdown_digit",
                    "task",
                    Geom("text", {"text": str(v), "size": DIGIT["size"],
                                  "anchor": DIGIT["anchor"], "font": DIGIT["font"]}),
                    (0, 0, 0),
                    [state(cx, cy + DIGIT["dy"], visible=n == v) for _, n in per_frame],
                    answer_dependent=seq[-1][1] == v,
                    attrs={"direction": d, "value": v, "part_of": f"light_{d}",
                           "g1_glyph_max_px": GLYPH_MAX_PX},
                )
            )  # fmt: skip
        lights[d] = {
            "initial": list(seq[0]),
            "final": list(seq[-1]),
            "per_second": [list(s) for s in seq],
        }
    # A key frame at the first frame of every simulated second: each displayed state is
    # masked and checked once.
    events = [{"frame": 2 * s, "type": "tick", "second": s} for s in range(1, t + 1)]
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=roads + lamps + boxes + digits,
        answer={d: v["final"] for d, v in lights.items()},
        background=BACKGROUND,
        scene={"time_elapsed": t, "lights": lights, "task_type": p["task_type"]},
        events=events,
        flags=[],
    )
