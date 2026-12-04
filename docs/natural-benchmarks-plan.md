# Natural twins of three video-reasoning benchmarks, built with Omni — analysis and plan

Written 2026-09-25 · status: **PLAN, nothing run** · companion to `docs/natural-evalkit.md` (the
adapted evaluator) and to the Omni session's `docs/omni-photoreal-plan.md` (branch
`natural-omni-photoreal`).

**Ask.** Build natural, photographic item-matched twins of **VBVR-Bench**, **V-ReasonBench** and
**Gen-ViRe**. Use the Gemini keys (Omni video and Nano Banana Pro image) rather than new Blender work.
**VBVR-Bench and the VBVR-EvalKit adaptation come first.** WorldReasonBench's logic subset is out
of scope for now.

**Who owns what.** The VBVR-Bench transformation is covered elsewhere:
- **The Blender set is done**: HF `xvreason/vbvr-natural-2500` @ `44dc965`.
- **The Omni photographic pass is running in a separate session**, which owns its code, PVC paths,
  quota and decisions.

This plan does **not** schedule or re-plan that pass. For VBVR it covers only the evaluator
adaptation (§4), which reads the Omni session's outputs **read-only**. The staging work here is
V-ReasonBench and Gen-ViRe.

**Research record.** Repos, data, contact sheets and per-task tables live in
`outputs/external-benchmarks/{vreasonbench,genvire,worldreasonbench}/`, in the main checkout
(gitignored). Each directory has an `analysis.json`, and every count below was recomputed from those
files. Anything that rests only on reading code and was not run is marked *(code-read)*.

---

## 0. The decision that shapes everything: what each benchmark scores

A twin must reproduce whatever the benchmark's scorer reads. The three benchmarks read different
things, so they need different artefacts.

| | VBVR-Bench | V-ReasonBench | Gen-ViRe |
|---|---|---|---|
| Items | 500 (100 families × 5) | **328** (13 tasks) | **72** (24 sub-tasks × 3) |
| What is scored | **the whole video**, by rules against a GT video | **the last frame only**, pass@5 | 36 items **last frame**, 36 items **whole video** |
| Scorer | EvalKit rules; 77/100 are colour-keyed and 15 diff raw pixels | 7 tasks: exact colour/pixel/ΔE rules on the GT PNG; 6 tasks: Gemini-2.5-Pro judge | Gemini-2.5-Pro judge with per-task rubrics (vs a GT image, a text key, KiVA options, or open-ended) |
| Latent state | Recovered, per item (`input.json`) | CSV answers for math, code and sudoku; the rest recoverable from pixels (all procedural); generators **not** released | Almost none stored; recoverable for maze and symmetry, and for analogy from its ids; the rest needs hand transcription |
| **A twin must ship** | natural first frame + prompt + **natural GT video** | natural first frame + prompt + **answer key (state)** + a natural answer frame, needed only as a positive control | natural first frame + prompt + **natural GT image** (static items) or **reworded rubric** (video items) |

**Consequence.** Omni video is essential only for VBVR, whose evaluator compares against a GT video.
V-ReasonBench and Gen-ViRe are scored from images and text keys, so the image model does the
staging. Both models run on the same Gemini keys. Omni then has three other jobs:

1. **Answer-supplied solution clips.** Omni animates the natural first frame with the answer stated in
   the prompt. A clip is kept only if its last frame reads back as the answer. These clips are the
   positive controls every adapted scorer needs.
2. The **six staged Gen-ViRe items judged on video** (maze, graph traversal).
3. Checking that a staged first frame animates without the model "correcting" the scene. This is our
   measured O-17 lesson: a realistic generator will repair non-physical set-ups.

## 1. "We don't have to use Blender" — where that holds

- **V-ReasonBench and Gen-ViRe: it holds. No Blender.** Answer preservation cannot come from a
  renderer here. It is replaced by **content by construction, appearance by generation** (§2.2),
  plus **exact state read-back** (§2.3).
