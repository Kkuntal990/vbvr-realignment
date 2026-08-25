# All 100 VBVR families: does de-leaking help, does theming help, and which theme?

**Date:** 2026-08-10 · **Status:** classification, nothing run.
**Companions:** [`dataset-realignment-plan.md`](dataset-realignment-plan.md) ·
[`vbvr-prompt-leak-comparison.md`](vbvr-prompt-leak-comparison.md) ·
[`realistic-theming-literature.md`](realistic-theming-literature.md) ·
[`theme-selection-experiments.md`](theme-selection-experiments.md)

Every family in the balanced 100k classified on two independent axes:

- **De-leak** — is there answer leakage left in the prompt to remove? Grounded in
  the L1–L5 rubric and each family's actual prompt text + reorg diff.
- **Theme** — would a natural-scene render help, and which theme? Grounded in the
  tier logic below.

Source data: `metadata.csv` (original) vs `vbvr-reorg/…/metadata.csv`, joined per
family with `TASK_INVENTORY.json` for the PR/IF class. 47 Pure_Reasoning + 53
Instruction_Following = 100.

## The decision rules, and why

### De-leak axis

| Class | The prompt's legitimate job | Leak = |
|---|---|---|
| **Pure_Reasoning (47)** | state initial conditions, pose the question | naming the rule (L1), stating the outcome (L2), giving the answer value (L3), narrating the dynamics (L4) |
| **Instruction_Following (53)** | state the instruction — that *is* the task | identifying *which* instances satisfy the predicate (L5) |

This is why reorg correctly changed **0 of 53 IF families**: "outline all
trapezoids" must stay. IF leakage would look like "outline the trapezoid at
top-left", and a scan of all 53 IF prompts finds **no L5 instances** — they name
predicates, never instances. **IF needs no de-leaking.** The entire de-leak
workstream lives in the 47 PR families.

### Theme axis

Three tiers, each with a predicted effect and a literature basis:

| Tier | Definition | Predicted effect | Basis |
|---|---|---|---|
| **T1** | real physical dynamics WAN has pretrained on (falling, rolling, bouncing, pouring, occlusion, camera motion) | **positive, largest** | Wan's prior is natural video; PhyWorld (2411.02385) shows diffusion models learn dynamics by matching training appearance, so appearance in-distribution is where the prior is usable at all |
| **T2** | real-world *object* with a conventional/symbolic task (clock, traffic light, chart, bookshelf) | **positive but smaller** | Eversberg & Lambrecht 2021: realism helps for *the object of interest*; the reasoning step itself is symbolic and unaffected |
| **T3** | intrinsically abstract relational form (analogies, sequences, symmetry, geometry predicates) | **≈ zero, possibly negative** | Bongard-RWR (2411.01173): holding the concept fixed and rendering realistically made GPT-4o go 17% → 8.3%. Realistic pixels over an abstract relation are decoration |

**T3 families are negative controls, not targets.** If theming improves them,
the experiment has a confound.

⚠ **A caveat that applies to every "theme helps" claim below.** The literature
supporting theming for a *generator* is indirect — nobody has trained a video
model on themed-vs-abstract versions of the same task. T1's rationale is Wan's
pretraining distribution, which is an argument, not a measured result. And
PhyWorld §5.5 warns the other way: realistic shading can destroy the pixel-level
determinacy that makes abstract renders unambiguous. Treat the tiering as a
**pre-registered prediction to be tested**, per
[`dataset-realignment-plan.md`](dataset-realignment-plan.md) §7.2.

---

## Group A — both axes apply (de-leak *and* theme). 14 families

The highest-value cohort: Pure_Reasoning with real physics. Every one is T1.

