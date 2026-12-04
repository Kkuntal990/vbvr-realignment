# VBVR motion authority and explicit natural-object correspondence

**Latest direction:** correspondence is now primarily a planning artifact. The generator's
default input is one photograph plus a self-contained prompt in natural-object terms.
See the [first-frame planned experiment](omni-vbvr-first-frame-planned-2026-09-29.md).
The reference/edit recipes below remain optional comparisons, not required dependencies.

2026-09-29. This records the user's revised direction and concrete prompts for the next
comparison. These are prepared prompts, not new generation results. No API requests were
submitted for this revision. The existing runner in the sibling worktree is unchanged.

## Source of truth

Use the original abstract VBVR video, task metadata and latent state, where available, for
identities, initial relationships, motion and task-defining events. Blender theme descriptions
may inform the setting. Do not infer contacts or timing from Blender video and do not attach
Blender video to the generator. New photographic first frames should be edited from the
abstract first frame using the same correspondence record as the video prompt.

An abstract clip is still an abstraction. Record artificial holds, instantaneous changes or
missing mechanisms explicitly. Permit the smallest physically plausible adaptation that
preserves the task. Colors and exact trajectories may change when they do not encode the rule;
object correspondence, causal relationships and the required outcome remain fixed.

The current pilot does not establish that abstract conditioning outperforms Blender on average.
This is the selected next approach, supported by the user's experience, and needs a controlled
test of the revised correspondence prompts.

## Concrete omission in the previous prompts

The previous `physics_pilot.py::compile_prompt` includes `spec['mapping']` only in the
appearance paragraph for editing. Reference-video generation never includes it. Compact edit
mode also drops that paragraph, losing the mapping. The saved O-15 reference prompt confirms
that it describes the natural ball and its motion without explicitly binding the black disk
and diagram boundaries to the ball and cushions.

This could contribute to ambiguity, but it does not prove the cause of duplication. Keep the
old results intact. All future prompt variants must retain the identical correspondence block;
vary causal elaboration separately. These drafts correct the prompt content, not the old runner.

## Construct the prompt from a correspondence record

1. Inspect the entire original clip. Assign a stable ID to every task object, target, support
   and contact boundary. Separate physical entities from arrows, labels and question icons.
2. Give each physical entity a natural counterpart. Identify the source by initial position,
   shape, distinguishing appearance and role; identify its natural counterpart by its visible
   initial position, material and role. IDs are internal references, not labels to render.
3. Carry the mapping through occlusion, crossings and transformations. Do not reassign IDs by
   sorting objects left-to-right each frame. If the task splits, joins or creates objects,
   record that lifecycle instead of imposing a universal constant-count rule.
4. Map the coordinate frame: source boundaries to natural surfaces, source row order to the
   natural row axis, and source direction to direction on the supporting surface. A change in
   viewpoint changes projected motion; do not copy screen-pixel displacement into an oblique
   photograph. Keep the first trial's view close to the source when that makes mapping easier.
5. Write each event as actor -> action/contact -> recipient -> state change. Include what
   remains stationary and the final state. Store source timestamps as evidence; do not invent
   precise timestamps or require exact speed when natural timing is allowed.
6. Check the photographic frame against the record before animation: count, ordering,
   visibility, support, reachable contacts and unreachable gaps. An incompatible layout needs
   a new first frame; contradictory text cannot reliably repair it during animation.
7. Compile media roles, correspondence, ordered action, physical adaptations, photographic
   appearance and camera into the final prompt. Expand text to resolve actual ambiguity;
   do not use word count as a quality target. Keep generation prompts containing outcomes
   separate from benchmark evaluation questions.

For many-object scenes, a private annotated contact sheet can help a reviewer verify the map.
Keep those labels out of the photograph supplied as the first frame. An annotated model
reference would be a separate experiment, because labels can leak into the generated footage.

## Two routes, both with abstract motion input

| Route | Media roles | Purpose |
|---|---|---|
| First-frame generation | Image1 = photographic first frame; Video1 = short abstract reference | Test whether explicit mapping makes the reference's events useful for natural animation |
| Source-video editing | Video1 = original abstract source; Image1 = photographic appearance reference | Test direct abstract-to-natural replacement while retaining source object relationships |

