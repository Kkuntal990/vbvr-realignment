# Five VBVR themes and the experiments that would validate them

**Date:** 2026-08-10 · **Status:** recommendation / pre-registration; nothing
in this document has been run.
**Scope:** the dataset-theming axis for the Qwen-VL planner and WAN video
generator. Prompt de-leaking remains a separate axis.

## Decision

Pilot the following five visual domains, in this order:

1. **Clean educational animation**
2. **Tabletop mechanics and construction toys**
3. **Material-correct colour media: paint and light**
4. **Laboratory physics**
5. **Overhead real-world navigation**

This is deliberately not a list of five photorealistic skins. The literature
does not establish that photorealism itself improves reasoning. The strongest
controlled rendering result is improved spatial separation; category-matched
natural tasks in VRIQ are easier, but they are not matched instances; and the
closest concept-matched comparison, Bongard-RWR, found that translating the same
abstract concepts into real-world images made open-ended solving harder.

The selection therefore spans three mechanisms:

- **perceptual clarity** — clean educational animation;
- **reuse of familiar motion and object priors** — tabletop, laboratory, and
  navigation;
- **semantic grounding** — paint versus light makes the applicable colour law
  physically explicit.

No theme is expected to win everywhere. The goal is to identify
which mechanism works for which VBVR family, then use themes as
**prompt-tagged augmentation**, not replace the abstract domain.

## The five themes

| Priority | Theme and fixed visual grammar | First pilot families | Why it is a good VBVR test | Main risk |
|---|---|---|---|---|
| **1** | **Clean educational animation:** flat 2D, white or neutral background, high contrast, consistent outlines, larger non-task-critical spacing, no texture, no decorative objects | `G-12` and `G-15` grid reasoning; `O-8` rotation as a predicted-null control; also render this arm for every family below | It operationalizes the best-controlled result in the literature: layout and separation helped when colour, resolution, and font did not. It is plausibly closer to an animation-trained WAN prior while preserving VBVR's exact geometry | It may only improve perception. Spacing must never change an answer-bearing relation such as overlap, tangency, or distance threshold |
| **2** | **Tabletop mechanics and construction toys:** object-centric camera, plain wood or felt surface, real dominoes/balls/blocks, soft studio light, minimal background clutter | `O-24` domino chain and `O-15` bouncing ball; `O-55` camera orbit is an optional positive sanity check | It is the closest controlled natural domain to the existing 2D physics: familiar objects and motions, but a simple scene whose geometry remains readable. It covers dominoes, billiards, Jenga, LEGO, packing, and camera rotation | Texture or perspective may obscure exact positions; `O-24` must use a fully de-leaked prompt in every arm |
| **3** | **Material-correct colour media:** opaque pigment on a palette for subtractive mixing; projected spotlights on a neutral screen for additive mixing | The matched pair `O-17` subtraction and `O-16` addition, with `O-1` as an optional replication | This is the sharpest semantic test. The prompt already names the mixing convention, yet the model often follows its visual RGB prior. Paint and light make the two different laws true in the pixels | Colour is the answer, so any unverified hue, alpha, or illumination change can silently change the label or break EvalKit |
| **4** | **Laboratory physics:** uncluttered bench, transparent vessels, clearly visible liquid/beam, dark optical background only when needed, fixed camera | `O-87` ink diffusion and `O-18` refraction; later `O-75` communicating vessels and `O-19` reflection | These prompts already describe physical phenomena. The theme restores the scene the words refer to, rather than inventing a metaphor. It tests fluid and optical priors separately | Transparency, reflections, and shading can reduce pixel-level determinacy even when the scene looks more realistic |
| **5** | **Overhead real-world navigation:** orthographic or near-orthographic view, roads/paths and barriers, one moving agent, sparse surroundings, no horizon or perspective distortion | `O-39` maze and `G-15` obstacle navigation; later `G-17`/`G-18` | It maps grid movement to a common route-planning domain while keeping topology explicit. Comparing it with the clean educational arm directly tests semantic familiarity versus layout clarity | A hedge maze or street texture can hide cells and change apparent connectivity; full photographic clutter should be avoided |

These are **theme families**, not one immutable asset pack. Within a theme,
surface assets, lighting, and palettes should vary independently of task family,
seed, and answer. The theme ID must be explicit in the prompt so WAN can be
asked to return to the stock abstract style at benchmark time.

## What not to select as one of the five

- **Generic photorealism** is not a theme or a mechanism. Without semantic
  coherence it adds texture and clutter, and Bongard-RWR shows that can hurt.
- **Future trajectory traces** leak the answer for prediction tasks. A
  past-only trace is worth a separate experiment, but it is a visual scaffold,
  not a scene domain.
- **In-image labels or coordinates** can turn perception into OCR and recreate
  the shortcut problem that prompt de-leaking is intended to remove.
