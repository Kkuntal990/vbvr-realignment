# Photographic VBVR transfer: prompts, conditioning, and physics

Research and pilot specification, 2026-09-28. This follows the current request: borrow Blender
themes, create camera-like footage with Omni, and preserve the task's events and outcome while
allowing natural differences in color, trajectory and timing. It supersedes pixel-exact
acceptance assumptions in earlier transfer proposals. It does not claim VIPE-level quality
has already been reached.

**2026-09-29 direction update:** the user selected the original abstract VBVR video as the
authority for object identity, motion and event order. Blender designs may suggest themes,
but Blender video is no longer a motion input for the next comparison. The revised
[VBVR correspondence and prompt specification](omni-vbvr-correspondence-2026-09-29.md)
supersedes the prospective Blender-input recommendations below; the original experiment
matrix remains a historical record. Inspection also found that the previous compiler omitted
the stored object mapping from reference-video generation prompts and compact edit prompts.
The new prompt drafts include correspondence explicitly; they have not been generated or
validated as videos, and the existing runner has not yet been changed.

## Recommendation

Write a detailed, source-grounded **scene specification**, then compile different prompts for
first-frame generation and source-video editing. Make every causal detail explicit; do not
assume that describing every visible background detail will improve motion. Try both proposed
routes on identical items, with the same photographic plate and causal requirements. Evaluate
realism, task fidelity and physics independently.

The key distinction is between **describing a trajectory** and **explaining a feasible action**.
A box cannot move itself just because its destination is specified. A billiard ball cannot
freeze immediately after a rebound. A domino cannot transmit a collision across an unreachable
gap. Theme selection must supply the mechanism that makes the requested event possible.

## What the research supports