| Family | Reorg | De-leak needed | Natural theme |
|---|---|---|---|
| **O-24** domino chain gap analysis | 100% | **Yes — residual L4.** Still narrates "each domino falls and turns red" and the green-circle answer convention | **Real dominoes on a wooden table** ★ |
| **O-23** domino chain branch path | 100% | Clean now (reorg cut the whole trunk/branch narration) | Real dominoes, branching layout ★ |
| **O-87** fluid diffusion (ink) | 100% | Clean now (reorg cut tendrils→swirl→uniform) | **Ink in a real glass beaker** — the prompt *already* describes this; only the render is abstract ★ |
| **O-75** communicating vessels | 100% | Clean (levels given = input) | **Real glass tubes with coloured liquid** ★ |
| **O-15** ball bounces given time | 100% | Clean (reorg cut "angle of incidence equals angle of reflection") | **Billiards / pool table** ★ |
| **G-35** hit target after bounce | 100% | **Mild residual L2** — still says the ball "will eventually align exactly with" a target, i.e. that it *does* hit one | Billiards with pockets ★ |
| **G-48** multiple bounces | 100% | Clean (law of reflection removed) | Billiards between two rails ★ |
| **G-21** occlusions vertical | 100% | Clean (reorg cut "temporarily blocking them from view") | **Object falling behind a curtain / wall** ★ |
| **G-36** occlusions horizontal | 100% | Clean | Object sliding behind a wall ★ |
| **O-31** ball eating | 100% | Clean | Larger ball absorbing smaller ones — or fish/bubbles |
| **O-29** ballcolor clusters | 100% | Clean (only "step by step" removed) | Real coloured balls merging |
| **O-18** glass refraction | 100% | Clean (reorg cut "Using Snell's law"; index + angle are inputs) | **Real glass block, light beam in a dark room** ★ |
| **O-19** mirror reflection | **0% — untouched** | **Audit.** Reflectivity given as input; likely low leak, but never checked | **A real mirror** ★ |
| **O-21** construction blueprint | 100% | Clean (reorg cut the sequential-check choreography that walked through candidates) | Real jigsaw / masonry gap |

**Why this cohort first:** the theme is unambiguous, the dynamics are exactly
what Wan pretrained on, and several already *describe* a real scene (ink in a
beaker, glass refraction, communicating vessels) while rendering it as flat 2D —
so the theme is a rendering change, not a semantic reinterpretation.

---

## Group B — theme applies, de-leak does not. 20 families

Instruction_Following (no leak by construction) with a real-world analogue.

| Family | Tier | Natural theme |
|---|---|---|
| **O-25** LEGO construction assembly | T1 | **Already LEGO** — render photoreal bricks ★ |
| **O-30** bookshelf | T1 | **Already a bookshelf** — render real books ★ |
| **O-32** rolling ball on platforms | T1 | **Ball rolling down real steps/ramps** ★ |
| **O-55** camera rotation around sculpture | T1 | **Real object on a table, real camera orbit** ★★ — a pure camera-motion task, Wan's single strongest prior |
| **O-66** animal colour sorting | T1 | **Already animals** — real animals into coloured crates |
| **G-33** visual Jenga | T1 | **Actual Jenga tower** ★ |
| **G-34** object packing | T1 | Packing items into a real box |
| **G-7** return to correct bin | T1 | **Recycling bins** — a real, common scene ★ |
| **G-11** object reappearance | T1 | Object leaving and re-entering frame |
| **G-1** object trajectory to target | T1 | Sliding an object onto a marked spot |
| **G-5** multi-object placement | T1 | Items onto colour-matched mats |
| **G-8** track object movement | T1 | Object sliding under a marker |
| **G-2** reorder objects | T2 | Items rearranged on a shelf |
| **G-3** stable sort | T2 | Sorting real objects by type then size |
| **G-19** sort objects by rule | T2 | Stacking real objects by size |
| **G-165** tangent point after motion | T2 | Two balls rolling until they touch |
| **O-37** light sequence | T2 | **Real bulbs / a light board** |
| **O-38** majority colour | T2 | Real coloured objects |
| **G-27/G-29/G-30** chart reading (3 families) | T2 | **A photographed chart or screen** — charts are a document type Wan has seen |
| **O-34** dot-to-dot | T2 | A child's puzzle book page |