- **Set-of-Mark overlays** have evidence of degrading relation reasoning on
  smaller open VLMs and are a poor first bet for this stack.
- **Full neural video re-rendering** is not suitable for the pilot because it
  cannot guarantee answer identity. Change the procedural generator's render
  layer and leave its sampled state and dynamics unchanged.

## Common construction rules

Every experiment below uses these invariants:

1. **Matched latent item.** Generate all renderings from the same generator,
   seed, and task parameters. Require
   `param_hash(abstract) == param_hash(themed)` for every pair.
2. **One leak-free prompt template.** The reasoning content is identical across
   arms. Only necessary entity words and an explicit style tag may change. Do
   not compare original prompts in one arm with reorganized prompts in another.
3. **Answer legibility.** Decode the answer-bearing state from the rendered
   pixels and compare it with metadata. Reject rather than repair ambiguous
   items after seeing model output.
4. **Theme independence.** Randomize assets and palettes within every family;
   theme, asset, and palette must be independent of the answer.
5. **Fixed information budget.** A theme may change appearance, but may not add
   labels, arrows, future traces, highlighted solutions, or remove distractors.
6. **Human QC.** Two independent reviewers label 20 clips per family as
   `{correct, wrong, ambiguous}` before model evaluation. Advance only if the
   wrong-plus-ambiguous rate is at most 5% and disagreements are resolved
   without consulting model predictions.

## Experiment 1 — paired VLM screen, no training

**Question:** Does a theme improve the 32B planner's task-relevant perception
and final-state reasoning on the same latent item?

Use two pilot families per theme where possible. Start with 20 matched seeds per
family as an engineering smoke test; after the render and answer gates pass,
increase to **100 matched seeds per family** for the screen. A screen is not a
final claim: confirm a winning theme on a fresh **300 matched seeds per family**
before spending GPU time.

### Arms

| Arm | Rendering | What it isolates |
|---|---|---|
| `V0` | current abstract render | status quo |
| `V1` | clean educational animation | perceptual clarity / layout |
| `V2` | semantically coherent natural theme | familiarity plus semantic coherence |
| `V3` | equally detailed realistic textures with shuffled or incoherent object semantics | surface familiarity and visual diversity without coherent grounding |
| `Oracle` | exact first-frame state as text, no image | reasoning ceiling given perfect perception |
| `Blind` | prompt only, no image or state | chance and leakage floor |

For the clean educational theme itself, `V1` is the treatment; `V2` and `V3`
are unnecessary on its predicted-null family. For colour media, `V2` uses
paint for subtraction and lights for addition; `V3` deliberately swaps those
media while preserving all numeric inputs.

Ask Qwen-VL for a small family-specific JSON state or action plan that can be
scored directly against generator metadata. Also ask atomic perception probes
for only the attributes required by the task. Do not use a VLM judge.

**Report:** exact task accuracy, required-attribute accuracy, invalid-JSON rate,
and latency; paired accuracy differences with a paired bootstrap 95% confidence
interval and McNemar's test. Report every family separately before pooling.

**Advance rule:** a theme advances if its treatment (`V1` for clean educational
animation, `V2` otherwise) improves on `V0` by at least **+10 percentage points**
on the 100-pair screen, its pooled paired 95% interval excludes zero, and the
direction agrees across both pilot families. On the fresh 300-pair confirmation,
require at least **+5 points** with the family-level intervals excluding zero.
The colour-media pair may instead advance on a pre-registered
family-by-rendering interaction: paint helps subtraction while lights help
addition, and the deliberately swapped media do not. `O-8` is a predicted-null
control, not a family that must improve. `Blind` must remain at chance. If
`Oracle` is no better than `V0`, stop theming that family because the remaining
error is not perceptual.

### How to read the result

| Pattern | Interpretation |
|---|---|
| `V2 > V1 > V0` | semantic familiarity and clarity both help |
| `V2 ≈ V1 > V0` | layout/legibility helps; natural theming is unnecessary |
| `V2 ≈ V3 > V0` | extra appearance diversity or texture helps, not semantics |
| `V2 > V3` and `V2 > V1` | evidence for coherent semantic grounding |
| `Oracle ≫ V0`, but all visual arms are flat | perception headroom exists, but these renderings do not recover it |
| all arms ≈ `Oracle` and are wrong | reasoning ceiling; stop the family |

## Experiment 2 — zero-training WAN compatibility check

**Question:** Before fine-tuning, can base WAN preserve the answer-bearing state
and motion in the candidate domain?

Run only the themes that pass Experiment 1. For 20 matched items per family,
generate with both base WAN and the current abstract-fine-tuned checkpoint from
`V0`, `V1`, and `V2` first frames. Decode the task result with a theme-aware
parameter checker and record temporal failures manually. This is a compatibility
screen, not evidence that training on the theme improves reasoning.

