# VBVR-Natural — an item-matched natural-domain video-reasoning benchmark

**Date:** 2026-08-14 · **Status:** active construction; a 50-clip VACE smoke and the
first fail-closed transfer gate have run (see `natural-domain-quality-gate.md`).
**Component:** 3 of 3 (see [`../CLAUDE.md`](../CLAUDE.md)). **Deliverable is the
benchmark itself**, not an A/B verdict about WAN.
**Companions:** [`family-classification.md`](family-classification.md) (all 100 families
tiered — the scoping input) · [`dataset-realignment-plan.md`](dataset-realignment-plan.md)
(answer-preservation gates, scorer probe) ·
[`theme-selection-experiments.md`](theme-selection-experiments.md) (theme design) ·
[`eval-metrics.md`](eval-metrics.md) ·
[`natural-domain-quality-gate.md`](natural-domain-quality-gate.md) (current gate and
50-clip result) ·
[`natural-production-improvement-research.md`](natural-production-improvement-research.md)
(post-smoke rendering diagnosis and next-method pilot).

**Goal.** Transfer VBVR-Bench into natural visual domains: the same reasoning problem,
the same latent state, the same answer, re-staged in a domain WAN's pretraining covers.
Every natural item is an **item-matched twin** of its abstract original. That matching
property is the whole value — it turns the set from "another benchmark" into an
instrument that isolates visual domain as a variable for any video model.

---

## Bottom line up front

1. **Only ~34 of the 100 bench families can be naturally staged at all.**
   [`family-classification.md`](family-classification.md) already tiered every family:
   Group A (14) + Group B (20) = **34 themeable**; Group C (16, intrinsically abstract
   Pure_Reasoning) + Group D (50, instruction-following over abstract geometry) = **66
   with no natural analogue — "the content *is* abstract form."** At 5 samples/family
   that is **~170 of the 500 samples**. "Transfer all 500" is not achievable as stated,
   and that is a finding about VBVR, not a shortfall in effort. Scope the artifact to
   the themeable subset and keep the abstract families in the benchmark as **abstract-only
   negative controls** — a benchmark that ships its own null cells is stronger, not weaker.

