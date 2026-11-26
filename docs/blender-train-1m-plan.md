# Blender natural-domain training set (1M clips) — implementation plan

Prepared 2026-11-16. Status: plan only. Nothing has been built, rendered or launched.

## 1. What is being built

A Blender-rendered natural-domain twin of the VBVR training set: **100 training families ×
10,000 clips = 1,000,000 clips**, each clip built from the per-clip generator parameters of
one VBVR training clip.

- **50 families have an eval design.** These are the In-Domain bench families. Their accepted
  Blender eval designs (`outputs/vbvr-domain-transfer-blender-r2`) are transferred to training.
- **50 families have no bench samples and therefore no design.** These need new designs.
  This plan reads "the 50 families which are not in the training set" as these 50 training
  families that are absent from the eval set. The 50 Out-of-Domain bench families stay
  untrained, as in VBVR. If the other reading was meant, section 6 changes and the rest holds.

"One shot" is defined here as: **the bulk render runs once.** Every discovery that forced a
revision of the eval set is moved to a stage that costs at most 200 clips per family, and the
bulk render does not start for a family until that family has passed every gate.

## 2. Why the eval set needed revisions, and what changes

The eval set was rejected as a whole four times (v3 re-skin 08-14, bench500 2,717 videos 09-16,
the 2,500 campaign 09-19, the 514 selected renders 09-21), then repaired family by family until
the 10-26 closure. The causes fall into six groups. Each one maps to a structural change, not to
more care.

| Cause in the eval work | Evidence | Change in this plan |
|---|---|---|
| Bulk rendering started before the owner had seen the look | Four whole-set rejections, about 10 GPU-days each | No family renders more than 200 clips before its design sheet is approved by the owner (gates G3, G4) |
| Task state was recovered from the pixels of the abstract video | 50 of 50 In-Domain families; missing elements in 76 clips / 23 families; binder silently ignored `cells`, `points`, `segments`, `border_alpha` | State comes from the generator parameters in the VBVR parquet (all 100 families, all 1M clips, available locally). Pixels are used only to validate the reading of the parameters |
| Checks passed on clips that were wrong | `validation.json`: 132 passed, 0 failed on a set the owner rejected the same evening; sampled AI review passed 446 of the 514 | Every check must fail its own negative control before it is trusted (section 8.3). Realism is never delegated to a check |
| Defects were fixed per sample by hand | 5 families hard-coded to the five bench samples, 8 with per-sample tables, 15 with a second in-place recovery pass | No per-clip fixes exist at 10,000 clips. A failing clip means a builder fix before the bulk run, or exclusion during it |
| Prompt and video were authored separately | 80 stale or empty prompt rows in round 3; "follow the arrow" with no arrow | Prompt and scene are generated from the same task record, and a lint compares them |
| Cues added for legibility leaked the answer | 78 clips / 19 families; G-3 and O-65 outlines removed at closure | An answer-blind first-frame test: the first frame must be identical under a different answer |

The sixteen defect classes found in the revision records, and the control that covers each,
are in section 8.1.

## 3. Facts the plan rests on

All measured or read on 2026-11-16 unless marked as an estimate.

**Training data**

- Parquet: `outputs/vbvr-1m/inputs/vbvr_data_metadata.parquet`, 1,000,000 rows, 10,000 per
  family, with `metadata_json.parameters` for every clip.
- Parameter coverage: **84 families give the full state and answer, 16 need a solver, none is
  blocked.** The 16: G-12, G-13, G-14, G-15, G-16, G-17, G-18, G-37, G-38, G-44, G-45, G-46,
  G-137, O-15, O-32, O-47.
- Frame count, frame rate and resolution are not in the parquet. From 12,283 staged clips:
  1024², 16 fps in 95 families (10 fps in G-45, O-37, O-66; 2 fps in O-52; 30 fps in G-166),
  mean 57.0 frames, median 50, max 152. That is about **57 million frames** for 1M clips.
- Coordinate conventions differ by family (`[row, col]` in G-12, G-16, G-37, G-45, G-46, O-47,
  O-36; `[x, y]` in G-14, G-15, G-18), and two existing notes disagree on G-16.
- Training parameter ranges exceed the five bench samples (G-5 has 2–4 objects, O-45 has
  lengths 5–8), so an eval design cannot be transferred without generalising it.
- Known source defects: 1,751 clips whose ground truth contradicts the prompt
  (`outputs/vbvr-1m/hf/flagged_clips.csv`), plus per-family issues listed in section 5.3.

**Eval Blender code**

- Every In-Domain family uses one design (`<family>-S1`). All 250 release clips match a local
  `render.json` by hash, so the final builder per family is known.
- Reuse verdict for the 50 builders: **6 take a compact semantic contract, 39 are generic but
  expect pixel-recovered geometry and per-frame arrays, 5 are tied to the five bench samples**
  (G-29, G-43, O-12, O-13, O-14). Table in Appendix A.
- 29 of the 50 In-Domain families still carry AI render flags on 89 clips that the closure did
  not reopen (Appendix A, last column). Whether each still holds in r2 is unverified.