---

## Group C — de-leak applies, theme does not. 16 families

Pure_Reasoning over intrinsically abstract form. **These are the T3 negative
controls** — and simultaneously the families where prompt work pays.

| Family | Reorg | De-leak verdict |
|---|---|---|
| **G-132** find fragment for gap filling | **0% — untouched** | **★ Clear L1 leak, and an obvious oversight.** Prompt still says *"First compare the candidate sizes and determine which…"* — the exact choreography reorg **did** strip from its three siblings G-131/133/134. Fix this first |
| **O-8** shape rotation | **0% — untouched** | **Audit — likely L3.** "infer the single rotation that maps A (trapezoid) to B" — check whether the angle is stated |
| **O-45** sequence completion | 100% | **★ Residual L3 — the prompt still says "fibonacci sequence".** Naming the rule *is* the answer; reorg removed the formula but left the name |
| **O-12** shape colour then scale | 100% | **Residual L3.** Reorg still verbalises the top-row rule ("color_028 → color_254, then large → extra_large"). Since the bottom row applies the *same* rule, stating it is stating the answer |
| **O-7** shape colour change | 100% | Same residual pattern, milder ("unknown" placeholders reduce it) |
| **O-13** shape outline then move | 100% | Clean (reorg cut both rule statements) |
| **O-10** shape outline fill | 98% | Clean |
| **O-14** shape scale then outline | 100% | Clean |
| **G-131/G-133/G-134** size-sequence (3) | 100% | Clean — the model rewrite here is the template to copy for G-132 |
| **O-44** rotation puzzle (pipes) | **0%** | Audit — rules stated, solution withheld. Likely low |
| **O-47** sliding puzzle | **0%** | Audit — rules stated. Likely low |
| **G-51** predict next colour | **0%** | **Already clean** — the prompt is literally "Predict the next color in the sequence." Nothing to remove |
| **G-43** understand scene structure | **0%** | Low — it is IF-shaped ("identify the living room, draw a box") |
| **G-44** BFS on a tree | 100% | Verify — reorg diff looks near-identical in the snippet |

---

## Group D — neither axis applies. 50 families

Instruction_Following over abstract geometry: no leak to remove (the instruction
is the task, no L5 instances found) and no natural analogue (the content *is*
abstract form). **Leave alone.**

Attention/marking: G-4, G-9, G-22, G-39, G-138, G-141, G-143, G-146, G-158,
G-163, G-166, G-199, G-200, O-33 ·
Geometry predicates: G-49, G-50, G-137, G-195, G-198, G-194, G-165\* ·
Symmetry/transform: G-37, G-38, G-6, G-25, G-40, G-26, O-83, O-36 ·
Symbol manipulation: O-3, O-4 ·
(\*G-165 appears in Group B on the theme axis — it is borderline.)

---

## Group E — the special cases, where the classification is interesting

### O-17 / O-16 / O-1 — colour mixing, and a correction to my own earlier claim

I previously argued that O-17's catastrophic **0.003** accuracy comes from the
subtractive convention being "unknowable from a flat coloured square", and that a
paint theme would supply it. **Reading the actual prompt, that is wrong**: the
prompt already says *"Show subtractive color mixing when they overlap."* The
convention **is** stated in text and the model fails anyway.

That changes the argument but does not kill it — it sharpens it into a **testable
claim about modality precedence**. PhyWorld's finding is that video diffusion
keys on **appearance before anything else** (colour above every other attribute,
0 exceptions in 1,400 trials). If the visual prior overrides the text
instruction, then a *pigment* render — where subtractive mixing is what the
pixels themselves imply — should beat a text instruction the model demonstrably
ignores. That is a clean, cheap, single-family experiment, and it is the sharpest
test of "theme > text" we have.

