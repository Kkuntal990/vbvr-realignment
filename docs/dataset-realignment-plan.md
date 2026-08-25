# Realigning VBVR for reasoning: options and experiment plan

**Date:** 2026-08-10 · **Status:** design only — nothing here has been run.
**Companions:** [`vbvr-prompt-leak-comparison.md`](vbvr-prompt-leak-comparison.md)
(prompt axis, matched samples) ·
[`realistic-theming-literature.md`](realistic-theming-literature.md) (theming
axis, first survey — **now carries a correction header**) ·
[`experiments.md`](../experiments.md) (run log).

## The objective this plan serves

**The target is WAN's reasoning capability.** Natural-scene theming is a
*training-data intervention for the video generator* — the bet is that a model
pretrained overwhelmingly on natural video reasons better about dynamics when the
task is rendered in a domain its priors cover. **In parallel, a 32B VLM produces
the plans that condition WAN.** So there are two tracks with different evidence
bases, and conflating them (as an earlier draft of this document did) misreads
the literature:

| Track | Intervention | What the evidence says |
|---|---|---|
| **WAN (primary)** | natural-scene renders as training data | **Untested anywhere.** The relevant literature (PhyWorld, domain randomization) is about coverage and distribution shift in *generative* training, and it is neutral-to-encouraging with diversity mattering more than realism |
| **VLM-32B (plan quality)** | natural-scene renders as VLM input | **Contested, leaning negative** — the one item-level matched test (Bongard-RWR) says realistic re-rendering makes *problem-solving* worse |

The negative VLM evidence in Part 1 is about **models solving abstract puzzles**.
It bounds how much theming can help the *plan generator*; it says almost nothing
about whether WAN learns dynamics better in a familiar visual domain. **Do not
let it veto the WAN experiment** — that experiment has genuinely never been run,
which is what makes it worth running.

Three workstreams follow from this, and they are independent enough to run in
parallel:

1. **Prompt de-leaking** — done and it worked, but reorg is **not** fully
   leak-proof (Part 6 designs the audit that finds what remains).
2. **Natural-scene theming for WAN** — Parts 3–5 and 7.
3. **Plan quality from the 32B VLM** — the E0/E1′ probes, now scoped as a
   *plan-quality* question rather than a gate on theming.

---

Two axes were proposed for making VBVR test *reasoning* rather than
transcription: **(1) stop the prompt leaking the answer**, and **(2) give the
videos a realistic theme**. This document reports what the literature actually
established and *how*, restates our options against that evidence, and turns the
result into an experiment ladder whose arms are copied from the designs that
made the published claims credible.

## Bottom line up front

1. **De-leaking worked — and reorg leaves plenty on the table.** On matched
   prompts it **beats the original-prompt baseline (0.5927 vs 0.5866)** with the
   **best OOD score of any 5B run (0.5437, +6.6%)**; the reported "Knowledge
   collapse" was a scorer artifact and is retracted. But **reorg de-leaked only
   29 of 100 generators — 18 Pure_Reasoning generators were left completely
   untouched**, including the whole grid-pathfinding family. Since the partial
   rewrite already bought +6.6% OOD, finishing the job is the highest
   return-on-effort item in this document. Part 6 is the audit that finds what
   remains.
2. **The theming evidence is weaker than the first survey said — but it bounds
   the VLM track, not the WAN track.** VRIQ is **not a controlled matched-pair
   experiment**, half its effect is mirrored in humans, and its effect is absent
   in our model class; the one *item-level matched* test (Bongard-RWR) is
   **negative**, 17% → 8.3%. All of that is about VLMs *solving* puzzles. For
   WAN-as-generator the experiment is simply unrun, so theming for WAN stays
   open — and a positive result there would be novel.
3. **Theme a five-family pilot, not the dataset.** Re-skinning is *feasible and
   provably answer-preserving* (all 100 bench families have public generator
   code, seeds ship, `param_hash` gives a free correctness unit-test) but costs
   **1–3 person-weeks for 10 families and 3–6 person-months for all 100**, plus
   forking the ~86 of 100 evaluators that hardcode colours. Part 7 picks five
   families spanning three predicted-effect tiers — including a **negative
   control that must not improve** — so the premise gets tested for days of work
   rather than months. The scorer probe (CPU-only, ~1–3 h) runs first because it
   tells us which families our metric can even measure a theme on.
4. **One family is worth theming on semantic grounds alone.** `O-17`/`O-2`
   subtractive colour mixing scores **0.003** because the model applies
   *additive* RGB mixing; the correct convention is unknowable from a flat
   coloured square. Real paint *is* subtractive, so a pigment theme supplies the
   missing semantics rather than merely moving the input closer to the prior.
   Highest information per unit of effort in the whole theming workstream.
5. **A cheaper intervention sits next to theming, for the VLM track.** If plan
   quality is perception-bound, the literature's *effective* fix was symbolic
   substitution (a text grid: 6% → 80%), not realistic rendering — and for us
   that is a prompts-only change on the pipeline we already ran for the reorg A/B.

---

## Part 0 — Where we already are (read this first)

### 0.1 Axis 1 has been run, with a control

`May-apple/VBVR-Reorganized` rewrites 27,719 of our balanced 100k prompts (59% of
Pure_Reasoning, 0% of Instruction_Following — see the head-to-head doc for the
leak taxonomy). We trained an otherwise byte-identical LoRA on it and scored it
twice.

> **⚠ These are the post-re-score numbers** read directly from
> `/outputs/eval/*.results.log` (all re-scored 2026-08-03). **`experiments.md`
> still carries the pre-re-score values and every number in it is wrong** — the
> entries were written 08-01/08-02, before the EvalKit re-score. Do not quote
> that file for these runs.

| Run (identical training config) | In-Domain | Out-of-Domain | **Overall** | Knowledge | Perception |
|---|---|---|---|---|---|
| Original prompts / stock bench (baseline) | **0.6631** | 0.5101 | 0.5866 | 0.5212 | **0.5122** |
| Reorg prompts / stock bench | 0.6623 | 0.4848 | 0.5736 | **0.5450** | 0.4657 |
| **Reorg prompts / reorg bench (matched)** | 0.6417 | **0.5437** | **0.5927** | 0.5443 | 0.5032 |

**De-leaking is a WIN, not a trade.** Evaluated with matched prompts — the only
apples-to-apples comparison — the de-leaked run **beats the original-prompt
baseline on Overall (0.5927 vs 0.5866)** and produces **the best out-of-domain
score of any 5B run we have (0.5437 vs 0.5101, +6.6%)**, while In-Domain gives up
0.0214. It transfers better to unseen generators at a small in-domain cost,
which is exactly the shape you would predict from removing solution scaffolding.

**The "Knowledge collapse" was a scoring artifact and no longer exists.** The old
numbers showed Knowledge cratering 0.5212 → 0.3332 and *not* recovering under
matched prompts, which was read as genuine capability loss. Under the corrected
scorer Knowledge **rises** with reorg prompts (0.5212 → 0.5450 stock, 0.5443
matched). That conclusion is retracted in full.

What survives is smaller and different: on the **stock** bench the reorg model
loses 0.0130 Overall, and the loss now lives in **Perception** (0.5122 → 0.4657)
and OOD, not Knowledge — i.e. a modest train/test prompt-distribution mismatch,
exactly what the matched-prompt eval removes.

The durable prior for axis 2 is unchanged in spirit though not in detail: **a
dataset intervention moves categories in different directions and by different
amounts, so the flat `mean_score` average hides the effect** — and, now, **a
scorer bug can invert the sign of the whole conclusion.** Pre-register
per-category and per-split predictions, and re-verify the scorer before trusting
any of them.