- There is no randomisation of environment, lighting, materials or camera anywhere.
- The asset library is small: 25 HDRIs, 34 PBR sets, 15 custom textures, no imported 3D models.
- The camera record in `render.json` is stale on the generic path (`render_any.py:1927`, no
  `view_layer.update()` before the report).
- `render_any.py` keeps module globals, so it runs one Blender process per clip.
- The working tree has uncommitted edits to `scripts/pilot_real/`. The authoritative builder
  source for each release clip is its frozen bundle, not the working tree.

**Cost**

- Eval settings (1024², Cycles 96 samples, mixed consumer GPUs): median 63.9 s per clip, mean
  79.8 s, median 1.44 s per frame. G-45 is an outlier at 450–1,867 s per clip.
- At eval settings, 1M clips would cost about **22,000 GPU-hours** (computed: 1M × 79.8 s),
  before G-45.
- Eval video averages 0.40 MB per clip at 1024²; first-frame PNGs average 1.2 MB each.

## 4. Decisions needed from the owner

Work that does not depend on these proceeds in parallel. Each has a recommended default.

| # | Decision | Recommendation | Why |
|---|---|---|---|
| D1 | Which 50 families get new designs | The 50 training families with no bench samples | Matches VBVR: Out-of-Domain bench families are never trained on |
| D2 | Clip identity | Reuse the 1M VBVR clip ids and parameters, one natural clip per abstract clip | The generator sources are gone, so new instances would need 100 re-implemented samplers. Reuse also gives paired abstract/natural data and reuses the v8 1M prompt chain |
| D3 | Render quality | 512², Cycles 32 samples with denoising, native frame count and frame rate | Training runs at 384². Section 9 estimates 4,000–7,000 GPU-hours against 22,000 at eval settings. Scenes are stored as frozen specs, so a later 768² re-render is mechanical |
| D4 | Variation inside a family | The eval scene with nuisance variation only: light rotation and strength, prop placement, small camera jitter, non-task material variants | The request is to transfer the same designs. New places triple the design and review load, which is where earlier campaigns failed. Places can be added later without re-rendering what exists |
| D5 | Open flags on eval designs | Fix confirmed defects in the training builder, log them as eval errata, leave r2 frozen | Otherwise a known defect is multiplied by 10,000. Evaluations against r2 are in progress |
| D6 | Source clips that are wrong or ambiguous | Follow the clip; re-solve under the stated rule when the clip contradicts its own prompt or visible physics; exclude only when neither gives a well-posed clip. One signed register per family (section 5.3) | The earlier owner rule was "never silently invent a rule". A register makes each choice explicit once instead of per clip |
| D7 | Exact count | Report the actual count per family; no synthetic top-up in this version | A top-up needs re-implemented samplers. Expected total is above 990,000 (estimate, pending the register) |
| D8 | GPU pool | About 40 generic GPUs of at most 48 GiB, no A100 or H100 | Same pool the 2,500 campaign used; leaves the A100 budget for training |

## 5. Task layer: state from parameters

This phase is CPU-only and removes the largest source of eval defects.

### 5.1 Task record

One typed record per clip, produced by one adapter per family from `parameters`:

- entities with shape class, size, colour and identity
- initial state in canvas coordinates
- an ordered event list (move, appear, recolour, collide, reveal) with times
- the answer state and which entities or marks depend on the answer
- frame count and frame rate
- flags: tie, source defect, diverges from source

The answer logic for 85 families already exists in the Omni training adapters
(`vbvr-omni-train/src/think_gen/omni_train/adapters/`) and in the 1M audit
(`outputs/vbvr-1m/audit/results/`). Port that logic; do not re-derive it.

### 5.2 Solvers and routes

- **Routes that exist only in the video** (G-13, G-14, G-15, G-16, G-17, O-47; most clips have
  several valid routes): recover the clip's own route with `scripts/probe/track_grid_agent.py`,
  as was done for G-12 and G-18 on all 1M clips (5.7 CPU-hours). This needs the 60,000 source
  videos of those six families extracted from the tars. Fall back to a solver with a fixed
  tie-break only where tracking fails, and flag the clip.
- **Deterministic solvers** for the rest (mirror, intersection, tree path, perfect maze,
  elastic bounce, platform path). O-15's simulation already reproduces `final_center` within
  1 px on 10,000 of 10,000.

### 5.3 Source-defect register

One row per family and defect, with the chosen policy (D6) and the affected clip count.
Starting list:

| Family | Defect | Clips |
|---|---|---|
| G-12, G-16, O-47, G-146, O-31, G-30, G-198, G-31 | ground truth contradicts the prompt | 1,751 in total |
| O-21 | recorded candidate is not the first exact fit | 971 |
| G-35 | final leg of the bounce is not specular | 5,797 |
| G-33 | block exits downward through the stack | 5,651 |
| O-38 | objects overlap | 8,036 |
| O-17 | "subtractive" result is brighter than both sources | 2,757 |
| O-55 | a block is hidden in the first frame | 1,241 |
| G-4 | named objects differ from `is_target` | 4,644 |
| G-199 | circles a non-crossing | 787 |
| G-2, O-37, O-53, G-158, O-8, O-10 | no visible change | 320, 168, 845, 74, 276, up to 1,947 |
| G-134 | truncated source clips | 42 |