- **VBVR-Bench: settled and in progress elsewhere.** The Blender set is done, and the Omni session is
  re-photographing it. The evidence for that route is below. It is also the main input to the "by
  construction" design in §2.2. Every head-to-head we have measured says Omni fails at
  *choreographing* from an abstract diagram and does well at *re-photographing* a correct scene:

  | Omni input | Result |
  |---|---|
  | Abstract guide | O-15 path error **415 px** |
  | Photographic composite guide | O-15 path error **28 px** |
  | Abstract source, no reference | answer held **0/5** |
  | Render as source | answer held **3/5 → 4/5** |
  | Abstract source, Codex line | **56/200** usable |

  So the Omni session runs the render-to-photo recipe ("R2P"). The same evidence is why the
  V-ReasonBench and Gen-ViRe stagings below place answer-bearing content deterministically and never
  ask a generator to choreograph it.

## 2. Method common to all three

### 2.1 The twin contract (one record per natural item)

`twin_id`, `source_benchmark`, `source_item_id`, `latent_state` (JSON), `answer_key` (state, not
pixels), `first_frame`, `prompt` (natural wording), `gt` (video, image, or none), `arm` (§2.6),
`domain` (`omni` | `blender` | `composite` | `carried`), and `provenance`: model id, prompt, key
index, draw index, every gate readout, and whether the item was reviewed and by whom. A twin that
fails its gates is **not shipped with a weaker check**. It keeps its fallback domain, or it is marked
missing with the failure class.

### 2.2 Staging: content by construction, appearance by generation

This is the 2D analogue of R2P. The elements that carry the answer are placed deterministically; the
generator is only allowed to make them photographic.

1. **Scene card per task.** One natural domain per task, chosen by the owner's rule: real
   recognisable objects in a real place, oblique camera, dressed world. No primitives in real
   materials, and no top-down diagrams, *except* where a task needs a camera constraint (§3,
   visual_analogy).
2. **Plate.** Nano Banana Pro generates the empty scene: the place and the carrier object (a
   blackboard, a board, U-tubes, a ramp), with no task state.
3. **Content.** Answer-bearing marks are composited with a known homography from the latent state:
   digits and letters in a real font, X/O, pegs, liquid levels, block pose. Nothing that carries the
   answer is left to the generator to invent.
4. **Harmonise.** A Nano Banana Pro edit with a *change-materials-only* instruction folds the
   composite into the photo: chalk texture, ink bleed, shadows, contact. The prompt is linted in the
   R2P way: no digits, no task verbs, and every object named.
5. **Where the content is simple geometry** (liquid level, block position, maze walls from a solution
   PNG), a direct generative re-stage is also tried. It is accepted only through the read-back gate.

This keeps the generator on the job it is good at, and it is the lesson of
`place-from-diagram fails, retexture-in-place works`.

### 2.3 Read-back gate: the state must come back out exactly

Each task gets a **state reader**:

- rectification of the known layout (board or grid corners → homography);
- cell or object classification **against exemplars in the same frame**, never absolute colour;
- OCR against the CSV for digits and letters;
- an independent **structured VLM read** as a second reader.

**Accept only if both readers return exactly the latent state.** The readers are themselves
battery-calibrated before they may gate anything:

- they must read the abstract inputs correctly;
- they must reject mutated states (one cell changed, one level moved);
- they must survive nuisances.

Our gate once went blind on photographic plates; every gate is calibrated first because of that.

### 2.4 Answer frames and solution clips

- **Natural answer frame.** A constrained edit of the *accepted* natural first frame: "apply exactly
  this change, nothing else". The frame is accepted when two checks pass:
  - the reader returns the answer state;
  - the unchanged region matches the first frame. This check is pixel-aligned, because both frames
    are the same image.

  This generalises O-17's deterministic final plate. Where the change is compositable (a chalk X, a
  pin moved), it is composited and then harmonised.
- **Omni solution clip.** First frame plus the answer spelled out in the prompt (GT production, not a
  test, so this is allowed), 3–10 s, 720p, keeping the source orientation. It is accepted when the
  last frame reads back as the answer and the frame-0 framing gate (R2P G1) passes.