**One control remains open, and it is cheap.** The runs above varied leak content
*and* prompt style together — reorg's test prompts are the training template
rewritten, not leak-stripped versions of the bench's terser prompts.
`scripts/data/prepare_vbvr_reorg_bench.py --use-original` already exists to emit
the same-template, leaks-restored set. Eval-only, against an existing checkpoint.

### 0.2 Three hard constraints, verified first-hand

**(a) Re-theming the eval set would break VBVR-EvalKit outright.** Reading our
staged scorers (`/outputs/tools/VBVR-EvalKit/vbvr_bench/`): objects are found by
HSV thresholding — `cv2.inRange(hsv, [0,30,30], [180,255,255])`, i.e. *anything
non-white/non-black is a shape* — and colors matched against hard-coded
high-saturation bands (red `[0,100,100]–[10,255,255]` ∪ `[160,100,100]–[180,255,255]`,
green `[35,100,100]–[85,255,255]`). Realistic textures are desaturated and sit on
non-white backgrounds, so themed content either fails to register as a colored
object or registers as one giant blob.

The consequence the first survey missed: training data determines *output*
appearance, so a model trained on themed clips **generates themed video the
scorer cannot parse** — the metric would collapse for reasons unrelated to
reasoning.

> **Design requirement R1.** Theme must be a *prompt-controllable attribute*
> (style stated in the caption — "flat vector diagram on white background" vs
> "photorealistic wooden dominoes on a table"), never a silent property of the
> data. At eval we prompt for the abstract style. Without R1, theming is
> untestable on our metric.

**(b) Themed twins of the existing bench ARE possible — via a different source.**
The bench copy on our PVC contains only `first_frame.png`, `final_frame.png`,
`ground_truth.mp4`, `prompt.txt` — no seed. But `May-apple/VBVR-Reorganized`'s
`test_in_domain` / `test_out_of_domain` splits **do** carry `metadata_json`, and
the bench seed is **42**, sequential from index 0; the train dataset likewise
ships `generation.seed` per row with the structure `seed(i) = base + ⌊i/10⌋`, so
any released train sample regenerates by replaying 10 samples (~2.5 s). This was
verified by exact `param_hash` match on 9 bench samples across 2 families and 1
train sample (N is small — extend before relying on it). **A paired,
item-matched design on the real bench is therefore available**, which is the
single biggest lever against the power problem in (c).

**(c) The bench is underpowered for a family-scoped intervention.** 50 tasks per
split × **5 samples per task** = 500. An intervention on ~10 families is measured
on ~50 samples; with per-sample scores spread over [0,1] (σ ≈ 0.3) the standard
error is ≈ 0.042 — the size of the entire hoped-for effect. Fixes, both from the
literature: an extended in-house set with many samples per family
(distribution-over-instantiations — the generators can mint arbitrarily many),
and a **paired** design so instance difficulty cancels. Per (b), pairing is
available on the real bench, not just on fresh samples.

### 0.3 Our own evidence on whether perception is the bottleneck is split

- **`think-gen-vlm-planning-ceiling` (2026-06-25):** first frames are 1024²,
  correctly loaded, ~1024 vision tokens, and the VLM *enumerates scene elements
  accurately*. Conclusion then: the ceiling is **reasoning**.
- **`think-gen-vlm-failure-diagnosis` (2026-08-01):** lists "perception of
  abstract 2D shapes" as one of four failure modes, citing BlindTest as "our
  exact input class".

These reconcile, and the reconciliation is the experiment: **enumerating objects
is not perceiving relations.** BlindTest's whole finding is that VLMs name
elements correctly while failing at spatial relations among abstract primitives.
"The VLM listed the shapes correctly" does not license "perception is fine."
A perception oracle settles it — and we can run one today (§3, E0).

---

## Part 1 — What the literature actually proved, and how

The first survey read abstracts and related work. A full methods read of the same
papers changes the verdict on the VLM side.

### 1.1 The headline paper is not a controlled experiment

**VRIQ (arXiv:2602.05382)** reports abstract 27.52% → natural 42.53% across 14
VLMs. On inspection:

- **Matching is category-level, not item-level.** No puzzle exists in both
  renderings. The sets differ in size (200 vs 100 per category), in source
  (abstract items adapted from *public-domain civil-service and aptitude exams*,
  authored by professional test-writers with high-similarity distractors; natural
  items authored in-house with GPT-5.2-Thinking proposing instances), and in one
  cell even in answer-space size (natural Figure Rotation is 3-choice against a
  4-choice abstract counterpart, folded into the average unadjusted).
- **About half the gap is mirrored in humans.** Humans go 90.36 → 98.20 (+7.84
  pp) on the same items while models go +15.01 pp. If the natural set were merely
  better-perceived and logically equivalent, the human gap should be ≈ 0. The
  paper has this data and never runs the subtraction.
- **The effect is absent in exactly our model class.** Qwen2.5-VL-7B **−1.2**,
  llava-1.6-mistral-7b **−1.9**, llava-1.6-vicuna-7b **+2.0**. The +18 to +35
  gains are all frontier closed models. We use sub-10B open VLMs.
- **No significance test on the headline comparison**; CIs reported only for the
  human baseline; single-run.
- The natural images were generated by **GPT-5.2-Thinking**, a member of the
  highest-gaining family (GPT-4o +23.9, GPT-5.1 +22.5). Unaddressed.

VRIQ's genuinely excellent contribution is not the A/B — it is the
**P-probe/R-probe instrument** (§1.3), which we should copy wholesale.

### 1.2 The one item-level matched test is negative

**Bongard-RWR (arXiv:2411.01173)** re-rendered the original 1970 Bongard
Problems as real photographs, holding the *concept* fixed and changing only the
rendering. This is the closest analogue to what we would do.

| Model | Synthetic BP (abstract) | Bongard-HOI (natively real) | **Bongard-RWR (re-rendered real)** |
|---|---|---|---|
| GPT-4o | 17/100 | 35/100 | **5/60 (8.3%)** |
| Claude 3.5 Sonnet | 13/100 | 5/100 | **1/60 (1.7%)** |
| Gemini 1.5 Pro | 7/100 | 23/100 | **3/60 (5.0%)** |
| Human | — | — | **39.2/60 (65%)** |

Re-rendering realistically made models **worse**. The apparent "real images are
easier" effect in this literature was a **concept-granularity confound**: moving
to natively-real benchmarks also moves to coarser concepts. The authors state it
directly — *"the discrepancy is more related to the specific underlying concepts
than the visual domain as such."*

