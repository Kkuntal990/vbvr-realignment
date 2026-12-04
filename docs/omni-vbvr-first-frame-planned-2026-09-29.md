# Photographic first frame plus a planned natural-action prompt

The user selected the WorldReasonBench-style workflow as the primary VBVR transfer recipe:
convert the abstract first frame into a photographic scene with a detailed real setting;
use the abstract task and video to plan the natural action; generate from the photograph and
that prompt. Video/reference frames are optional additional conditioning, not prerequisites.

## What changed

The previous primary experiment attached an abstract video in every request and sent the
generator a long correspondence record. The new primary experiment sends **exactly one image
and one text part, with no video, final frame or previous interaction**. The detailed
correspondence stays in the planning record. The final prompt names the actual photographed
objects and supplies a complete causal action that does not refer to unseen source material.

The local WorldReasonBench implementation in `scripts/worldreasonbench/omni_wrb.py` supplies
the structure: inventory, task, solution, mechanism, camera, timed beats, final state,
invariants and a final prose prompt. Its saved v2 examples describe specific acts, such as
pressing a flashlight switch before the beam appears, rather than asking the generator to
solve an ambiguous instruction itself. This is a useful structure, not evidence that every
WRB example is physical: one saved graphical-placement plan permits floating and scaling,
which must not carry into a photographic physical task.

The new [planner instruction](../configs/omni-vbvr-first-frame-planner.txt) preserves that
structure while requiring source-grounded correspondence, compatible first-frame geometry,
explicitly recorded natural mechanisms, and physically appropriate endings. The detailed
environment is established in the photograph. The generation prompt concentrates on the
visible process and preserves the photograph's appearance. There is no universal optimal
prompt length; these five drafts happen to use 145–178 words.

