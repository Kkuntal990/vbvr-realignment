# natural-2500 — 100 families x 5 samples x 5 natural variants

**Owner request, 2026-09-17:** for every family, design five variants with real depth — objects,
background, extra props — each a *different* theme, background and object set, staged so it looks
like a natural setting; then render them in Blender. 500 source samples x 5 = **2500 videos**. The
sixteen design previews of the same day (`../vbvr-realignment/outputs/design-previews-v2-20260917/`)
are the detail standard.

## Why the previous route was rejected

The first bench500 route rendered 2,390 videos and the owner's verdict was *"our videos are not
good enough"*. The mechanical causes, measured, not guessed:

| cause | anchor |
|---|---|
| one primitive per object, no parts, no bevels | `archetypes.py` — 20 v1 archetypes, `Ball` is `sphere_geometry` + a roughness |
| micro-bevel and surface wear are switched **off** on answer surfaces | `blender_engine.py:2067-2074` |
| scanned ground textures replaced by flat colour when the tint gain leaves [1/2, 2] | `environments.py:713-720` |
| patterned scans banned near answer surfaces | `engine_geometry.py:1344` |
| props forcibly desaturated, saturation capped 0.25 | `environments.py:1275-1277` |
| 105 mm quasi-orthographic camera, framed by constraint solve | `blender_engine.py:82`, `engine_geometry.py:299` |
| every reseed constraint was written to pass a gate: nothing in the play area, no props, no reflections, matte, dark neutral grounds, locked camera | `docs/bench500-reseed-constraints.md` |

The owner's rule follows from it: **a staging is judged first by whether a person would recognise
the place and the things in it, and only then by gate scores. If a constraint makes the scene less
recognisable, the constraint changes, not the scene.**

## What this campaign keeps and what it replaces

**Keeps** — everything that makes the answer provable: `extract_state.py` (state.json + masks.npz,
480/500 round trips passing), the binding logic in `compile_plans.bind_layers`, the ID-pass identity
checks, the units/shards/K8s orchestration, and the answer-preservation discipline.

**Replaces** — the staging layer: the object catalogue, the environment catalogue, the design cards,
and the parts of the gate that punish realism rather than measure the answer.

## The pipeline this campaign rides

```
bench clip ─► extract_state.py ─► state.json + masks.npz          (unchanged, already done for 100 families)
design pass ─► designs/<F>.json ─► cards v2 (configs/bench500/families/<F>.json, schema bench500-card/v2)
        └─► compile_plans.py ──(schema v2)──► real_compile.compile_sample_v2 ─► plans/<F>/<S>/<d>.json
                └─► blender_engine.py + proc:<key> objects ─► renders/<F>/<S>/<d>/
                        └─► gate_render.py / gate_real.py ─► gates/ ─► sheets ─► review
```

Card v2 dispatch already exists (`compile_plans.py:79`), and `archetypes.py:1971` already injects
`proc:<key>` objects into the registry, so the campaign is an extension of a live path, not a fork.

## Stages

| # | stage | artefact | status |
|---|---|---|---|
| 0 | campaign inventory: 100 families, 500 samples, measured task + motion invariants | `outputs/blender-natural-2500-20260917/planning/family-inventory.{json,md}` | **done** |
| 1 | design contract, validator, worked exemplar | `docs/natural-2500/DESIGN-SPEC.md`, `scripts/natural2500/design_io.py`, `designs/O-24.json` | **done** |
| 2 | design packets, one per family | `outputs/blender-natural-2500-20260917/packets/<F>.md` | **done** |
| 3 | reference sweep (36 sources) + master catalogue: **98 environments, 186 objects** | `docs/natural-2500/vocabulary-research.md`, `vocab/*.json` | **done** |
| 4 | allocation: 500/500 slots, all 98 places used, 130 objects, 5 distinct categories in every family | `allocation/allocation.json`, `allocation/slots/<F>.md` | **done** |
| 5 | design pass: 5 rich variants x 100 families | `designs/<F>.{json,md}` | wave 1 (10 hard-case families) running |
| 6 | catalogue build: 238 object descriptors validate; 98 environment descriptors and the first 12 rich builders in progress | `configs/bench500/{objects,environments}/`, `scripts/bench500/rich_geometry.py` | in progress |
| 7 | cards v2 generated from designs; plans compiled | `configs/bench500/families/<F>.json`, `plans/` | pending |
| 8 | gate adaptation (silhouette→embodiment, colour off albedo, mark carriers) | `docs/natural-2500/GATE-ADAPTATION.md` | plan in progress |
| 9 | pilot render + owner review | `pilot-realv2/`, review gallery | running |
| 10 | full render, 2500 units, 160 shards | `/outputs/bench500-blender/renders/` | pending |

