# Improving natural-domain video production

**Date:** 2026-08-25. **Status:** researched recommendation; run the comparison
pilot before changing the production renderer. **Scope:** transfer the visual domain of
an existing VBVR item while preserving its latent state, answer, timing, and evaluation
criteria.

This document uses the fail-closed results in
[`natural-domain-quality-gate.md`](natural-domain-quality-gate.md) as the diagnosis. It
does not treat visual appeal as evidence that a clip is a valid ground-truth twin.

## Decision

The next production version should **stop using VACE as an unconstrained full-frame
translator**. Build a natural proxy from simulator state, freeze the natural background,
and expose only a narrow object/interaction region to generation. Compare two motion
engines on that controlled input:

1. **masked/layout-conditioned VACE** as the lowest-integration-cost route; and
2. **Time-to-Move (TTM)** as the strongest immediate training-free alternative for rigid
   motion.

Use different routes for content that is not rigid motion:

- deterministic layered rendering for topology, symbolic state, and exact colour;
- DiffusionRenderer or a high-quality 3D/PBR render for camera/3D families; and
- Cosmos Transfer as a higher-cost sim-to-real comparison arm, not the first production
  dependency.

The gate, not the generator, decides admissibility. Naturalness ranks only candidates
that already preserve the task.

## What the 50-clip smoke says

The batch used `alibaba-pai/Wan2.2-VACE-Fun-A14B` at 512x512, 16 fps, 16 inference
steps, CFG 5, and VACE scale 1. It supplied:

- the abstract RGB ground-truth clip as `vace_video`; and
- one edited natural first frame as `vace_reference_image`.

It did **not** provide a generation mask, a natural proxy video, an object track, an
instance mask, depth, flow, or a camera trajectory. The model therefore had to infer
abstract-to-natural correspondence, appearance, and exact dynamics jointly.

| Observed gate result | Count | Interpretation |
|---|---:|---|
| Provisional `ACCEPT` | 2 / 50 | current production yield is 4% |
| Unexpected static/background change | 23 / 50 | full-frame generation is changing pixels that should be frozen |
| First-frame/reference mismatch | 17 / 50 | the video model is not reliably anchored to the accepted image |
| Semantic-state failure | 12 / 15 measurable | target identity/path/endpoint/colour failed in 80% of clips that had an adapter |
| Semantic state unmeasurable | 35 / 50 | seven more family contracts are still needed; unknown is not pass |

Three other implementation choices compound the problem:

1. The positive prompts are instructions such as “follows every segment” and “keep
   exactly one object.” The official VACE guide recommends a descriptive content prompt,
   not instructions.
2. The batch used 16 steps. The official VideoX-Fun example uses 50 steps. This may
   improve texture and conditioning response, but it cannot make an absent hard control
   recover the correct state.
3. Each staging supplied only one natural first-frame candidate and immediately paid
   the cost of video generation. Bad references were not rejected cheaply first.

## The proposed production architecture

```text
VBVR latent state + abstract GT
             |
             v
family state adapter -> masks, tracks, events, depth/edge/camera signals
             |
             +----> first-frame editor, best-of-5 -> reference gate
             |                                      |
             |                                      v
             +----------------------------> accepted natural plate + subject layers
                                                    |
                                      exact proxy animation from simulator state
                                                    |
                     +------------------------------+---------------------------+
                     |                              |                           |
              masked/layout VACE                  TTM                 3D / deterministic
                     |                              |                           |
                     +------------------------------+---------------------------+
                                                    |
                                   transfer gate -> naturalness ranking
                                                    |
                                    accepted natural GT -> unchanged EvalKit
```

### 1. Convert latent state into controls

Each family adapter should emit the task facts we already know, rather than estimating
them from the abstract pixels:

- background/immutable-region mask;
- per-instance RGBA or segmentation mask;
- centroid, dense point, or bounding-box trajectory;
- interaction/event frames and final state;
- exact depth, edge, optical-flow, or camera pose where the renderer has them; and
- a narrow **travel tube**: the union of the moving mask over time, dilated only enough
  for contact shadow, blur, and local interaction.

For 3D families, export render AOVs/G-buffers directly. For 2D families, state-derived
masks and tracks are better than model-estimated masks and optical flow.

### 2. Gate the natural first frame before making a video

Generate up to five natural first-frame candidates. Reject candidates that change task
layout, instance count, initial state, colour identity, or camera geometry. Among
survivors, choose the most natural candidate by a blinded human comparison during the
pilot; automate that ranking only after it agrees with reviewers.

