# Reaching VIPE-quality natural themes — literature survey and recommendation

*2026-08-21. Follow-up to `natural-domain-transfer-plan.md` Parts 3–4, triggered by the
owner's decision that generation is allowed as long as trajectories are preserved.*

Disambiguation first: the paper behind visual-prompt-engineering.github.io is **VIPE,
arXiv:2607.25537 (DeepMind, Geirhos et al.)** — *Visual Prompt Engineering for video
models*. It is unrelated to NVIDIA's **ViPE** video pose engine (arXiv:2508.10934) that
`natural-domain-transfer-plan.md` §"ViPE-quality resolved" discusses; that section
resolved the wrong acronym and is superseded by this doc.

## 1. How VIPE actually produces "macro PCB electronics" quality

**They never render. The entire look is a frontier image-editing model.**

| Stage | Model | What it does |
|---|---|---|
| Ideator | Gemini 3.1 Pro | Proposes edit instructions in natural language; freeform mode generates n=20 sequential proposals, each conditioned on the previous ones to force diversity |
| Editor | Nano Banana Pro / 2 (Gemini image editing) | Applies each instruction, m=5 candidate variants per instruction |
| Filter | Gemini 3.1 Pro | Scores the 5 candidates with a scoring function S(v, xᵢ), keeps the best |

Two automation variants: **Freeform** (open-loop diverse proposals) and **ACE — Atomic
Concept Editing** (tree search over add/remove/replace single-concept edits, closed-loop
with autorater feedback, learned "constitutions" guiding mutations).

The canonical instruction (VPCT task, verbatim):

> "Transform this into a realistic photograph, without changing the camera perspective
> that is facing the wall dead on. Replace the white circle with a small red billiard
> ball. Replace each black line by a wooden shelf board of exactly the same length,
> orientation, and placement. Do not add anything else."

Note what this is: **element-wise semantic substitution with explicit invariants**
(camera fixed, geometry fixed, nothing added) — the same principle we extracted from
their gallery earlier, now confirmed as their literal prompt template.

**Their verification is soft.** Best-of-5 VLM filtering plus a post-hoc author check
that the edit "did not accidentally make the problem easier." No hard geometric gate.
They can afford this because they only need the *input image* of a task instance to stay
correct — they never produce ground-truth videos. We do, which is the entire delta
between their problem and ours (§3).

**Headline numbers:** VPCT with Veo 3.1: 41.3% → 59.3% (+18 pp); a single VIPE variant
(59.3%) beats 20-attempt self-consistency on the original rendering (50%). Sort-3
numbers 4% → 76%; maze variants 50–75% error reduction.

## 2. The measured reason our Cycles route plateaus — and why pushing it harder won't close the gap

VIPE ran the ablation that adjudicates our situation directly:

- Realism ladder (human-rated scene consistency of Veo generations): baseline synthetic
  **0%** → +railway tracks 11% → +wagons 24% → +full realistic background **59%**.
- **"Unnatural textures" — 3D structure without photorealism — showed minimal
  improvement.** Realism itself, not 3D-ness, drives the gain. "Video models clearly
  have a realism bias."

Our v7/v8 renders — Cycles, GT geometry, PBR sets, HDRIs — are *exactly* the
"3D-but-not-photoreal" arm. The owner's read ("still abstract themes," "quality is
still not there") matches what VIPE measured for that arm. This also agrees with our own
earlier measurement ordering (lighting content beats renderer choice ~4×; real PBR the
dominant factor): appearance is carried by a *natural-image prior*, and a graphics
pipeline only approaches it with artist-grade asset work we don't have. The conclusion
is structural, not effort-dependent: **keep Blender as the geometry/trajectory/GT
engine, move appearance into a neural stage.**

## 3. What we must hold that VIPE doesn't

1. **Item-matched GT videos** — identical trajectory, timing, frame count, camera —
   because EvalKit compares generated video to GT pixels.