This is consistent with Google's advice to provide a high-resolution initial image and
specific subject/camera motion for image-to-video generation.
[Omni image-to-video guidance](https://ai.google.dev/gemini-api/docs/omni)

## Five-family comparison

Reuse the five previously generated and inspected photographs to isolate the prompt change.
All were generated directly from abstract first frames, without Blender frames as inputs.

| Family | Natural setting | Required visible process | Duration |
|---|---|---|---:|
| O-15 | Wooden games room, green pocketless table | One ball contacts near, far, near, right, far cushions; still rolling at clip end | 5 s |
| O-24 | Sunlit reading-room game table | First two of eight dominoes fall; gap protects the other six | 4 s |
| G-21 | Vintage wooden display cabinet | One finite shutter lowers, hides three objects, then reveals them unchanged | 4 s |
| O-85 | Motorized wooden plaques on a workshop bench | Two plaques rotate counterclockwise 77 degrees about fixed centers | 4 s |
| O-34 | Desktop plotter on an architect's workbench | Supported pen draws 1→2→3→4→5; ink appears at contact and persists | 7 s |

For each photograph compare a short, naturalized task instruction with the planned prompt.
The baseline is a natural-language translation of the task, not the verbatim abstract prompt
with its incompatible object names. Both variants get the same photograph, duration, model,
720p output and high thinking setting. Two independent draws per variant per family gives
**20 planned video requests**. This is a small diagnostic comparison, not an established
method ranking. No fixed seed or sample equivalence is assumed.

The planned prompts use approximate phases; those are proposed staging, not source-time
measurements. Contact order and physically possible motion take priority over precise phase
boundaries. Domino duration is reduced from the previous seven-second configuration to four
seconds, keeping a natural short fall and visible settled ending. The comparison within that
family holds this new duration constant. Moving balls and plaques do not receive a mandatory
instantaneous-stop ending.

All five plans are **assistant-authored from inspected source evidence and photographs**.
They are not outputs of a new Gemini planner call. Provenance is stored in each `plan.json`.
Video API access recovered on the latest attempt. The plans remain assistant-authored; no new remote planner call was made.

## Browser review and execution

- [Current review page](../outputs/omni-photoreal/vbvr-first-frame-planned-20260929/index.html)
- [Full experiment manifest](../configs/omni-vbvr-first-frame-planned-20260929.json)
- [Five natural-action plans and prompts](../configs/omni-vbvr-first-frame-plans-20260929.json)
- [Trial ledger](../outputs/omni-photoreal/vbvr-first-frame-planned-20260929/campaign-summary.json)

The page exposes each original clip as planning evidence, its photograph, task/mechanism/end
state, both prompt bodies, object correspondence, and individual result slots. It clearly
states that the abstract clip is not attached to the primary request. The page is served locally at `http://127.0.0.1:54836/` and has been opened in Chrome.
It now includes all twenty outputs, the strongest candidate, per-clip findings, frame stepping,
evidence sheets, and proposed next prompt changes. HTTP and asset checks are separate from
visual video review; automated browser control remains unavailable.

```bash
python3 scripts/natural_prompts/run_vbvr_omni_experiment.py --execute
```

The default now selects the first-frame-only manifest. Omitting `--execute` only prepares and
refreshes the page. The prior 40-request reference/edit manifest is preserved, superseded as
the default, and not submitted in addition to the new round.

Current status: **20 output slots, 21 API attempts, 20 videos returned**. The original batch
returned 19 clips and one HTTP 400. After an interval, the failed request was retried once with
the same inputs and returned successfully. Its original request and error are preserved under
`O-34/i2v-task-02/attempts/01/`. No returned or uncertain-outcome request was repeated. The
runner's explicit `--retry-api-errors` flag archives confirmed API errors before retrying.

## Observed results

| Family | Short task prompt | Planned prompt | Main finding |
|---|---|---|---|
| O-15 | 0/2 task passes | 0/2 task passes | Extra balls or open-cloth turns; wrong rebound order |
| O-24 | 1/2 task passes; both fail rigid-body checks | 0/2 task passes | Task draw 2 gets 2 fallen/6 upright, but the second piece bends while landing |
| G-21 | 2/2 visual task passes; candidates | 0/2 complete task passes | Short prompts complete the reveal; planned clips leave the panel over the objects at the end |
| O-85 | 0/2 task passes | 0/2 task passes | Wrong rotation direction, excess rotation or reversal |
| O-34 | 0/2 task passes | 0/2 task passes | Detached/duplicate pens, unstable targets and incorrect ink paths |

The strongest candidate is **G-21 / task / draw 1**. All 96 frames were inspected on sequential
sheets: the shutter hides the objects around 1.42–2.04 seconds, reveals the same three in their
original positions, clears them around 3.0 seconds, and keeps descending. This supports a
visual task pass; it is not independently calibrated physical validation. The other short-prompt
cabinet draw is also a candidate after a 24-frame screen.

The closest domino result is **O-24 / task / draw 2**. It preserves the outcome but is rejected
for a visibly bending second piece around 1.5–1.6 seconds. Dense inspection of task draw 1
found a split piece that was easy to miss in a small overview. This demonstrates why a good
final count and photographic appearance are insufficient.

All twenty clips received a 24-frame full-scene visual screen. The leading cabinet clip and
both short-prompt domino clips received additional sequential-frame inspection of the relevant
motion. **2 candidates, 18 rejected, 0 validated joint task/physics/realism passes.** Reviews
are assistant visual assessments, not real-time playback, an external judge or a calibrated
physics score. No VIPE parity claim is supported. This two-draw comparison does not establish
that short prompts are generally better, but it does not support adding detail as a reliable
quality fix for these five scenes.

## Next changes suggested by this round

Keep the photograph-plus-prompt workflow. Make the initial photograph expose the physical
mechanism clearly, then spend prompt detail on the few observable events that determine
correctness. Proposed follow-ups, not yet generated:

- Billiards: solve a feasible path for the photographed table and compare a compact event
  description against a sparse motion reference; do not assume prose can enforce five rebounds.
- Dominoes: retain the short contact/gap/outcome prompt and shorten the actual fall phase;
  inspect rigid geometry during contact and settling rather than only the endpoint.
- Occlusion: retain the simple prompt, with enough panel travel and timing margin to clear
  all objects before the recording ends.
- Rotation: put an obvious orientation mark on the plaques and describe its visible arc;
  verify direction and center stability before accepting approximate angular progress.
- Drawing: make the pen's mechanical support and target labels unmistakable in the photograph;
  the current assembly repeatedly permits detached pens and invented stroke paths.

Optional later comparison: `i2v-ref-vbvr` with the planned prompt adds a short abstract
reference and a source-to-natural mapping bridge. It is not enabled in the current manifest.
Because it adds both media and that bridge text, interpret it as a combined conditioning
comparison rather than attributing any difference to video alone.

Validation checks all ten primary request templates for one image, zero videos, correct
first-frame role, duration and thinking settings, and no references to unseen abstract inputs.
All local page links resolve. The optional reference request remains distinct and the prior
manifest still expands to its original 40 trials. Software validation is not video-quality
validation; the recorded visual reviews remain distinct from independent task, physics and photographic validation.