G-35, G-33 and O-38 matter most: a physically staged scene makes the source's violation
visible, so "follow the clip" there renders wrong physics realistically.

### 5.4 Timing

Event timing is a per-family constant of the lost generators, not a per-clip parameter.

1. Scan frame count and frame rate for all 1M clips from the tar headers (also needed for any
   1M training run).
2. Per family, fit the animation timing (frames per move, easing, hold lengths) on 20 tracked
   source clips and test it on 180 others.
3. Natural clips keep the source clip's frame count and frame rate.

### 5.5 Gate G1 — the task record reproduces the source

On 200 clips per family, with the source first frame, final frame and video:

- A flat 2-D rasteriser draws the record's first and final state. Entity count must match
  exactly; positions within 4 px at 1024²; colours within the source palette.
- Predicted frame count equals the source's on at least 99% of clips.
- Tracked source trajectories and predicted trajectories agree to a median of 6 px per frame.
- Every `[row, col]` versus `[x, y]` convention is asserted by this test, not by a note.

Thresholds are starting values, to be calibrated on families whose record is known to be right
(G-12, G-18, O-15). A family that fails G1 does not enter design work.

## 6. Design layer

### 6.1 Builder contract

Every family has one builder with one signature: task record, staging layout and a seed in;
Blender scene and a scene manifest out. The manifest lists every task entity with its role,
its expected world transform per key frame, its identity colour, the first frame at which it
is visible and whether it depends on the answer; plus camera, lights and colour management.
The verifier works from the manifest and from render passes, never from colour keys.

Rules that apply to all 100 builders:

- No module globals; one Blender process renders many clips, with the environment built once
  per family and only the task objects replaced per clip.
- No sample-indexed tables, no asserts on object counts, no fixed palettes. Counts, sizes and
  colours cover the full parameter range found in the parquet for that family.
- Props are placed by a layout solver that keeps them out of the swept volume of every task
  entity and out of the camera's line of sight to it. Fixed prop positions caused collisions
  and occlusions in G-13 and G-131.
- Colour-identity families use a neutral view transform and matte, uniquely named materials
  per mark. The AgX wash-out and the G-167 material-name collision both came from sharing.
- The camera is recorded after `view_layer.update()`.
- Natural prompts are templates in the prompt module, not strings inside builders.

### 6.2 Transferring the 50 eval designs

The eval builders already consume one input shape: canvas geometry at 1024 px plus per-frame
arrays. The least-change port keeps the scene construction code, which is what makes the look
the same, and replaces only the source of that input.

1. **Recover the exact source** of each family's builder from its frozen bundle and the
   closure patch, not from the working tree.
2. **Synthesise the builder's input from the task record**: geometry from parameters,
   per-frame arrays from the timing model. The 39 "needs state adapter" families need only
   this plus the rules in 6.1.
3. **Generalise** the builders that assume the bench samples: object counts (G-194 = 2,
   G-3 = 6, O-44 = 4), G-51's five-colour palette, O-37's fixed framing bounds, O-18's angle
   labels, G-18's exactly-two-waypoints assert, O-23/O-24's physics constants.
4. **Rebuild the five sample-specific families** (G-29, G-43, O-12, O-13, O-14) against the
   same look: charts drawn from data instead of a source raster, furniture from parameters
   instead of a hash table, analogy shapes from parameters instead of index-5 lists.
5. **Cut G-45's cost** (450–1,867 s per clip at eval) before it enters the bulk run.
6. **Audit the open flags** (Appendix A) against r2 frames and apply D5.

**Gate G2 — the port is the same design.** The ported builder still accepts the eval
`input.json`. Re-render first, event and last frame of the five bench samples through it and
compare with the release frames (structural similarity above a calibrated bar, same object
inventory, camera within 0.5°). Then render 8 training clips at the parameter extremes
(fewest and most objects, smallest and largest sizes, longest clip) and check them
automatically (section 8) and by eye beside the eval frame.

### 6.3 New designs for the 50 no-bench families

This is the part with the most owner judgement, so it gets the earliest and smallest gates.

**Standard.** The six owner gates of 2026-09-22 (`docs/owner-review-acceptance.md`):
recognisable real objects, readable framing, destinations, physical consistency, source
fidelity, credible setting. The accepted eval set is the visual reference. Standing rules: no
abstract shapes anywhere; an oblique perspective camera unless the family reads better
otherwise; no people or hands; a mark is a physical carrier that is present but unlit on every
candidate from frame 0.

**Starting material.**

- 23 of the 50 are already matched to settings S01–S30 in
  `docs/blender-natural-2500-reference-guide.md`.
- 35 have an Omni composite design. These are 2-D, mostly top-down and unreviewed, so they are
  idea sources only.
- Owner direction exists for two: G-33 "an actual jenga set", G-34 a factory or workshop with
  factory objects and background detail.
- About 20 are mechanical siblings of an In-Domain family (G-133 of G-131, G-36 of G-21, G-17
  of G-15, G-14 of G-13, G-46 of G-45, G-40 of G-25, G-22 of G-39, G-30 and G-27 of G-29, G-32
  and G-44 of G-31, G-35 and G-48 of O-15). A sibling may reuse the In-Domain environment with
  its own object kit.

