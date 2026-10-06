# Per-step keyframes — authoring guide (round 12 pilot)

Owner, 2026-10-02: "let's do step 3 with per-step keyframes. First do with 5 failed videos and 5
successful ones too, so we know the method does not regress our successful videos."

Why: with only the first and last photographs pinned, Omni reaches the right end but fakes the
middle (round 11: 364 of 369 reviewer issues were mid-video — relabelled boxes, bent elbows,
stretched clock hands, balls rising far too high). Here every step boundary gets its own composed
photograph, and Omni makes one short clip per step (`src/think_gen/omni_photoreal/stepwise.py`).

Read `docs/omni-composed-frames.md` first: the keyframes are built with the same composer
(`src/think_gen/omni_photoreal/composed.py`, run with `--run steps-pilot`). Item folders:
`outputs/omni-photoreal/runs/steps-pilot/<F>/<S>/` (copies of the round-11 items; their round-11
result is in `round11.json`, and the round-11 folder with its reviews is
`outputs/omni-photoreal/runs/real20-r11/<F>/<S>/`).

## Workflow per item

1. **Find the steps.** Read the task (`plan/plan.json`), the round-11 video verdicts (in the
   round-11 folder `review/a*.verdict.json`: they say what Omni faked) and frame verdicts (they may
   correct the planner). Run `motion --item F/S --times t1 t2 ...` to get the Blender guide's motion
   per quarter second (pauses between steps show as low values) and its frames at chosen times
   (`design/guide_steps.jpg`). Choose **2–5 steps**, each ONE simple change: one box slides one
   cell, one coaster turns a quarter turn, one toy is placed, the ball rises to its peak (zero
   speed there, so the clip boundary is natural). Never cut a continuous motion where the object is
   moving fast, except at a natural rest point.
2. **Plates and masks** (skip what the item already has): as in the composed-frames guide, one
   removal plate per object that moves at any step, then check `design/composite_masks.jpg`.
3. **Poses at each keyframe time**: `suggest --at T` measures every object's pose at guide time
   T (`design/composite_suggest_t<T>.jpg` shows the outlines). Check them; measure yourself where
   the suggestion is wrong.
4. **Write the spec**: `keyframes: [{"name": "k1", "t": T1, "ops": [...]}, ...]` plus `last`
   ops (compose the last frame too, so every keyframe comes from the same photograph; use the
   end poses), and `first` only if the first frame must change. `build` writes
   `design/composed_k1.png` ... and `design/keyframes_preview.jpg` (top row the keyframes, bottom
   row the Blender guide at the same times). Check every keyframe at full size for composition
   flaws (as in the composed-frames guide) and that each consecutive pair differs by exactly one
   simple change.
5. **Write `design/steps.json`**:

   ```json
   {"frames": ["natural_first.png", "composed_k1.png", "composed_k2.png", "composed_last.png"],
    "steps": [{"prompt": "...", "seconds": 4}, {"prompt": "...", "seconds": 4},
              {"prompt": "...", "seconds": 3, "play_seconds": 1.2}]}
   ```

   One step per consecutive pair, plus `"actor"`: one description of the hand used in every step
   (e.g. "one bare adult right hand and forearm in a plain grey sweatshirt sleeve"; separate clips
   otherwise changed the sleeve between steps). **The joined video keeps the item's original length**
   (`prep.json` `duration_s`, owner 2026-10-05): the joiner trims still frames and plays moves at 1x
   or exactly 2x, so make each step BRISK — `"seconds": 3`, the hand arrives already moving, makes the
   move in about one second and is gone by about 1.4 s, then everything is still. Never more steps
   than fit the original length at 2x (about one step per 1.2 s).
   `play_seconds` (optional) retimes that clip in the joined video, for physics whose real duration
   is shorter than 3 s (O-62's rise to the peak). Each prompt describes only that step:

   > In a single continuous shot with no cuts, the static camera of Image1. [0–1.4 s] The hand
   > arrives already moving, makes the whole move briskly in about one second, and is out of the
   > frame by 1.4 s. An empty hand enters from the bottom edge, rests two fingers on the blue box
   > labelled 5 in the middle-right cell and slides it flat straight down into the empty
   > bottom-right cell, then leaves the frame. [1.4–3 s] Everything is still. Only box 5 moves; it
   > keeps its size, colour, bow and its printed 5 the whole time; every other box stays exactly
   > where it is. Exactly one of each box in every frame; nothing appears, fades, or changes its
   > number. No captions, no music.

   Name the object by how it looks in the photograph, the exact move (from where to where, slide /
   turn flat about its centre / lift and set down, which way), what moves it (an empty hand that
   enters and leaves within the step; physics steps need no hand), and forbid the defect round 11
   saw for this item. "Use Image1 as the first frame and Image2 as the last frame." is appended
   automatically.
6. Stop. Do not run Omni (`stepwise.py`); the coordinator does, after a reviewer approves the
   keyframes.

## Safety

Never print or copy API key values; the CLI reads them. Write only inside your items' folders in
`steps-pilot` and your own scratchpad subfolder, which you delete when done (the disk is nearly
full: keep images in memory where you can). Never touch `real20-r11`.

## Lessons from the pilot (2026-10-05)

- Works for discrete steps and rigid turns (relabelling, morphing, duplicating, pushing are gone);
  not for continuous physics (falls, fluids), so do not use it there.
- Name the touch point that worked: a clock hand pushed at its OUTER END (on the middle, the
  fingertip slid onto the pin); a ball LOWERED straight down onto its spot (dropped or rolled, it
  kept rolling); boxes slid with two fingers; a person must never appear at the frame edge.
- `suggest --at` fails on rotations and near-identical objects: measure poses yourself.
- Keep the old step prompts' object names and forbidden defects; only the timing template changes.

## Lessons from the repair runs (2026-10-05/06)

- Change WHERE the hand touches, not only what the prompt forbids: every remade step that passed
  moved the touch point (a bare rim or the bare half of a coaster, never the pipe; the far rim of
  the hoop being moved; straight down onto the target).
- A piece that cannot turn where it sits (a square tile in a tight tray or grid: its diagonal is
  1.41x its side) must not be turned in place. Stage it the way a person would: lift it out onto
  open bench, turn it there in 45° steps, set it back (four keyframes, each a hand-free rest pose).
  O-44/00001 and O-44/00004 failed 8/8 and 3/3 turned in place and passed this way.
- On the bench, keep the hand away from the tray: in one scene a hand from the right reached over
  the tray, in the other a hand from the bottom-right landed on the nearest board tile. Name the
  side the hand stays on and forbid any tray tile moving; a tile that turns while no finger is on
  it is the failure to look for.
- After a joiner change, re-join instead of re-generating: touch `review/a<n>.rejoin` and the
  controller joins attempt n's clips again as attempt n+1 (no Omni call).