## The two facts that shape the schedule

**Render cost.** Measured over 1,813 prior units: median 244 s, mean 345 s per video, so 2500 units
is **≈ 239 GPU-hours**. At 40 consumer GPUs that is roughly 6-7 hours of wall clock, plus gating.

**Gate compounding — corrected 2026-09-17.** The "median 6 marks, 55% clearing, ~2.8% of
candidates" figure quoted earlier came from a *calibration* pass, not from the shipped corpus. Measured
over the 1,813 gate records actually on disk: a candidate carries a median of **11 gated layers and
36 measured marks** (7 of them visibility), per-mark clearing is **0.976 visibility / 0.986 colour /
0.913 thin-mark**, and the observed candidate pass rate is **75.5%**. The arithmetic still binds, it
just binds harder: `p_required = target^(1/marks)` at 37 marks is **0.9940** for an 80% candidate
target and **0.9986** for 95%, against a measured instrument ceiling of 0.9985. Nine families —
G-41, O-33, G-24, O-30, G-25, O-23, O-85, O-38, G-15 — cannot reach 0.80 at **any** staging quality
on the thin-mark test alone, so their marks must be promoted to solids or given carriers before a
render pass is commissioned, not after. Splitting the gate into an answer veto and an appearance
report lifts the projected yield on 2500 from 62.3% to 74.2% — about 300 more usable videos.

**One hard scheduling constraint:** the campaign's colour read must come off a `DiffCol` albedo AOV,
nothing writes that AOV today, and it **cannot be recovered retroactively**. The engine diff has to
land before the render pass, not after.

## Reading order for anyone joining

1. `DESIGN-SPEC.md` — the contract every design satisfies.
2. `DESIGNER-BRIEF.md` — what a design agent is told.
3. `BUILDER-BRIEF.md` — how a rich procedural object is implemented.
4. `VOCAB-SCHEMA.md` — the closed catalogue's shape.
5. `../real-v2/SPEC.md` — the 16 decisions the object/environment layer already inherits.

## What the literature settled, 2026-09-17

**VIPE (arXiv:2607.25537, DeepMind) is this experiment, published**, with Wan2.2-TI2V-5B among its
models under test. Three of its results bind this campaign, and all three are in
`docs/natural-2500/vocabulary-research.md` section 1:

1. Its **unnatural-texture control** — 3D geometry with unrealistic texture — showed *no significant
   difference* from the abstract baseline. "3D alone is insufficient" is our own rejected route,
   measured by someone else. Any diversity plan that is a texture swap is already refuted.
2. **They gave up on grids too**: all 20 of VIPE's Maze themes are rendering styles rather than
   places, and MazeBench measures Claude Sonnet 4.6 at 6/100 on maze images against 80/100 on the
   same mazes as text. Grid and maze families are extraction-limited; ship them as declared
   predicted-null arms and keep their grids crisply legible.
3. **Bongard-RWR is the counterexample and must be cited, not discovered by a reviewer**: re-staging
   into real photographs made models worse (GPT-4o 17/100 -> 5/60). Reconciling read: realism helps
   dynamics simulation and hurts relational induction, which splits our families into a VIPE side
   (O-15, O-24, O-75, O-62, O-273) and a Bongard side (Raven's, Venn, sorting, analogy).

Physics-IQ adds that visual realism is uncorrelated with physical understanding (r = -0.46,
p = .247) — realism and reasoning are separable axes, which is exactly the confound the paired
abstract/natural design exists to control.