### 2.5 Scorer adaptation: same criteria, new detectors

This is the Natural EvalKit rule, applied to the other two benchmarks:

- **Criteria, weights and pass bars stay frozen.** Only the detectors change: rectify and register,
  relative colour, exemplar classification, state-based answer keys.
- VLM judges keep their rubrics. Domain words are reworded ("white background", "blue water",
  "green checkmark"). A **pinned judge model** is used with repeated judging (k = 3), and the
  judge's variance is reported.
- **Upstream defects are fixed, and both numbers are reported**: the upstream rule and the fixed
  rule, on the abstract and natural arms alike (§4.4, §5.3).
- **Validation battery per task, before any scorer is quoted.**
  - Positives that must pass: the GT answer frame or GT clip, accepted Omni solution clips,
    nuisances (exposure, JPEG, blur, small camera shift).
  - Negatives that must fail: the input frame held still, wrong-answer edits at two severities, a
    wrong-instance splice.
  - Cross-check: the upstream scorer on the abstract twins must agree.
- Verdicts follow the Natural EvalKit scheme: VALIDATED, WEAK, BLIND or BROKEN.

### 2.6 Arms, controls and pre-registered predictions

Every item belongs to one arm, and every arm has a declared expectation. The null or negative cells
are there on purpose; otherwise a uniform shift could not be told from a pipeline artefact.

| Arm | Contents | Prediction (declared now) |
|---|---|---|
| **DYN** — physical dynamics | V-R vessels, block_slide; VBVR physical families | natural ≥ abstract (VIPE side) |
| **GRID** — grids, mazes, boards | V-R tic-tac-toe, sudoku; Gen-ViRe maze, symmetry | natural ≤ abstract (MazeBench: pixel-to-grid extraction is the bottleneck) |
| **REL** — relational / analogy | Gen-ViRe matching, analogy, geometric; V-R color_connect | ≈ or ≤ (Bongard-RWR: realism hurts induction) |
| **CTRL-A** — abstract-pattern, staged optionally | V-R symmetry, rule_follow, sequence, analogy; Gen-ViRe abstract-only | predicted null or negative |
| **CARRY** — already natural, copied unchanged | V-R shape_fit, temperature (38); Gen-ViRe planning and spatial (21) | **identical inputs in both arms**: the live control. Any score difference is sampling or judge noise, and that difference is the noise band |

The paired analysis is abstract vs natural per item, with a bootstrap clustered by task.
**Gen-ViRe has 3 items per sub-task**, so only dimension-level reads are interpretable there.

## 3. VBVR-Bench — done (Blender) and running (Omni, other session): the interface only

Nothing here is scheduled by this plan. It only records what the evaluator work (§4) and the other
two benchmarks need from that run, and the rules for not getting in its way.

- **What this plan consumes, read-only:**
  - the Omni session's **accepted and rejected draws**, with their gate readouts and the Blender
    source each was edited from;
  - its final per-item choice of GT (`omni` or the Blender fallback).

  Paths and manifest format are whatever that session publishes. **Never write to its PVC
  directories or its branch.**
- **Scores are reported per domain.** Where an Omni clip becomes an item's natural GT, the Natural
  EvalKit scores against *that* clip, and scores are not comparable across visual domains. E1/E2
  (§4) establish that the evaluator holds on Omni GTs before any Omni-GT number is quoted.
- **Shared quota: this is the real constraint.** V-ReasonBench and Gen-ViRe call the **same 5
  Gemini keys** (Omni and Nano Banana Pro) as the running Omni pass. Their controller paces itself
  per key, and calls from this line would show up to it as unexplained 429s and throttle its run.
  So **no API calls from this line while the Omni run is live**, unless that session sets a key
  aside for it. Every CPU-only phase below (E3/E4/E6/E7, V0–V2, G0–G1) runs meanwhile.
