# Realistic Theming of VBVR: Literature Memo

**Date:** 2026-08-10 · **Feeds:** dataset-improvement decision (theming axis) ·
**Scope:** train-time re-theming of VBVR clips / first frames for
Wan2.2-TI2V-5B fine-tuning and Qwen-VL reasoning. Companion workstream:
[`vbvr-prompt-leak-comparison.md`](vbvr-prompt-leak-comparison.md) (prompt axis).

> ## ⚠ CORRECTION (2026-08-10, same day): the VLM-side verdict below is TOO STRONG
>
> A follow-up methodology review found a **controlled counterexample** that this
> memo missed. **Bongard-RWR** (predecessor of Bongard-RWR+, arXiv:2508.12026)
> re-rendered *the same abstract concepts* as realistic photographic imagery —
> which is exactly the intervention proposed here — and models got **worse**:
> GPT-4o **17% → 8.3%**, Claude 3.5 Sonnet 13% → 1.7%, Gemini 1.5 Pro 7% → 5.0%,
> while natively-real benchmarks (Bongard-HOI) score 35–46% and humans score 65%
> on the re-rendered set. The authors' conclusion is the opposite of this memo's:
> *"the discrepancy is more related to the **specific underlying concepts than
> the visual domain**."*
>
> So VRIQ and Bongard-RWR **disagree**, and Bongard-RWR is the closer analogue to
> what we would actually do: VRIQ instantiates *similar task types* in two styles
> (so its abstract and natural sets are not the same items), whereas Bongard-RWR
> holds the concept fixed and changes only the rendering. Treat the theming
> hypothesis as **contested, not supported**, and see
> [`dataset-realignment-plan.md`](dataset-realignment-plan.md) for the experiment
> designed to settle it on our own data.

## TL;DR

- **VLM side — hypothesis SUPPORTED by controlled evidence.** VRIQ (2602.05382) ran the exact A/B: identical reasoning tasks rendered abstract vs. natural. Natural renderings gain ~10–20 pp across nearly every category (sequence completion 28.18%→44.21%, odd-one-out 27.32%→47.29%). Failure analysis: 56% of errors are perception-only, 1% reasoning-only. Independent replication of the mechanism: ~80% of failures on ARC-style benchmarks are perception errors (2512.21329).
- **Mechanism is well-grounded:** VLMs are near-blind on synthetic line-graphics ("VLMs are blind," 2407.06581 — but note their linear probes show the *encoder* sees the info; the LM fails to decode it), and LLMs/LMMs show human-like *content effects* — reasoning is more reliable on believable, realistic content than abstract/nonsense content (Dasgupta et al., 2207.07051; mirrors the classic Wason-task thematic-materials effect, Griggs & Cox 1982).
- **Tempering evidence:** realistic rendering is *not sufficient* — KiVA (2407.17773) and Bongard-RWR+ (2508.12026) both use real/realistic imagery and frontier models still fail at rule extrapolation and fine-grained concepts. Expect theming to lift the perception floor, not to solve the reasoning ceiling (consistent with our own finding that the hard-task ceiling is VLM reasoning, not perception).
- **Video-gen side — hypothesis PLAUSIBLE but NOT directly tested anywhere.** No paper fine-tunes a video diffusion model on themed-vs-abstract versions of the same reasoning task. Closest: phyworld (2411.02385) shows video diffusion models trained on synthetic 2D physics do case-based *appearance* matching (color > size > velocity > shape) and fail OOD; **coverage/diversity of the training set, not realism per se, drives combinatorial generalization**. This supports *theme-as-augmentation* more than *theme-as-canonicalization*.
- **Biggest risk is train/eval distribution mismatch:** VBVR-Bench is abstract and scored by rule-based EvalKit. Training mostly-themed and evaluating abstract is a transfer bet the literature does not underwrite; domain-randomization results (Tobin et al., 1703.06907) argue for keeping the abstract theme *in* the training mix and adding themes as extra domains.
- **Feasibility unlock:** VBVR's generators are public and deterministic (VBVR-DataFactory, Apache-2.0; seed+params → first_frame/prompt/ground_truth.mp4). Procedural re-skinning at the generator level is the cheap, answer-preserving-by-construction path — no diffusion-based re-rendering of 100k clips needed.
- **Recommended experiment:** pick 5–10 failing-but-perception-bound generator families, produce themed variants at the generator level (N themes + original), train the standard ~5k-step probe with a theme-balanced mix, evaluate on (i) unchanged VBVR-Bench (transfer) and (ii) a themed clone of the same bench samples regenerated from seeds (in-theme). The VLM-side claim can be tested in one day with zero training: run Qwen-VL on themed vs. original first frames of the 7 families that ship metadata.json.

---

## 1. VLM side: abstract vs. realistic renderings of the same task

**Strong (controlled) evidence FOR:**