[Qwen-Image-Edit-2511](https://huggingface.co/Qwen/Qwen-Image-Edit-2511) is a reasonable
open first-frame editor because its release specifically targets image drift, consistency,
and geometric reasoning. It still offers learned preservation, not a guarantee. If an
edited reference does not separate cleanly, [Qwen-Image-Layered](https://github.com/QwenLM/Qwen-Image-Layered)
can decompose it into RGBA layers. Prefer simulator masks whenever the natural edit keeps
the original geometry; generated layer decomposition adds another failure surface and
must pass a recomposition/layout gate.

### 3. Animate an exact natural proxy

The input to the video model should already be in the natural domain:

- a frozen accepted background plate;
- one accepted natural subject layer per task-critical instance;
- subject layers moved according to the exact simulator track and event schedule; and
- deterministic state changes composited at their exact frames.

This proxy may look mechanically composited. That is acceptable: its job is to encode
the right answer. The video model's smaller job is to add contact, shadow, micro-motion,
grain, and local temporal coherence without redrawing the whole problem.

### 4. Generate only the pixels that need realism

For VACE, use its documented masked/layout workflow:

- black/frozen mask outside the travel tube;
- white/generative mask inside the tube and a narrow interaction band;
- the natural proxy, not the abstract RGB clip, as the video input;
- accepted subject crop(s) as reference images;
- `layout_track` / `masktrack` / `bboxtrack` from the exact simulator trajectory; and
- a descriptive scene-and-motion prompt.

The official [VACE user guide](https://github.com/ali-vilab/VACE/blob/main/UserGuide.md)
defines `src_mask` as white where content is generated and black where it is retained,
and documents `layout_track` plus the compositional “Move Anything” task. The official
[Wan2.2 VACE-Fun implementation](https://github.com/aigc-apps/VideoX-Fun/blob/main/videox_fun/pipeline/pipeline_wan2_2_vace_fun.py)
also has mask conditioning. Our current DiffSynth runner exposes only
`vace_video`/`vace_reference_image`, so the probe should use the official VideoX-Fun
pipeline or extend the pinned DiffSynth adapter only after verifying equivalent mask
semantics.

If task-critical edges or colours still drift, composite the exact foreground state back
after generation and use the neural output only for shadow/interaction/nuisance layers.
Feathered alpha, separate shadow mattes, and a narrow seam restoration pass reduce the
cut-out look without surrendering the answer.

### 5. Select with a cascade, not a VLM vote

Run cheap checks first and stop at the first failure:

1. reference layout/count/identity;
2. technical contract and provenance;
3. first-frame anchor and frozen-region change;
4. family state contract: path, count/order, topology, visibility, or camera pose;
5. unchanged EvalKit self-score against the same final-frame criteria; then
6. naturalness ranking among valid survivors.

A VLM can flag obvious artifacts for review, but it cannot certify exact event timing,
an occluded track, a refraction endpoint, or an evaluator-specific colour state.

## Techniques worth testing

| Technique | Best role here | Why it addresses our observed flaws | Cost / limitation | Priority |
|---|---|---|---|---|
| **Masked/layout VACE** | generic controlled local regeneration | freezes 80–95% of pixels and supplies the missing object track/reference | requires changing input construction and likely using the official VideoX-Fun mask API | **A: implement first** |
| **Time-to-Move** | rigid one- or few-object motion | consumes a cut-and-drag proxy and mask; dual-clock denoising separates strong path adherence from background freedom | Wan2.2 I2V 14B, 50-step inference; tune two clock indices per mask scale | **A: compare directly** |
| **Wan-Move** | dense single/multi-object tracks | propagates first-frame features along dense point trajectories, directly targeting colour/identity and path drift | Wan2.1 14B/480p checkpoint; another runtime to maintain | **B: use if TTM multi-object control is weak** |
| **Cosmos Transfer 2.5 / 3** | sim-to-real ceiling using exact edge/depth/seg controls | designed for world-to-world/simulation transfer and supports structural control videos | higher integration/VRAM/license burden and constrained reference geometries in current recipes | **B: one comparison item** |
| **DiffusionRenderer** | O-55 and other 3D/camera families | forward-renders photoreal video from exact geometry/material G-buffers | needs true G-buffer/AOV production; not applicable to an RGB-only 2D clip | **A for 3D, not generic** |
| **Qwen image editing/layers** | first frame and clean plate/subject assets | attacks bad reference edits before costly video generation | no temporal model; decomposition can produce seams | **A for input preparation** |
| **SeedVR2** | optional final restoration | can unify grain and soften composite seams in one restoration step | cannot correct motion/state and can hallucinate; keep low-strength and gated | **C: polish only** |

Evidence behind the ranking:

- [Time-to-Move](https://github.com/time-to-move/TTM) is training-free and includes a
  Wan2.2 I2V 14B implementation. Its authors explicitly report duplication/deformation
  when outside-mask denoising begins too early and path drift when inside-mask control is
  too weak—the same failure classes we need to tune against.
- [Wan-Move](https://github.com/ali-vilab/Wan-Move) releases dense point-trajectory
  control on Wan I2V 14B, including multi-object mode and a single-40-GB-offload path.
- [Cosmos Transfer 2.5](https://github.com/nvidia-cosmos/cosmos-transfer2.5) is explicitly
  a spatially controlled world/simulation transfer model with edge, depth, segmentation,
  and blur controls. [Cosmos 3's Diffusers interface](https://github.com/huggingface/diffusers/blob/main/docs/source/en/api/pipelines/cosmos3.md)
  exposes edge/depth/segmentation/blur control videos, making it a useful ceiling rather
  than a vague text-only alternative.
- [DiffusionRenderer](https://github.com/nv-tlabs/diffusion-renderer) synthesizes
  photoreal video from geometry/material G-buffers and lighting. This is the strongest
  fit when VBVR already owns the 3D scene and exact camera path.
- [SeedVR2](https://github.com/IceClear/SeedVR2) is video restoration, not motion
  control. It should never be credited with preserving an answer merely because the
  output looks cleaner.

An especially relevant future direction is explicit layered video generation:
[DBL-Diffusion](https://arxiv.org/abs/2607.25802) jointly models RGB composites and RGBA
foreground layers, including associated effects. It matches our desired representation,
but the paper appeared in July 2026 and does not yet provide a mature production route;
track it rather than block the pilot on it.

## Three small experiments before production

All experiments reuse one accepted natural first frame per item, the same abstract
latent state, the same frame count/FPS, and three matched seeds. VACE and TTM use 50
steps where their official recipes do. Existing current-VACE clips are the baseline.

Every review card must show the **original VBVR ground-truth clip** beside the edited
natural first frame and all natural candidates. Videos use synchronized restart/playback
so trajectory, event timing, camera motion, and final state can be compared frame for
frame. The original is always presented as the reference—not as another generated arm.

### Experiment 1 — Does explicit motion control fix identity and trajectory?

Use `O-15` plus one multi-object `O-24` item.

| Arm | Input |
|---|---|
| Current | abstract RGB full-frame VACE + natural reference |
| Masked VACE | natural proxy + exact travel mask + layout track + subject reference |
| Trajectory engine | TTM cut-drag for `O-15`; Wan-Move dense tracks for multi-object `O-24` |

Generate 2 families x 3 arms x 3 seeds = **18 clips**. Primary readout: fraction passing
the background, identity/count, path, endpoint, and timing gates. This tests mechanism,
not just prettier prompts.

### Experiment 2 — How much of the frame may generation touch?

Use `O-39`, where walls, corridors, and the route are task-bearing.

| Arm | Generative surface |
|---|---|
| Current | full frame |
| Deterministic | no generative video; exact plate/layers only |
| Hybrid | only agent travel tube, local shadow, and interaction band |

Generate three seeds for each neural arm plus one deterministic clip = **7 clips**.
Primary readout: topology/route gate and frozen-region change. Secondary readout: blinded
pairwise realism among clips that pass. If the deterministic clip wins validity and the
hybrid does not win realism, this family should not use generative V2V.

### Experiment 3 — Does a geometry-native route beat RGB transfer for camera motion?

Use `O-55` with the exact camera path and object geometry.

| Arm | Control representation |
|---|---|
| Current | abstract RGB full-frame VACE |
| 3D/PBR | exact geometry, materials, lighting, and camera |
| DiffusionRenderer or Cosmos | exact G-buffers, or exact depth+edge+seg control |

Use three seeds for generative arms and one deterministic/PBR output = **7 clips**.
Primary readout: camera pose, silhouette/keypoint geometry, object-part count, and
unchanged EvalKit self-score. This tells us whether an RGB-to-RGB method is the wrong
representation for 3D families.

The complete decision batch is **32 clips**. It is small enough to inspect but spans
rigid motion, multi-object state, topology, and 3D camera pose.

## Advancement rule

This is an engineering selection smoke, not statistical proof. Advance a route only if:

1. all known-corruption controls are rejected and the decode/re-encode null passes;
2. at least 2 of 3 seeds pass every implemented validity gate for its family;
3. the accepted natural GT fed through unchanged EvalKit remains at the calibrated
   ground-truth ceiling, including final-frame SSIM/PSNR;
4. at least two blinded reviewers prefer its naturalness to the current VACE output; and
5. no threshold is relaxed after viewing a method's failures.

Log candidate-level failures, including rejected seeds. Acceptance rate is a production
metric: a method that yields one pretty valid clip from fifty attempts is not yet a
scalable construction method.

## What not to spend compute on yet

- More variants from the current full-frame abstract-RGB VACE input.
- Prompt and negative-prompt expansion without adding masks/tracks.
- A 16-vs-50-step ablation before controlled inputs exist.
- Super-resolution/restoration as a fix for wrong paths, colour changes, or objects.
- VLM-only quality selection.
- Lowering the quality gate to raise apparent yield.

The immediate implementation order is: build the `O-15` and `O-24` proxy/mask/track
adapters; add an official masked-VACE runner; add the TTM Wan2.2 runner; then execute
Experiment 1. Experiments 2 and 3 should follow only if Experiment 1 demonstrates that
explicit control materially raises valid yield.
