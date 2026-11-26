"""G-33 visual jenga: take a vertical stack apart, top block first, each block out of frame.

Parameters: ``number`` (3-5) and ``blocks`` (``width``, ``height``, ``color`` RGB,
``initial_position``, ``final_position``, ``order``; order 1 is the top block).

Facts measured 2026-11-23 on staged source clips (``outputs/blender-train-1m/source``):

* canvas 1024^2, 16 fps; background (251, 253, 250); every block a flat fill in its
  ``color`` with a 2 px black outline;
* layout over all 10,000 clips: one column at x = 512, blocks 146 px tall and either square
  (146 wide, 20,026 of 39,918 blocks) or wide (219-291 px), centres 146 px apart, the column
  centred on y = 512 (top block at 366 / 293 / 220 for 3 / 4 / 5 blocks);
* exits: each block leaves by one side (L 10,026 / R 10,040 / U 9,954 / D 9,898 blocks,
  independent per block). ``final_position`` is the point just past the canvas edge:
  (-w, 512) / (1024 + w, 512) for side exits - so a side exit also drifts vertically to
  y = 512 - and (512, -m) / (512, 1024 + m) with m = max(w, 146) for vertical exits;
* timing (fitted per frame on tracked bounding boxes): block k (0 = top) moves linearly
  from ``initial_position`` to ``final_position`` over frames ``s_k .. s_k + T`` with
  ``s_k = 5 + k (T + 4)``; T = 14 for 3 and 4 blocks, 13 for 5; the clip ends 5 frames after
  the last move (61 / 79 / 92 frames). Blocks never move before their turn;
* draw order: the moving block is drawn over the blocks below it (a downward exit crosses
  them in front), i.e. lower ``order`` on top.

Gate G1 (2026-11-23, 200 PVC-staged clips): 200/200 on :func:`g1_record`, 0 of 80 standard
controls passed; family answer controls (wrong order, bottom first, wrong exit side, a block
that stays) in ``scripts/blender_train/g33_answer_control.py``: 0 of 160 passed on 40 clips.
The frame-count formula held on all 200.

Source-defect register (D6, counted over all 10,000 clips with
``scripts/blender_train/g33_register.py``):

* ``down_exit_through_stack`` - a block that is not the bottom one exits downward, through
  every block below it: 5,651 clips (7,431 exits). Contradicts visible physics.
  RE-SOLVED: the block exits upward (the prompt fixes no side; lifting is the only free
  direction for the top block of a standing stack besides sliding).
* ``down_exit_bottom`` - the bottom block exits downward: 2,467 clips. The source has no
  support, but a staged tower stands on a table, so the exit would pass through the table
  top. RE-SOLVED the same way (upward).
* ``side_exit_sinks`` - a side exit of a block above the canvas middle drifts down towards
  y = 512 and runs 60-120 px into the block below before it clears it: 6,744 clips
  (8,398 exits). RE-SOLVED: the block slides out level at its own height (the Jenga slide).
* side exits of blocks below the middle rise towards y = 512 while sliding (8,382 exits):
  physically possible for a gripped block (lifted while it slides) - FOLLOWED.
* refused: none. 9,293 clips carry at least one re-solved exit.

Natural timing (shipped record, :func:`build`): the blocks are taken by one robot gripper,
which must come back for the next block between two exits. The source leaves 4-7 still
frames for that, which would make the empty gripper run 3-4x faster than the block it just
carried. Each block after the first therefore leaves its rest pose up to ``MAX_DELAY``
frames after the source start (``delay = clamp(DESCENT_FRAMES + 2 - gap, 0, MAX_DELAY)``,
``gap`` = source start minus the frame the previous block left the canvas; measured gaps
5-9 frames) and travels its (re-solved) line faster, so that it is fully out of the canvas
on the SAME frame as in the source (``gone_frame``): the order of the moves, the frames on
which each block disappears and the clip length are the source's. The top block keeps the
source start (the gripper has the 5 lead frames). Gate G1 tests the source
timing (:func:`g1_record`, the record as the source draws it: every exit as recorded).
"""

from __future__ import annotations

from think_gen.blender_train.params import SourceClip
from think_gen.blender_train.record import CANVAS, Entity, Geom, TaskRecord, state

FAMILY = "G-33"
FPS = 16.0
BACKGROUND = (251, 253, 250)
LEAD, HOLD, TAIL = 5, 4, 5  # still frames before the first move, between moves, after the last
MOVE_FRAMES = {3: 14, 4: 14, 5: 13}
BLOCK_H = 146
MIDDLE = CANVAS / 2
MAX_DELAY = 3  # natural record: most frames a block's departure trails the source start
DESCENT_FRAMES = 7  # natural record: frames the empty gripper gets to come down to a block


def exit_side(b: dict) -> str:
    """``L`` / ``R`` / ``U`` / ``D``: the canvas side a block leaves by."""
    fx, fy = b["final_position"]
    if fx < 0:
        return "L"
    if fx > CANVAS:
        return "R"
    return "U" if fy < 0 else "D"


def timing(n: int) -> tuple[int, list[int], int]:
    """(move frames T, move start frame per block top-first, clip frames)."""
    t = MOVE_FRAMES[n]
    starts = [LEAD + k * (t + HOLD) for k in range(n)]
    return t, starts, starts[-1] + t + TAIL + 1