**Advance rule:** at least 90% of conditioning frames pass answer-legibility;
theme-conditioned generations must not lose more than 10 points of task success
relative to their own abstract input. If both WAN variants destroy transparent
vessels, exact colours, or path topology, drop or simplify that theme before
training.

## Experiment 3 — one small causal WAN training test

Run this first on the highest-scoring broad theme from Experiments 1–2. The
colour-media pair can run separately because it tests a family-specific semantic
hypothesis rather than a general theme.

Use the existing **5k-step probe** and the same optimizer, scheduler, resolution,
clip count, and seed set for every arm. Keep the total number of training clips
fixed by subsampling augmented pools.

| Arm | Training mix, fixed total `N` | Question |
|---|---|---|
| `W0` | 100% original abstract | baseline |
| `W1` | 50% abstract + 50% coherent theme | does prompt-tagged theme augmentation transfer? |
| `W2` | 50% abstract + 50% randomized palette/texture, matched number of distinct looks | is any gain merely visual diversity? |

First run one seed to catch large failures. If `W1` is directionally positive,
run **three seeds for all arms**, including a fresh baseline; do not compare one
new seed with the historical checkpoint.

Evaluate on:

1. a fresh, **paired abstract set with at least 100 items per pilot family** —
   the primary transfer test;
2. unchanged VBVR-Bench — the deployment and leaderboard check;
3. a matched themed set with its own verified decoder/scorer — the in-theme
   diagnostic, not the headline;
4. at least two intrinsically abstract families, including `O-8`, as predicted
   nulls.

Report per-family and ID/OOD results, the between-seed mean and interval, style
controllability when explicitly prompted for the abstract render, and each
condition's scorer ceiling. The stock benchmark's five examples per family are
not enough to adjudicate a family-scoped theme by themselves.

## Claim and stop rules

Call the result **transferable reasoning improvement** only if all of the
following hold:

- `W1 - W0 ≥ 0.05` on the pilot-family mean score of the fresh abstract
  evaluation, with a paired interval excluding zero;
- `W1 - W2 ≥ 0.03`, showing semantic themes add more than matched visual
  diversity;
- the gain repeats across seeds and exceeds the measured seed noise floor;
- the predicted family pattern holds: physical/semantic families improve more
  than the `O-8`-type abstract controls;
- blind controls remain at chance, answer identity is 100%, and human ambiguity
  does not increase;
- stock VBVR Overall and OOD do not materially regress.

Use narrower language for the other outcomes:

- better only on themed evaluation = **domain adaptation**;
- `W1 ≈ W2 > W0` = **diversity augmentation**;
- `V1 > V2` = **layout/perception improvement**;
- VLM improves but WAN does not = **planner-side benefit only**;
- WAN improves while the VLM does not = **generator-prior benefit**, still a
  useful and novel result;
- `W1 ≤ W0` on abstract evaluation = stop scaling that theme.

## Recommended execution order

1. Fix/audit the pilot prompts so the same leak-free template is used in every
   rendering.
2. Run the seed-variance and task-specific scorer prerequisites already defined
   in [`dataset-realignment-plan.md`](dataset-realignment-plan.md).
3. Implement `V0` and `V1` once as the shared renderer interface.
4. Implement the five themes only for the listed pilot families and run the
   20-seed construction smoke test.
5. Run the 100-pair VLM screen.
6. Run the 20-item WAN compatibility screen on winners.
7. Spend GPU time on one three-arm WAN 5k-step probe; expand to another theme
   only after the first passes its transfer rule.

## Literature basis

- [VRIQ](https://arxiv.org/abs/2602.05382) reports higher scores on natural than
  abstract task sets and diagnoses a large perception component, but its natural
  and abstract examples are category-matched rather than item-matched.
- [Bongard-RWR](https://arxiv.org/abs/2411.01173) holds abstract concepts fixed
  while representing them with real-world images and finds that realism alone
  does not remove abstract-reasoning limitations.
- [Vision language models are blind](https://arxiv.org/abs/2407.06581) motivates
  the clean educational arm: controlled layout/separation changes were more
  effective than surface changes.
- [How Far is Video Generation from World Model](https://arxiv.org/abs/2411.02385)
  shows diffusion video models generalize by nearby cases and prioritize
  appearance attributes, motivating familiar domains but also the diversity
  control.
- [Domain Randomization](https://arxiv.org/abs/1703.06907) motivates keeping the
  abstract style in the mix and testing diversity independently of realism.
- [TraceVLA](https://arxiv.org/abs/2412.10345) supports representing useful
  spatiotemporal state visually, but only past traces are safe for a predictive
  VBVR task; it does not justify future-path overlays.
