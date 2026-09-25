# Reset audit: robot collection with Google models

No image or video generation requests were submitted during this reset audit. Existing experiments remain intact on branch `natural-omni-v2v-codex`.

## What the task actually requires

Produce a natural-looking rendering of an already solved abstract sequence. Preserve object identity, count, source-relative footprint, center trajectory, event order, collection contact and terminal state. The video model is not being asked to choose a cleaning route or solve the task again. Realism and task preservation are separate acceptance criteria.

Latest geometry instruction supersedes the older one-tile instruction: match the original circle, about 0.35 tile wide. A visually attractive one-tile cleaner is no longer a valid size reference for this requirement.

## 1. Original ground truth — verified

- Original: 1024×1024, 16 fps, 96 frames, 6 seconds. Original SHA-256: `3ac38d65e982b4828a69f857f6b2260724f6b979eaa72e7bf06404c27a5505d0`.
- Upload: scene resized without cropping into the central 720×720 region of a 1280×720 frame, x=280 through 999, with black side bars. Padded SHA-256: `71ef18258eaa44165781c13ca5535115b1610ae688a83729ec7e3e032b9dacb2`.
- Both decode fully. Latest request A and B contain the identical padded video bytes.
- Source circle opening color-mask bounding box is 36×36 pixels, approximately 0.35 tile or 25.3 pixels at the uploaded scene scale. Antialiasing, source compression and mask definitions affect precise boundaries.
- One-based (column,row): robot starts (1,2), peach (2,3), lavender (2,9), coral (7,10), destination (4,5).
- Route: right to (2,2), down to (2,9), right to (7,9), down to (7,10), left to (4,10), up to (4,5).
- Hold until 0.875s; pickups at 1.25s, 2.375s and 3.5s; reach destination at 5s; hold until 6s.
- Existing extracted source-state JSON is available for every source frame. It is an evaluation record; it was not sent as a separate model-control input.

Offline verification record: `outputs/natural-omni-reset-audit/audit.json`.

## 2. Natural first-frame editing — not solved

The Google image editor generates a new image from input images and instructions. We do not enforce object masks or exact sizes through our current image request. Whole-scene appearance can improve while geometry changes.

The user approved the v4 home image under the then-current one-tile size request. Later, the user explicitly requested the original smaller circle size. These are different geometric requirements, not interchangeable approvals.

The latest paired test used v5 image attempt 01, approximately 0.48 tile wide. Its prior size rejection was recorded, but it was still admitted as an experimental appearance reference. That makes the latest comparison a test with a known input conflict. I should not use that reference as evidence of a correctly constructed natural starting state. Textual source-precedence instructions do not remove the visual discrepancy.

A valid future reference must pass object count, source centers, footprint and empty-state checks before video generation. If none passes, record no valid reference. Do not silently substitute an abstract frame or a rejected candidate for the requested natural-reference arm.

## 3. What actually reaches Omni

```text
A: abstract MP4 + natural PNG + text
   [# Sources <VIDEO_0>@Video1]
   [# References <IMAGE_REF_0>@Image1]

B: abstract MP4 + text
   [# Sources <VIDEO_0>@Video1]

model: gemini-omni-1.1-flash
video_config.task: edit
seed: 202
response: 720p video, inline
store: false; background: false
```