| Evidence | What it supports here | Limitation |
|---|---|---|
| [Google VIPE](https://arxiv.org/html/2607.25537) edits task images into photographic scenes, filters candidate images, then generates video. Its realism experiment raises human-rated scene consistency from 0% to 59%. | Invest in a good initial photograph and preserve task-object relationships during editing. | Scene consistency and reasoning accuracy are not a quality certification for our generated ground-truth clips. The study does not establish a universal text-prompt length. |
| [Omni API guidance](https://ai.google.dev/gemini-api/docs/omni) distinguishes detailed motion descriptions for image-to-video from simple instructions for editing. | Use different prompt forms for the two routes, and explicitly request a continuous fixed-camera shot. | A detailed prompt is an instruction, not a hard constraint. |
| [DeepMind's prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/) covers framing, style, lighting, location and action, and recommends focused conversational revisions. | Specify the physically relevant action and setting; change one observed defect per correction turn. | It does not promise that an exhaustive caption preserves trajectories or physics. |
| [PhyPrompt](https://arxiv.org/html/2603.03505) reports improved joint semantic/physical success using a trained physics-aware prompt rewriter, reaching 40.8% on its VideoPhy2 evaluation. | Describe observable physical consequences such as contact preceding motion or liquid levels rising. | Its experiments concern other generators, including CogVideoX; this is not an Omni result. Its improvements do not establish universal physical correctness. |
| [T2VPhysBench](https://arxiv.org/html/2505.00337) evaluates physical-law compliance and detailed-hint interventions. | Keep an empirical physics gate even with carefully written prompts. | Its findings on persistent violations caution against a prompt-only guarantee; the models and tasks differ from this pilot. |
| [Physics-IQ](https://arxiv.org/abs/2501.09038) and [Physics-IQ Verified](https://arxiv.org/abs/2606.18943) evaluate physical understanding against real experiments. | Measure motion/interaction correctness separately from how convincing the materials and lighting look. | Their experiment-specific scores cannot be directly presented as our VBVR transfer score. |

**Synthesis, not a published result:** prompt specificity can remove ambiguity, but useful
specificity concerns identities, state changes, contacts, forces, constraints and endings.
Repeated realism adjectives, pixel coordinates and redundant timing clauses can add conflicts.
The appropriate amount of text must be measured separately for generation and editing.

## Build the detailed specification before writing the video prompt

Use source evidence in this order:

1. Read the abstract task prompt and latent state, if available. They determine the rule and
   answer. Inspect the entire abstract video, including the last state.
2. Inspect the Blender video and its design metadata. Borrow the setting and object identities;
   record any Blender error instead of copying it into the target.
3. Inspect the photographic first frame. Establish which intended objects are actually visible,
   their count, support surfaces, sizes and separations. Reject an invalid plate before video.
4. Read event frames densely: before contact, at contact, after contact, at occlusion and at the
   ending. A sparse six-frame storyboard is insufficient for certifying a collision sequence.
5. Store observations and uncertainty separately from proposed natural adaptations. A VLM can
   draft this record, but must not invent a contact, initial force or hidden mechanism as a fact.

Suggested record:

```json
{
  "task": {"rule": "...", "required_outcome": "..."},
  "sources": {"abstract": "path and hash", "blender": "path and hash"},
  "camera": {"view": "...", "static": true},
  "objects": [{
    "id": "mover_1", "source_identity": "...", "natural_identity": "...",
    "count": 1, "support": "...", "material": "...", "initial_state": "..."
  }],
  "events": [{
    "before": "...", "actor": "mover_1", "cause": "...",
    "contact_partner": "...", "observable_effect": "...", "after": "..."
  }],
  "must_preserve": ["identity relationships", "event order", "answer"],
  "may_change": ["nonsemantic colors", "small path differences", "natural pacing"],
  "physical_conflicts_in_source": [],
  "allowed_adaptations": [],
  "uncertainties": [],
  "acceptance_questions": []
}
```

For benchmark construction, the **generation prompt may describe the correct outcome**.
Keep it separate from the eventual **evaluation prompt**, which must not disclose the solution.
Also, colors are only free when they are not part of the rule: matching relationships or
subtractive-color outcomes still need a consistent semantic mapping.

### Reusable extraction instruction

```text
Describe the complete task shown by the abstract source. Use the Blender source for the
proposed natural setting, and the photograph for what will actually exist at the start.
Return a scene record, not a polished generation prompt. Give each task object a stable ID.
List initial states, the ordered events, contacts and causes, and the required final state.
Separate directly observed facts, inferred facts and proposed changes. Cite source timestamps
for each event and state uncertainty when contact is not visible. Do not assume an overhead
view or straight paths. Identify source motion that cannot occur for the proposed materials.
Suggest the smallest physical adaptation that keeps the task and answer. Do not add people,
tools or forces without recording them as proposed adaptations. List concrete checks that
could falsify the result. Ignore decorative details that neither establish a photographic
setting nor affect object identity, visibility, contact or task outcome.
```

The understanding model may inspect both sources separately and combine their records.
The video generator receives only one video per call in this pilot.

## How much detail to put in each prompt

These are **experimental starting ranges**, not documented optima or model limits.

| Artifact | Starting size | Contents |
|---|---:|---|
| Master scene record | As long as needed for audit | Complete inventory, mapping, chronology, physical mechanism, uncertainties, criteria |
| First-frame image edit | Roughly 100–250 words | Element-by-element natural replacement, setting, light, support/contact, invariant count and relationships |
| Compact I2V | Roughly 80–160 words | Initial motion, ordered events, mechanism, ending and camera |
| Detailed I2V | Roughly 250–450 words | Above plus appearance, unambiguous object references and important stationary elements |
| Compact video edit | Roughly 60–160 words | Desired natural appearance, task-defining event/outcome and minimum physical corrections |
| Detailed video edit | Roughly 250–500 words | Same content as the detailed I2V spec plus source-to-natural identity mapping |
| Correction turn | 1–3 sentences | One observed failure, observable correction, preservation clause |

Prefer positive observable instructions: “the second domino moves only after contact” or
“the ball changes direction at the cushion.” A phrase like “physically accurate” does not
specify how to reject a bad result. Use approximate phase timing when necessary. Exact
timestamps are inappropriate when the source has nonphysical speed changes. Stationary endings
are suitable for settled dominoes, but not a generic requirement for every moving object.

## The comparison matrix

| Arm | Inputs to Omni | Purpose |
|---|---|---|
| A | Photographic first frame + prompt | Pure image-to-video baseline; model constructs motion |
| B | Same photograph + Blender video reference + prompt | Test whether the natural staging helps event fidelity |
| C | Same photograph + abstract video reference + prompt | Test whether the simple source communicates events better |
| D | Blender video + edit prompt | User option 2, with already-natural object staging |
| E | Abstract video + edit prompt | User option 2, requiring both appearance transfer and staging |
| F | A returned video through its previous interaction ID + focused correction | Test one-turn repair against the actual observed failure |

Start with one draw per cell to detect API incompatibilities and gross failures. Add a compact
prompt control on identical inputs. After finding viable arms, use at least four draws per item
and multiple items per physical mechanism. Keep failed requests in the request-yield denominator;
report physically/task-valid yield separately among returned clips. Compare repair against fresh
resampling at the same total call budget before claiming that conversation helps.

Current API documentation limits uploaded edit sources to ten seconds. Video references are
short clips, described primarily for likeness, so motion transfer via a reference remains an
experiment. This pilot compresses the **whole** reference sequence below three seconds and
records the time mapping, rather than dropping all later events. The prompt warns that this
reference conveys event order, not real speed. That compression is itself a confound to audit.
Follow-up requests preserve the same project/key, use stored interactions and omit a forced task
setting. Output is 720p; an API return alone never marks a video accepted.
[API documentation](https://ai.google.dev/gemini-api/docs/omni)

## Initial themes and physical requirements

| Pilot scene | Natural setting | Required mechanism and result |
|---|---|---|
| O-24/00000 | Warm wooden game table in a reading room | Eight dominoes; first hits second, wide gap prevents contact with third; two fall, six stay upright |
| O-15/00000 | Wood-paneled billiard parlor | One rolling ball; cushion sequence near → far → near → right → far; no mid-cloth turns or artificial freeze |

These reuse inspected photographic plates from the earlier campaign so prompt/input comparisons
do not also change the image generator. The full source files and hashes are saved with the
pilot. Two interiors are not adequate theme coverage for a dataset-wide claim.

After this pilot, expand to workshop mechanisms, garden navigation, kitchen containers and
outdoor motion. Choose themes by **physical affordance**: wheels for self-propelled navigation,
supported rigid parts for sliding, fixed hinges for rotation, and actual containers for fluids.
Do not turn independent moving blocks into ordinary books that inexplicably propel themselves.
Human or robot manipulation is a separate arm with extra contact/occlusion requirements.

O-62/00000 is deliberately deferred: its source specifies gravitational acceleration 8.3 m/s².
A generic Earth-gravity rewrite would silently change a task-defining parameter. It needs an
explicit treatment of the specified physics and natural staging before inclusion, not an
unacknowledged replacement with a familiar toss.

## Acceptance and the VIPE target

For each returned clip record three separate judgments:

1. **Task:** expected objects persist, event order and outcome are correct, no new task objects.
2. **Physics:** each state change has its stated cause, contact is visible before momentum
   transfer, supports are respected, rigid objects remain solid and identities persist.
3. **Photographic quality:** plausible materials, lighting, contact shadows, exposure, camera
   response and temporal consistency. No CGI-looking surfaces or compositing seams.

A clip must satisfy all three. “Looks real” must not compensate for an extra domino falling.
Inspect the full video and dense contact windows; use trackers or manual frame coordinates for
rigid movers and calibrated surface geometry where available. A source-pixel distance threshold
is no longer the acceptance rule. A VLM assessment is a second opinion, not a proof.

To substantiate matching/exceeding VIPE, preselect comparable public VIPE clips by mechanism and
view, match viewing resolution/duration, and conduct blinded pairwise photographic-quality
judgments with independent reviewers. Require absolute task/physics acceptance on our clips
before counting a visual-quality win. Report the number of scenes, draws, raters, win/tie/loss
rates and uncertainty; published showcase clips are selected samples, not an unbiased baseline.
No pilot output is labeled “VIPE quality” without that comparison.

## Artifacts and commands

Implementation is in the existing `../vbvr-natural-omni-photoreal` worktree, in new files so the
already-running G-5 detailed campaign is untouched:

- `src/think_gen/omni_photoreal/physics_pilot.py`
- `configs/omni-physics-pilot-20260928.json`
- `tests/test_omni_physics_pilot.py`
- Shared outputs: `outputs/omni-photoreal/physics-pilot-20260928/`

```bash
PYTHONPATH=src .venv/bin/python -m think_gen.omni_photoreal.physics_pilot \
  --manifest configs/omni-physics-pilot-20260928.json \
  --out outputs/omni-photoreal/physics-pilot-20260928
```

That prepares the comparison without sending requests. Add `--execute` to submit selected
cells; `--items`, `--arms`, `--detail compact`, and `--draws` bound the experiment. Existing attempt
directories are not overwritten or automatically resubmitted, including uncertain outcomes.
Use `--repair PATH --correction TEXT_FILE --execute` only after inspecting the parent's failure.
Returned videos remain explicitly unreviewed until the evidence is recorded.