- **VRIQ: Benchmarking and Analyzing Visual-Reasoning IQ of VLMs (arXiv:2602.05382).** The only direct A/B found: the same reasoning task types instantiated as abstract puzzles vs. natural-image variants. Abstract ≈ 28% (near random); natural ≈ 45%. Per-category: sequence completion 28.18→44.21, odd-one-out 27.32→47.29 — "grounding reasoning tasks in natural imagery leads to consistent gains of roughly 10–20 percentage points… across nearly all categories." Attribution: "around 56% of failures arise from perception alone, 43% from both, and only 1% from reasoning alone."
- **Your Reasoning Benchmark May Not Test Reasoning (arXiv:2512.21329).** On Mini-ARC, ACRE, Bongard-LOGO: "approximately 80% of model failures stem from perception errors"; routing perception through language descriptions largely closes the gap. Abstract-rendering perception is the bottleneck, which is precisely what theming attacks.
- **Vision language models are blind (arXiv:2407.06581, ACCV 2024).** SOTA VLMs average 58% on trivially easy synthetic line-graphics (overlapping circles, line intersections). Crucially, linear probing shows the vision encoder *contains* the information — the failure is in decoding synthetic-graphic features into tokens, a distribution problem, since VLM instruction data is overwhelmingly natural imagery.
- **Language models show human-like content effects on reasoning tasks (arXiv:2207.07051, Dasgupta et al.).** Controlled NLI/syllogism/Wason experiments: "models reason more effectively about believable situations than unrealistic or abstract ones." The cognitive-science original: realistic/familiar framing flips human Wason-task success from ~10–20% to ~70%+ (Griggs & Cox 1982, *Brit. J. Psych.*). This is the exact effect the owner hypothesizes, demonstrated on the language side.

**Evidence AGAINST / limiting:**

- **KiVA (arXiv:2407.17773).** Visual analogies built from *real-world everyday objects*, solvable by 3-year-olds; GPT-4V/o1-class models identify *what* changed but fail at *how* and at extrapolation. Realistic content did not rescue relational reasoning.
- **Bongard-RWR+ (arXiv:2508.12026).** Translated abstract Bongard concepts into 5,400 realistic images (Pixtral-12B descriptions → Flux.1-dev synthesis): VLMs "consistently struggle with discerning fine-grained concepts" even in realistic form. (Notably, their pipeline — describe → re-synthesize → verify — is a template for our re-theming QA.)

**Verdict:** theming should recover a meaningful chunk of the *perception-bound* error mass (the majority, per two independent studies) but not the relational-reasoning ceiling. Given our earlier diagnosis that VBVR failures split into perception-bound and capability-bound families, theming is best targeted at the former.

## 2. Video-generation side: distribution shift and structure-preserving re-rendering

**What the literature actually shows (no direct test of our hypothesis exists):**