Omni documents video references primarily for subject likeness, with a three-second limit;
they are not a guaranteed motion-control interface. Uploaded edit sources can be up to ten
seconds. Prefer the original-duration abstract source for the editing arm. In the reference
arm, if a full sequence must be compressed, record the time factor and explicitly distinguish
event order from natural speed. Never truncate away required events. If a long task exceeds
the edit limit, record a deliberate temporal adaptation before submission; do not silently
drop the ending. [Official input roles and limits](https://ai.google.dev/gemini-api/docs/omni)

The prefixes below assume exactly one image, Image1, and one video, Video1, attached with the
stated roles. Do not concatenate them with another client's conflicting role declaration.
Use one shared body per scene in both routes so the correspondence and events stay constant.

Generation prefix:

```text
[# Sources <FIRST_FRAME>@Image1] [# References <VIDEO_REF_0>@Video1]
Animate Image1 as the photographic first frame. Video1 is an abstract reference for the
mapped objects and ordered events. Its objects represent the same entities already visible
in Image1. Use the source-to-natural correspondence below throughout the shot. The reference
contains the complete event sequence at compressed speed; use natural physical timing.
```

Editing prefix:

```text
[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1]
Transform the abstract source Video1 into photographic footage using Image1 for the natural
objects, setting and viewpoint. The photograph depicts counterparts of the source entities.
Replace each source entity with its mapped counterpart and carry its role through the action.
Image1 is an appearance reference. Preserve the source event order with the physical
adaptations described below.
```

## O-15/00000: ball and cushion mapping

Source: `outputs/bench500/vbvr-bench/In-Domain_50/O-15_ball_bounces_given_time_data-generator/00000/ground_truth.mp4`.
Candidate photograph: `outputs/omni-photoreal/physics-plate-probe-20260928/assets/first-clean.png`.
This is the previously tested cleaned plate, reused to isolate prompt changes; it is not a
new abstract-first image edit. The source is five seconds. The existing short reference has
a time factor of 0.58. Contact order comes from the prior source inspection, not Blender.

| Stable role | Abstract source | Photographic counterpart |
|---|---|---|
| ball_1 | Single black disk, initially in the lower-left interior | Single black billiard ball in the left half of the green cloth |
| surface | Interior of the bounding square | Green cloth playing surface |
| boundary_bottom | Bottom side of the square | Near cushion, closest to the camera |
| boundary_top | Top side of the square | Far cushion, opposite the camera |
| boundary_left / boundary_right | Left / right square sides | Left / right cushions, viewed from the near end |
| annotation | Orange velocity arrow | Omitted; not a moving object |

Shared video prompt body:

```text
Correspondence: the single black disk in Video1 is the single black billiard ball visible
in Image1. The diagram's square interior becomes the green cloth. Its bottom, top, left and
right boundaries become the near, far, left and right solid cushions respectively. Near
means the cushion closest to the camera. All motion takes place on that same cloth plane.
The orange arrow indicates initial motion and is absent from the footage. Exactly one ball
exists for the entire shot. The source disk and photographed ball are the same entity.

The ball is already rolling from a strike before recording starts, initially toward the near
cushion and to the right. Follow these five contacts in order: near, far, near, right, far.
The near-right pair are two successive contacts, not one merged corner collision. The ball
rolls straight between contacts. At each contact it rebounds away from the contacted cushion
and loses a little speed. It stays supported by the cloth with a consistent contact shadow.
Preserve the contact sequence while allowing natural timing and small path differences.
After the fifth rebound it continues rolling; the abstract clip's terminal hold is not a
request for an instantaneous stop. End while the ball is still moving.

Match the photograph's pocketless green table, wooden frame and softly lit billiard room.
Show a solid sphere, fine cloth texture, restrained highlights and stable shadows in real
camera footage. Keep all four cushions and the entire playing surface visible in one
continuous fixed-camera shot. The room stays still. No extra ball, table pockets, trajectory
graphics, hands entering, cuts or camera motion.
```

## O-24/00000: ordered domino correspondence

Source: `outputs/bench500/vbvr-bench/In-Domain_50/O-24_domino_chain_gap_analysis_data-generator/00000/ground_truth.mp4`.
Candidate photograph: `outputs/omni-photoreal/physics-pilot-20260928/O-24-00000/inputs/first.png`.
This is the previously inspected eight-domino plate, reused as a prompt control. Original
source timing is about 6.58 seconds in the prepared clip; its short reference has a recorded
time factor of approximately 0.4405. The photograph's empty gap must be checked against the
domino falling reach before treating it as a physically valid starting state.

| Stable role | Abstract source | Photographic counterpart |
|---|---|---|
| D1 | Leftmost numbered blue bar | Upper-left domino at the start of the diagonal row |
| D2 | Second blue bar | Second domino, immediately after D1 and before the wide gap |
| D3 | Third blue bar | First domino beyond the wide gap |
| D4 | Fourth blue bar | Second domino beyond the gap |
| D5 | Fifth blue bar | Third domino beyond the gap |
| D6 | Sixth blue bar | Fourth domino beyond the gap |
| D7 | Seventh blue bar | Fifth domino beyond the gap |
| D8 | Eighth blue bar | Sixth domino beyond the gap, at the lower-right end |
| annotations | Arrow, question text, yellow question icon | Omitted; not physical objects |

Shared video prompt body:

```text
Correspondence: the eight blue bars in Video1, numbered from left to right, become the eight
ivory dominoes in Image1, ordered along the diagonal row from upper left to lower right.
The first two dominoes are D1 and D2. The six dominoes beyond the wide gap are D3 through D8
in sequence. These names identify existing objects; do not print the names on the scene.
Each source bar and its photographic counterpart are one entity. Preserve exactly eight
dominoes and preserve their order. Source movement to the right maps to movement along the
row toward its lower-right end. Remove the source arrow and question graphics.

D1 starts tipping toward D2 from an initial nudge immediately before recording. It rotates
about its bottom edge under gravity, contacts D2, and only then starts D2 falling in the
same direction. D2's falling reach ends in the empty gap before D3. It lands without touching
D3. D3 through D8 remain upright and motionless throughout. After impact the first two pieces
settle naturally against the tabletop and each other. The final state has exactly two fallen
pieces and six upright pieces. Retain the source's contact order and stopped-chain outcome;
allow natural timing. No jump or slide bridges the gap.

Use the photograph's ivory pieces with recessed dark pips, warm wooden table and softly lit
reading-room setting. Show solid thickness, supported bases, natural wood grain and stable
contact shadows. Keep all eight pieces and the wide gap visible in one fixed continuous shot.
No new pieces, identity swaps, added hand, camera movement or scene cuts.
```

## First-frame prompt construction

The first-frame editor should receive the original abstract first frame, a proposed natural
theme, and the same correspondence record. The reusable instruction is:

```text
Convert this abstract first frame into a photograph of [natural setting]. Replace each
physical entity according to [explicit correspondence]. Preserve [initial count, order,
relative placement, contact boundaries, support and gaps]. Render [materials and natural
lighting] while keeping the task objects clearly visible. Use [camera view with an explicit
source-to-scene orientation]. Omit [enumerated diagram annotations]. Depict only the initial
state; no future positions, repeated moving objects or drawn trajectories. The resulting
layout must permit [required contacts] and prevent [unreachable contacts].
```

Fill the placeholders from source evidence. Validate the returned photograph and update its
descriptors in the correspondence record; do not assert that a requested object is present
without inspecting it. For the first controlled comparison, reuse the two existing plates
above. Test fresh abstract-derived plates as a separate input change.

## Next comparison and acceptance

Within each input route, compare mapping plus concise events against the same mapping plus
expanded causal events. Hold the photograph, source, model, output configuration and draw
budget fixed. The mapping is mandatory in both prompt lengths. The earlier omitted-mapping
results are historical context, not a matched control for any new plate or model settings.

Inspect correspondence and persistence, event order/outcome, physically feasible contacts and
photographic quality separately. Check actual contact windows rather than only endpoints.
Permit nonsemantic color, timing and path changes. Score wrong identities, spontaneous extra
objects, unsupported turns and incorrect task outcomes explicitly. Use a focused correction
turn only after identifying a specific failure in a returned video.

Do not claim these prompts fix quality before generating and reviewing them. The immediate
deliverable is an auditable mapping and four concrete prompt combinations, with Blender motion
removed from the proposed inputs.