- **Carry over the Omni session's learnings, don't re-derive them:** its client, key pool, retry
  policy, prompt linter and R2P gates G1/G2/G7 are what V3 and G2 reuse for their Omni solution
  clips and harmonise passes. That includes the move off `gemini-omni-flash-preview`, which shuts
  down on 09-30.

## 4. Priority 1 — VBVR-EvalKit adaptation (Natural EvalKit → photographic GTs)

**Where it stands:** `src/think_gen/natural_evalkit/`, same EvalKit contract and weights (EvalKit
`275472f`). Battery v7 on the Blender GTs (Hub `44dc965`, all 100 families):

- **58 VALIDATED / 42 WEAK / 0 BROKEN**; identity scores 1.00.
- Of the 42 WEAK families: **36** fail only the nuisance tolerance (mostly exposure), **7** fail
  gross negatives, 2 fail partial-monotone and 1 fails the process negative.
- 90 families use the generic change-field evaluator, 9 the route evaluator, 1 ball-bounce.
- **It has never scored a video whose appearance differs from its GT.** That is exactly what every
  generated video will be, and exactly what an Omni GT introduces.

**Owner scope, kept:** no Wan generation. Validate with controls only.

| # | Work item | Why | Done when |
|---|---|---|---|
| E1 | **Cross-appearance positives.** Score the Blender clip against the Omni GT and the reverse, and two accepted Omni draws of the same item against each other | Same answer, different look. It is the only control that imitates a correct generated video, and none of the 19 existing controls does | Score ≥ that family's nuisance floor in ≥ 90 % of families; each failure is named |
| E2 | **Battery on Omni GTs.** Re-run the 19 controls with the Omni clip as GT: identity, nuisances, partial 25/50/75, wrong-splice, shuffled, reversed, frozen, camera nuisances | Omni adds shimmer, relighting and micro-motion; check the static-region noise floor and the registration against them | Verdict table per domain; no family worse than WEAK without a named cause |
| E3 | **Mutated-state negatives** (owed since 09-22). Re-render from mutated latent state at two severities, one Blender job; photographic versions later, restyled by the Omni session's recipe once its run releases the keys | Video-edit controls cannot make a *plausible* wrong answer; these can | AUROC ≥ 0.9 against the matched positives |
| E4 | **Wrong-splice blind spot** in fixed-layout families (G-3, O-64, …; 7 WEAK on gross negatives): check object identity at arrival with first-frame templates | A sibling that fills the same slots with the wrong objects keeps 50–70 % final credit | Wrong-splice below 0.3 in those families |
| E5 | **Exposure robustness** (the 36 nuisance-only WEAK) | Omni restyles change exposure by design; this becomes the dominant nuisance | Exposure nuisance within the tolerance band |
| E6 | **Freeze and ship Natural EvalKit v1.0**: version tag, pinned EvalKit SHA, `cv2`/`numpy` versions and decoder environment recorded, per-family verdicts shipped with the dataset, non-VALIDATED families flagged in every report | CLAUDE.md measurement rule 5 | Tagged; the battery report is reproducible from a Job |
| E7 | **Factor out a shared `natural_eval_core`**: registration, photometric alignment, rectification, relative colour, exemplar classifier | V-R and Gen-ViRe scorers reuse it (§5–6) rather than growing a third copy | Natural EvalKit tests still pass after the move |

E1, E2 and E5 need Omni GTs. They start as the Omni session publishes accepted draws, reading them
read-only. E3, E4, E6 and E7 can start now. E3's mutated-state re-renders are a Blender job on
cluster pods, so they use no API quota.

## 5. Priority 2 — V-ReasonBench (328 items)

**Upstream facts:**
- arXiv 2511.16668, commit `08b37b3`; code Apache-2.0, no data licence stated; all data is in the
  repo.
- Scoring is **last frame only**, **pass@5** (5 videos per input; 16:9, ~5 s, 720p–768p).
- 7 tasks use pixel and colour rules; 6 use a Gemini-2.5-Pro judge through an OpenAI-style proxy.
- Generators are not released, but the latent state is recoverable from pixels for every procedural
  task. For example, all 10 U-tubes have equal-width tubes with the GT level at the mean.