def on_canvas(x: float, y: float, w: float, h: float) -> bool:
    """Whether any part of a ``w`` x ``h`` box centred at (x, y) lies on the canvas."""
    return x + w / 2 > 0 and x - w / 2 < CANVAS and y + h / 2 > 0 and y - h / 2 < CANVAS


def _lerp(a: tuple | list, b: tuple | list, u: float) -> tuple[float, float]:
    return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u


def natural_final(b: dict, top_first: list[dict]) -> tuple[list[float], str, str | None]:
    """(end point, exit side, defect class or None) of one block under the D6 register."""
    side = exit_side(b)
    (ix, iy), (fx, fy) = b["initial_position"], b["final_position"]
    w, h = b["width"], b["height"]
    if side == "D":
        cls = "down_exit_bottom" if b is top_first[-1] else "down_exit_through_stack"
        return [ix, -max(w, h)], "U", cls
    if side in "LR" and iy < MIDDLE:
        return [fx, iy], side, "side_exit_sinks"
    return [fx, fy], side, None


def _record(clip: SourceClip, natural: bool) -> TaskRecord:
    p = clip.parameters
    top_first = sorted(p["blocks"], key=lambda b: b["order"])
    n = len(top_first)
    t, starts, frames = timing(n)
    ents: list[Entity] = []
    exits: dict[str, str] = {}
    gone: dict[str, int] = {}
    classes: set[str] = set()
    per_block_class: dict[str, str] = {}
    for k, b in enumerate(top_first):
        bid = f"block_{b['order']}"
        (ix, iy) = b["initial_position"]
        if natural:
            end, side, cls = natural_final(b, top_first)
            if cls:
                classes.add(cls)
                per_block_class[bid] = cls
        else:
            end, side = list(b["final_position"]), exit_side(b)
        exits[bid] = side
        w, h = b["width"], b["height"]
        # First frame on which the block is wholly off the canvas at the source's speed.
        out = next(
            f
            for f in range(starts[k], starts[k] + t + 1)
            if not on_canvas(*_lerp((ix, iy), end, (f - starts[k]) / t), w, h)
        )
        cut = _lerp((ix, iy), end, (out - starts[k]) / t)
        depart = starts[k]
        if natural and k:
            gap = starts[k] - gone[f"block_{top_first[k - 1]['order']}"]
            depart += min(max(DESCENT_FRAMES + 2 - gap, 0), MAX_DELAY)
        gone[bid] = out
        track = []
        for f in range(frames):
            if natural:
                u = min(max((f - depart) / (out - depart), 0.0), 1.0)
                x, y = _lerp((ix, iy), cut, u)
            else:
                u = min(max((f - starts[k]) / t, 0.0), 1.0)
                x, y = _lerp((ix, iy), end, u)
            track.append(state(x, y, visible=on_canvas(x, y, w, h)))
        ents.append(
            Entity(
                bid,
                "block",
                "task",
                Geom("rect", {"w": w, "h": h}),
                tuple(int(v) for v in b["color"]),
                track,
                answer_dependent=True,
                attrs={
                    # G1 opt-ins (shared gate, O-12 / G-3 precedents): the source draws every
                    # block with a 2 px black outline, so dark pixels inside a block's dilated
                    # mask are its outline; and a block crossing the canvas edge leaves a
                    # sliver thinner than the boundary band (1-3 rows, mostly outline) whose
                    # colour cannot be scored (2 of 200 clips read 0.0 agreement there).
                    "outlined": True,
                    "g1_skip_outline_sliver": True,
                    "order": b["order"],
                    "stack_index": k,
                    "width_class": "square" if w == h else "wide",
                    "exit": side,
                    "source_exit": exit_side(b),
                    "move_start": depart,
                    "source_start": starts[k],
                    "gone": out,
                    "exit_from": [ix, iy],
                    "exit_cut": [round(cut[0], 2), round(cut[1], 2)],
                },
            )
        )
    # Lower ``order`` (higher in the stack) is drawn on top: render bottom block first.
    ents.reverse()
    events = []
    for k, b in enumerate(top_first):
        bid = f"block_{b['order']}"
        start = next(e for e in ents if e.id == bid).attrs["move_start"]
        events.append({"frame": start, "type": "move_start", "entity": bid})
    flags = sorted(classes)
    return TaskRecord(
        family=FAMILY,
        clip_id=clip.clip_id,
        video=clip.video,
        frames=frames,
        fps=FPS,
        prompt=clip.prompt,
        entities=ents,
        answer={
            "order": [f"block_{b['order']}" for b in top_first],
            "exits": exits,
            "gone_frame": gone,
        },
        background=BACKGROUND,
        scene={
            "blocks": n,
            "move_frames": t,
            "move_starts": starts,
            "stack_x": top_first[0]["initial_position"][0],
            "stack_ys": [b["initial_position"][1] for b in top_first],
            "resolved": per_block_class,
            "natural": natural,
            # Random block colours include near-greys, where the RGB-inverse recolour
            # control is no change (1 of 20 controls passed): use the far cube corner.
            "g1_recolor_corner": True,
        },
        events=events,
        flags=flags,
    )


def build(clip: SourceClip) -> TaskRecord:
    """The shipped record: source timing, exits re-solved under the D6 register."""
    return _record(clip, natural=True)


def g1_record(clip: SourceClip) -> TaskRecord:
    """The record as the source draws it (every exit as recorded), for gate G1."""
    rec = _record(clip, natural=False)
    rec.flags = build(clip).flags
    return rec
