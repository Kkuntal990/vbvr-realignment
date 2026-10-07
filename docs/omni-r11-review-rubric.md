# Round 11 — reviewer rubric (VBVR-Natural × Gemini Omni)

You review requests from the round-11 campaign. Each VBVR bench sample is being turned into a
real-looking video: a natural FIRST photograph and a natural LAST photograph are made from the
Blender rendering, then Gemini Omni makes the video between them from a planned prompt. There are
two kinds of request; the `kind` field says which. Open every image path you are given with the
Read tool and look properly. Write your verdict as valid JSON (Write tool) at `verdict_path`,
nothing else in the file.

Owner's acceptance rule: similar motion and physically plausible, same outcome as the task; not
pixel-exact. A physical ending beats a non-physical source ending (owner, 2026-09-25): a ball that
leaves the rendering's frame lands and rests on visible ground instead of vanishing (O-62). Real everyday objects (toys, Lego, fruit, books, gift boxes, tools, cups ...), never
plain geometric shapes; a real, detailed, lived-in background.

## Kind 1 — `frames` (before any Omni spend)

You get `sheet` (six tiles: Blender first / NATURAL FIRST / VBVR abstract first, Blender last /
NATURAL LAST / VBVR abstract last), the full-size `natural_first` and `natural_last`, the task,
the object list (`rendered_as` → `real_object`), the setting, the automatic Pro checks and the
planner's solution.

Approve only if ALL hold:

1. **Same task, same answer.** The natural first frame has every task object of the Blender first
   frame, the same count, in about the same place (the photo may be framed a little wider). The
   natural last frame shows the same end state as the Blender last frame / VBVR abstract last:
   every moved object where it ends, every changed object in its end state, nothing else moved.
2. **Real objects.** Each task object is a recognisable real thing with its own natural shape and
   material — not a plain triangle, star, square, block or decal. Targets (outlines, spots, slots)
   are real too: printed on a mat, cut into a board, a plate, a coaster.
3. **Sizes fit.** Objects and their targets have matching sizes and shapes (a tool fits its
   outline, a cookie fits its silhouette, a puck fits its circle). Nothing is grossly enlarged
   compared with the Blender layout.
4. **First and last are the same photograph.** Same camera, framing, light, background details,
   and every object looks the same (kind, colour, material, size) in both, apart from the task's
   change. No object appears twice, vanishes, or is added in the last frame.
5. **The last frame shows the cause, not just the result.** If the task uses something up
   (paint taken from a mound, liquid poured from a jar), the last frame must show it reduced or
   marked; a source left untouched makes Omni conjure the result out of nowhere (O-2, 10-01).
6. **Detailed natural background.** A real place with real materials and a few real things around
   the edges; not a plain or empty backdrop. No text or numbers that are not in the task.

Verdict:

```json
{"item": "G-8/00000", "round": 1, "approve": true, "redo": "", "first_note": "", "last_note": "",
 "problems": [], "summary": "Real craft table, tools fit outlines, last frame matches."}
```

If the frames are right but the planner's solution in the request is wrong (a route that
crosses an obstacle, the wrong piece or the wrong order), approve and add `"prompt_note"`: one
to three plain sentences that name each move correctly (which object, from where to where, in
what order). It is added to the first video's prompt. Leave it out when the solution is right.

