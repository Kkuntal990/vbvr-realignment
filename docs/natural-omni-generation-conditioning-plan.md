# Generation from a natural starting frame with motion references

Status: proposed after the reset discussion; no new generation requests submitted. Worktree: `natural-omni-v2v-codex`. Google API only.

## The distinct experiment

Previous requests use the abstract clip as the source to edit (`VIDEO_0`), a natural image as an appearance reference (`IMAGE_REF_0`), and `video_config.task=edit`.

The proposed request makes the natural image the starting frame (`FIRST_FRAME`) and the abstract clip a video reference (`VIDEO_REF_0`). It asks for a newly generated natural shot. Omit the forced edit task; initially let the model infer the task from explicit roles and generation language. Do not route this through the existing `client.video_request` unchanged, because that helper inserts editing roles and forces edit mode.

Candidate role declaration, not yet validated for this combined use:

```text
[# Sources <FIRST_FRAME>@Image1]
[# References <VIDEO_REF_0>@Video1]
```

The relevant roles and generation task options are documented individually. Google describes video references primarily for character/object likeness and limits each reference clip to three seconds. Exact geometric motion transfer with a first frame and an abstract reference is not an established capability. The guide supports first/last-frame interpolation; it does not document arbitrary timestamp-locked intermediate keyframes. [Google Omni guide](https://ai.google.dev/gemini-api/docs/omni#using-tags-in-prompts-to-set-image-and-video-roles), [limitations](https://ai.google.dev/gemini-api/docs/omni#limitations).

The historical O-17 FIRST_FRAME probe is not this experiment: it retained VIDEO_0 source editing and forced edit mode. No previous successful request in this thread has established the proposed FIRST_FRAME + VIDEO_REF_0 behavior.

## Input agreement before submission

Use a natural frame only after object counts, starting centers and footprints match the source. The latest requirement is source-circle diameter, approximately 0.35 tile. Neither the old one-tile approved reference nor the 0.48-tile candidate satisfies that exact target. Do not silently reuse either as a valid source-sized first frame. Pixel-perfect photographic equality is not assumed; define tolerances and measure the visible body separately from its shadow.

The first diagnostic should cover only the first three seconds of the source, in original temporal order and speed. It is a partial-task experiment, not a complete six-second transfer. Do not label a six-second uploaded video as a compliant three-second reference, compress its timeline without disclosure, or imply several shorter references guarantee whole-trajectory reasoning. Output duration is requested in prose and must be verified; this plan does not assume an undocumented duration field.

In this interval the robot starts on the green tile, moves right then down through peach and lavender, and begins moving right along row 9; coral remains. The natural reference must depict the initial state, not the already-collected state.

## Controlled generation comparison

G0: valid natural starting frame plus an explicit generation prompt describing this three-second motion.

G1: the identical starting frame, seed, settings and common action prompt, plus the one three-second abstract video reference and an instruction assigning it motion guidance.

This asks whether the added abstract reference improves generated motion. It is different from the previous natural-image-plus-edit-video versus video-only-edit comparison. One pair is a capability probe, not a statistical estimate.

Common generation wording (to finalize against the accepted frame):

> Generate a three-second continuous overhead shot beginning with Image1. Keep its complete small vacuum, three paper balls, tile grid, camera and lighting consistent. The robot waits on the green starting tile until 0.875s, moves right one tile, then straight down column 2, passing over peach at 1.25s and lavender at 2.375s, before beginning to move right along row 9. Each paper stays fixed until the robot physically passes over it, then disappears beneath the body and remains absent. Coral remains untouched during this segment. Keep the robot's body size constant. No scene cuts or camera motion.

Motion-reference addition for G1:

> Use Video1 only to guide the robot's positions, straight path segments, turns and timing. Its moving circle corresponds to Image1's robot and its diamonds to Image1's paper balls. Generate the photographed scene beginning from Image1; the abstract colors and shapes must not appear in the output.

These instructions describe intended behavior. They are not proof of an enforced first-frame lock, body-size lock or trajectory constraint.

## Other frames

A natural final frame can define the desired terminal scene via FIRST_FRAME + LAST_FRAME interpolation. Both endpoints must depict the same room, camera, grid, object sizes and identities with only task-state changes. Endpoint conditioning alone does not establish the intermediate route or collection timing.

Selected intermediate images may be tested as explicitly labeled state references. They must not be called hard keyframes: the documented interface does not expose a guaranteed timestamp-to-image constraint for arbitrary intermediate states. Adding abstract stills can also compete with the natural visual representation. Start with one first frame and one short reference; introduce other frames only to test a specific unresolved failure.

## Evaluation

Check whether the output actually begins in the supplied natural state, then compare the complete output trajectory to the source presentation clock. Report body footprint, object count and centers, stationary-paper behavior before contact, pickup timing/order, absence after passage, and static-scene preservation. Generation may alter total duration even if the prompt requests three seconds; record that mismatch rather than silently retiming the output.

No generation was performed while preparing this proposal. No new reference has been accepted.