2. **One caveat on that number, and it is cheap to resolve.** The A–D grouping was
   made under the *training-intervention* question ("would theming improve what WAN
   learns?"), not the *benchmark* question ("can this problem be posed in a natural scene
   at all?"). Some Group D families are plausibly stageable even though theming wouldn't
   help them — "outline all trapezoids" becomes "outline all the round fruit in the
   crate." Re-adjudicate Group D on a **feasibility** axis before freezing scope (§1.2).
   It is a classification pass, not engineering, and it could move the ceiling from 34
   toward ~50.

3. **What flips now that the benchmark is the deliverable.** Two days ago I advised
   *don't build VIPE-grade realism yet* — that was right when realism was instrumentation
   for an experiment that a cheap probe might kill. It is **wrong now**: a natural-domain
   benchmark whose frames don't read as natural has no claim to the name. Realism is
   load-bearing, and it needs a **measured** target, not a vibe (§6.4). Likewise the
   evaluator and its validation stop being overhead and become shipped components.

4. **The frozen-model margin probe survives, with a demoted job.** It is no longer a
   go/no-go gate on the program — a null result is now a publishable benchmark finding,
   not a reason to stop building. It stays because it is cheap and it answers a **design**
   question: the realism dose-response tells us how real the renders must be before the
   model can tell the difference, which is exactly the bar §6.4 needs to set.

5. **The lane is open.** No published work re-stages a *video*-reasoning benchmark into
   naturalistic domains with matched items. VR-Bench does texture skins on mazes;
   Bongard-RWR+ does static images for VLMs; Physics-IQ is real filmed video with no
   abstract twin. Nobody has the matched pair on video, and nobody has measured pass@k
   as a function of visual domain at matched task content.

6. **Build order:** freeze scope (§1) → realism + GT pipeline on the 5 built families
   (§3–4) → evaluator + validation battery (§5–6) → ship the 34-family core → baselines
   and analyses (§8). The margin probe and the evaluator battery run in parallel and
   need no new assets.

---

## Part 0 — The artifact

What "VBVR-Natural" ships:

| Component | Contents |
|---|---|
| **Core matched set** | ~170 items (34 themeable families × 5) — twins of *actual* VBVR-Bench samples, so results are directly comparable with published VBVR-Bench numbers |
| **Extended set** | the same families regenerated from seeds to **20+ items/family** (~680+), both abstract and natural rendered by us — properly powered, not comparable to published numbers |
| **Per item** | natural first frame, natural GT video, prompt, latent-state metadata, `param_hash`, its abstract twin, and a **second nuisance render** (§6.2) |
| **Variants** | 3 natural stagings per family (e.g. billiards / air-hockey / marble tray) so appearance is not confounded with family identity |
| **Negative controls** | the T3 abstract families, shipped abstract-only, plus a per-family **recolour arm** (hue-permuted abstract, matched diversity) |
| **Evaluator** | EvalKit fork with a natural-domain detection layer — **criteria and weights unchanged** — plus cached detection artifacts |
| **Anchors** | per-family, per-domain floor and ceiling (§6.1–6.2) — without these the scores are not comparable across domains |
| **Baselines** | multiple video generators, plus human (§6.3, §8) |

**Density is a deliberate improvement over the source.** VBVR-Bench's 5 samples/family
gives SE ≈ 0.042 on a per-family effect — the size of the entire effect we would want to
detect. Building fresh, go to ≥20/family.

**Current state:** 5 families × 3 variants × 20 samples exist
(`scripts/themes/render_real_variants_blender.py`) — **G-12** collection/navigation,
**O-15** collision/bouncing, **O-17** subtractive colour, **O-18** refraction, **O-39**
path planning. The renderer reconstructs paths, reflections, refraction rays and maze
solutions **analytically from stored latent state**, so answers are preserved by
construction and never estimated from pixels. That property is the benchmark's core
validity claim and must never be traded away for realism.

---

## Part 1 — Scope

### 1.1 The themeable subset (from `family-classification.md`)

| Group | Families | Natural staging | Role in VBVR-Natural |
|---|---|---|---|
| **A** — de-leak + theme | 14 | T1, all | core |
| **B** — theme only (IF) | 20 | T1 ×12, T2 ×8 | core |
| **C** — de-leak only | 16 | T3 — abstract relational form | **abstract-only negative controls** |
| **D** — neither | 50 | none as classified | out of scope pending §1.2 |

T1 = real physical dynamics WAN pretrained on (rolling, bouncing, pouring, occlusion,
camera motion). T2 = real object with a conventional/symbolic task (clock, traffic light,
chart, shelf). T3 = intrinsically abstract relation — **must not improve under
naturalization; if it does, the pipeline has a confound.**

The five built families are a good spine but not a balanced pilot: all are T1/T2
predicted-positive. Group B contains the single cleanest test in the whole set —
**O-55 camera rotation around an object**, pure camera motion, WAN's strongest prior —
and it should join the pilot. **O-8 shape rotation (T3)** must join as the negative
control.

### 1.2 Re-adjudicate Group D on feasibility (do this before freezing scope)

Group D was dismissed as "no natural analogue (the content *is* abstract form)" — a
judgment about whether *theming would help training*. For a benchmark the test is
different: **can the problem be posed in a natural scene without changing what is being
reasoned about?** Pass each of the 50 through three questions:

1. Does the task have a physical or everyday referent (even a mundane one)?
2. Does a natural staging preserve the reasoning demand, or does it smuggle in a
   shortcut (a real apple is *obviously* round; the abstract version made you measure)?
3. Does the answer remain machine-decodable from natural pixels?

Expect the attention/marking block (G-4, G-9, G-22, …) to be largely stageable, geometry
predicates partly, symmetry/transform rarely, and symbol manipulation (O-3, O-4) never.
Output: a feasibility column appended to `family-classification.md` and a frozen family
list. Cost: a day of classification, no engineering.

---

## Part 2 — Novelty and the evidence it sits on

**Nobody has the matched video pair.** VR-Bench (arXiv:2511.15065) renders mazes in
multiple themes and texture skins — but skins, not semantic re-stagings, and no abstract
twin per item. VideoRLVR (arXiv:2605.15458) varies colour themes as nuisance
augmentation. Bongard-RWR / RWR+ (arXiv:2411.01173 / 2508.12026) is the true
item-matched re-rendering — static images, VLMs. Physics-IQ (arXiv:2501.09038) is
rule-scored natural video with no abstract counterpart. SynRL (arXiv:2603.17693) runs the
inverse direction for VLMs.

**Two forces will fight inside this benchmark, and it should be built to measure both.**
*Familiarity* pulls toward natural — Veo-3's own paper reports segmentation is better on
a green background than white (0.74 vs 0.66 mIoU) purely from training-set prevalence
(arXiv:2509.20328), the one direct generator-side familiarity result. *Pixel determinacy*
pulls toward abstract — PhysicsMind (arXiv:2601.16007) finds every tested video/world
model, **Wan2.2 included (+0.048 IoU)**, predicts clean synthetic better than real, and
PhyWorld §5.5 warns that realistic shading destroys the pixel-level determinacy that makes
abstract renders unambiguous. A benchmark that can separate these is more useful than one
that assumes an answer.

**Consequence for the abstract-only comparison arms:** all the item-matched *negative*
evidence in the literature is VLM-side, and the post-SFT regime differs again — VR-Bench
and VideoRLVR both find fine-tuned Wan-class models generalize across skins, i.e. surface
style stops binding after task-family SFT. So our own abstract-fine-tuned checkpoints
have abstract as their *training* distribution and natural as OOD, while base WAN is the
reverse. Report both; predict opposite signs.

---

## Part 3 — Construction A: natural first frames

Hard constraint: any latent-diffusion editor round-trips an 8× VAE, so **pixel-exact
restyling is impossible by construction**. Since answers and evaluators key on positions
and colours, every 2D-editing route needs an automatic extract-and-compare gate
(re-detect positions/colours, compare to scene ground truth, reject/retry —
ControlNet++'s cycle-consistency idea, arXiv:2404.07987, used as a gate).

| Route | Geometry guarantee | Notes |
|---|---|---|
| **A. 3D-native re-materialization** — Cycles + photogrammetry PBR (Poly Haven / BlenderKit, CC0) + 16K HDRI + camera response (sensor noise, DOF, chromatic aberration, real tone curve); Infinigen (arXiv:2306.09310, BSD) vegetation for hedge/orchard; Material Palette (arXiv:2311.17060) to extract PBR from real reference photos of felt/hedge/concrete | **exact, by construction** | **primary.** One-time per scene family, render time only. Archviz-grade indoor is solved artist practice; Infinigen proves procedural photoreal vegetation in pure Cycles |
| **B. Structure-pinned diffusion restyle** — FLUX.1-Depth-dev initialized from our render at SDEdit strength ~0.25–0.4 so the init pins colours/identities while depth pins geometry; or Qwen-Image-Edit-2511 as a separately gated appearance editor | few-pixel; drift is stochastic per seed → reject-resample converges | realism upper rung, behind the gate. The official Qwen release improves drift/geometric consistency but does **not** document native depth/edge control. LucidSim (arXiv:2411.00083) is precedent that depth-ControlNet imagery preserves task-load-bearing geometry well enough for zero-shot real-robot transfer |
| **C. Instruction editors** — FLUX.1 Kontext dev, Qwen-Image-Edit-2511, FLUX.2 dev | learned, not enforced; documented residual zoom/shift and colour drift | exploration only |

**"ViPE-quality" resolved:** ViPE is NVIDIA's *Video Pose Engine* (arXiv:2508.10934), an
annotation engine over ~100K in-the-wild internet videos — not a generator. As a realism
bar it operationally means "in-distribution for a model pretrained on natural web video,"
which §6.4 turns into a measurable target.

If route B under-delivers, **DiffusionRenderer** (arXiv:2501.18590) forward-renders
photoreal frames directly from Blender G-buffers, and its **albedo conditioning carries
object colours** — the one channel where object identity survives by input rather than by
luck.

---

## Part 4 — Construction B: matched natural GT video

Every natural item needs a full natural GT video with identical trajectory, timing, frame
count and camera, because EvalKit compares generated video against GT pixels.

1. **The 2023 zero-shot V2V toolbox is obsolete** — TokenFlow, CoDeF, Rerender-A-Video,
   AnyV2V, ControlVideo, Ctrl-Adapter are SD1.5/SVD-bound, ≤512p, dominated on both
   consistency and realism. Only CoDeF's edit-canonical-then-warp idea survives, and we
   implement it better with exact sim flow.
2. **The current SOTA is in our stack.** VACE (arXiv:2503.07598) —
   **Wan2.2-VACE-Fun-A14B** (Apache-2.0, multi-resolution incl. **square 1024**,
   depth/canny/trajectory control, ~60 GB with offload) with DiffSynth-Studio shipping
   both inference and LoRA/full training scripts (`vace_video` / `vace_reference_image`).
3. **Our structural advantage:** every published V2V method *estimates* depth/edges/flow
   from source video; Blender exports **ground-truth** control passes (Z-pass depth,
   Freestyle edges, Cryptomatte instance masks, exact per-pixel motion vectors),
   eliminating estimator error — the largest avoidable source of drift. Add
   Go-with-the-Flow (arXiv:2501.08331) warped-noise init from exact motion vectors.
4. **Cosmos-Transfer is a comparison arm, not the backbone.** Transfer1
   (arXiv:2503.14492) measures Edge F1 0.20 / depth si-RMSE 0.47; Transfer2.5
   (arXiv:2511.00062) fits one 80 GB GPU but its current single-view recipe uses
   720p/93-frame clips. Cosmos 3 now exposes edge/depth/segmentation/blur transfer, but
   its published modular examples use 121 frames at 30 fps. Both remain useful
   sim-to-real ceilings with more integration cost than masked VACE.

**Recommendation: route A (3D-native) produces the shipped GT** — trajectories, timing,
frame count and camera exact by construction, temporal consistency free, evaluator
reference trustworthy. The VACE route is admissible only behind:

**The trajectory-preservation gate (build first — it is dual-use).** Project the
simulator's logged trajectories to 2D → seed CoTracker3 (arXiv:2410.11831) at object
centroids → track → threshold endpoint/per-frame error; plus SAM 2.1 mask propagation
scored as IoU against Cryptomatte GT. Precedent: Motion Fidelity (arXiv:2311.17009),
IVEBench. The same gate validates restyled first frames, any generative arm, generated
model outputs at eval time, and our own renders as a regression test. Cost calibration
from Ditto (arXiv:2510.15742): ~17 GPU-min/clip at 1M scale — trivial at bench scale.

---

## Part 5 — The evaluator, as a shipped component

**This is genuinely novel and therefore on us to validate:** no published work ports a
rule-based evaluator suite from synthetic to natural imagery with criteria and weights
frozen. Every ingredient has precedent — detector-grounded rule scoring on natural images
is proven and human-validated (GenEval arXiv:2310.11513, **83% human agreement vs 88%
inter-annotator ceiling**; T2V-CompBench arXiv:2407.14505 uses Grounding DINO + SAM +
tracking as its metric layer at Kendall τ 0.41–0.66; VPEval arXiv:2305.15328 formalizes
swappable perception modules under fixed scoring logic). ClevrTex (arXiv:2111.10265) is
the warning: adding realistic texture to CLEVR broke *every* flat-domain method.

**Stack (open weights only).** MM-Grounding-DINO or Grounding DINO (Apache-2.0)
text-prompted boxes on frame 0 → **SAM 2.1** Hiera-L mask propagation. **Never Grounding
DINO 1.5/1.6/2.0/DINO-X — API-only, non-pinnable, fatal for a shipped evaluator.**
Evaluate SAM 3 (arXiv:2511.16719) as the single-model replacement.

**Per-family mapping** — emit the same abstractions the abstract evaluator consumed:
presence/identity from concept-prompted masks; **colour from mask-interior median CIELAB**
against per-family calibrated swatches (GenEval's pattern) replacing the
`cv2.inRange` HSV bands that 86/100 evaluators hardcode; position/count from centroids;
trajectories from SAM2 centroid tracks or CoTracker3 seeded at frame 0, with
occlusion/visibility flags gating which frames score. Multi-instance distractors (15
billiard balls) disambiguate at t=0 by colour+position with per-frame identity
verification; DAM4SAM (arXiv:2411.17576) if drift appears.

**Determinism.** Pinned versions; batch 1, single stream;
`torch.use_deterministic_algorithms(True)`; no TF32 on the decision head; **cache detector
outputs (boxes / RLE masks / tracks / colours) to JSON per video and make the scorer a
pure function of the cache**; hysteresis margins so a decision within ε of a threshold is
flagged for audit rather than silently scored. The cache ships with the benchmark, so
others can re-score without re-running detection.

---

## Part 6 — Validity apparatus

This is what separates a benchmark from a pile of videos.

### 6.1 Cross-domain scores are not comparable, and the fix is anchoring

The literature is unambiguous. SSIM is content-dependent to the point of pathology
(arXiv:2006.13846); the perception–distortion tradeoff (arXiv:1711.06077) means **more
photorealistic output necessarily scores worse on pixel-aligned distortion** — natural
texture is never pixel-aligned with GT texture, so a better natural clip can score lower.
DISTS (arXiv:2004.07728) exists precisely because SSIM misjudges texture resampling.

**Therefore:** primary metric is the **task-specific (reasoning) subscore** — which is
already our headline path (`task_specific_only=True`). The blended score ships only
**anchor-normalized**, with DISTS and DreamSim (arXiv:2306.09344) on final frames as a
divergence flag. Conclusions come from paired within-item deltas, never cross-domain
absolutes.

### 6.2 The two-render ceiling (Physics-IQ's instrument, cheaper for us)

Physics-IQ filmed every scenario **twice** and normalized so real-vs-real scores 100%,
which is what makes their rule-based metrics comparable across scenes. We get the same
instrument almost free: **render each item a second time with identical latent state but
different nuisance draws** — lighting seed, camera jitter, asset instance, material
variation. That pair defines the **per-domain, per-family ceiling**. Complementary
ceiling: the **Wan-VAE round-trip** of GT (no generator can beat its own VAE's
reconstruction, and that penalty differs by domain). **Floor** = wrong-video from the same
family. Every shipped score is min–max normalized between its own domain's floor and
ceiling.

This is not optional bookkeeping: without it, the benchmark's natural arm carries a
mechanical penalty that looks exactly like a reasoning deficit.

### 6.3 Human baseline

Mandatory for a reasoning benchmark, and it is what makes headroom interpretable
(Bongard-RWR's humans scored 65% where models scored ~10%; without that number the model
scores mean little). Run it on both domains over the same items — the abstract-vs-natural
human delta is also the **difficulty subtraction** that VRIQ failed to do, and it is the
control that distinguishes "natural is easier for models" from "natural is just easier."

### 6.4 Measure realism; don't assert it

"Still closer to polished synthetic than VIPE-quality" is currently a judgment. Convert it
to a number: distance from a **real reference corpus** (real billiards footage, hedge-maze
walkthroughs, warehouse video) via FID / DreamSim / DINOv2 feature distance, reporting the
abstract arm's distance as contrast. Ship the numbers. The target is stated as a fraction
of the abstract→real gap closed, and §7's dose-response probe sets how much is *needed*.

### 6.5 Controls, and contamination

- **Negative-control families (T3)** — must not improve under naturalization.
- **Recolour arm** — hue-permuted abstract at matched diversity. This is what makes
  "not merely recolouring" an empirical claim rather than an assertion.
- **Blind control** — a model seeing prompt + first frame only must be at chance;
  catches theme→answer leakage.
- **Answer-preservation gates** (`dataset-realignment-plan.md` §5.5): `param_hash`
  identity (100% by construction), answer legibility decoded from natural pixels (the
  §5 detector does this for free), two-rater human audit on 20 clips/family with κ
  reported.
- **Contamination resistance** — procedural generation means a **public set plus a
  privately held regeneration seed**; scores can be re-verified on fresh items that
  cannot have been trained on. Few video benchmarks can offer this. Ship the generator
  configuration, withhold a seed range.

### 6.6 Difficulty calibration

Check before freezing: no family saturated (>0.9) or floored (<0.1) for all baseline
models in either domain, and EvalKit's own ceiling measured per family (the abstract
ceiling is **~0.92, not 1.0** — feeding GT back scores 0.9214). Report per-family
ceilings alongside scores.

---

## Part 7 — Build order

**S1 — Freeze scope (days, no GPU).** §1.2 feasibility re-adjudication of Group D;
frozen family list; add **O-55** (T1, camera motion) and **O-8** (T3, negative control)
to the pilot.

**S2 — Realism + GT pipeline on the built families (the main engineering).** Route A
materialization pass on G-12/O-15/O-17/O-18/O-39; second nuisance render per item (§6.2);
GT videos with exported control passes; realism measured against the reference corpus
(§6.4). Gate: realism target met, `param_hash` identity 100%, human audit passed.

**S3 — Evaluator + battery (parallel with S2, CPU/A6000).** Build the §5 stack for the
pilot families; run: **abstract-domain regression test** (adapted stack must reproduce
stock evaluator task-specific subscores on abstract video, Spearman ≥ 0.9 — the single
strongest proof that only the perception layer changed); per-family unit tests on GT
*and* WAN-generated frames (F1 ≥ 0.95, colour ≥ 0.98, ≈0 ID switches); positive control
(natural GT scores at its own ceiling); negative controls incl. counterfactual renders
and monotonic degradation; human correlation (τ ≥ ~0.5, agreement approaching
inter-annotator); stability ≪ 0.004.

**S4 — Frozen-model probes (cheap, parallel).** Margin probe: render counterfactual GT
(same first frame, same style, wrong-but-smooth dynamics — wrong bounce angle, wrong
path, wrong mix colour) and measure loss(counterfactual) − loss(correct) with **shared
noise draws** and a mid-SNR timestep band (Diffusion Classifier recipe, arXiv:2303.16203).
Margins are within-domain contrasts, so the texture/complexity confound that invalidates
raw loss comparison (Serrà ICLR 2020; Nalisnick arXiv:1810.09136) cancels. Run it up the
realism ladder (abstract → v3 → materialized → diffusion-restyled) to **set the realism
bar** for §6.4. Counterfactuals double as S3's corruption controls.

**S5 — Ship the core.** Extend S2–S3 to the 34-family core set; both matched (~170) and
extended (~680) sets; anchors, caches, generator configs, held-out seeds.

**S6 — Baselines and analyses (§8).**

---

## Part 8 — What the benchmark is for

The analyses it enables, in order of novelty:

1. **Item-matched abstract-vs-natural on video generators** — unclaimed. Base WAN,
   our fine-tuned checkpoints (opposite predicted signs, §2), plus external models
   (Veo-3.x, Sora-2, Kling, Wan2.2 variants) so it is a benchmark rather than a
   self-report. Paired per-item deltas, per-family before pooling, bootstrap CI + sign
   test; report against the ±0.04 clustered noise band.
2. **pass@k by visual domain at matched content** — unclaimed. Per Video-T1
   (arXiv:2503.18942) test-time scaling rescues latent competence, not absent competence;
   per TBS (arXiv:2606.13861, on our exact base model) structured search surfaces OOD
   solves that root sampling never produces. So the domain effect may live entirely in
   the tail — k=1 flat with pass@k diverging is a real and interesting outcome.
3. **Frozen-model familiarity vs. task performance** — does the S4 margin predict which
   families move?
4. **Human-vs-model domain deltas** — the difficulty subtraction (§6.3).
5. **Downstream:** mixed abstract+natural training (then follow
   `dataset-realignment-plan.md` E3's matched-diversity arms — W1/W2, fixed steps,
   prompt-tagged style so abstract can still be elicited at eval).

---

## Part 9 — Integrity checklist

1. **First-frame chain.** The conditioning image must be bit-identical to frame 0 of the
   GT **as encoded** — extract from the encoded file, not the pre-encode render, or
   first-frame consistency measures codec drift. H.264 chroma subsampling penalizes fine
   natural texture more than flat fills; encode GT at CRF ≤ 12 or losslessly.
2. **GT self-consistency.** Natural GT and natural first frame come from the same render
   of the same scene — never an independently edited image.
3. **Prompt-domain congruence.** Natural arms get prompts describing the natural scene
   (same semantics, entity words swapped). Since our fine-tuned checkpoints only ever saw
   abstract-style captions, include a diagnostic cell — natural frame × abstract-style
   prompt — to separate visual-domain OOD from caption-style OOD.
4. **Theme ≠ answer, theme ≠ family shortcut.** Randomize variant within family; keep the
   blind control.
5. **No mixed-provenance comparisons.** Never score the natural arm with the adapted
   evaluator and the abstract arm with the stock one unless §S3's regression test passed;
   after it passes, use the adapted stack for both so detector bias cancels in the pair.
6. **Provenance annotation** on every run: checkpoint, planner, scorer version, detection
   cache hash, domain, pre/post-cv2-repair. Differencing arms that differ in more than the
   intervention has already manufactured one false finding in this project.
7. **Power honesty.** 20 pairs/family detects only |Δ| ≳ 0.13 per family; ~0.06 pooled
   over 100 pairs. The pilot is a large-effect screen — a null bounds the effect, it does
   not prove zero. Say so in the write-up.