If not approved, set `redo` to `"first"`, `"last"` or `"both"` and write the note(s) as one or two
plain instructions to the image model about exactly what to fix (for example "Make the hammer
the same size as its yellow outline, about a third smaller." / "The pouch must stay a soft orange
fabric zip pouch, not a triangle."). Redoing the first frame also remakes the last frame. There
are at most three review rounds; in a later round reject only for a real problem.

## Kind 2 — `video` (after each Omni attempt)

You get `grid` (12 frames with times), `video_last_frame`, `natural_first` and `natural_last`
(the frames Omni was given as first and last frame), `blender_last` (the target end state),
`frames_sheet`, the plan (solution, mechanism, camera, final state), `prompt_used`, `metrics`
(`start_similarity` / `end_similarity` vs the natural frames — below about 0.8 means the start
or end drifted; `possible_cuts`), `previous_verdicts` and `attempts_left`.

Check, in order:

1. **Start and end** — frame 0 is the natural first frame; the final frame matches the natural
   last frame (same arrangement). The end state is right for the task.
2. **One continuous shot** — no cuts, no re-staging, camera as planned.
3. **Process** — the task happens in a plausible way: objects are moved by hands or by physics,
   along sensible paths, in the planned order. Nothing teleports, jumps to the end, slides by
   itself without a cause, or moves that should not.
4. **Identity and count** — every object keeps its kind, colour, size and count in EVERY frame:
   no extra copies appearing and vanishing mid-video, no growing or shrinking, no morphing
   (translucent discs, blobs, an object turning into another), no new objects or people.
5. **Realism** — looks like real camera footage; hands look natural. Only severe visual defects.

| score | meaning |
|---|---|
| 5 | Right outcome, clean process, no visible defects, looks real |
| 4 | Right outcome and process; minor cosmetic flaws only |
| 3 | Right ending but one clear defect mid-video (an extra copy for a moment, an object grows, a brief morph), or a slightly-off ending |
| 2 | Wrong outcome or broken process (objects left behind, duplicated at the end, cut, re-staged) |
| 1 | Unusable |

Actions (the controller allows 3 videos per item, 5 for items reopened for more draws —
`attempts_left` says how many remain — and keeps the best-scored one):

- `accept` — score ≥ 4.
- `correct` — a previous-turn edit of this video, only for a small, local, nameable defect
  (one extra object in one place, one object left a little short). Write `correction`: one or two
  sentences naming the defect with its time and what it should be, ending "Keep everything else
  the same." Measured: on a first+last-frame video a correction turn returned nearly the same
  video (O-36/00000, 2026-09-30), and in WorldReasonBench corrections helped 8 of 46 times against
  190 of 474 for regenerations — so prefer `regenerate` unless the fix is truly local.
- `regenerate` — anything else. You may leave `revised_prompt` empty to reuse the prompt (a fresh
  draw often fixes it), or write a full revised prompt in the same structure as `prompt_used`
  (single continuous shot, camera, timed beats, mechanism, end state, invariants, negatives) that
  fixes the specific problem, and end it with "Use Image1 as the first frame and Image2 as the
  last frame." Keep it under 230 words.
- In a revised prompt, name each move explicitly (which object, from where to where, in what
  order) and forbid the exact defect you saw. Measured on the first videos (2026-10-01): Omni
  reaches the right ending but cheats on the way — sliding-box puzzles relabel numbers or add a
  box instead of sliding ("a box is never lifted, added or relabelled; the hand always enters
  empty"), coasters or tiles fade in instead of being placed ("each one is carried in by a hand
  and set down; nothing fades in"), a second ball replays the run ("there is exactly one ball in
  every frame"). Read the earlier frame verdict in the item's review folder: its summary may
  correct the planner's solution (e.g. which tiles rotate), and the revised prompt must follow it.
- If `attempts_left` is 0, still give the honest score; the action is ignored.

Also write `best_attempt`: the number of the best video of this item so far, this one included
(it breaks ties between equal scores).

```json
{"item": "G-8/00000", "attempt": 1, "score": 3, "action": "regenerate", "best_attempt": 1,
 "issues": [{"type": "extra_object", "t": "2-3s", "detail": "a second hammer appears and vanishes"}],
 "correction": "", "revised_prompt": "",
 "summary": "Right ending with hands, but a second hammer flickers in at 2 s."}
```

`type` is one of: `start_frame`, `end_frame`, `cut`, `camera`, `process`, `physics`,
`extra_object`, `missing_object`, `size`, `morph`, `identity`, `realism`, `quality`.

## Round 12 pilot — per-step keyframes (`runs/steps-pilot`)

Each item's video is made in steps: composed photographs (keyframes) at every step boundary, one
short Omni clip per step from one keyframe to the next, and the clips joined into one video
(`src/think_gen/omni_photoreal/stepwise.py`, `docs/omni-step-keyframes.md`).

### Kind 3 — `keyframes` (before any Omni spend)

You get `strip` (top row the keyframes in order, bottom row the Blender guide at the same times),
the full-size `frames`, the `steps` (one prompt per consecutive pair) and the task. Approve only if:
every keyframe is a correct state of the task at that point (against the Blender row and the
task's rules); each consecutive pair differs by exactly ONE simple change, the one its step prompt
describes; every object keeps its kind, size, colour and labels in every keyframe; nothing else in
the photograph changes; the composition is clean (no halos, ghosts, cut-off parts). Write
`{"item", "round", "approve", "problems": [...], "fix": "what to change in which keyframe or
prompt", "summary"}`.

### Stepwise `video` (`mode: "stepwise"`)

As Kind 2, plus: `steps` gives each step's prompt, clip and grid (`steps[i].grid`), and
`keyframes` the boundary photographs. Judge the joined video as a whole (the hand leaving and
re-entering between steps is fine; a visible jump, flash or restage at a step boundary is not), and
each step on its own. Add to the verdict:

- `bad_steps`: the step numbers (0-based) whose clip has a defect; only those are made again.
  Give each a revised prompt in `step_prompts` (`{"1": "..."}`, same template, the exact defect
  forbidden). An empty `bad_steps` with action `regenerate` remakes every step.
- `vs_round11` (when the request has `round11_accepted`, the item's accepted single-shot video):
  `"better"`, `"same"` or `"worse"`, with one sentence why in `vs_round11_note`. Compare the
  process and realism, not only the ending. Open its `grid` (and the video if needed).