- **How Far is Video Generation from World Model (arXiv:2411.02385, ICML'25).** Diffusion video models trained *on* synthetic 2D physics learn in-distribution dynamics nearly perfectly but fail OOD; they generalize by **case-based imitation with an appearance hierarchy (color > size > velocity > shape)** — "video generation models may prioritize visual appearance changes over physical accuracy." Two readings for us: (i) our 5B model can learn abstract VBVR dynamics fine in-distribution (matches base 0.2955 → FT 0.5636); (ii) what improves *generalization* is combinatorial **coverage/diversity** of the training distribution, not realism per se. This is the strongest argument for theme-as-augmentation and against betting on realism alone.
- **Catastrophic forgetting under domain-shifted fine-tuning** is real for diffusion models: fine-tuning erodes pretrained priors and can cause content collapse (e.g., latent-replay work, arXiv:2509.10529; LaVie observations, arXiv:2309.15103). Training 100% abstract 2D pushes Wan far from its natural-video prior; keeping some training data closer to that prior (themed clips, real-texture assets) plausibly preserves priors that the OOD bench split needs — *plausible, not demonstrated*.
- **Sim2real:** domain randomization (Tobin et al., arXiv:1703.06907) transfers *unrealistic*-textured synthetic training to real deployment via variability, and realism-vs-randomization comparisons in detection find physically-based realism helps but randomization is competitive (Eversberg & Lambrecht 2021, *Sensors*, PMC8659618). Consensus: **variability ≥ realism** for transfer. Caveat: all of this is discriminative-model evidence; treat as suggestive for generative training.
- **Structure-preserving re-rendering machinery exists and is mature:** ControlNet (arXiv:2302.05543) and InstructPix2Pix (arXiv:2211.09800) for first frames; zero-shot video re-styling via Rerender-A-Video (arXiv:2306.07954), TokenFlow (arXiv:2307.10373), CoDeF (arXiv:2308.07926); and — most relevant to us — **VACE: All-in-One Video Creation and Editing (arXiv:2503.07598)**, Wan-family, unified V2V/masked-V2V conditioning. If we ever re-theme by neural re-rendering, VACE on Wan is the natural tool.
- One reassurance on "abstract 2D is maximally OOD for Wan": it isn't — Wan2.x pretraining includes animation/cartoon styles; flat 2D isn't outside its support, just thin in it.

## 3. Closest prior art for "re-theme the benchmark to boost reasoning"

- **Bongard-LOGO → Bongard-HOI (arXiv:2205.13803) → Bongard-RWR/RWR+ (arXiv:2508.12026):** the one lineage that literally re-represents an abstract reasoning benchmark with realistic images. Direction of travel there was evaluation (do models get it *with* real images?) — answer: still hard. No training-side result.
- **Mind's Eye (arXiv:2210.05359):** grounding LM reasoning in a *realistic physics simulation* (MuJoCo rollouts injected as evidence) dramatically improves physical reasoning — evidence that moving a reasoning task into a grounded, familiar substrate helps, though the mechanism (extra evidence) differs from re-skinning.
- **VideoPhy (arXiv:2406.03520), Physion (arXiv:2106.08261):** physics reasoning evaluated in realistic scenes; establish that realistic-scene dynamics are the home domain of these models but don't compare against abstract renderings.
- **GSM-Symbolic (arXiv:2410.05229):** changing surface instantiations of the same math problem swings LLM accuracy — surface form matters, and robustness comes from training-time surface diversity. Analogy: themes are surface instantiations of a VBVR generator's latent rule; many-theme training is the visual analog of instance augmentation.
- **VideoRLVR (arXiv:2605.15458)** — our planned RL line — trains/evaluates on Maze, FlowFree, Sokoban (all abstract renderings) and reports OOD gains from dense decomposed rewards, *not* from visual domain manipulation. Nothing in that line touches theming; a themed-VBVR result would be novel there.
- **Genie (arXiv:2402.15391)** learns a world model from real platformer videos — tangential; supports only the broad claim that interaction dynamics are learnable from realistic 2D game footage.

**Net:** nobody has shown "re-theme training data realistically → reasoning metric goes up" for either VLMs or video models. VRIQ (eval-side) plus content-effect results make it a well-motivated hypothesis; the training-side experiment is open — that's a contribution opportunity for us, but it means we're validating, not applying, established practice.

## 4. How to apply it to VBVR (ranked)

1. **(c) Procedural re-skinning at the generator level — RECOMMENDED FIRST.** VBVR's 300+ generators are public, deterministic, Apache-2.0 (VBVR-DataFactory; seed+params → first_frame/prompt/GT video). Modify renderers to swap sprites/palettes/backgrounds for realistic assets (dominoes → real domino photos on a wood table; maze walls → hedges; color-mix blobs → paint) while the task logic and answer are untouched *by construction*. Cost: CPU-only regeneration (the factory produces "millions of instances in minutes" on Lambda; local regeneration of a 100k-equivalent is cheap next to any GPU option). Risk: engineering effort scales with number of families (each generator is its own repo); realistic *sprites composited on 2D logic* is "concrete," not photoreal — but that's exactly the KiVA/Bongard-RWR level of realism where VLM gains were measured (VRIQ's natural variants are similarly composited).
2. **(d) Theme-as-augmentation over theme-as-canonicalization.** Whatever the rendering path, train on a mix: original abstract + K themes per family (not one fixed realistic theme). Evidence: domain randomization (1703.06907), phyworld's diversity-driven combinatorial generalization (2411.02385), GSM-Symbolic's surface-diversity logic (2410.05229). Keeping the abstract theme in the mix also protects unchanged-VBVR-Bench performance. A canonical single theme risks trading one narrow distribution for another and breaking eval alignment.
3. **(a) First-frame re-theming with ControlNet/InstructPix2Pix-class editors, model continues.** Only coherent as part of a *consistently re-rendered clip* (themed first frame + themed GT video). Theming only the conditioning frame while GT stays abstract creates contradictory training pairs; at inference it's OOD for a model fine-tuned on abstract dynamics (phyworld's appearance-matching says it will drift toward whatever training appearance is nearest). Use only as a quick *VLM-side* probe (themed first frames → does Qwen-VL's plan accuracy rise?) — that costs one afternoon and directly tests the perception-bottleneck claim on our data.
4. **(b) Full neural video re-theming (VACE on Wan / Rerender-A-Video / TokenFlow).** Highest fidelity to "realistic," highest cost and risk: ~1–5 GPU-min per 81-frame clip → order 200–700 A6000-days for 100k clips; per-clip failure modes (identity drift, attribute swaps) can silently change answers, so it needs automated verification (final-frame checks against metadata.json exist for only 7/100 families). Use, at most, on a small subset for a fidelity ceiling comparison against (c).

**Cheapest decisive probes, in order:** (i) zero-training VLM A/B on themed vs. original first frames (families with metadata.json for auto-scoring); (ii) generator-level themed 5–10 families → standard 5k-step probe (one change per run, per owner rule) → eval on unchanged bench + seed-matched themed bench.

## 5. Risks and caveats specific to us

- **Eval must stay fixed (or be re-verified).** VBVR-Bench + rule-based EvalKit score against abstract GT. Default design: theming is **train-time-only augmentation, eval untouched** — which makes the experiment a *transfer* claim, and the literature (sim2real aside) doesn't guarantee abstract-target transfer from themed training; the abstract-in-the-mix requirement in (d) is the hedge. A themed eval is *possible* because generators are deterministic (regenerate bench samples from seeds under a theme, GT regenerates with them), but EvalKit's rules would need re-validation per theme, and themed-bench numbers wouldn't be leaderboard-comparable.
- **Answer preservation.** Neural re-rendering can silently alter the answer (a re-textured domino flips its pip count). Generator-level re-skinning avoids this by construction; any diffusion-based path needs a verify step (Bongard-RWR+'s describe→synthesize→manually-verify pipeline is the template, and manual verification is what capped RWR at 60 instances — automate or stay procedural).
- **Leakage through theme.** If theme correlates with task family or answer (e.g., all mazes become hedges), models can shortcut on texture — texture bias is well documented (Geirhos et al., arXiv:1811.12231). Randomize theme⊥answer and theme⊥family where possible.
- **Perception gains ≠ reasoning gains.** KiVA/Bongard-RWR+ predict the capability-bound families (rotation, pathfinding at depth) won't move. Target theming at families our failure analysis marked perception-bound; use the others as negative controls.
- **Compute/ops:** node-local NVMe staging, metadata.csv rebuild, and the 5k-step-probe-first rule all apply; themed data multiplies dataset size by (K+1) unless subsampled per epoch. Prompt text must be re-themed consistently with visuals (ties into the prompt-leakage workstream — themed prompts must also not leak answers; see [`vbvr-prompt-leak-comparison.md`](vbvr-prompt-leak-comparison.md)).

## References

1. VRIQ: Benchmarking and Analyzing Visual-Reasoning IQ of VLMs — arXiv:2602.05382
2. Your Reasoning Benchmark May Not Test Reasoning: Revealing Perception Bottleneck in Abstract Reasoning Benchmarks — arXiv:2512.21329
3. Vision language models are blind — Rahmanzadehgervi et al., arXiv:2407.06581 (ACCV 2024)
4. Language models show human-like content effects on reasoning tasks — Dasgupta et al., arXiv:2207.07051
5. Griggs & Cox, "The elusive thematic-materials effect in Wason's selection task," *British Journal of Psychology* 73:407–420, 1982
6. KiVA: Kid-inspired Visual Analogies for Testing Large Multimodal Models — arXiv:2407.17773
7. Bongard-RWR+: Real-World Representations of Fine-Grained Concepts in Bongard Problems — arXiv:2508.12026
8. Bongard-HOI — arXiv:2205.13803
9. How Far is Video Generation from World Model: A Physical Law Perspective — Kang et al., arXiv:2411.02385 (ICML 2025)
10. Domain Randomization for Transferring Deep Neural Networks from Simulation to the Real World — Tobin et al., arXiv:1703.06907
11. Eversberg & Lambrecht, "Generating Images with Physics-Based Rendering for an Industrial Object Detection Task: Realism versus Domain Randomization," *Sensors* 2021 (PMC8659618)
12. ControlNet — arXiv:2302.05543 · InstructPix2Pix — arXiv:2211.09800
13. Rerender-A-Video — arXiv:2306.07954 · TokenFlow — arXiv:2307.10373 · CoDeF — arXiv:2308.07926
14. VACE: All-in-One Video Creation and Editing — arXiv:2503.07598
15. Mind's Eye: Grounded Language Model Reasoning through Simulation — arXiv:2210.05359
16. VideoPhy — arXiv:2406.03520 · Physion — arXiv:2106.08261
17. GSM-Symbolic — arXiv:2410.05229
18. Video Models Can Reason with Verifiable Rewards (VideoRLVR) — arXiv:2605.15458
19. Genie: Generative Interactive Environments — arXiv:2402.15391
20. Geirhos et al., ImageNet-trained CNNs are biased towards texture — arXiv:1811.12231
21. VBVR-DataFactory — github.com/Video-Reason/VBVR-DataFactory (Apache-2.0; 300+ deterministic seed-parameterized generators)
22. Mitigating Catastrophic Forgetting and Mode Collapse in Text-to-Image Diffusion via Latent Replay — arXiv:2509.10529 · LaVie — arXiv:2309.15103