### 5.1 Tasks, arms and stagings

| Task | n | Arm | Natural staging | Answer key (state) | Scorer change |
|---|---|---|---|---|---|
| communicating_vessels | 10 | DYN | Glass U-tube with dyed water on a lab bench; reuse the O-75 staging | final level = mean of the two start heights | Replace whole-image RMSE (its `_mask.png` does not exist) with per-tube waterline detection in rectified tube ROIs: levels equal and at the target, within tolerance |
| block_slide | 10 | DYN | Wooden block and plank ramp onto a table, side-on camera, tape measure along the run. d/L is scale-free, so a tabletop 1:10 model keeps the answer. θ/μ go on a printed lab card (composited, OCR-checked) | rest position; sample 00 stays put (tan θ < μ) | Track the block from a first-frame template and convert to metres on the known tape. **Fix the axis leak**: the tape length must not depend on the answer |
| tic_tac_toe | 30 | GRID | Chalk noughts and crosses on a blackboard, or a wooden board with X/O pieces | set of winning X cells | Rectify, then classify cells by shape (every board has X and O exemplars). **Accept any winning move**; items 3_06 and 3_09 have 3 and 2, upstream accepts 1. Subtype 4 has one empty cell: keep it, but flag it as trivial |
| sudoku | 50 | GRID | Newspaper puzzle with a pen, or a wooden number-tile tray; digits typeset by construction | givens + validity | Givens preserved **and** grid valid. Upstream accepts only the stored grid, and **6/50 puzzles have multiple solutions** |
| color_connect | 10 | REL | Push-pins on a corkboard joined with matching yarn | the pairing | Reword the judge; the pair's colours must stay 2 distinct groups by *relative* hue. Upstream runs the judge at temperature 1.0 |
| math | 50 | text re-skin | Worksheet or chalkboard, typeset text | CSV | Keep the judge transcription. **Fix the item-count loophole**: upstream scores only the items the judge reads, so erasing problems passes |
| code | 45 | text re-skin | Printed page or monitor | CSV | Same as math, plus relaxing the code-match threshold |
| visual_symmetry | 30 | CTRL-A | Bead pegboard; "filled" means a bead is present | mask | Occupancy judged against the given half **in the same frame**. Some colours are nearly white, e.g. (253,206,225) |
| rule_follow | 25 | CTRL-A | LEGO baseplate: blue L-trominoes, orange bricks added | corner cells | 3-class exemplar classifier. Note: **all 25 items use one rule** (complete the L), so this measures one ARC rule, not breadth |
| visual_analogy | 10 | CTRL-A | Real objects, **top-down camera**, so size is not confused with distance. The resize is applied **deterministically** to a segmented object | size ratio | Size ratio D/C against B/A in known boxes. Drop upstream's white-background and 60 px offset assumptions |
| sequence_completion | 20 | CTRL-A | Flash cards on a desk (at most) | glyph masks | Align to the known card, compare glyph masks |
| shape_fit | 28 | CARRY | already photos; copied | — | none |
| temperature | 10 | CARRY | already photos (Gemini-generated); copied | — | none (it is a weak separator: pass@5 is 60–100 for every model) |

**Arm totals:**

| Arm | Tasks | Items |
|---|---|---|
| DYN | vessels, block_slide | 20 |
| GRID | tic_tac_toe, sudoku | 80 |
| REL | color_connect | 10 |
| Text re-skin | math, code | 95 |
| CTRL-A | symmetry, rule_follow, analogy, sequence | 85 |
| CARRY | shape_fit, temperature | 38 |
| **Total** | | **328** |

The **recommended first build is DYN + GRID + REL = 110 items**. The text re-skins and CTRL-A wait
for owner decisions D2 and D3.

### 5.2 Phases

