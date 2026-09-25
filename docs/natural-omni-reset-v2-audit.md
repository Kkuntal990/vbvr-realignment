# Robot collection: review from the source after v7

Generation is paused for this review. No new image or video requests were submitted. Existing artifacts remain unchanged on natural-omni-v2v-codex. The objective is a natural rendering of the existing VBVR solution: preserve identity, counts, dimensions, locations, path, pickup contact, event order and final state. Google API only remains the constraint.

The first unresolved requirement is preservation of the supplied initial state. Both latest outputs already fail at time zero. More detailed pickup or endpoint instructions cannot establish a starting-frame contract that has not yet been demonstrated.

## What was actually done

| Stage | Actual operation | Finding |
| --- | --- | --- |
| Source | 1024-square, 16 fps, 96 frames, six seconds; pinned source metadata/states | Source positions and pickup order are known. |
| Video preparation | Resize into the central 720-square of 1280 x 720; black side padding; take the first three seconds at original speed | Media is intact; the latest test excludes the third pickup and final dock. |
| Natural image | Latest repair sends an existing natural home frame plus a tile-footprint diagram to gemini-3-pro-image | Not a fresh abstract-to-natural edit. Approximate count/center/footprint checks passed, not exact certification. |
| G0 generation | Natural image tagged FIRST_FRAME, 189-word action prompt, auto task, flat input list | Output enlarges/shifts the robot and adds a paper from the opening. |
| G1 original request | Same image plus three-second abstract VIDEO_REF_0, 236-word prompt, auto task | Repeated 404s and one high-demand response; no video. |
| G1 successful retry | Same media/text/seed, SDK user_input envelope, explicit reference_to_video | Video returned but duplicates the robot, changes layout, and fails pickups. This is a different task configuration from G0. |
| Review | Hash checks, full media decoding, 13 timestamped visual samples per completed output, 27 local implementation tests | Sufficient to reject obvious failures. Neither tests nor successful HTTP/media handling certify task correctness. |

Source event audit: start (column 1,row 2); peach (2,3), lavender (2,9), coral (7,10); destination (4,5). First absent source frames are 20, 38 and 56: 1.25 s, 2.375 s and 3.5 s. At the last frame of the three-second reference (2.9375 s), only coral remains and the robot is around (5,9). The complete source reaches the destination at 5 s and holds to 6 s. Row/column metadata uses a different convention from our one-based prose; conversions were checked against source states.

The robot's approximately 0.35-tile target follows the latest request to match the original circle, superseding the earlier one-tile preference. At the actual video-input scale it is only about 25–27 pixels wide. The paper silhouettes are approximately as large or slightly larger. This makes object recognition and plausible suction worth examining, but it is not evidence of the internal cause of the model's errors and does not authorize changing benchmark geometry or timing.

## Where the reasoning went wrong

1. We never established an isolated first-frame preservation baseline. G0 mixed initial-state preservation with a full movement/pickup description. After it failed at the opening, later runs still attempted the combined task.
2. We treated the abstract video as intended motion guidance without an established mechanism that enforces its trajectories. Source-state JSON was used for analysis/evaluation, not a separate control input. No trajectory tensor, flow, mask video or control-strength parameter was supplied.
3. A successful reference-generation request was useful transport evidence but did not restore the planned controlled comparison. The explicit task and envelope changed alongside adding the abstract reference relative to G0. There is no supported conclusion that the reference improved motion.
4. The prior reset's staged checks were never demonstrated before this generation comparison. Rewriting a plan did not resolve those unknowns. More seed searches and service retries cannot answer them.
5. The current prompt is already much shorter than earlier 600-word descriptions. Shortening again may be a diagnostic, but prompt length is not an established root cause. Added column numbers suggest coordinate wording deserves testing, not a claim that it caused the artifact.
6. We need to review the actual resized input, not only the attractive 2048-square image. A small flat circular robot can lose recognizability after reduction. Geometric validity and recognizable natural appearance are separate gates.

## Google, VACE and VIPE do not provide the same evidence

Google documents FIRST_FRAME for starting images, video references primarily for likeness, and task overrides that impose additional constraints. It does not establish exact motion transfer for this particular combined use. The latest output demonstrates that FIRST_FRAME was not behaviorally preserved in our successful reference-mode request. The 404 cause remains unknown: the SDK-envelope change alone also failed. [Google Omni guide](https://ai.google.dev/gemini-api/docs/omni#using-tags-in-prompts-to-set-image-and-video-roles), [task parameter](https://ai.google.dev/gemini-api/docs/omni#tasks-parameter).

The local historical Wan2.2 VACE runner passes vace_video, vace_reference_image and vace_scale together at scripts/themes/run_vace_a14b_batch.py:276 in the vbvr-natural-frontier worktree. Copying its prose into Omni does not reproduce that conditioning interface. Historical photographic quality is useful reference evidence; its known fidelity errors preclude treating it as exact ground truth transfer.

VIPE edits a task image, optionally filters candidates, then generates and evaluates a solution attempt. It does not demonstrate exact replay of an already known abstract ground-truth video. Its strict RushHour parser also rejected widespread motion-axis deviations, illustrating why visual quality is not sufficient. [VIPE method](https://arxiv.org/html/2607.25537v1#S2), [evaluation](https://arxiv.org/html/2607.25537v1#A8.SS4).

## Rebuild the experiment around prerequisites

This is a proposed review sequence, not newly executed generation.

1. Freeze the source contract and inspect source/natural input side by side at the actual submitted resolution. Keep one robot, three papers, source-relative footprints and centers, the same camera/grid and no labels. Preserve geometry as requested; if photographic object recognition is doubtful, repair only appearance detail and recheck geometry.
2. Isolate starting-state preservation: the natural frame alone, an explicit image_to_video request, and a short stationary-shot prompt. Require the correct opening and a stable hold, with no movement, added objects or layout changes. This diagnostic intentionally has no task action; it is not a benchmark solution video. Stop if this fails.
3. After that passes, test one adjacent-tile straight movement with the same setup before adding pickup behavior. Declare the diagnostic timeline explicitly, and do not label it a full benchmark replay.
4. Only then test whether adding the abstract video preserves that baseline and improves source alignment. Pin media, prompt, seed, task and envelope for a comparison. If the API requires a different task to accept the reference, record an experiment with different conditions rather than asserting a clean comparison. No usable combined route is established merely because a file returns.
5. Require one correct pickup, then the two-pickup segment, and finally a supported strategy for the entire six-second source. A three-second reference has not solved the full task. First/last-frame interpolation or intermediate images are hypotheses for later testing; endpoints do not enforce intermediate motion.

Before each next stage, define count/center/footprint/contact/timing tolerances and evaluate by timestamps across the complete output, not matching frame numbers between 16-fps source and 24-fps output. Distinguish temporary occlusion from collection and reject reappearing or displaced paper. No learned tracker has yet been validated to certify the natural scene, so manual review remains necessary. Do not broaden the scene or relax thresholds in response to a failed result.

The immediate unresolved question is whether the Google image-to-video route can preserve this exact natural initial state at all. That question precedes selecting another seed or revising the complete task narration.

Local evidence: outputs/natural-omni-reset-v2/audit.json and opening-audit.jpg; exact v7 requests, response errors, source states and frame reviews remain under outputs/natural-omni-robot-home-v7.
