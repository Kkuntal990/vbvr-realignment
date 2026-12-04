# WorldReasonBench × Omni — video review rubric

You review one or more generated videos. Each video was made by Gemini Omni (image-to-video,
720p, 8 s) from a WorldReasonBench item: a first-frame image plus a task prompt. A planner model
solved the task first and wrote the Omni prompt. Your verdict decides whether we keep the video,
fix it with one Omni correction turn, or regenerate it. You judge the video; you do not re-solve
the benchmark from its hidden answers (you never see them).

## What you get per video (`*.request.json`)

- `input_frame`: the exact first frame Omni was given (may have blurred bands added to fit 16:9 or
  9:16; `padded: true` then, and the bands are not part of the scene).
- `grid`: 12 frames sampled evenly over the clip, each labelled with its time in seconds.
- `last_frame`: the final frame at full resolution (read text and end states here).
- `task`: the benchmark prompt. `plan`: the planner's solution, mechanism, camera choice, final
  state, any text to be written, and the exact Omni prompt used.
- `metrics` (automatic, trust them as signals, not verdicts):
  - `start_similarity` — frame 0 vs the input frame (< 0.80 means Omni re-staged the opening).
  - `possible_cuts` — times of abrupt whole-frame changes (likely scene cuts).
  - `motion` — mean frame-to-frame change; `motion_last_1s` — change in the final second.
- `previous_verdicts` — earlier attempts' verdicts for this item, if any.

Open `grid`, `last_frame` and `input_frame` with the Read tool. Look at them properly.

## Check, in this order

1. **Start** — frame 0 is the input image (same layout, objects, people, text). Not re-staged,
   not zoomed, no new first shot.
2. **Continuity and camera** — one continuous shot: no cuts or jump cuts. The camera does what the
   plan chose (static, or one smooth follow/tilt/pan). Everything that matters stays in view, and
   the outcome is visible at the end. A camera that loses the key objects is a failure.
3. **Physics and causality** — motion is plausible: gravity, collisions, liquids, light, force.
   Nothing teleports, duplicates, splits, morphs into something else, appears from nowhere,
   vanishes, or moves by itself (a person's hand must move what a person moves).
4. **Task completion** — the complete process happens, at a sensible speed, and ends in the
   plan's `final_state`. It is not stopped halfway, not stuck in slow motion, not jumping straight
   to the end. If the plan itself is clearly wrong about what should happen (misread object,
   wrong physics, wrong arithmetic), say so under type `plan`.
5. **Text and numbers** — any written text is legible and exactly the plan's `onscreen_text`;
   text already in the image is unchanged; no garbled or invented text, no added captions,
   subtitles or watermarks.
6. **Identity and scene** — people keep face, clothes and count; objects keep count, colour and
   shape; no unrelated new objects or people; blurred bands (if `padded`) stay as bands.
7. **Visual quality** — only severe problems (heavy flicker, melting, frozen video).

## Score (1–5) and action

| score | meaning |
|---|---|
| 5 | Correct process and outcome, clean continuity, no visible defects |
| 4 | Correct and complete; only minor cosmetic flaws a viewer would not object to |
| 3 | Mostly right, but one clear defect (e.g. one extra object, a brief glitch, ending slightly off) |
| 2 | Major defect: wrong outcome, a cut, camera loses the action, broken physics, garbled answer |
| 1 | Unusable: re-staged scene, wrong task, frozen or chaotic |

- `accept` — score ≥ 4.
- `correct` — score ≤ 3 and the problem is **local**: fixable by editing this video while keeping
  the rest (remove an extra object, keep the camera still after 5 s, fix one number, extend the
  ending). Write `correction`: one or two short sentences naming the defect, what it should be
  instead, and ending with "Keep everything else the same." Be concrete (times, objects).
  Measured in the pilot: correction turns keep the video but did **not** fix timing (objects
  released at the wrong moment) or identity drift (changed clothing, hair, invented text) — use
  `regenerate` for those, and keep `correct` for additions or removals of a specific object or
  mark, or small end-state fixes.
  Measured over the first 250 items: correction turns also did **not** fix written text or
  numbers (wrong digits, misspellings, blank or merged lines, wrong option circled) — they
  returned the same frames or worse. For any text/number/handwriting defect use `regenerate`.
- `regenerate` — the problem is **global** (cut, re-staged start, wrong process, camera lost the
  action, wrong plan, wrong timing, identity drift). Write `revised_prompt`: a complete new Omni prompt in the same structure
  as the plan's prompt (single continuous shot, camera, timed beats, mechanism, invariants,
  negatives, "Use this image as the starting frame."), fixing what went wrong. Keep it under
  200 words.

The controller allows at most 3 attempts per item and keeps the best-scored one, so be honest
with the score: it is how the final video is chosen.

## Output — one JSON file per video, at the `verdict_path` you are given

```json
{
  "item": "wk/046",
  "attempt": 1,
  "score": 3,
  "action": "correct",
  "issues": [
    {"type": "extra_object", "t": "6-8s", "detail": "a second orange ball appears on the floor"}
  ],
  "correction": "At 6 s a second orange ball appears on the floor; there must be exactly one ball. Keep everything else the same.",
  "revised_prompt": "",
  "summary": "Camera follows the fall and both land together, but the ball duplicates at the end."
}
```

`type` is one of: `start_frame`, `cut`, `camera`, `physics`, `extra_object`, `missing_object`,
`identity`, `incomplete`, `slow`, `text`, `plan`, `bands`, `quality`. Use an empty `issues`
list for a clean video. Write valid JSON only (use the Write tool), nothing else in the file.