| Phase | What | Spend |
|---|---|---|
| V0 | Reproduce the harness on the abstract set: upstream scorers on the GT PNGs (ceiling) and on the input frames (floor). Fix the filename parser: the README example mis-parses; the working form is `<task>_<model>_<subtype>_<idx>_seed<N>.mp4` | CPU + judge calls |
| V1 | `latent_state.json` for all 328 items: CSVs for math/code/sudoku; pixel parsers for tic-tac-toe, vessels, rule, symmetry and block; OCR of the block_slide annotation box. Round-trip check: re-draw the state and compare with the input | CPU |
| V2 | Scene cards for the 5 first-build tasks; state readers (§2.3) and their calibration battery | CPU + VLM reads |
| V3 | **Pilot: vessels, block_slide, tic-tac-toe, 3 items each.** Candidates per item: plate + composite + harmonise, and a direct re-stage; best-of-4 through read-back; answer frames; Omni solution clips (2 draws). Owner review | ≈ 9 × 8 image calls + ≈ 90 output-s |
| V4 | Natural scorers for the 5 tasks (§2.5) plus the battery; cross-check against the upstream scorers on the abstract twins | CPU + judge |
| V5 | Scale to 110; then the text re-skins and CTRL-A if D2 and D3 say so | ≈ 880 image calls + ≈ 520 output-s for the 110; ≈ 2,320 + ≈ 1,240 for all 290 non-CARRY items |

### 5.3 Upstream defects to carry in the fork

All of these were found by reading the code; none were run.

- **Duplicate inputs (measured 2026-09-28, md5 of `dataset/*.png`):** only **306 of the 328 inputs are
  distinct**. Code has 25 distinct images for its 45 items (easy 10/20, medium 10/15, hard 5/10), with
  identical answers; tic-tac-toe subtype 3 has 8 for 10 (3_00 = 3_02, 3_01 = 3_07). Stage each
  distinct input once and report pass@5 both per item (upstream) and per distinct input.
- **Sudoku:** 6/50 puzzles have multiple solutions, yet only one is accepted.
- **Tic-tac-toe:** multiple winning moves exist but only one is accepted; subtype 4 is trivial (one
  empty cell).
- **Math and code:** the item-count loophole.
- **Communicating vessels:** the mask file is missing.
- **Block slide:** the axis leaks the answer.
- **Harness:** the filename parser mis-parses the README's own example.
- **Paper vs code mismatches:** 326 vs 328 items; lever-balance is listed but absent; four scorers
  differ from the paper's description.

## 6. Priority 3 — Gen-ViRe (72 items)

**Upstream facts:**
- arXiv 2511.13853, commit `dd532d1`; HF `ciciciciliu/Gen-Vire_ds` @ `d2369001`.
- **No licence file.** Several inputs carry third-party watermarks (VectorStock, megaworkbook, 摄图).
- The judge is `gemini-2.5-pro` with no temperature or seed set, so it is non-deterministic.
- The overall number is the unweighted mean of the 6 dimensions.
- 11 inputs are portrait (9:16). Omni supports 9:16 output, so they **keep their orientation**.

### 6.1 Sub-tasks by what the twin must ship

| Group | Sub-tasks (n) | Arm | Twin ships | Staging |
|---|---|---|---|---|
| Video-judged, staged | maze 3, graph_tr 3 | GRID / DYN | first frame + reworded prompt and rubric; no GT | Hedge maze or wooden labyrinth built from the solution PNG (the `maze-dataset` source is identified); a well feeding irrigation channels, with unconnected basins as distractors |
| Last frame vs GT image | symmetry 3, 3d_rule 3, geometric 3 | GRID / REL | first frame + **natural GT image** | Tiles or pegboard from the recoverable mask; wooden polycubes (voxels transcribed by hand; 3d_rule 03 has **no GT upstream**, since GT = input); lettered pins and string on a corkboard (labels composited) |
| Last frame vs text key | matching_color 3, matching_num 3, matching_pairs 3, matching_shape 3 | REL | first frame + reworded rubric and key | Real objects; number cards slid next to rows; photos cut in half; real shadows. The "green checkmark" becomes a physical pairing action. **matching_color is high-risk**: colour *is* the answer, so its swatches are composited, never generated |
| KiVA analogy (crop + 3 options) | color 3, reflect 3, resize 3, rotation 3 | REL | first frame + **3 natural option images** | One natural object is segmented, then reflect, resize, 2D-rotate and hue-shift are applied **deterministically**, so the options are consistent by construction. The answer cell stays in the bottom-right quadrant the judge crops. **color is high-risk** |
| Abstract-only | 2d_rule 3, raven 3, crossword 3, sudoku 3 | CTRL-A (kept abstract) | — | — |
| Already natural | assemble, gui, multi_step, tool_use, auto_drive, spatial_obstacle, vla (3 each = 21) | CARRY | copied | — |