The image is an appearance reference in our actual requests, not a declared literal first frame. Google documents distinct first-frame and reference roles, and recommends short targeted editing prompts. Our latest text inputs contain about 663 words for A and 600 for B. Documentation: [Google Omni guide](https://ai.google.dev/gemini-api/docs/omni#gemini-omni-flash-prompt-guide).

The request supplies no per-frame position tensor, object mask video, optical flow, depth control, or motion-strength parameter. The source video is an editing input. Describing it as motion control is an intention, not a verified claim of exact trajectory enforcement. I should have made that distinction more clearly.

The earlier O-17 role experiment did try a combined VIDEO_0 + FIRST_FRAME declaration. It returned outputs, but did not establish an exact starting-frame lock or a preservation fix. That single experiment does not validate the combination for robot collection. See `docs/natural-omni-vipe-revision.md` and `docs/natural-omni-role-probe-results.json`.

## 4. Why the historical comparisons do not settle this

The historical VACE runner explicitly calls `vace_video=control_video`, `vace_reference_image=reference_image`, and `vace_scale=args.vace_scale`. Verified locally at `/Users/kuntalkokate/svcl-projects/vbvr-natural-frontier/scripts/themes/run_vace_a14b_batch.py:276`. That is a different exposed conditioning interface from the Omni request above. Reusing a similar prompt does not recreate it. The previous VACE output also had fidelity errors; better photographic quality alone does not certify motion correctness.

VIPE edits a task image, optionally filters variants for quality and faithfulness, then generates and evaluates a solution attempt. It is not a demonstration that an edited image and an existing ground-truth trajectory will yield exact framewise transfer. We should adopt its candidate filtering without treating selected examples as a guarantee. Primary source: [Visual prompt engineering for video models](https://arxiv.org/html/2607.25537v1#S2).

## 5. Supported findings versus hypotheses

Verified failures: starting positions change, robot size changes, objects duplicate or move before collection, source paths and final holds are missed. Files and submitted source hashes are correct. No evidence here that omitting the video accidentally caused the failures.

Experiment-design problems: too many scene transformations at once; conflicting reference geometry; ambiguous language about first-frame and motion enforcement; repeated prompt/seed changes without a simple preservation baseline. Final output checks used 16 sample frames, sufficient to reject obvious errors but insufficient to certify a successful complete sequence.

Unproven explanations: detailed narration may encourage the model to recreate a scene rather than narrowly edit it; ordinary vacuum imagery may bias size and behavior. We should test these explanations, not report them as the established internal cause.

The source travels 22 tile widths in 4.125 moving seconds, approximately 5.33 tiles/s. For illustration only, mapping a tile to 60 cm implies 3.2 m/s. Physical scene scale and abstract timing can conflict. This does not authorize retiming or resizing the benchmark; preserve the source while treating realistic vacuum dynamics as a potential competing cue. Exact disappearance also needs an operational interpretation: a paper may become occluded before its state changes, but must not reappear after the robot passes.

## 6. Rebuild one question at a time

These are proposed tests, not newly executed generations. Use Google models only. Keep the original source pinned and preserve failed outputs.

| Stage | Single question | Concrete input/edit | Gate before proceeding |
|---|---|---|---|
| 0 — source contract | What must remain invariant? | Existing source states, route, object footprints and clock | Completed by this audit; geometry target fixed at original circle size |
| 1 — minimal edit | Can this API path preserve the task under a trivial visual edit? | Original abstract video; recolor only the moving circle blue; short prompt | Same first center, diameter, trajectory, reward events, background and hold at source timestamps |
| 2 — one natural object | Does circle-to-robot replacement itself cause drift? | Edit only the circle into a complete cleaner of the same footprint; grid and diamonds remain diagnostic context | Correct image footprint first; then correct trajectory with just this object replacement |
| 3 — paper interaction | Does replacing diamonds introduce collection errors? | Add only three paper substitutions, preserving source centers and disappearance state | No extra paper, no displacement before contact, correct source event order and absence after passage |
| 4 — complete natural scene | Does adding home appearance break a previously correct task? | Add tile materials and coherent lighting; furniture only outside the task region; accepted natural scene reference | Starting image and every video state pass; natural appearance judged separately |
| 5 — requested A/B comparison | Does the valid natural reference help? | Same source, same shared edit instruction, same seed; with versus without the accepted reference | Compare geometry, events and realism; one pair is exploratory, not a statistical winner |

At each stage, a failure stops progression to more elaborate scenes. No rejected first frame is promoted merely to keep generation moving. First-frame-role behavior is a separate capability test; do not claim changing the role tag alone solves trajectory preservation.

Minimal stage-1 prompt, prepared but not submitted:

> Change only the moving orange circle to solid blue. Keep its size, position and motion identical at every moment. Keep the grid, colored tiles, all three diamonds, their disappearance times, camera and video duration unchanged.

For an output at 24 fps and a source at 16 fps, compare states on presentation timestamps, not equal frame numbers. Report center error and diameter ratio over time, remaining object count, fixed paper-center displacement before occlusion, pickup order/time, floor geometry changes and final-hold drift. Use source-video presentation states rather than silently smoothing source motion. Check silhouette extent separately from shadows. Simple source-color masks cannot certify a natural robot, so any tracker needs manual validation. Acceptance tolerances must be declared before interpreting a result, with reference to source compression and sampling; do not loosen them after seeing failures.

The immediate next test is the minimal recoloring diagnostic. We have not yet established that more elaborate whole-scene prompting preserves the simplest invariant, so no new complete house video was generated in this reset.