2. **Answer preservation by construction or by hard gate.** VIPE's best-of-5 + author
   check is not sufficient for us; any latent-diffusion stage round-trips an 8× VAE, so
   pixel-exactness is impossible and preservation must be *verified*, not assumed.
3. **Scorer compatibility** — 86/100 EvalKit evaluators hardcode colour. This breaks on
   natural imagery whether we render or generate; the natural-domain detection layer is
   needed either way and is not an argument between routes.

**The gate (build before any generative arm; dual-use):** project simulator-logged
trajectories to 2D → seed CoTracker3 (arXiv:2410.11831) at object centroids → threshold
endpoint/per-frame error; SAM 2.1 mask propagation scored as IoU against Cryptomatte GT;
per-family colour/position re-detection against scene ground truth
(ControlNet++-style cycle-consistency gate, arXiv:2404.07987). The same gate validates
our existing renders, restyled first frames, generated GT, and model outputs at eval
time.

## 4. The routes (all runnable on our cluster today)

### R1 — DiffusionRenderer (Cosmos version): neural forward rendering from our G-buffers — **primary candidate**

arXiv:2501.18590; Cosmos-based upgrade released 2025-06-12,
github.com/nv-tlabs/cosmos-transfer1-diffusion-renderer, weights on HF
(`zianw/diffusionrenderer-cosmos`). Code Apache-2.0, **weights NVIDIA Open Model
License** (permits research use; re-check redistribution terms before shipping rendered
frames in a public bench).

- Input: per-frame G-buffers — **basecolor, normal, depth, roughness, metallic** — plus
  an HDRI environment map. Output: temporally consistent photoreal video with real
  shadows/reflections.
- **Geometry and trajectory are exact by construction** — the G-buffers are ours, from
  Blender, bit-derived from the same latent state as the abstract original. This is the
  only generative route where trajectory preservation is an input property rather than a
  gated hope.
- **Albedo conditioning carries object colour** — the one channel where identity
  survives by input rather than by luck; matters enormously for the colour-keyed
  evaluator suite.
- ~27 GB peak at 1280×704×57f → **fits a single A6000/L40S**; no A100 budget touched.
- Risks: (a) the released pipeline demonstrates only its own inverse-renderer buffers as
  input — feeding Blender GT needs a format adapter (colour space, normal convention,
  depth normalization); their training data is synthetic (Objaverse-class), so GT
  buffers are in-distribution and this should be an adapter problem, not a domain gap.
  (b) 57-frame granularity vs our native bench lengths — needs windowing or retiming.

### R2 — VIPE-style first-frame instruction editing (their exact recipe, our hard gate)

Editors available to us:

| Editor | Access | Notes |
|---|---|---|
| Nano Banana Pro / 2 | Gemini API — **no Gemini key in-namespace** (secrets: hf-token, wandb, openai, ghcr) | The editor VIPE actually used; ask owner if adding a key is acceptable |
| gpt-image-1 | `openai-api-key` secret, already present | Closest available frontier editor |
| Qwen-Image-Edit-2511 | open weights, fits A6000-class with offload | Built-in depth/edge conditioning — pins geometry |
| FLUX.1 Kontext dev (12B) / FLUX.2 dev | open weights | Kontext fits 48 GB easily; documented residual zoom/shift drift |

Recipe: VIPE's prompt template (element-wise substitution + explicit invariants) ×
best-of-5 × VLM filter, **plus** structure pinning unavailable to VIPE — SDEdit init
from our existing Cycles render at strength ~0.25–0.4 and GT depth conditioning — and
the hard re-detect gate from §3 with reject-resample. LucidSim (arXiv:2411.00083) is
precedent that depth-conditioned imagery preserves task-load-bearing geometry.

### R3 — VACE full-video generation: Wan2.2-VACE-Fun-A14B

Apache-2.0, `alibaba-pai/Wan2.2-VACE-Fun-A14B`; controls: depth, canny, pose, MLSD,
trajectory, reference image; resolutions 512/768/1024; trained 81f @ 16 fps; CPU-offload
modes down to single-80GB (A100/H100). DiffSynth-Studio ships inference + training
(`vace_video` / `vace_reference_image`).