**Totals: 39 staged + 12 abstract-only + 21 carried = 72.** Of the 39 staged items, 6 are
video-judged, 9 are judged against a GT image, 12 against a text key and 12 against KiVA options;
6 are high-risk (colour is the answer).

### 6.2 Judge fork: fix before any number is quoted

All of these were found by reading the code; runtime effects are unverified.

- **maze:** the parser reads `Score`, but the appended hint asks for `score`. If the judge obeys the
  hint, maze scores 0.
- **rotation:** a JSON-only hint is appended, but the answer is parsed with a `Final Answer:` regex.
- **3d_rule 03:** GT = input.
- **crossword:** the GT paths for 02/03 point at blank puzzles; item 01's prompt carries item 03's
  clues.
- **matching_num 03:** the prompt states the wrong numerals.
- **matching_shape 01:** the answer key is wrong (egg → circle).
- **sudoku:** the prompt says "3x3 box" on a 4×4 grid.
- **geometric:** default-1 criteria create a floor of about 0.33.
- **Harness:** file names break for 12 items.
- **A live-looking Gemini key is hard-coded** in `c4_analogy_resoning copy/color/color_eval.py:20`.
  Patch every script to read our env var so nothing silently uses a stranger's key, and never use
  that key.
- Also: pin the judge model, set temperature 0 where the API allows, judge k = 3, and report judge
  variance.

### 6.3 Phases

- **G0 — reproduce and fix.** Reproduce the harness on the abstract set, apply the fork, and compute
  the ceilings and floors: the GT image as a "video", and the input frame held still. No spend beyond
  judge calls.
- **G1 — transcribe state.** Latent state for the 39 staged items: exact for maze and symmetry, from
  the ids for analogy, by hand for 3d_rule voxels, the graph adjacency, geometry points and matching
  keys.
- **G2 — stage.** Stage, read back, build answer images and option strips, and make Omni solution
  clips for the 6 video-judged items plus positive controls. About 39 × 8 ≈ 310 image calls and
  about 310 output-s.
- **G3 — validate.** Validate the reworded judge on the natural controls, then publish.

## 7. WorldReasonBench — deferred, and what "deferred" leaves

- **The data:** 436 items (HF `WorldReasonBench/WorldReasonBench`). The logic subset is 131 curated
  found images: textbook, YouTube and whiteboard screenshots. They have no latent state; answers are
  Gemini-written QA.
- **Outside logic, nothing needs staging.** World Knowledge and Human-Centric are photographic.
  About 47 Information-Based charts and diagrams are information-form by design.
- **Licence:** the README forbids redistribution or modification "without prior approval". Before any
  later twin work, the owner must get the authors' approval.
- **If it is revisited:** the candidates are the 12 logic puzzles, a few pattern items, and about 19
  experimental-science diagrams.

## 8. Decisions needed from the owner

