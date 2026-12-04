# Omni natural-transfer pilot: both routes tested, no accepted final clips yet

2026-09-28. Nineteen video requests completed: **nine returned videos and ten API errors**
(nine HTTP 503 capacity errors, one HTTP 404). All nine returned videos were visually screened;
**none meets the combined task, physics and photographic-quality requirement**. This is a small,
uneven pilot, not a statistically meaningful ranking of methods. No VIPE-quality claim is made.

The practical finding is that longer prompts did not resolve the observed errors. Clean
photographic input and short editing instructions each showed useful behavior in individual
draws, but neither supplied a complete solution. These observations justify a controlled next
experiment, not a declaration of a winning recipe.

## What was actually tried

- Photographic first frame plus detailed motion prompt.
- The same route with either a Blender or abstract VBVR video reference, separately.
- Detailed editing of Blender and abstract VBVR source videos.
- Compact prompt controls and a 47-word Blender-edit instruction.
- Focused previous-interaction correction turns.
- Identical compact I2V prompts with the original first frame versus a newly edited frame with
  chalk arrows removed.
- A separately labeled `gemini-omni-flash-preview` availability probe after Omni 1.1 capacity
  failures. Its results are not pooled as though they came from Omni 1.1.

Two source tasks were selected: O-15/00000, one billiard ball with five cushion contacts; and
O-24/00000, eight dominoes whose chain must stop after the second piece. Existing photographic
plates were inspected and reused for the main comparison. Detailed prompts were 323–452 words.
The source video's final freeze was explicitly relaxed for the billiard ball. Object roles,
causal contacts and task outcomes remained mandatory.

The prompt-design rationale, primary literature and reusable extraction instruction are in
[the research note](omni-physics-prompt-research-2026-09-28.md).

## Returned videos and screening decisions

Paths below are relative to this report. Each attempt also contains its exact prompt, sanitized
request, response metadata, result record and timestamped contact sheet.

| Model / scene / input | Visible result | Decision |
|---|---|---|
| Omni 1.1 · O-15 · photo + detailed prompt | One ball splits into two near 1.0 s; two persist to the end. | [Reject: count](../outputs/omni-photoreal/physics-pilot-20260928/O-15-00000/i2v-detailed-01/omni.mp4) |
| Omni 1.1 · O-15 · photo + abstract reference + detailed prompt | Second ball appears by about 0.8 s; a ball later changes appearance. | [Reject: count](../outputs/omni-photoreal/physics-pilot-20260928/O-15-00000/i2v-ref-vbvr-detailed-01/omni.mp4) |
| Omni 1.1 · O-15 · Blender edit, detailed | Adds pool-table pockets and a second ball, visible by 3.9 s. | [Reject: count and geometry](../outputs/omni-photoreal/physics-pilot-20260928/O-15-00000/edit-blender-detailed-01/omni.mp4) |
| Omni 1.1 · O-15 · abstract edit, detailed | Two balls by about 2.8 s; adds pockets and retains gray side bars. | [Reject: count and staging](../outputs/omni-photoreal/physics-pilot-20260928/O-15-00000/edit-vbvr-detailed-01/omni.mp4) |
| Omni 1.1 · O-15 · Blender edit, 47 words | Retains one ball and source-like motion, but the scene still visibly resembles the Blender render; the ending still holds near the far rail. | [Reject: photographic target not met](../outputs/omni-photoreal/physics-pilot-20260928/O-15-00000/edit-blender-minimal-01/omni.mp4) |
| Omni 1.1 · O-15 · original photo + compact prompt, plate comparison | Two balls by 0.25 s. | [Reject: count](../outputs/omni-photoreal/physics-plate-probe-20260928/O-15-original-plate/i2v-compact-01/omni.mp4) |
| Omni 1.1 · O-15 · cleaned photo + same compact prompt | Retains one ball in the inspected sequence, but does not perform the required near → far → near → right → far sequence. | [Reject: event sequence](../outputs/omni-photoreal/physics-plate-probe-20260928/O-15-clean-plate/i2v-compact-01/omni.mp4) |
| Omni preview · O-24 · photo + compact prompt | Three dominoes end flat and five upright; the third should remain untouched beyond the gap. | [Reject: outcome](../outputs/omni-photoreal/physics-preview-probe-20260928/O-24-00000/i2v-compact-01/omni.mp4) |
| Omni preview · O-24 · focused correction of that clip | Still three fallen and five upright. | [Reject: correction ineffective](../outputs/omni-photoreal/physics-preview-probe-20260928/O-24-00000/i2v-compact-01-turn/omni.mp4) |