**Separation rule.** A new training design must not reuse the environment and object kit of
any of the 50 Out-of-Domain eval designs. Otherwise the Out-of-Domain bench is no longer
unseen on the visual axis. Twelve training families have an Out-of-Domain near-twin and need
deliberate distance: G-165 (G-222 tangent point), G-166 (G-223 horizontal lines), G-137
(G-136 overlapping area), G-195 (G-168 nearest-to-square rectangle), G-199 (G-169 segment
intersections), G-200 (G-160 largest value), O-1 (O-2 pigment mixing), O-66 (O-65 animal
sorting), G-37 and G-38 (O-49 symmetry), O-3 and O-4 (O-5, O-58–O-61 symbol edits).

**Process per family.**

1. Brief: the seven items of the reference guide (task fit, primary object, setting, context,
   protected state, sibling distinction, physical limits), plus the parameter ranges and the
   defect register rows.
2. Three candidate concepts in one paragraph each; reject any whose object cannot physically
   do the motion. "Physical analogy makes no sense" caused 19 full redesigns in the eval work.
3. Build the chosen concept on the shared library. New objects are modelled procedurally or
   taken from the vetted CC0 sources (Poly Haven, ambientCG); the asset library must grow,
   since 50 new families cannot share 26 environments without looking alike.
4. Probe render on a cluster pod: first, event and last frame for 8 clips at the parameter
   extremes.
5. Automatic checks (section 8) and a scene-naming probe: a vision model is asked what place
   and objects it sees; "a diagram" or a wrong place fails.
6. **Gate G3 — owner design sheet.** One page per batch of about 10 families, each with the
   source clip, the 8 probe clips and the natural prompt, and an approve / revise / replace
   verdict stored on the page. Nothing beyond 200 clips renders for a family without approval.

Families expected to be hard, to be scheduled first so that a replacement concept has time:
G-6 (resizing a solid object), O-87 (diffusion must be simulated), O-83 (planar warp), G-26
(identity through swaps), G-49 and G-50 (contours and spurious edges), O-17 (source rule is
not physical).

Seed concepts for all 50 are in Appendix B. They are seeds, not designs.

## 7. Prompts

- One template per family. In-Domain families start from the reviewed r2 Blender prompts;
  new families start from the v8 training prompt with the design's object vocabulary.
- Slots are filled from the task record, so the prompt cannot name an entity, colour or cue
  the scene does not contain.
- The v8 rules carry over: no dynamics narration, no outcome, no procedure; referential
  fields stay even when the frame shows them.
- Lint on all 1M: every noun and colour in the prompt maps to a manifest entity; no answer
  field appears in the text; length within the 512-token umT5 budget.
- Paired blind A/B (`scripts/probe/blind_ab.py`) on every family whose natural template adds
  an instance-varying slot that v8 did not have: two draws, live unchanged-prompt controls,
  nothing called a leak or a fix under a two-draw mean of about 0.15.

## 8. Verification

### 8.1 Defect classes and their controls

| # | Defect class from the eval records | Prevented by | Checked by |
|---|---|---|---|
| 1 | Task objects are primitives or extruded polygons | Design standard, object kits | Owner sheet G3; scene-naming probe |
| 2 | Setting not actually present | Design standard | Owner sheet G3; scene-naming probe |
| 3 | Diagram camera, mover tiny | Per-family camera, framing solver | Projected size of every task entity at least 24 px at 512² on every key frame |
| 4 | State recovery dropped elements | State from parameters | G1 entity-count equality; per-clip mask count equals record count |
| 5 | Tracker artefacts became objects or motion | No tracker in the render path | Per-frame speed against the timing model; no jump above 3× the model speed |
| 6 | Outcome, order or timing wrong | Motion generated from the event list | Final-state readout from object masks equals the answer; event order on key frames |
| 7 | Added cue leaks the answer | Manifest marks every answer-dependent entity | Answer-blind first frame: build with a different answer, first frames must be identical |
| 8 | Marker missing, misplaced or ambiguous | Markers are manifest entities with targets | Marker mask centroid within tolerance of its projected target; visible fraction at least 0.9 |
| 9 | Colour identity washed out | Neutral transform, matte unique materials, albedo calibration | Per-entity colour from the mask within a calibrated distance of its identity, and distinct from every entity it must be told apart from |
| 10 | Shape, fill or count differs | Kits declare which shape classes they can carry | Mask silhouette against the declared class; hollow and solid checked by hole count |
| 11 | Interpenetration, merging | Layout solver, swept volumes | Swept-collision test on the manifest before render |
| 12 | Occlusion or cropping | Layout solver, framing solver | Ray-cast visibility of every task entity on every key frame; frustum margin |
| 13 | Physical analogy makes no sense | Concept stage rejects it | Owner sheet G3 |
| 14 | Prompt and video disagree | One task record feeds both | Prompt lint (section 7) |
| 15 | Defect inherited from the source | Defect register | Register policy applied and counted per family |
| 16 | Pipeline and material faults | Frozen bundle, unique material names, no coplanar faces in library parts | Bundle hash in every output; black-frame and blank-frame test; canary shard |

### 8.2 Where each check runs