- Condition on the R2-edited first frame + **GT control passes from Blender** (Z-depth,
  Freestyle edges, exact per-pixel motion vectors) — every published V2V method
  *estimates* these from source video; we export them exactly, removing the largest
  avoidable drift source.
- Optional strengthener: Go-with-the-Flow warped-noise init (arXiv:2501.08331) computed
  from exact motion vectors rather than estimated flow. (GitHub fetch returned an empty
  page this session — re-check code status before depending on it.)
- Trajectory preservation is *learned, not enforced* → admissible only behind the §3
  gate. Frame count (81) vs native bench lengths is a real mismatch to solve.

### R4 — Cosmos-Transfer 2.5 — comparison arm only

Measured Edge F1 0.20 / depth si-RMSE 0.47 (Transfer1); 720p/16:9 only, 93-frame
granularity, model card lists "disappearing or morphing objects." Do not build on it.

## 5. Family-level fit

| Family | Route | Why |
|---|---|---|
| G-12, O-39 (grids, mazes) | R1 | Static scene + moving agent; G-buffers trivially exact; largest visual-variety win |
| O-15 (billiards etc.) | R1, R3 as B-arm | Fast small object — check DiffusionRenderer temporal sharpness on it |
| O-17 (subtractive colour) | **stay rendered**, or R1 behind a hue gate | Colour IS the answer; we measured hue drift 10–26° on transmissive stagings in our own renders — a neural stage can only widen that. 86/100 evaluators hardcode colour |
| O-18 (refraction) | hybrid: render the beam, R1 the scene — flagged open | Beams/caustics are the weakest case for a G-buffer renderer (light transport isn't in the buffers) |

## 6. Probe ladder (owner rules: one change per run; cheap probes before any full run; instrumentation first)

- **P0 — gate build + AOV export** (CPU/code only). CoTracker3+SAM2.1+re-detect gate;
  Cycles AOV export (basecolor/normal/depth/roughness/metallic/Cryptomatte/Vector) from
  the 5 existing builders + DiffusionRenderer format adapter. Gate is dual-use: run it
  on the existing v7/v8 renders as its own validation.
- **P1 — DiffusionRenderer smoke** (1× A6000, hours): 5 samples × 5 families × 1
  variant, same HDRIs as v7/v8; gallery + gate pass-rate + side-by-side vs Cycles.
- **P2 — first-frame editor bake-off** (1× A6000 + API): 10 first frames × {gpt-image-1,
  Qwen-Image-Edit-2511, FLUX.1-Kontext} × best-of-5 with VIPE's prompt template; metric
  = hard-gate pass rate and owner eyeball.
- **P3 — VACE full-clip** (1× A100/H100): P2-winning first frames + GT depth control on
  ~10 clips; CoTracker3 endpoint error vs the R1 output on identical items.
- **P4 — decision**: per-family route table frozen; scale winner; realism measured (VLM
  realism rating + Diffusion Classifier recipe, arXiv:2303.16203), never asserted.

## Sources

- VIPE: https://visual-prompt-engineering.github.io/ · arXiv:2607.25537 (pipeline,
  prompts, ablation figures read from the HTML full text this session)
- DiffusionRenderer: https://research.nvidia.com/labs/toronto-ai/DiffusionRenderer/ ·
  github.com/nv-tlabs/cosmos-transfer1-diffusion-renderer · arXiv:2501.18590
- VACE: arXiv:2503.07598 · huggingface.co/alibaba-pai/Wan2.2-VACE-Fun-A14B
- Go-with-the-Flow: arXiv:2501.08331 · CoTracker3: arXiv:2410.11831 ·
  ControlNet++ gate: arXiv:2404.07987 · LucidSim: arXiv:2411.00083 ·
  Cosmos-Transfer: arXiv:2503.14492, arXiv:2511.00062
- Prior in-repo survey: `docs/natural-domain-transfer-plan.md` Parts 3–4