Two citation fixes for our earlier memo: the source is the original Bongard
Problems, **not Bongard-LOGO**; and Bongard-RWR is arXiv:**2411.01173**
(2410.19546 is a different group's paper).

### 1.3 What survives, and it is mostly instruments rather than findings

- **KiVA (2407.17773) ran no abstract-vs-realistic comparison at all.** The
  contrast is motivational rhetoric plus a qualitative figure. It cannot be cited
  as a comparison — only as "models fail on realistic relational tasks too."
- **"Perception bottleneck" (2512.21329) has no oracle arm.** Its two-stage
  pipeline feeds the model **the image *plus* its own generated description plus
  n+1 extra forward passes** — an information *and* compute superset, not a text
  substitution. No reported N, no error bars, no significance test; the
  Bongard-LOGO result is **not significant** at the inferred N (z=1.66, p=0.097);
  the widely-quoted "~80% of failures are perception" is never derived and ranges
  66–86% depending on unstated choices. Its error taxonomy attributes ambiguous
  failures to perception **by construction** (earliest-step tie-break).
- **"VLMs are blind" (2407.06581) is the best-constructed benchmark** — fully
  procedural matplotlib generation from a parameter grid, a beautiful
  dose-response curve (two-circle accuracy: GPT-4o .98 at gap −0.25 → **.18** at
  +0.05 → .96 at +0.5), and an explicit hypothesis-adjudicating separation
  control. But its encoder-probe claim is over-stated: the probe is *supervised*
  on 8,880 in-distribution examples while the VLM is zero-shot, it **mean-pools**
  — discarding the very spatial structure at issue — and still hits ~100%, which
  points at a global shortcut (total ink tracks overlap). **This is the same rock
  our own decodability probe hit** (`think-gen-decodability-probe`, NO_SIGNAL).
- **Dasgupta (2207.07051) has the best matched-pair design in the set** (2×2
  valid/invalid × believable/violate over one entity triple, 12 clusters), and
  its most useful result for us is a *control*: the **shuffled-realistic** arm.
  Keeping realistic surface material but destroying the rule's plausibility
  **preserves most of the model benefit** (Chinchilla 57→39, PaLM 2-L 70→**82**)
  while humans lose it entirely (39→13). So the model-side benefit tracks
  *familiar surface material*, not *semantic coherence* — mildly encouraging for
  a re-skinning intervention, but it is an inference from the language modality.

### 1.4 On the generative side, the relevant experiment has never been run

No paper diversifies the render style of a *generative* model's training data
while holding structure fixed and measures a held-out appearance. The closest is
**PhyWorld (2411.02385)**, which is structurally our experiment (video diffusion
trained on synthetic 2D scenes, rule-based physical scoring). Its transferable
results:

- **Diversity, not volume, drives generalization** — and the only *clean* proof
  is their §5.1 sweep where each training set is held to exactly 200K videos and
  only coverage varies: *"when a subset of the missing range is reintroduced
  (**without increasing the amount of data**), the model exhibits stronger
  interpolation abilities."* Their famous template sweep (6/30/60 → 67%/18%/10%
  abnormal) is *illustrative only* — templates and volume are perfectly collinear
  there (0.6M/3M/6M videos).
- **Pixel-quality metrics rank the arms backwards.** In their Table 2 the
  worst-generalizing arm has the **best** in-template SSIM, PSNR and LPIPS.
  Direct support for scoring on rule-based `mean_score` and treating FVD/VBench
  as colour only.
- **The sharpest warning against our own hypothesis (§5.5):** *"visual ambiguity
  leads to significant inaccuracies in fine-grained physics modeling."* Abstract
  flat rendering *guarantees* pixel-level determinacy — a gap is exactly N
  pixels, a color is exactly one RGB triple. Realistic shading and texture
  **destroy** that determinacy. Theming risks making the task harder to specify
  visually, not easier.