The [full machine-readable ledger](../outputs/omni-photoreal/physics-pilot-20260928/campaign-summary.json)
includes every failure and returned result. Of nine returned videos, five were rejected for
object-count violations, two for the domino outcome, one for event sequence, and one for
insufficient photographic appearance. These are rejection categories, not independent accuracy
metrics or calibrated realism scores.

## What the cleaner first frame tells us

The original plate contains chalk trajectory arrows. A targeted built-in `image_gen` edit
removed them while retaining the ball, continuous cushions and room. The [saved first frame](../outputs/omni-photoreal/physics-plate-probe-20260928/assets/first-clean.png)
and [exact image-edit prompt](../outputs/omni-photoreal/physics-plate-probe-20260928/assets/image-edit-prompt.txt)
are preserved with provenance.

With identical compact video prompts, the original plate produced two balls and the cleaned
plate produced one. This is **one draw per condition**, without seed control, on different API
keys. The image editor also changed image resolution and may have altered fine details. Thus
the observation does not prove that chalk removal caused the improvement. It is a concrete
hypothesis worth replicating. It also shows why count success must be separated from motion
success: the cleaner clip still fails the task sequence.

A simple diagnostic tracker recovered a single dark candidate in 129/144 frames of the cleaner
clip and missed 15 frames. Its manual planar calibration and raw tracks are in
`diagnostic-track.json` alongside the clip. This is exploratory evidence, not a validated
physics or object-count evaluator.

## Previous turns and service behavior

The new Omni 1.1 billiard correction request returned HTTP 503, so its effectiveness is
unmeasured. The preview domino correction returned a new video but did not fix the outcome.
Separately, an already-running G-5 campaign was left untouched: its inspected sample
`family-G-5-d1/G-5/00000` had an added yellow object after a correction turn. That older example
is contextual evidence only and is excluded from the 19-request totals here.

No uncertain submission was automatically repeated. Each submitted trial has its own directory.
The API errors mean several intended cells have no visual result; those errors cannot be
interpreted as evidence about prompt quality or model physics. No requests from this new pilot
remain pending at completion.

## Decision for the next experiment

Do not scale these recipes to the full dataset yet. The next meaningful comparison is:

1. Replicate the cleaned first-frame condition across at least four draws and several billiard
   items, with a concise event description and a detailed causal version at equal call budget.
2. Check source-contact geometry before generation, and inspect every resulting contact window.
   Keep object count, event correctness and photographic quality as separate recorded outcomes.
3. Where text cannot preserve events, test a photographic motion guide that already carries
   physically valid contacts, followed by a short Omni appearance edit. The minimal-edit draw
   suggests preservation can improve when the editor is given less to reinterpret, but this
   combined photographic-guide hypothesis was not tested in this new pilot.
4. Repeat a successful route on a different mechanism and setting before generalizing. A
   two-interior pilot does not establish broad theme coverage or VIPE parity.

Do not replace a failed natural clip with its Blender source or silently relax an incorrect
answer into a pass. The evidence supports retaining the detailed specification as an audit
record while making the text sent to Omni task- and mode-specific.

## Implementation and validation

New files in `../vbvr-natural-omni-photoreal`:

- `src/think_gen/omni_photoreal/physics_pilot.py`: input preparation, five input arms, compact and
  detailed prompts, same-project conversational repair, model provenance, immutable attempts.
- `configs/omni-physics-pilot-20260928.json`: source-grounded billiard and domino specifications.
- `configs/omni-physics-clean-plate-20260928.json`: matched-prompt plate comparison.
- `tests/test_omni_physics_pilot.py`: request routing, full-sequence reference construction,
  unknown-outcome preservation, response-recovery metadata and explicit model selection.

**Validation:** 42 relevant tests passed; Ruff passed on the new runner and tests. Existing
worktree edits, prior outputs and the running G-5 campaign were preserved. New image generation
used the built-in image tool; video requests used the existing Gemini Interactions client.