| # | Decision | Recommendation |
|---|---|---|
| D1 | Quota: while the VBVR Omni run is live, set one of the 5 keys aside for this line, or hold every API phase (V3, G2) until that run finishes? | **Hold.** V0–V2 and G0–G1 are CPU-only and fill the wait. Revisit only if the Omni run will outlast them. (VBVR's own route, Blender → Omni R2P, is settled and owned by the other session) |
| D2 | V-R math + code (95 items): stage as text re-skins, or keep them abstract? | **Keep them abstract at first.** A chalkboard adds no reasoning content; revisit if a full 328-item twin is required |
| D3 | Abstract-pattern tasks (V-R 85; Gen-ViRe 12 abstract-only): stage as predicted-null arms, or leave abstract? | Stage **V-R CTRL-A after the first build** as a declared null arm; keep Gen-ViRe's 12 abstract |
| D4 | Report upstream-rule and fixed-rule scores side by side? | **Yes.** Comparability with published numbers, and the fixes stay honest |
| D5 | Release: licences are unclear (V-R data, Gen-ViRe) or restrictive (WorldReasonBench) | **Private HF repos under `xvreason` until the authors are asked**; the scripts are ours to publish |
| D6 | Judge model: stay on `gemini-2.5-pro` for comparability, or move to a current model? | Stay with the upstream judge while it is served; if it is retired, re-judge **both** arms with the substitute |
| D7 | Carry the already-natural items unchanged as the live control? | **Yes.** It is the only way to see the noise floor of a paired run |

## 9. Budget and order

This plan's API spend only; the VBVR Omni run is budgeted in its own plan.

| Line | Omni output-s | Nano Banana Pro calls | Notes |
|---|---|---|---|
| V-R first build (110) → all non-CARRY (290) | ≈ 520 → ≈ 1,240 | ≈ 880 → ≈ 2,320 | Image: 8 calls/item (4 first-frame candidates + 2 answer-frame + 2 harmonise retries). Omni: one ≈ 4 s solution clip per item, 2 draws on the 20 DYN items |
| Gen-ViRe (39) | ≈ 310 | ≈ 310 | One ≈ 8 s clip per item; 8 image calls per item |
| **Total** | **≈ 830 first build, ≈ 1,550 all** | **≈ 1,190 → ≈ 2,630** | Omni ≈ 0.5 h at Tier 1 if the 5 keys are 5 projects (≈ 600 output-s/h each), ≈ 2.6 h if they are 1. Nano Banana limits: take them from the Omni session's quota probe, don't re-probe |

**Order.**

1. **Now, while the VBVR Omni run is live (no API calls, D1):**
   - E3, E4, E6, E7.
   - V0–V2 and G0–G1 (CPU, abstract sets): harness reproduction, the upstream-defect fork,
     latent-state extraction, scene cards, state readers and their batteries.
2. **As the Omni run publishes accepted draws:** E1, E2, E5 (read-only).
3. **After the Omni run releases the keys:**
   - the V-R pilot (§5.2 V3: vessels, block_slide, tic-tac-toe, 3 items each; owner review);
   - then V4/V5;
   - then Gen-ViRe G2/G3.

All runs are CPU Kubernetes Jobs writing to the PVC under their own prefix (e.g.
`/outputs/natural-external-benches/`). They do not run on the laptop: the Mac is 95 % full, and
macOS purges `/tmp`.

**Where the code goes.**
- Shared evaluator core (E7): `src/think_gen/natural_eval_core/`, on main.
- The two external benchmarks: a new branch `natural-external-benches`, with
  `src/think_gen/twins/{vreason,genvire}/` for staging and readers, and
  `src/think_gen/twin_scorers/{vreason,genvire}/`.

## 10. Risks

- **Quota contention with the live VBVR Omni run** (same 5 keys). Handled by D1: no API calls from
  this line until that run releases the keys. Google has also had multi-hour outages (5xx, spurious
  401s), and the quota tier is unknown.
- **Generative content drift**: digits, hue, extra objects. Mitigated by content-by-construction and
  exact two-reader read-back; an item that cannot pass keeps its fallback domain.
- **"Flat composite" look.** The owner rejected sprite composites for video. For images, the
  harmonise pass plus a realism rank (R2P G7) and owner review guard against it.
- **Small n.** Gen-ViRe has 3 items per sub-task; V-R's DYN arm has 20. Interpret at arm or
  dimension level, with CARRY as the noise floor.
- **Judge non-determinism and retirement.** Mitigated by pinning, k = 3, and re-judging both arms
  together.
- **Licensing** of derivatives (§8 D5).
