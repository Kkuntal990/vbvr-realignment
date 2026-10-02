# Composed natural frames — authoring guide (round 11, fix step 2)

Owner, 2026-10-01: fix the 19 round-11 samples whose frames the reviewer rejected three times.
Nano Banana's last frames kept changing what must not change (objects grew 14–30%, a third
spotlight, a fish tank, a word, shifted dominoes). The fix is to **compose** frames from the natural
first photograph: cut each object out (with its shadow) and paste it at its end pose. Kind, colour
and size are then exact by construction, and nothing else in the picture changes.

Tool: `src/think_gen/omni_photoreal/composed.py` (read its module docstring: the ops are listed there).
Run everything from `/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-photoreal` with
`PYTHONPATH=$PWD/src .venv/bin/python -m think_gen.omni_photoreal.composed <stage> --item F/S`.
Item folder: `outputs/omni-photoreal/runs/real20-r11/<F>/<S>/`, frames in `design/`.

## Workflow per item

1. **Look first.** Open `review/frames-r3.sheet.jpg` (Blender first / natural first / VBVR abstract
   first, then the same three for the last frame) and read every `review/frames-r*.verdict.json`.
   The last verdict's `problems`, `first_note` and `last_note` say exactly what was wrong. Also read
   `design/design.json` (object list: `rendered_as` → `real_object`, `role`) and `plan/plan.json`
   (`solution`). The Blender last frame is the target end state, except where the owner's
   physical-ending rule or the reviewer says otherwise (e.g. O-62: the ball rests on the ground).
2. **Only if the FIRST frame's layout is wrong** and cannot be fixed by moving or painting its own
   objects (a mast's height labels, a track's shape): `refirst --note "<one or two plain
   instructions>"`. This remakes the first photograph with Nano Banana from the Blender first frame
   (3 tries + Gemini Pro layout check, about 3 min). Look at the new `design/natural_first.png`.
   Do it at most twice per item.
3. **Write `design/composite_spec.json`** with `plates` and `objects` (ops empty), then run
   `plates`. Each plate is one Nano Banana removal edit of the source (about 1 min each, cached as
   `design/plate_<name>.png`). Name each object precisely in its plate text, in the words the photo
   would be described with ("the blue plastic drafting set square and the thin metal arm joining it
   to the red pushpin"). One object per plate; when objects overlap, add a plate removing all of them
   (`"fill"`) and give each object `"under": [other]` so its hidden part is taken from the other's
   plate. Keep to about 6 plates per item; never re-run a plate in a loop (delete the png only to
   retry a bad one).
4. **Check the masks:** open `design/composite_masks.jpg`. Each object's mask must cover the object
   and its shadow and nothing far away. If the plate changed something else nearby, add
   `"box": [x0, y0, x1, y1]` to the object. If the plate did not remove the object, delete the
   plate png and rephrase.
5. **Poses:** `suggest` measures each object's rigid move (rotation about its box centre, then a
   shift) on the Blender guide, prints it and draws the moved outlines on the Blender last frame
   (`design/composite_suggest.jpg`). Check the outlines sit on the Blender objects. The natural
   photo is an edit of the Blender frame, so the coordinates normally agree to a few pixels. When
   the suggestion is wrong (an object that leaves the frame, a merged object, a symmetric one),
   measure it yourself with Python/OpenCV on the full-size images and write the numbers.
6. **Write the ops** (`common` for both frames, then `first` and `last`; each frame is built from
   the source photograph independently, so a `last` move is relative to where the object stands in
   the SOURCE). Run `build` and open `design/composite_preview.jpg`. Then crop the changed areas of
   `design/composed_last.png` (and `composed_first.png`) at full size and look closely: halos,
   leftover bits of a moved object, ghost outlines, a sprite cut short, a missing shadow. Iterate.
   `build` also reports each moved object's area before and after: they must agree (same size).
7. Stop when the composed frames would pass the frame rubric
   (`docs/omni-r11-review-rubric.md`, Kind 1). Do **not** run `install`; the coordinator installs.

## Op cheat sheet (coordinates in 1280x720 px; angles in degrees, counter-clockwise as seen)

- Rigid moves: `{"op": "move", "object": "k", "dx": 0, "dy": 95, "angle": 0, "pivot": [x, y]}`
  (pivot defaults to the mask centroid; `suggest` gives a pivot, keep it with its angle). Later ops
  are drawn on top: put the object that ends underneath first. `"shadow": {"centre": [x, y],
  "axes": [a, b], "strength": 0.45}` inside a move draws a contact shadow first.
- `copy`: as `move`, but the original stays (a correct tile copied over a wrong one; remove the
  wrong one first with `remove`).
- `remove`: the object is filled from its plate.
- `merge`: reuse part of another image. `{"op": "merge", "source": "last", "mask": [{"circle":
  [x, y, r]}, {"box": [x0, y0, x1, y1], "dilate": 6}]}`; `"last"` is the previous natural last
  frame (`natural_last.prev.png`), `"first"` the source. Use it only where the old last frame was
  right (e.g. a merged light pool) and keep its mask tight so its additions stay out. A
  `{"guide_diff": {}}` region is where the Blender frames change; do not use it where the Blender
  last frame has something the reviewer rejected.
- `light`: coloured light pools that move to one spot and add up: `{"op": "light", "pools":
  ["a", "b"], "to": [x, y], "shape_of": "a"}` (each pool is an object whose plate is the floor
  without that pool of light).
- `paint`: a printed silhouette of an object at a pose: `{"op": "paint", "object": "hammer",
  "dx": .., "dy": .., "angle": .., "colour": [235, 200, 40]}`. Put it in `common` so both frames
  have it, after a `remove` of the old, wrong silhouette.
- `line`: `{"op": "line", "start": [x, y], "end": [x, y], "colour": [r, g, b], "width": 4,
  "arrow": false}` (an ink line; `"arrow": true` for an arrow).
- `shadow`: as above, on its own.

## Safety

Never print or copy API key values (`~/.config/vbvr/google-keys.json`); the CLI reads them itself.
Only write inside the item folders you are given and your scratchpad. Do not touch `review/`,
`attempts/`, `final*.json`, `state.json` or `prep.json`.