| Family | Reorg | De-leak | Theme |
|---|---|---|---|
| **O-17** colour subtraction | **25%** | Audit — the rule name is still stated | **Real paint / pigment on a palette** ★ |
| **O-16** colour addition | **53%** | Audit — "displays the additive mixture" still states the rule | **Coloured stage lights overlapping** (additive *is* light) ★ |
| **O-1** colour mixing (lights) | 100% | Verify — reorg gives exact input RGBs; confirm it does not state the *result* | Real coloured spotlights ★ |

Note the pleasing symmetry: additive → **lights**, subtractive → **paint**. Each
theme makes its own convention physically true, which is exactly why this pair is
worth running together.

### O-52 traffic light, O-53 clock, G-162 clocks — T2 with unusually strong priors

Untouched PR (O-52, O-53) whose *objects* are among the most photographed things
in any video corpus. O-53's prompt is already minimal ("The clock shows 3:49.
Show what the clock will look like after 24 hours."). Both are cheap theme wins
with essentially no de-leak work — but both are also **colour-semantic** (Gate 3
in the plan): a traffic light's answer *is* its colour, so any re-skin must
preserve colour semantics exactly.

### G-12 … G-18, G-31, G-32 — the grid/graph block

Twelve untouched PR families. Their prompts state **rules** (adjacency, movement,
ordering) and withhold the **path** — which is legitimate input, not leakage. So
despite being the largest untouched cohort, my expectation is **low leak yield**
here; they should be audited but ranked below G-132 and O-45.

On theming they split: the grid-pathfinding families (G-15/G-17/G-18) have a
plausible T1/T2 theme (an overhead view of a real route, a hedge maze), while
graph navigation (G-31/G-32) is a node-link diagram with no physical analogue —
T3. **Do not theme a graph.**

---

## Summary counts

| Group | Families | De-leak | Theme |
|---|---|---|---|
| **A** — both | 14 | 3 need work, 11 clean | T1, all |
| **B** — theme only | 20 | n/a (IF) | T1 ×12, T2 ×8 |
| **C** — de-leak only | 16 | **4 clear leaks + 6 audits** | T3 — negative controls |
| **D** — neither | 50 | none | none |
| **E** — special | overlaps A/C | 3 audits | the colour pair ★ |

**The de-leak queue, ranked by confidence:**

1. **G-132** — L1 choreography, siblings already fixed. Unambiguous.
2. **O-45** — "fibonacci sequence" names the rule. Unambiguous.
3. **O-12 / O-7** — top-row rule verbalised, same rule answers the bottom row.
4. **O-24** — residual dynamics narration.
5. **G-35** — residual outcome disclosure.
6. Audits: **O-8**, **O-17**, **O-16**, **O-1**, **O-19**, **G-44**.
7. Low-yield sweep: the 12-family grid/graph block.

**The family pilot, revised** from the plan's §7.3 now that all 100 are classified.
This table chooses high-information *families*; it should not be read as five
general-purpose render domains. The reusable five-theme selection and its
matched VLM/WAN experiment are specified in
[`theme-selection-experiments.md`](theme-selection-experiments.md).

| Family | Tier | Why |
|---|---|---|
| **O-55** camera rotation | T1 | Pure camera motion — Wan's strongest prior, and the cleanest possible test of "does familiar appearance unlock the pretrained prior" |
| **O-24** domino chain | T1 | Strong physical prior; pymunk-driven so the dynamics are already real |
| **G-21** vertical occlusion | T1 | Simplest re-skin; object permanence is a core pretrained prior |
| **O-17 + O-16** colour pair | T2 | **The modality-precedence test** — does a pigment/light render beat a text instruction the model ignores? |
| **O-8** shape rotation | **T3** | **Negative control — must not improve** |

⚠ **Read all of this against the noise floor.** Our VBVR-Bench deltas cluster
inside ~0.04 and the seed-variance floor has never been measured
([`dataset-realignment-plan.md`](dataset-realignment-plan.md) E-prereq-2). A
per-family intervention measured on 5 bench samples cannot resolve anything on
its own — these recommendations are about *where to spend effort*, and any
resulting claim needs the paired design and the extended per-family sample counts
described in the plan.