- Two more priors worth knowing: adding **text conditioning** to their physics
  task *raised* OOD error (*"the embeddings of language tokens and numerics may
  cause the model to overfit"*) — a prior negative for conditioning generally;
  and their attribute hierarchy (color > size > velocity > shape) is, by their
  own appendix, a consequence of **pixel-space L2 distance**, not a law — it
  breaks for a blue ball vs a red *ring*. The durable claim is narrower:
  diffusion retrieves training cases by whatever is cheapest in pixel space.

**Domain randomization** (Tobin, 1703.06907) contributes the canonical
fixed-N coverage sweep — 10,000 images held constant while the texture pool
varies, with performance degrading below ~1,000 textures, and the finding that
*appearance* diversity buys more than *geometric* diversity at matched N. Its
textures are deliberately **unrealistic**. **Eversberg & Lambrecht (2021)**
ran the realism-vs-randomization head-to-head and split the verdict — realism for
the object of interest, randomization for everything else — but single-seed,
greedy-sequential, no significance tests, so cite the hypothesis and not the
deltas.

### 1.5 Verification protocols, if we ever transform data

Every group that re-rendered a benchmark built a heavy verification apparatus,
because generative re-rendering **cannot** guarantee label preservation:
Bongard-RWR needed human intervention on **80%** of 60 problems (40% built
entirely by hand); Bongard-RWR+ used two expert annotators, **κ = 0.64**, 77.3%
raw agreement, **30.2% rejection**, with rejection strongly concept-dependent —
**Rotation 39%, Count 30%, Contour 30%**, which are precisely our failing
families. VisMin's automated VQA cycle-check removed 75%, then only **26%**
survived human review, with counting and spatial relations worst (41%, 22%).

Two protocol ideas are worth adopting regardless of route:

- **The blind control (SugarCrepe).** Score the set with a model that never sees
  the video — prompt and first frame only. It must be at chance. On existing
  compositionality benchmarks blind models beat all 17 CLIP models on 9 of 10
  tasks before this fix. This catches theme→answer leakage, which is our
  texture-bias risk.
- **The impure-set ablation (Bongard-RWR+).** Deliberately inject
  verification-failing items into a training mix and measure the delta. If it is
  ≈ 0, the filter is cosmetic. Theirs was worth 3.85–8.60 points.

**GSM-Symbolic's round-trip invariant** is the cheap version of all this: verify
programmatically that the transformed item's answer still equals the original's.
For *procedural* re-skinning this is exhaustive and free — which is the whole
argument for doing it at the generator level rather than with a diffusion editor.

---

## Part 2 — Design patterns worth copying

Named instruments, assembled into the ladder in Part 3.

**Constructing the matched pair**

| # | Pattern | What it proves | Cost |
|---|---|---|---|
| **A1** | **Latent-spec re-rendering** — generate both presentations from the same symbolic spec | The two conditions are the same task; answer invariant *by construction* | Cheap once you own the generator |
| **A3** | **Cluster balancing** — instantiate every cell of the condition grid over the same underlying entities | The effect isn't carried by which items appear | Hand-authoring |
| **A4** | **Category-level matching** — match task *type* only | Very little; cannot separate presentation from difficulty | Cheap, which is why it gets used (VRIQ) |

**Isolating perception from reasoning**

| # | Pattern | What it proves | Cost |
|---|---|---|---|
| **B1** | **Perception oracle (R-probe)** — remove the image, supply ground-truth visual facts as text | Whether the reasoning operator works given perfect percepts | Needs writable ground-truth percepts — we have them |
| **B2** | **Atomic perception probe (P-probe)** — one question per visual attribute, on the image | *Which* percept fails | Probe authoring |
| **B5** | **Teacher-forced staging** — supply stage *k*'s answer, score stage *k+1* | Whether later failure is downstream | Cheap per item; **power is everything** (KiVA ran it at 10% and got noise) |
| **B6** | **Encoder linear probe** | Whether information survives the encoder | **Trap:** supervised vs zero-shot; mean-pooling invites shortcuts |

**Separating "different presentation" from "easier task"**

| # | Pattern | What it proves | Cost |
|---|---|---|---|
| **C1** | **Human/oracle baseline on *both* conditions** | How much of the gap is item difficulty vs perception | The most under-used pattern in this literature |
| **C2** | **Component-difficulty control** | The effect isn't a base-rate difference in reading the stimulus | One forced-choice pass |
| **C3** | **Separation arm** — push the critical parameter to the easy extreme | Adjudicates "can't perceive" vs "can't do the task" | One parameter setting |
| **C4** | **Parametric dose-response sweep** | A graded causal relationship, immune to the different-items objection | N × parameter values |
| **C5** | **Answer-space matching** | Nothing alone; failing it invalidates the comparison | Free |

**Negative controls**

| # | Pattern | Guards against |
|---|---|---|
| **D1** | Chance floor per condition | Below-chance baselines that mean instruction-following failure, not perception failure |
| **D3** | **Component-recombination (shuffled/violate)** | Confusing *familiar surface material* with *semantic coherence* — Dasgupta's key result |
| **D4** | Non-reasoning embedding baseline | "Reasoning" that a nearest-centroid classifier matches (it beat every 78B–110B VLM on Bongard-RWR+) |
| **D5** | Identity / no-change trials | Hallucination rate |
| **D6** | Invariance battery (resolution, colour, font, prompt wording) | Artifacts of one nuisance factor |
| **D7** | **Compute-matched control** | Gains that are extra forward passes, not the intervention — **missing from every VLM paper reviewed** |
| **D8** | Contamination control | Memorization; note new *strings* ≠ new *schemas* |

**Generative-side, data interventions**

| # | Pattern | Guards against |
|---|---|---|
| **P3** | **Coverage sweep at fixed N** | **The central confound: diversity vs volume** |
| **P4** | **Matched-compute arms** (fix steps; verify the budget isn't binding) | "More data helped" when it was "more steps" |
| **P5** | Stratified evaluation along the targeted axis | A flat average hiding a 4× effect in one stratum |
| **P9** | Prior-retention probe | Winning the benchmark, losing the model |
| **P10** | **Seed-variance noise floor** (≥3 seeds) | Reading 0.5866 vs 0.5791 as a result |
| **P14** | Structural-vs-quality metric divergence | Optimizing FVD and calling it reasoning |

**Measurement hygiene.** Repeat-consistency (KiVA: GPT-4V flips >50% of repeated
spatial trials; LLaVA/MANTIS sit at exactly the ~33% pure guessing yields at 3
options); rule-based parsed answers, not LLM judges — relevant given
`think-gen-judge-unreliable`; mixed-effects regression with item random effects
(only Dasgupta does this — VRIQ, 2512.21329, KiVA and Bongard-RWR+ report **no
significance test on their headline comparison**).

---

## Part 3 — The experiment ladder

Ordered so the cheapest experiment can kill the expensive one. Each is stated as
a pre-registration: hypothesis, the pattern it copies, arms, metric, and **the
decision rule that would stop the line of work**.

### E0 — Perception-oracle gate (no new assets, no training) ★ run this first

**Hypothesis.** VBVR failures on the hard families are perception-bound: given
perfect percepts as text, the VLM solves tasks it fails from the image.

**Pattern.** B1 (VRIQ's R-probe) + B2 (P-probe) + D1 (chance floor).

**Why we can run it now.** VBVR train clips ship `metadata.json` with exact
structured scene state — for G-12 grid pathfinding, the literal `start`, `end`,
and every reward's `position` and `color`. That *is* the ground-truth percept
text an R-probe needs. Seven families have it, six of them failing ones spanning
the two most distinct types (G-12 maze/pathfinding, G-131/132/133/134
sequence/analogy, G-11). This probe was already designed as item (c) of
`think-gen-vlm-failure-diagnosis`; the literature review says it is the decisive
one.

**Arms**, all on the same clips:

| Arm | Input | Measures |
|---|---|---|
| **R-probe** | symbolic state as text, **no image** | reasoning given perfect percepts |
| **P-probe** | image, atomic attribute questions (count/position/colour/orientation) | which percept fails |
| **Baseline** | image + prompt (current pipeline) | status quo |
| **Blind** (D1/D4) | prompt only, no image, no state | chance floor / answer-space leakage |

**Metric.** Programmatic scoring against `metadata.json` — **no VLM judge**
(ours is disproven: ceiling 0.72, scores hand-verified-perfect captions 0.0).
Report per-family with the chance floor stated.

**Decision rule.**
- **R-probe ≈ baseline** (perfect percepts don't help) → perception is *not* the
  bottleneck; **theming is dead — stop axis 2 entirely.** Bongard-RWR predicts
  this outcome.
- **R-probe ≫ baseline** (the MazeBench shape: 6% → 80% with a text grid) →
  there is perception headroom **H**. Proceed — but note that the literature's
  effective fix for H was *symbolic substitution*, not realistic rendering, which
  routes to E1′ below before E2.
- **Blind arm above chance** → the family's answer space leaks; fix or drop that
  family before anything else.

**Prerequisite check — OPEN, not yet done.** E0's whole validity rests on
`metadata.json` describing *its own* clip. One file inspected on 2026-08-10
showed `task_id: grid_obtaining_award_00000006` inside directory
`..._00004666`. The benign reading is release renumbering (VBVR over-extracted
several generators, so directory index ≠ generator-internal task id) and the
`parameters` block did contain specific, plausible values — but **this was not
confirmed.** Two attempts to enumerate and compare `parameters` across samples
were killed after 300 s: cephfs was under heavy load and could not even read six
files. Redo it when the PVC is quiet, on a single family:

- Do `parameters` differ across samples? (All identical ⇒ templated ⇒ E0 invalid.)
- Does `task_id` mismatch the directory *systematically*, and is the offset
  consistent with renumbering?
- Spot-check 2–3 clips' `parameters` against their `first_frame.png` by eye.

Until that passes, **do not build the R-probe on `metadata.json`** — a stale or
mis-associated scene state would silently make the oracle arm meaningless, and
E0 is the gate everything else hangs off.

### E1′ — Symbolic state injection (prompts-only, reuses a proven pipeline)

**Run this before building any renderer** if E0 shows headroom.

**Hypothesis.** If perception is the bottleneck, supplying the scene state *in
the caption* recovers part of H — for both the VLM and the video model — at
zero asset cost.

**Why it is the better-supported intervention.** MazeBench: 6% on maze images →
**80%** given a text grid. VRIQ's R-only failure rate: **1.1%**. SpatialEval: a
text-only LLM beats its own VLM on identical tasks. Nobody achieved anything like
this with realistic rendering. Note the state is *input*, not answer — this is
orthogonal to the axis-1 de-leaking, and it is exactly the prompts-only A/B we
have already executed once (`prepare_vbvr_reorg.py` → matched metadata.csv →
identical training config).

**Arms.** Baseline prompt / prompt + structured first-frame state / prompt +
state with **shuffled** state values (D3-style control: if shuffled state helps
as much, the model is using the extra tokens, not the content).

**Caveat to respect.** PhyWorld's appendix E.1 found text conditioning *raised*
OOD error on a physics task. Predict per-category direction in advance;
Knowledge and Perception should move, Abstraction should not.

### E2 — Matched-pair themed vs abstract (requires a re-skinnable generator)

**Hypothesis.** At item level, with the answer invariant by construction, a
realistic theme improves VLM task accuracy relative to the abstract rendering.

**Pattern.** A1 (latent-spec re-rendering — strictly stronger than anything
Bongard-RWR could do, since our answer is preserved programmatically), plus C1,
D3, D6.

**Arms**, generated from identical seeds so the design is **paired** (this is
where the statistical power comes from, given §0.2c):

| Arm | Rendering | Purpose |
|---|---|---|
| **T0** | abstract (original) | baseline |
| **T1** | realistic theme | the hypothesis |
| **T2** | **realistic textures, incoherent semantics** (e.g. photoreal wood-grain shapes in a nonsense scene) | **D3** — separates *familiar surface material* from *semantic coherence*; Dasgupta says most of the model benefit survives here |
| **T3** | unrealistic recolouring, matched diversity | separates realism from mere variation |
| **Oracle** | symbolic state (E0's R-probe) on the same items | **C1** — the difficulty subtraction VRIQ left on the table |
| **Blind** | prompt only | **D6/SugarCrepe** — must be at chance |

**Metric.** Programmatic against the generating parameters. Paired per-item
comparison; report mean ± bootstrap CI and a mixed-effects fit with an item
random effect (the statistic four of five reviewed papers omitted).

**Decision rule.** T1 ≤ T0 → matches Bongard-RWR; stop. T1 > T0 but T2 ≈ T1 →
the effect is surface familiarity, so buy it the cheap way (texture swap), not
with a semantic asset pipeline. T1 > T0 and T3 ≈ T1 → it was never realism, it
was variation — buy a palette shuffle.

### E3 — Generative training arms (only if E0–E2 clear)

**Hypothesis.** Training with prompt-tagged themed variants improves VBVR-Bench
`mean_score` when prompted in abstract style (R1).

Separating the three bundled variables — **volume**, **diversity**, **realism**:

| Arm | Appearance | Distinct looks | N clips | Steps | Isolates |
|---|---|---|---|---|---|
| **A0** | abstract (original) | 1 | N | S | baseline (= our 0.5866 LoRA run) |
| **A1** | realistic, one fixed theme | 1 | N | S | **realism at matched diversity** |
| **A2** | abstract, K recolourings | K | N | S | **diversity at matched realism** |
| **A3** | realistic, K themes | K | N | S | interaction |
| **A4** | abstract, K exact repeats | 1 | N×K | S | **volume-only placebo** |

A1-vs-A0 is *canonicalization*; A2/A3-vs-A0 are *augmentation*, and the
realism-vs-randomization literature predicts they point in opposite directions.
**A2 is the arm that decides the argument and the one most likely to be skipped:**
if unrealistic recolouring at matched diversity performs like realistic theming,
the effect was never realism — it was variance, and a palette shuffle costs
nothing while a realistic asset pipeline costs months.

Matching rules: fix **optimizer steps**, not epochs (DiffSynth's per-GPU batch is
pinned at 1, so steps and epochs coincide only at equal N); prefer **subsampling
an augmented set back to N** over inflating the baseline; hold eval generation
config byte-identical across arms; report ID/OOD separately (P5 — our history
says OOD is where interventions die).

### E-prereq-1 — The A/B/C/D scorer probe (CPU-only, ~1–3 hours)

Before any re-skinning engineering: run the four arms of §5.4 across all 100
evaluator classes (2,000 evaluations, no GPU, no cluster) **with
`task_specific_only=True`** so it measures our actual metric. Deliverable: the
per-family distribution of the theme penalty, i.e. **which families are
theme-tolerant** — plus each family's own ceiling (arm A), since the pilot found
the ceiling is 0.92, not 1.0. If the penalty is large and uniform, theming is
unmeasurable on our metric without forking the scorer, and that cost must be
budgeted before anything else.

### E-prereq-2 — The seed-variance noise floor (P10)

**This should arguably run before everything above.** Post-re-score, our 5B
results — full-FT **0.5791**, LoRA **0.5866**, reorg-matched **0.5927** — sit
inside a 0.014 band whose noise floor we have **never measured**. Re-running one
arm across ≥3 seeds tells us retroactively whether any of our head-to-head
conclusions are real. The only published noise floor in the adjacent literature
(Ablating Concepts) is ±0.2 COCO FID against effects of +0.6 to +4.2 — the field
learned this mattered the hard way.

The re-score itself is the argument: **it moved every number by +0.005 to +0.052
and inverted the sign of the axis-1 conclusion.** A measured noise floor plus a
re-verified scorer are now prerequisites for reading any of these deltas.

---

## Part 4 — Options, re-ranked against the evidence

| Option | Evidence | Cost | Verdict |
|---|---|---|---|
| **Prompt de-leaking (axis 1)** | **Run. A win on matched prompts** — 0.5927 vs 0.5866 baseline, best-ever OOD (+6.6%), Knowledge up | Done | **Adopt it.** Close the open style-vs-leak control (`--use-original`) to attribute the gain precisely |
| **Symbolic state injection (E1′)** | Strongest in the literature (MazeBench 6%→80%; R-only 1.1%) | Prompts-only; pipeline already exists | **Best next bet** if E0 shows headroom |
| **Generator-level procedural re-skinning (E2/E3)** | Contested; the one matched test is negative | **1–3 person-weeks for 10 families; 3–6 person-months for all 100** — plus forking ~86 evaluators. Regeneration compute is ~30 min | Feasible and answer-preserving *by construction*, but only after E0, E1′ and the scorer probe; theme must be prompt-tagged (R1) |
| **Theme-as-augmentation, K themes** | Diversity-not-volume is well supported; realism is not | As above × K | Preferred *form* of theming if we do it — never canonicalization |
| **Neural video re-theming (VACE/Rerender)** | Fidelity failures alter answers; verification is brutal (26–70% rejection) | ~200–700 A6000-days for 100k clips | Not worth it; procedural preserves answers by construction |
| **Re-theming the eval set** | Breaks EvalKit's HSV scorers outright | — | **Ruled out** |

**The honest summary.** Axis 1 gave us a real, interpretable result and one
loose end. Axis 2's supporting evidence did not survive a methods read: the
headline paper is unmatched and its effect vanishes in our model class, and the
one properly matched test says re-theming makes things *worse*. That does not
make theming wrong — it makes it **unproven in either direction**, which is
precisely why the two zero-asset gates (E0, E1′) should run before any renderer
is written. If we do eventually run E2/E3 and it works, it is a genuinely novel
result, because the generative version of this experiment has never been run.

---

## Part 5 — Feasibility: can we actually re-skin, and what breaks?

### 5.1 The generators are public and cover every bench family

They are **not** in `github.com/Video-Reason` — they live in a separate org,
**`github.com/VBVR-DataFactory`**, with 187 public repos: 92 `G-*`, 58 `O-*`
(150 generators), plus a separate 36-task `Multi-*` long-horizon set. The
DataFactory README claims "300+" and the paper "200"; **150 are actually
public**. Crucially, intersecting EvalKit's `TASK_EVALUATOR_MAP` (100 task keys)
with the repo list gives **100/100 — every VBVR-Bench family has public
generator code, none missing.**

> **Correction to our own docs:** generator repos are **MIT**, not Apache-2.0.
> `CLAUDE.md` and `realistic-theming-literature.md` both say Apache-2.0 (that is
> correct for VBVR-DataFactory and VBVR-EvalKit themselves, but not for the 150
> generator repos). GitHub reports `NOASSERTION` because of an unrecognised
> header.

**Structure.** One repo per generator, rigidly uniform: a `core/` scaffolding
(~850 LOC) that is **copied into each repo, not shared** — and it has already
drifted (across 8 sampled repos: 2 distinct `base_generator.py`, 3 distinct
`video_utils.py`, 3 distinct `output_writer.py`), so "patch core once" does not
propagate. Rendering is **pure 2D raster via Pillow** (`ImageDraw.rectangle /
ellipse / polygon / line / text`), with numpy + OpenCV for encoding only, plus
pymunk for O-24 domino physics and scipy for O-87 fluid. No matplotlib, pygame,
manim, Blender, SVG or moviepy anywhere.

**Determinism.** `random.seed()` once at init, then sequential generation — no
per-sample seed in the base class, but output is **prefix-stable**, so sample *i*
is recoverable by replaying from index 0 (and seeds batch by 10, so ~10 samples
of work).

### 5.2 There is no palette layer — the cost is engineering, not compute

**Appearance lives nowhere central.** `core/image_utils.py` is a 40-line stub,
not a rendering library. Grepping all cloned repos for
`PALETTE|THEME|load_sprite|asset` finds no theming module, and **no `assets/`,
`sprites/` or `fonts/` directory exists in any generator repo**. Only 2 of 11
sampled generators have module-level colour constants; everywhere else colours
are **inline literals at the draw site** (O-39 maze: `wall_color = (30,30,30)`,
`path_color = (255,255,255)`, `(255,200,0)` solution, `(50,200,50)` start).

Worse, **appearance is baked into the labels**: O-39's metadata writes
`{"symbol":"start","color":[50,200,50]}`, and G-131's four candidates differ
partly by colour — the distractor is `[128,0,128]` against `[0,170,0]`, so
recolouring changes which candidate is correct.

**But the seam is clean.** Every generator is uniformly `_generate_task_data()`
(logic, all randomness, defines the answer) → `_render_*` / `_create_*_frames()`
(appearance) → shared encode. Logic and appearance already live in different
methods. Note a re-skin must touch the *animation* builder too, not just the two
key frames — 6 of 11 sampled generators build bespoke frame lists.

**Cost (AST analysis over 9 generators):** median 445 LOC total, **199 render LOC
(40%), 4 render functions**; worst case O-24 with 15 render functions.
≈ **200 LOC of PIL rewrite per family, ~0.5–2 days each** → **10 families ≈ 1–3
person-weeks; all 100 ≈ ~20k LOC ≈ 3–6 person-months.**

**Regeneration compute is a rounding error:** ~0.28 s/clip → **100k themed clips
≈ 7.8 CPU-hours single-core (~30 min on 16 cores)**; the 500-sample bench ≈ 140 s.
The cheapest neural restyle alternative is ~670 A100-hours for 100k clips — an
~85× gap, and VACE scores worst of 10 systems on the one published benchmark for
unintended edits.

### 5.3 EvalKit is the real blocker

Static analysis over **all 100 evaluator classes**:

| Primitive | classes (of 100) |
|---|---|
| `cvtColor(…, COLOR_BGR2HSV)` | **86** |
| `cv2.inRange` (colour mask) | **75** |
| hardcoded `np.array([r,g,b])` bounds | **65** |
| `cv2.findContours` | **83** |
| `threshold` / `COLOR_BGR2GRAY` | 69 |
| **neither colour nor contour** | **3** |

The coupling is literal: `MazePathfindingEvaluator` finds the path by HSV orange
`[10,100,100]–[30,255,255]` (generator draws `(255,200,0)`), walls by
`gray < 50` (drawn `(30,30,30)`), start by HSV green `[35,100,100]–[85,255,255]`
(drawn `(50,200,50)`). A hedge maze breaks all three — green hedges satisfy the
*start-marker* detector, the wall detector finds nothing, a dirt trail is not
orange.

> **⚠ Which scoring path matters for us.** The 5-dimension weighted blend
> (`first_frame_consistency` 0.15 + `final_frame_accuracy` 0.35 +
> `temporal_smoothness` 0.15 + `visual_quality` 0.10 + `task_specific` 0.25) runs
> on `evaluate.py`/`BaseEvaluator.evaluate()` — the path we do **not** use. Our
> `run_evaluation.py` passes `task_specific_only=True`, so **only the
> task-specific rule score flows into our `mean_score`**
> ([`eval-metrics.md`](eval-metrics.md), verified 2026-06-17). That is good news
> — we are not exposed to the 0.60 of appearance-anchored SSIM/PSNR/sharpness —
> and bad news, because the column we *are* exposed to is the one where 86/100
> evaluators hardcode colours. Any A/B/C/D run must therefore be scored with
> `task_specific_only=True` to mean anything for us.

### 5.4 The cheapest possible prerequisite: the A/B/C/D scorer probe

Four arms scoring the **same reasoning content with geometry byte-identical**, so
any score change is pure appearance:

| Arm | Video scored | GT compared against | Measures |
|---|---|---|---|
| **A** | original GT video | its own GT | **Ceiling / evaluator miscalibration** — how high can a *perfect* answer score? |
| **B** | palette re-skin | **abstract** GT | the "train themed, eval on stock bench" penalty — our actual deployment |
| **C** | palette re-skin | **themed** GT | residual damage even after forking the bench |
| **D** | **hue-rotation only** (luminance + geometry preserved) | abstract GT | isolates colour-mask damage from luminance/SSIM damage |

A pilot on **one sample of one family (O-39 maze)** produced, on the blended
path: A 0.9214 / B 0.7351 / C 0.8690 / D 0.7489 — with the `task_specific`
column (the one that matters for us) at **A 0.860 / B 0.830 / C 0.830 /
D 0.455**. Three read-outs worth carrying forward, all N=1 and therefore
directional only:

1. **The ceiling is not 1.0.** Feeding ground truth back in scores 0.9214, with
   one sub-metric stuck at 0.3 on a provably perfect answer. We have seen this
   pattern before with the VLM judge (`think-gen-judge-unreliable`); it means any
   themed-vs-abstract comparison must be normalised against each condition's own
   ceiling.
2. **The two re-skin styles break EvalKit through different channels** — hue-only
   keeps frame-consistency at 1.0 (SSIM is computed on grayscale) but collapses
   `task_specific` 0.860 → 0.455, while the palette swap does the opposite. **No
   re-skin dodges both.**
3. Even a self-consistent themed bench (arm C) stayed ~5.7% below the abstract
   ceiling on the blended path.

**Scaling it is trivial: 100 families × 5 bench samples × 4 arms = 2,000
evaluations, ~1–3 CPU-hours, no GPU, no cluster** (inputs regenerate locally from
seed 42). The deliverable is the per-family distribution of the B and C
penalties — i.e. **which families are theme-tolerant** — and it should be run
*before* any re-skinning engineering is committed. Run it with
`task_specific_only=True`.

### 5.5 Answer-preservation gates

| Gate | What it does | Cost |
|---|---|---|
| **1. Answer identity** | Assert `param_hash(abstract) == param_hash(themed)`. `param_hash` is SHA-256 over sorted task parameters *excluding seed* — literally "same task". Any generator whose re-skin changes it has leaked appearance into logic. | Automatic, 100% of samples, free. This is GSM-Symbolic's round-trip invariant: label preservation becomes a unit test |
| **2. Answer legibility** | `param_hash` proves the *logic* survived, not that the *themed pixels still show it*. Decode the answer back out of the render and compare to metadata. Catches low-contrast themes (brown trail on brown dirt). | ~10–30 LOC/family. All 10 sampled generators expose machine-readable answers in `metadata.parameters`. Bongard-RWR+ lists this as unimplemented future work; procedural re-skinning gets it cheaply |
| **3. Colour-semantics exclusion** | Flag families where colour is answer-bearing; confirm by mutation test (apply a hue permutation, check whether `param_hash` or the Gate-2 decode changes). Exclude, or permute colour consistently across render **+ metadata + prompt text**. | One-time. **≥12 families** by keyword — but G-131 has a colour-only distractor and no colour keyword, so **12 is a lower bound**; only the mutation test gives the true count |
| **4. Human audit** | ~20 clips/family: is the themed clip unambiguous to a person, and does the prompt still match? **2 independent annotators, 3-way {correct/wrong/ambiguous}, discard on non-consensus, report κ and rejection rate.** Expect κ≈0.6 (field-wide: 0.62–0.67) | A few hours for 10 families |
| **5. Scorer re-validation** | Re-tune the ~86 colour-dependent evaluators, then **re-run arm A on themed GT**. A themed fork is only trustworthy if its ceiling matches the abstract 0.9214. | **The real work** |
| **6. Blind control** | Score with a model that never sees the video — prompt + first frame only. Must be at chance. Catches theme→answer leakage. | Cheap, no training |
| **7. Impure-set ablation** | Inject Gate-2-failing clips into a training mix; if the delta is ≈0 the filter is cosmetic (Bongard-RWR+'s was worth 3.85–8.60 pts). | 1 extra arm |
| **8. Matched-construction regression** | Never quote a themed number against an abstract number directly; regress one on the other and report r, R², slope, MAD (Bongard-RWR+ slopes ranged 0.87–1.42). | Eval-only |

**Budgeting note.** For *procedural* re-skinning Gate 1 rejection is **0% by
construction** — that is the entire argument for this route. Gate 2 rejection is
not free, and Bongard-RWR+'s per-concept rejection table predicts where it bites:
**Rotation 39%, Count 30%, Contour 30%** — our known-failing families. Generate
~1.5× target and treat a high Gate-2 rejection rate as an early signal to **drop
that family** (they found 52% rejection on concepts ultimately abandoned vs 23%
on retained ones).

### 5.6 Feasibility verdict

**Generator-level re-skinning is feasible, and it is the only route whose answer
preservation is *provable* rather than statistical.** 100/100 bench families have
public MIT code; generation is deterministic and prefix-stable; released train
*and* bench samples regenerate exactly; the logic/appearance seam is clean;
regeneration compute is negligible.

**The cost is engineering, not compute: ~200 LOC per family with no central
palette to swap — 1–3 person-weeks for 10 families, 3–6 person-months for all
100. And the blocker is not answer preservation, it is the scorer.** Budget for
"re-skin the data **and fork the evaluator**", or don't start.

---

## Part 6 — Finishing the de-leak: an automated leak audit

Reorg is a partial rewrite, not a leak-proof dataset. It changed **29 of 100
generators**; **71 changed nothing at all**, and while 53 of those are
Instruction_Following (unchanged *by design* — the instruction *is* the task),
**18 are Pure_Reasoning generators that received no de-leaking whatsoever.**
Given that the partial rewrite already bought +6.6% OOD, completing it is the
cheapest remaining win in this document.

### 6.1 The audit unit is the template, not the clip

Measured over the balanced 100k (normalising digits, colour words and
`color_NNN` tokens to slots):

| | value |
|---|---|
| Generators | 100 |
| Clips | 99,958 |
| **Distinct prompt templates (original)** | **3,797** |
| Distinct prompt templates (reorg) | 3,148 |
| **Median templates per generator** | **1** |
| Generators with exactly 1 template | **62** |

Prompts are generated from per-generator templates with parameter slots, so
**judging 100k clips is judging the same ~100 sentences 1,000 times each.** A
first pass over one template per generator is **100 LLM calls**. Full coverage is
3,797, and even that is inflated by five generators that alone contribute 3,071
(O-12 900, O-13 887, G-27 530, O-7 402, O-8 352) because their templates embed
shape/size words the slot-normaliser doesn't catch — better normalisation, or
stratified sampling within those five, brings full coverage to a few hundred.

**This is what makes the audit trivially affordable.** Budget it in hundreds of
calls, not hundreds of thousands.

### 6.2 The 18 untouched Pure_Reasoning generators — the priority queue

These received **zero** prompt changes in reorg and are the first cohort to audit:

| Generator | Templates | Note |
|---|---|---|
| `G-12_grid_obtaining_award` | 4 | our worst family (0.020 plan acc); MazeBench analogue |
| `G-13_grid_number_sequence` | 1 | |
| `G-14_grid_color_sequence` | 1 | prompt states the visiting *rule* explicitly |
| `G-15_grid_avoid_obstacles` | 1 | |
| `G-16_grid_go_through_block` | 3 | |
| `G-17_grid_avoid_red_block` | 1 | |
| `G-18_grid_shortest_path` | 1 | |
| `G-31_directed_graph_navigation` | 1 | |
| `G-32_undirected_graph_navigation` | 1 | |
| `G-43_understand_scene_structure` | 4 | |
| `G-51_predict_next_color` | 1 | colour-semantic (see Gate 3) |
| `G-132_find_fragment_for_gap_filling` | 1 | |
| `O-8_shape_rotation` | 352 | |
| `O-19_mirror_reflection` | 3 | |
| `O-44_rotation_puzzle` | 1 | |
| `O-47_sliding_puzzle` | 1 | |
| `O-52_traffic_light` | 27 | colour-semantic |
| `O-53_clock` | 1 | |

Note what this cohort *is*: the grid-pathfinding block, graph navigation, and the
rotation/puzzle block — i.e. **precisely the families our failure analysis flagged
as hardest.** Whether their prompts leak is unknown; that they were never checked
is now established.

⚠ Untouched ≠ leaky. G-14's prompt states the traversal *rules* but not the
*path*, which is legitimate input. The audit decides; this is the candidate set,
not the verdict.

### 6.3 What counts as a leak — a class-aware rubric

A single definition would be wrong, because PR and IF prompts have different jobs.

**Pure_Reasoning.** The prompt may state initial conditions and pose the
question. It must **not** state:

| Class | Description | Exemplar (hand-verified) |
|---|---|---|
| **L1 Procedure choreography** | scripts the reasoning steps | G-131: *"First identify the constant size step, then select…"* |
| **L2 Outcome disclosure** | states how the episode ends | O-24: *"The chain will stop when it reaches a gap that is too wide"* |
| **L3 Literal answer value** | contains the answer itself | O-12: *"first change color to color_012, then change size to large"* |
| **L4 Dynamics narration** | narrates the motion/physics to be predicted | O-87: tendrils → swirling → uniform distribution |

**Instruction_Following.** The prompt **must** state the instruction — that is the
task. It must **not** state:

| Class | Description |
|---|---|
| **L5 Instance identification** | *which* objects satisfy the predicate, or their positions/identities (e.g. "outline all trapezoids" is fine; "outline the trapezoid at top-left" leaks the perception step) |

The four PR exemplars above and the known-clean IF prompts (G-137, G-3, G-11 —
see [`vbvr-prompt-leak-comparison.md`](vbvr-prompt-leak-comparison.md)) are
hand-verified and become the auditor's calibration set (§6.6).

### 6.4 Stage 1 — LLM rubric labelling (cheap, produces the marks)

Input per judgment: generator id, class (PR/IF), the **original** prompt, the
**reorg** prompt, and — where available — `metadata.json` scene state. Showing
both versions matters: the diff between them is itself strong evidence of what
the rewriter considered a leak, and residual leak is what survived it.

Output, one row per (generator, template):

```json
{
  "generator": "O-24_domino_chain_gap_analysis_data-generator",
  "class": "Pure_Reasoning",
  "template_id": "t0",
  "n_clips": 1000,
  "leak_present": true,
  "leak_classes": ["L4"],
  "offending_spans": ["each domino falls and turns red",
                      "The last fallen domino will be circled in green"],
  "severity": 2,
  "rationale": "still narrates the fall dynamics and the answer-marking convention",
  "suggested_rewrite": "..."
}
```

Ask for the **span**, not just a boolean — the span is what makes the later fix
mechanical. Ask for `severity` 0–3 so we can rewrite in priority order.

### 6.5 Stage 2 — blind-solvability, to prove the mark is real

Rubric judgments are subjective. Quantify the flagged templates with the
**blind control** (SugarCrepe's instrument, already pattern D6 in Part 2):

| Arm | Sees | Measures |
|---|---|---|
| **Blind** | prompt only — no frame, no video | how much of the answer the *text alone* carries |
| **Sighted** | prompt + `first_frame.png` | the intended task |

**Leak score = blind accuracy.** A prompt a model can answer without seeing the
scene is leaking by definition — no rubric needed. **Reasoning headroom =
sighted − blind.**

Two scoring routes, to dodge our unreliable judge:

- **7 families with `metadata.json`** → score programmatically against the
  structured state. Exact, no judge.
- **Everything else** → force a small answer space (multiple choice over final
  states drawn from sibling samples of the same generator) so scoring is exact
  match. Chance floor is then known and must be reported.

Because we care about the blind-vs-sighted *gap*, judge noise largely cancels —
but report the chance floor per family regardless, since a below-chance blind arm
signals instruction-following failure rather than absence of leak.

We already have infrastructure precedent: `blind32b-plan-arm` and
`blind8bbb-plan-arm` runs exist on the PVC, so the blind harness is not new work.

### 6.6 Validating the auditor before trusting it

Every re-rendering group in the literature that skipped this got burned. Cheap
version here:

1. **Calibration set** — the four hand-verified PR leak exemplars (L1–L4) and
   the known-clean IF prompts. The auditor must recover them. Report
   sensitivity/specificity on this set before any bulk run.
2. **Human spot-check** — 50 templates, **two independent annotators, 3-way
   label {leak / clean / ambiguous}, discard on non-consensus, report Cohen's κ**
   and the disagreement rate. Expect κ ≈ 0.6; that is the field norm, not a
   failure.
3. **Ordering sanity** — reorg-changed templates should score *less* leaky than
   their originals. If they don't, the auditor is broken, because we know the
   rewrite removed real leaks.

### 6.7 The fix loop

Flagged templates → rewrite (LLM-drafted, human-approved) → rebuild
`metadata.csv` by the same join `scripts/data/prepare_vbvr_reorg.py` already
performs → train the identical LoRA recipe → **prompts-only A/B against the
0.5927 reorg-matched result**. Every piece of that pipeline has been run before;
only the prompt file changes.

Two disciplines carried from Part 2: pre-register the per-category and ID/OOD
direction before scoring, and treat the **impure-set ablation** as the proof the
fix mattered — if training on de-leaked-vs-not makes no difference, the audit was
cosmetic.

---

## Part 7 — Which natural themes to use, and where they should help

Theming is not uniformly applicable: some VBVR tasks have a real-world physical
analogue that WAN's pretraining covers, some have only a *conventional* analogue,
and some are intrinsically abstract. That tiering yields a **pre-registered
prediction** — the discipline Part 0 demanded — rather than a uniform hope.

### 7.1 Three tiers, with the prediction attached

**Tier 1 — natural physical analogue. WAN's priors apply directly.**
Predicted effect: **positive, largest.** These are tasks whose dynamics WAN has
seen thousands of hours of.

| Family | Natural theme |
|---|---|
| `O-24`/`O-23` domino chains | real dominoes on a wooden table |
| `O-87` fluid/ink diffusion | ink in a glass beaker (*already described this way — only the render is abstract*) |
| `O-75` communicating vessels | water in connected glass tubes |
| `G-1` object trajectory, `G-11` object reappearance | a ball rolling / passing out of frame |
| `G-21`/`G-36` occlusions | an object passing behind a curtain or wall |
| `O-39` maze, `G-15`/`G-17`/`G-18` grid pathfinding | hedge maze, or an overhead view of a real route |
| `O-19` mirror reflection | an actual mirror |
| `O-29` ballcolor | real coloured balls merging |

**Tier 2 — conventional analogue. Theme may fix a *semantic* error, not just
perception.** Predicted effect: **positive on the specific families whose
convention is wrong.**

| Family | Natural theme | Why it matters |
|---|---|---|
| `O-2` pigment mixing (subtractive), `O-16` colour addition | **real paint / pigment on a palette** | ⭐ see below |
| `O-52` traffic light | a real traffic light |
| `O-53` clock | a real analogue clock |
| `O-37` light sequence | real bulbs |
| `G-3` stable sort, `G-2` reorder | objects arranged on a shelf |

> **The strongest single argument for theming in our own data.** Our failure
> analysis found `O-17 color_subtraction` scores **0.003** because the model
> answers with **additive RGB** mixing ("green and blue → cyan") when the task is
> **subtractive**. That is not a perception failure and no amount of reasoning
> fixes it — the convention is unknowable from a flat coloured square. **Rendering
> it as real paint makes the subtractive convention visually implied**, because
> real pigment *is* subtractive. This is a case where a natural theme supplies
> missing semantics rather than merely moving the input closer to the prior — and
> it is testable on one family, cheaply.

**Tier 3 — intrinsically abstract, no natural analogue.** Predicted effect:
**≈ zero. Use as negative controls.**

`O-56` Raven's matrices · `G-131`/`G-132`/`G-133`/`G-134` sequence and gap-fill ·
`O-12`/`O-13` shape analogies · `O-8` shape rotation · `O-44` rotation puzzle ·
`G-137` overlapping-area.

These are IQ-test items whose content *is* abstract form. A "realistic" render
would be decoration over the same relational puzzle — which is exactly the
Bongard-RWR setting where realistic re-rendering made models **worse**. If
theming helps Tier 3, something is wrong with the experiment.

### 7.2 Why the tiering is the experiment, not just a taxonomy

A uniform "does theming help?" question is weak — it averages a predicted
positive over a predicted null and lands somewhere uninterpretable (exactly how
the flat `mean_score` hid the axis-1 effect). Tiering converts it into a
**stratified test with a predicted ordering: Tier 1 > Tier 2 > Tier 3 ≈ 0**, which
is pattern P5 (stratified evaluation) plus a pre-registered direction. An
observed ordering that matches is strong evidence; a flat result across tiers
says the effect is something other than domain familiarity.

### 7.3 The pilot — a handful of examples first

Five families, chosen to span the tiers and to include a control:

| Family | Tier | Why chosen |
|---|---|---|
| `O-24` domino chain | 1 | strong physical prior; pymunk-driven so dynamics are already real |
| `G-21` vertical occlusion | 1 | simplest possible re-skin; object permanence is a core pretrained prior |
| `O-39` maze | 1 | re-skin already prototyped; gates 1–2 verified on it |
| `O-2` pigment mixing | 2 | the convention-fix hypothesis — highest information per unit effort |
| `O-8` shape rotation | 3 | **negative control** — must not improve |

Per family: re-skin the render methods (~200 LOC), generate ~20 clips, then run
**Gate 1** (`param_hash` identity — must be 100%), **Gate 2** (decode the answer
back out of the themed pixels), and an eyeball pass. Total regeneration compute
is minutes; the cost is the ~0.5–2 days per family of PIL work.

Deliverable: a themed/abstract matched pair-set for five families, plus the
per-family gate results — enough to decide whether to scale to Tier 1 wholesale
without having committed to the 3–6 person-month full re-skin.

### 7.4 Two theme-design constraints that are easy to get wrong

1. **Theme must be prompt-tagged (requirement R1).** The caption states the
   style, so at inference we can ask for the abstract style and keep EvalKit
   working. A theme that is a silent property of the data makes the model's
   output style a lottery.
2. **Theme must not correlate with family or answer.** If every maze becomes a
   hedge and every domino a wooden tile, texture becomes a shortcut for task
   identity. Randomise theme within a family where possible, and run the blind
   control (Gate 6) to confirm the theme carries no answer signal.