- **Before render, CPU, all 1M:** task record validity, defect policy, prompt lint.
- **Dry build, no render, all 1M:** frustum, projected size, swept collision, ray-cast
  visibility, answer-blind manifest comparison. Run inside the worker just before the render so
  a failing clip costs no render time.
- **After render, all 1M:** decode, frame count, frame rate, resolution, black and blank
  frames; object-index pass on first, event and last frames for mask count, position, colour,
  silhouette and final-state readout; first frame differs from last where the task requires a
  visible change.
- **Sampled:** full-frame mask checks on 2% of clips; AI visual review on 50 clips per family
  (Gemini for the bulk, calibrated and spot-checked here, per the owner's rule).

### 8.3 Controls on the checks themselves

Before a check gates anything it runs on a control battery per family:

- positives: the 8 probe clips approved at G3 must pass
- negatives, each rendered from a mutated task record: wrong answer, one entity removed, two
  identities swapped in colour, one entity occluded by a prop, one entity out of frame, an
  answer-derived cue shown at frame 0
- nuisance: a different seed for lights and props must not change any verdict

A check that passes its matching negative is removed or fixed, not tuned around. Because the
overall verdict is a conjunction, compute the required per-check pass rate from the target
yield before the pilot (`p = target ** (1 / checks)`), as the bench500 gate compounding showed.

### 8.4 Gates

| Gate | Scope | Passes when |
|---|---|---|
| G1 | Task record, 200 clips per family | Section 5.5 |
| G2 | Ported eval design | Eval regression holds; 8 extreme clips pass section 8 |
| G3 | Every design | Owner approves the design sheet |
| G4 | Pilot, 200 clips per family | At least 98% of clips pass every check; zero confirmed answer-invalidating defects in AI review of 50; control battery clean |
| G5 | Canary, first 100 clips of the bulk run per family | Same as G4 on the production bundle |
| G6 | Bulk, per family | Rolling failure rate stays under 2%; otherwise the family halts and the rest continue |

A family below 98% at G4 gets a builder fix and a new pilot. The gate is not relaxed to admit it.

## 9. Rendering at scale

**Settings (D3).** 512², Cycles with 32 samples, adaptive sampling and denoising, bounces as
in eval with transmission raised for glass families, H.264 yuv420p with faststart, native frame
count and rate. Static frames are rendered once and reused, as the eval code already does.

**Cost estimate, to be replaced by a measurement.** Eval frames cost a median 1.44 s at
1024² and 96 samples. Pixel-samples drop by 12×, but scene sync, denoising and encoding do
not, so the working estimate is 0.25–0.45 s per frame: **4,000–7,000 GPU-hours** for 57M
frames. On 40 GPUs that is 4–8 days of wall time. The pilot (gate G4) measures seconds per
frame per family at three settings; the bulk run is sized from that, and if it exceeds
8,000 GPU-hours the fallbacks are 24 samples, EEVEE for families without glass or caustics,
and 384².

**Worker.**

- A prebuilt image with Blender 4.3.2 and the frozen bundle, so pods do not install or
  unpack anything at start.
- One persistent Blender process per worker; two or three per GPU, sized from measured
  utilisation (eval median was 66% with one or two). Nautilus policy: GPU above 40%, CPU and
  memory above 20% of requests, limits within 20% of requests.
- Generic `nvidia.com/gpu`, at most 48 GiB, no A100 or H100, no priority class, no
  tolerations, known-bad hosts excluded by affinity, a CUDA start-up guard before any claim.

**Queue.**

- 10,000 shards of 100 clips (100 per family). An Indexed Job maps its index to a shard list;
  a shard is done when its marker file exists, so resume is automatic and there are 10,000
  markers rather than a million claim directories on CephFS.
- A worker writes to node-local scratch and publishes one tar per shard plus one parquet of
  sidecar rows (manifest, check results, hashes, seed, bundle hash). No per-clip files on the
  PVC.
- Seeds are a hash of family, clip id and bundle version; the bundle hash is stored in every
  row. No code change reaches a running family; a fix is a new bundle for a halted family.

**Storage (estimate).** 150–250 GB of video at 512², extrapolated from 0.40 MB per clip at
1024². First frames are decoded from the video at training time rather than stored as PNG,
which would add about 300 GB. Confirm free space on `think-gen-outputs-pvc` in phase 0.

## 10. Phases

Durations are estimates for planning, not commitments. Phases 3 and 4 run in parallel after
phase 2, and the critical path is owner review of the 50 new designs plus the bulk render.

| Phase | Work | Exit | Estimate |
|---|---|---|---|
| 0 | Decisions D1–D8; freeze the two family lists; extract 200 reference clips per family; scan frame counts for 1M; check PVC space and GPU pool | Decisions recorded | 2 days |
| 1 | Task records, solvers, route recovery, defect register, timing models | G1 on 100 families | 1–1.5 weeks |
| 2 | Framework: builder contract, shared library, persistent worker, verifier, control battery, shard queue. Four pathfinder families end to end: O-53 (parametric-ready), G-15 (thin adapter), O-23 (physics), O-12 (sample-specific) | G2 and a 200-clip pilot on the four | 1.5–2 weeks |
| 3 | Port the other 46 eval designs; open-flag audit | G2 on 50 families | 2–3 weeks |
| 4 | Design and build the 50 new families, hard ones first | G3 on 50 families | 3–4 weeks |
| 5 | Pilot: 200 clips × 100 families; throughput measurement; prompt A/B | G4 on 100 families; measured cost forecast | 1 week |
| 6 | Bulk render with canary and stop rules | G5, G6; 1M minus exclusions | 1–2 weeks wall |
| 7 | Release: assemble, checksums, `metadata.csv`, pairing index to VBVR ids, known-issues list, dataset card, private upload, `experiments.md` entry | Release verified against its manifest | 3 days |

Agents do the per-family adapter, port and build work from one brief each, as in the Omni
training pipeline; the framework, the briefs, the control battery and the review of every
family's gate evidence stay with the lead session.

## 11. Code and data layout

- New worktree `../vbvr-blender-train`, branch `blender-train-1m`. Nothing in the frozen r2
  release, the eval scene modules or the other worktrees is edited.
- Package `src/think_gen/blender_train/`: `task/` (records, adapters, solvers), `stage/`
  (input synthesis, timing, layout), `designs/<family>.py`, `lib/` (environments, kits,
  materials, camera), `render/` (worker), `verify/` (checks, controls), `prompts/`, `cluster/`
  (shards, jobs), `release/`. Tests under `tests/blender_train/`.
- PVC root `/outputs/blender-train-1m/`: `bundle/<sha>/`, `shards/<family>/<nnn>.tar`,
  `sidecar/<family>/<nnn>.parquet`, `pilot/`, `controls/`, `review/`.
- Release layout mirrors VBVR (`<generator>/<task>/<sample>/video.mp4`) with
  `Wan2.2-TI2V-5B/metadata.csv` (`video,prompt`), so the existing trainer and NVMe staging
  work unchanged.
- All Blender rendering, probes included, runs on cluster pods.

## 12. Risks

| Risk | Signal | Response |
|---|---|---|
| Owner review of 50 new designs is the bottleneck | G3 batches waiting | Batch pages of 10; hard families first; sibling reuse where the owner agrees |
| A ported design does not generalise beyond the five bench layouts | G2 extreme clips fail or look wrong | Rebuild that builder's layout stage; treat as a new design if the look changes |
| Timing model does not match the source generator | G1 frame-count or trajectory test fails | Take per-clip timing from the source video for that family (needs its 10,000 videos) |
| Render cost above estimate | Pilot measurement | Fallback settings in section 9; reduce samples before resolution |
| Checks pass wrong clips | A control negative passes | The check does not gate until fixed; affected families return to pilot |
| Realism judged insufficient at 512² and 32 samples | Owner sheet rendered at production settings | Probe renders for G3 use the production settings, so this surfaces before the bulk run |
| Visual overlap with Out-of-Domain eval designs | Separation rule audit | Automatic comparison of environment and kit ids against the 50 Out-of-Domain cards |
| Training-set scenes memorised (one room per family) | Downstream: In-Domain gain without Out-of-Domain gain | D4 variation now; place variants as a later addition |

## 13. What this plan does not cover

- Training WAN on the result, and the evaluation design for it.
- A photoreal (Omni) pass over the Blender clips.
- Natural-domain EvalKit support, which today covers two families.
- Any change to the frozen eval release beyond logging errata.

## Appendix A — the 50 In-Domain families

Port class: **P** parametric-ready, **A** needs state adapter, **S** sample-specific rebuild.
Params: **F** full, **NS** needs solver or route recovery. Flags: clips with open AI render
flags in r2 (unverified).

| Family | Port | Params | Motion in eval builder | Generalise or fix | Flags |
|---|---|---|---|---|---|
| G-3 | P | F | planned pick-and-place | six-guide assert | – |
| G-5 | A | F | path replay | shape polygon input | 1 |
| G-8 | A | F | path replay | – | 2 |
| G-9 | A | F | static, highlight | – | – |
| G-13 | A | NS | path replay | route recovery; room-fitted span | – |
| G-15 | A | NS | path replay | route recovery | 1 |
| G-16 | A | NS | path replay | route recovery; convention | 5 |
| G-18 | A | NS | path replay | two-waypoint assert; cropping flag | 5 |
| G-21 | A | F | cloth simulation | occluder inputs | 5 |
| G-25 | A | F | path and angle replay | – | 1 |
| G-29 | S | F | static, mark | chart from data, no source raster | 2 |
| G-31 | A | F | path replay | – | – |
| G-39 | A | F | static, alpha | – | 1 |
| G-41 | A | F | path replay | 262 s per clip at eval | – |
| G-43 | S | F | static, highlight | furniture from parameters | 5 |
| G-45 | A | NS | centroid replay | cost; standalone scene | 5 |
| G-51 | A | F | static, reveal | five-colour palette | 4 |
| G-131 | A | F | static, mark | prop occlusion | – |
| G-134 | A | F | static, mark | – | – |
| G-138 | A | F | static, mark | kit renders every shape as an oval | 5 |
| G-158 | A | F | static, mark | hollow flag | 2 |
| G-194 | A | F | path replay | two-object assert | – |
| O-10 | A | F | step changes | per-sample constant; outline styles | 5 |
| O-12 | S | F | state replay | colour map, index-5 list | 2 |
| O-13 | S | F | state replay | shape tuples by index | 3 |
| O-14 | S | F | state replay | shape tuples by index | 5 |
| O-15 | A | NS | path replay | trail element missing | 5 |
| O-16 | P | F | interpolated | – | 1 |
| O-18 | A | F | ray replay | angle labels per sample | – |
| O-19 | P | F | interpolated | – | – |
| O-21 | A | F | interpolated | defect register (971) | – |
| O-23 | A | F | rigid-body simulation | physics constants; outcome assert | 3 |
| O-24 | A | F | rigid-body simulation | physics constants; outcome assert | – |
| O-25 | A | F | keyframes from poses | brick contract from parameters | 2 |
| O-29 | A | F | planned from events | – | – |
| O-30 | A | F | path replay | – | – |
| O-31 | A | F | path and size replay | defect register | – |
| O-32 | A | NS | path replay | builder ignores platforms | – |
| O-33 | A | F | static, timed colour | – | 3 |
| O-34 | A | F | growth replay | hand-tuned digits and reveal frames | 5 |
| O-36 | A | F | path replay | convention | 1 |
| O-37 | A | F | emission keys | fixed framing bounds; extra cue | 5 |
| O-38 | A | F | fade | overlap policy (8,036) | 2 |
| O-44 | P | F | rotor angles | fixed 2×2 layout to verify | – |
| O-45 | A | F | static, reveal | lengths 5–8 | 2 |
| O-47 | A | NS | tile path replay | move recovery | – |
| O-52 | A | F | signal timeline | – | – |
| O-53 | P | F | hour angles | – | – |
| O-55 | P | F | camera orbit | hidden-block clips (1,241) | 1 |
| O-75 | A | F | level replay | – | – |

## Appendix B — the 50 families that need a new design

Seeds only. "Avoid" names an Out-of-Domain eval design that must not be reused.

| Family | Task | Params | Seed concept | Note |
|---|---|---|---|---|
| G-1 | object trajectory | F | putting corner or toy car on a marked floor | S04 |
| G-2 | reorder objects | F | books on a shop display | S06; 320 no-change clips |
| G-4 | identify objects | F | produce on a market grading tray, ring lights | 4,644 label mismatches |
| G-6 | resize object | F | dough or inflatable; needs a real resizing mechanism | hard |
| G-7 | return to correct bin | F | recycling bins | – |
| G-11 | object reappearance | F | museum cart behind a partition | S18; sibling of G-21 |
| G-12 | grid, collect awards | NS | warehouse picking aisle | S15; routes already tracked |
| G-14 | grid, colour sequence | NS | sibling of G-13 | route recovery |
| G-17 | grid, avoid red block | NS | sibling of G-15 | route recovery |
| G-19 | sort by rule | F | confectioner's counter | S09 |
| G-22 | attention shift, same | F | sibling of G-39 | – |
| G-26 | maintain identity | F | cups swapped on a bar counter by a mechanism | hard |
| G-27 | read the chart | F | sibling of G-29, printed table on a desk | – |
| G-30 | chart extreme, no data | F | sibling of G-29 | 7 flagged |
| G-32 | undirected graph | F | sibling of G-31; owner asked for real roads | – |
| G-33 | visual jenga | F | an actual Jenga set (owner) | 5,651 unphysical exits |
| G-34 | object packing | F | factory tote with factory parts (owner) | – |
| G-35 | hit target after bounce | F | billiards bank shot | 5,797 non-specular |
| G-36 | occlusions, horizontal | F | sibling of G-21 | S13 |
| G-37 | symmetry, random | NS | ceramic mosaic restoration | S22; avoid O-49 |
| G-38 | symmetry, shape | NS | mosaic or tile inlay | avoid O-49 |
| G-40 | combined objects spinning | F | sibling of G-25 | – |
| G-44 | breadth-first search | NS | sibling of G-31 | – |
| G-46 | keys and doors | NS | sibling of G-45 | – |
| G-48 | multiple bounces | F | bearing inspection station or air hockey | S01 |
| G-49 | complete missing contour | F | rope or wire on a pegboard | hard |
| G-50 | suppress spurious edges | F | chalk lines on a cutting table | hard |
| G-132 | fragment for gap | F | stained-glass assembly | S20 |
| G-133 | next figure, decreasing | F | sibling of G-131 | – |
| G-137 | figure in overlap | NS | printmaking overlays | avoid G-136 |
| G-141 | polygon with most sides | F | die-cut gaskets or road signs | S21 |
| G-143 | box with most dots | F | seed trays or egg cartons | dot positions not recorded |
| G-146 | circle all squares | F | pastry cut-outs | S23; 49 flagged |
| G-162 | twelve o'clock arrows | F | wall of clocks or compasses | S30 |
| G-163 | identify one and nine | F | house-number tiles | – |
| G-165 | mark tangent point | F | wheels or hoops on a rack | avoid G-222 |
| G-166 | highlight horizontal lines | F | pencils or rails on a workbench | avoid G-223; 30 fps |
| G-195 | nearest 2:1 rectangle | F | bricks or timber offcuts | S10; avoid G-168 |
| G-198 | right-angled triangles | F | set squares on a drafting table | 255 degenerate |
| G-199 | line intersections | F | crossed cords on a map board | avoid G-169; 787 wrong circles |
| G-200 | circle maximum value | F | price tags or a scoreboard | avoid G-160 |
| O-1 | colour mixing | F | coloured lamps on a screen, not paint | sibling of O-16; avoid O-2 |
| O-3 | symbol reordering | F | letter tiles on a rack | avoid O-58–O-61 |
| O-4 | symbol substitution | F | fridge magnets or type blocks | avoid O-58–O-61 |
| O-7 | shape colour change | F | sibling of O-10–O-14 | – |
| O-8 | shape rotation | F | sibling of O-10–O-14 | 276 no-change clips |
| O-17 | colour subtraction | F | colour filters on a light table | S26; source rule not physical |
| O-66 | animal colour sorting | F | toy animals on a shelf | avoid O-65; 10 fps |
| O-83 | planar warp | F | projector on a tilted screen | hard |
| O-87 | fluid diffusion | F | dye laboratory wet bench | S29; needs simulation |

## Implementation status — 2026-11-16 (phases 0–2, pathfinders)

Working assumptions: the recommended defaults for D1–D8 (section 4), none confirmed by the
owner yet. Worktree `../vbvr-blender-train`, branch `blender-train-1m`; code in
`src/think_gen/blender_train/`, scripts in `scripts/blender_train/`, tests in
`tests/blender_train/`, PVC root `/outputs/blender-train-1m/`.

**Built**

- Task layer: `record.py` (per-frame entity tracks in source canvas coordinates),
  `params.py` (parquet + v8 prompts, per-family caches), adapters for O-53, G-15, O-23, O-12,
  `adapters/grid.py` (BFS routes, constant-speed cell paths) for the grid families.
- Gate G1 (`gate_g1.py`): per-frame raster vs source — entity colour agreement, largest
  unexplained blob, frame count — with four negative controls per clip (drop, shift, late,
  recolor). Controls exposed two blind spots during development (a full-dial disc
  explaining every pixel; thin-stroke registration), both fixed.
- Render runtime (`blender/runtime.py`): one Blender process per shard, scene reset per
  clip, cached frames for repeated states, flat Workbench mask pass on key frames, manifest
  with camera, projected anchors and audit. Designs reuse the vendored eval scene code
  (`blender/vendor_eval_r2/`, closure bundle `b463e186…`) through two shared runners,
  `designs/generic.py` (card path of `render_any`) and `designs/review.py`
  (`review_closeups.render`), so a ported family only synthesises its eval input.
- Cluster (`cluster.py`, `pod_worker.py`): reproducible source bundle by sha, shard files,
  Indexed Job, `.done` markers for resume; clip failures are recorded, not retried. Pods
  unpack a pinned runtime-libs snapshot instead of running apt (6+ min on some nodes).
- Verifier (`verify.py`, `scripts/blender_train/fetch_verify.py`): media, visibility and
  size, anchor-on-mask, frame margin, hidden-before-reveal, relative colour identity on
  declared colour-carrying parts, O-23 fall order; anchor checks carry their own negative
  controls (size-aware shift, swap).

**Measured**

| Family | G1 (200 staged clips) | Facts recovered from parameters + source |
|---|---|---|
| O-53 | 200/200, 0 blind controls | 120 frames; linear sweep frames 11–107; `number_style` not drawn by the source |
| G-15 | 200/200, 0 blind controls | BFS order L,U,D,R reproduces 200/200 tracked routes (155 tied); frames = 20 + 5·moves |
| O-23 | 200/200, 0 blind controls | 20°/frame about the centre from 10 + 4k; frames = 30 + 4·(trunk + longest falling run); piece size not in parameters; gap is a 31 px X, not a distance |
| O-12 | 198/200, 0 blind controls | fixed layout; colour then scale reveal at 10/30/50; 20-symbol outline library from largest-scale observations (crescent by fill colour); compound symbols carry internal outline seams; 2 residual small T-shapes |

Render cost at 512², 32 spp (manifests, V100 / RTX 2080 Ti / A10 nodes): 0.24–0.48 s per
frame including build, physics and mask pass; GPU utilisation 42–68 % with one Blender
process per pod.

Render probes on the final design versions (8 clips each): O-53 8/8, G-15 8/8, O-23 8/8,
O-12 8/8 (run o12-probe5, final library); zero blind verifier controls.

**Found by the probes and fixed before scale**

- Mask colours were written linear and read as sRGB (0 px masks) — sRGB→linear on assignment.
- The image's conda ffmpeg lacks libx264; the apt snapshot first missed `/etc/alternatives`.
- O-23 branch yaw sign was mirrored: every clip refused by the outcome check, none shipped.
  Long chains then still moved at the clip end; time scale 1.6→1.8, settle 2 mm/frame.
- G-15 robot at the eval's 0.62 cell spans 20–23 px at 512² (defect class 3) — 0.78 cell.
- O-12 colour identity sampled the steel grinder head — designs now declare colour parts.
- O-53 design had re-added the clock time the v8 prompts removed — prompts now start from
  v8 text with must-match phrase rules.
