# Realism upgrade plan — neural appearance over exact geometry

*2026-08-21. Execution plan for the route selected in `docs/vipe-quality-survey.md`.
Supersedes `natural-domain-transfer-plan.md` Part 3's route table.*

## The objective, and the one thing that must never break

Produce natural-domain twins of the VBVR bench that a video model reads as **real
footage**, while the twin remains an **item-matched** copy of its abstract original:
same latent state, same trajectory, same timing, same frame count, same camera.

**The invariant:** the answer is a function of geometry over time. Blender owns geometry
and keeps owning it. Appearance moves to a neural stage. Every generated frame must pass
a gate that re-measures the geometry from pixels and compares it to the simulator's own
logged trajectory — the same quantity `render_manifest.json` already records as
`verification/endpoint_error_pixels`.

## What we already have, and what is missing

| Have | Value |
|---|---|
| 5 builders, 50 variants, 1000 verified clips | 1024², 80 frames, 16 fps, Cycles 32 spp, ortho, PNG 8-bit |
| Exact camera in every manifest | `camera_matrix_world`, `ortho_scale` (11.2–11.4, per-family) |
| Projected GT key points | `key_points_pixels.initial_center` / `final_center` |
| An endpoint check | `verification/endpoint_error_pixels` — currently checks the *simulation*, not the *render* |

| Missing | Why it blocks |
|---|---|
| Any AOV export | `configure_render()` writes Combined-only PNG. No basecolor / normal / depth / roughness / metallic / Cryptomatte / vector passes exist |
| A pixel-side gate | Nothing today verifies that the *rendered* object went where the sim said. Fine for Cycles (deterministic); mandatory the moment a diffusion model touches a frame |
| A natural-domain detector layer | 86/100 EvalKit evaluators hardcode colour. Needed on any route |

## The target tool's actual contract (read from source, not the README)

`nv-tlabs/cosmos-transfer1-diffusion-renderer`, Apache-2.0 code / NVIDIA Open Model
License weights.

- **Forward:** `cosmos_predict1/diffusion/inference/inference_forward_renderer.py`,
  checkpoint `Diffusion_Renderer_Forward_Cosmos_7B`, args `--dataset_path`
  (G-buffer frame dir), `--num_video_frames`, `--envlight_ind`, `--use_custom_envmap`.
- **Inverse:** `inference_inverse_renderer.py` — estimates G-buffers *from an ordinary
  video*. This is the lever that makes Phase 1a free (below).
- **Loader (`VideoGBufferDataset`)** — the contract is looser than expected and this is
  good news:
  - passes are selected by **filename substring** `.{label}.`, i.e.
    `frame_0000.basecolor.png`, `frame_0000.normal.png`, … No fixed directory schema.
  - **LDR only** — `.png/.jpg/.jpeg/.gif/.tiff/.bmp`; **EXR is not accepted**.
  - **every pass is normalised identically to [-1, 1]** — there is no per-pass sRGB /
    normal-remap / depth-inversion logic. The encoding convention is therefore implicit
    in whatever the inverse renderer emits, which means **we can recover it empirically
    rather than guess it** (Phase 1a).
  - defaults: **57 frames**, resize → center-crop to **704×1280**.
- ~27 GB peak → one A6000/L40S. **Does not touch the A100/H100 quota**, which is
  currently held by the two `wan-ti2v-5b-lora-v4` jobs.

**Two mismatches to solve, both flagged as Phase-1a checks:** our clips are 80 frames
(theirs 57) and square 1024² (their default crop is 704×1280 landscape, which would
destroy a square frame).

---

## Phase 0 — the gate (CPU, no GPU, build first)

The gate is prerequisite to every generative arm and is **dual-use**: its first job is to
validate the renders we already have, so it is testable before any new imagery exists.

**`scripts/themes/gate_trajectory.py`**

1. Read `render_manifest.json` → `key_points_pixels`, `camera_matrix_world`,
   `ortho_scale`, `verification/*`.
2. Seed **CoTracker3** at `initial_center` on frame 0; track to the last frame.
3. Compare tracked endpoint to `final_center`; report `endpoint_error_pixels` and a
   per-frame max deviation against the analytic path
   (`verification/bounce_points` for O-15, the maze solution for O-39, …).
4. **SAM 2.1** mask propagation from the frame-0 object mask, scored as IoU against the
   Cryptomatte pass once Phase 1b exists; until then, against a colour-keyed mask.
5. Per-family answer re-detection — the same predicate the family's evaluator uses
   (final cell for G-12/O-39, blob hue for O-17, exit angle for O-18).
6. Emit `gate_report.json`: pass/fail + the measured numbers, never a bare boolean.

**Acceptance for Phase 0:** running it over the existing 1000 Cycles clips must pass at
~100%. A gate that fails on deterministic renders is measuring itself, not the imagery.
Any family it cannot score is *unmeasured*, and says so — the constant-prompt probe's
lesson.

**Also in Phase 0 — `--aov` in `render_real_variants_blender.py`:**

- Enable `use_pass_z`, `use_pass_normal`, `use_pass_diffuse_color`,
  `use_pass_cryptomatte_object`, `use_pass_vector` on the view layer.
- Roughness and metallic are **not** stock passes: add two `ShaderNodeOutputAOV` nodes to
  every material by walking `bpy.data.materials`, driven from each Principled BSDF's
  Roughness / Metallic inputs. One helper, applied uniformly — the same shape as the
  existing `mat_pbr()` plumbing.
- Compositor file-output nodes write `frame_%04d.{label}.png`, matching the loader's
  substring convention exactly.
- **Depth and normal encodings stay parameterised** (`--depth-norm`, `--normal-space`)
  because Phase 1a decides their values.

**Cost:** 2–3 days of code. No GPU.

---

## Phase 1 — DiffusionRenderer, in two steps that answer different questions

### 1a — Round-trip the clips we already have. **Zero new code.**

Run `inference_inverse_renderer.py` on existing v7/v8 MP4s, then
`inference_forward_renderer.py` on the resulting G-buffers with a fresh HDRI.

This is deliberately first because it answers two things at once:

- **The realism question, this week.** If a neural forward render of our own billiards
  table does not look materially more photographic than the Cycles frame, the whole route
  is wrong and we have spent one GPU-day, not two weeks.
- **The format question, exactly.** Its G-buffer dump *is* the encoding oracle. We match
  our Phase-0 AOV export to those images statistically — per-pass range, channel count,
  normal handedness, depth direction — instead of guessing conventions the loader never
  documents.

It also settles the two mismatches: try `--num_video_frames 80` directly, and force
square resolution; if 80 degrades (the model trained at 57), fall back to two overlapping
57-frame windows blended across the overlap.

**Scope:** 5 families × 2 variants × 2 samples = 20 clips. Deliverable: a side-by-side
gallery (Cycles | neural, same clip) plus gate pass-rate. One A6000, hours.

**Decision:** if realism is not visibly better, stop the DiffusionRenderer route and go
to Phase 2/3 as the primary — do not tune it twice, the constant-prompt probe already
taught us what that costs.

### 1b — Exact G-buffers from Blender

Only if 1a passes. Swap the estimated buffers for our exact ones, calibrated against
1a's dump. This removes estimator error — the largest avoidable drift source — and makes
trajectory preservation an input property rather than an inference outcome. Compare 1a
vs 1b on identical items through the gate; the delta is the value of exactness, and it is
a number we should have rather than assume.

**Cost:** 1 day of adapter work + a few GPU-hours.

---

## Phase 2 — First frames, VIPE's recipe with our gate

Independent of Phase 1 and runnable in parallel — the first frame is what the eval
actually conditions on, so it carries outsized weight.

Implement VIPE's loop in `scripts/themes/edit_first_frames.py`:
ideator prompt (element-wise substitution + explicit invariants, their template) →
**m = 5 candidates** → VLM filter → **our hard gate**, reject-resample on failure. Two
pins VIPE did not have: SDEdit init from our Cycles frame at strength 0.25–0.4, and GT
depth conditioning.

Bake-off across editors, 10 frames each:

| Editor | Access today |
|---|---|
| `gpt-image-1` | `openai-api-key` secret is already in-namespace |
| Qwen-Image-Edit-2511 | open weights, A6000-class |
| FLUX.1 Kontext dev | open weights |
| Nano Banana Pro/2 | **needs a Gemini API key we do not have** — decision for you |

**Metric:** hard-gate pass rate at fixed candidate budget, plus your eyeball. Not "looks
nice."

**Cost:** 1–2 days + one A6000.

---

## Phase 3 — VACE, the full-clip fallback

`Wan2.2-VACE-Fun-A14B` (Apache-2.0) conditioned on the Phase-2 first frame **plus
ground-truth control passes from Blender** — Z-depth, Freestyle edges, exact motion
vectors, all of which Phase 0 already exports. Every published V2V method estimates
these; we do not.

Trajectory adherence here is *learned, not enforced*, so this route lives entirely behind
the gate, and its honest comparison is CoTracker3 endpoint error against the Phase-1b
output **on identical items**. 81 frames @ 16 fps vs our 80 is a near-match — a real
advantage over DiffusionRenderer's 57.

**Cost:** 2–3 days; one A100/H100 with offload — schedule after the v4 LoRA jobs clear.

---

## Phase 4 — Freeze, scale, and measure realism

1. Freeze a **per-family route table** from measured gate pass-rates, not preference.
2. Scale the winner across the naturally-stageable bench (~34 of 100 families,
   ~170 of 500 samples; `docs/family-classification.md` Groups A+B). Ship the remaining
   66 families abstract-only as **negative controls** — a uniform shift cannot be
   distinguished from a pipeline artifact without them.
3. **Measure realism, never assert it:** a VLM realism rating on the abstract → Cycles →
   neural ladder, plus the Diffusion Classifier likelihood recipe (arXiv:2303.16203) with
   fixed noise draws in a mid-SNR band. This is the number that says whether we reached
   VIPE quality or merely moved.
4. Close the two known gaps before any paired run: add **O-8** as a T3 predicted-null
   family, and a **recolour control arm**.

---

## Per-family routing, with the carve-outs stated up front

| Family | Route | Reason |
|---|---|---|
| G-12, O-39 | Phase 1b primary | Static scene + moving agent; buffers trivially exact; biggest visual-variety win |
| O-15 | 1b primary, Phase 3 as B-arm | Fast small object — neural temporal sharpness is the open question |
| **O-17** | **stays Cycles** unless it clears a hue gate | Colour *is* the answer. Our own transmissive stagings already drift hue 10–26°; a neural stage can only widen that, and 86/100 evaluators key on colour |
| **O-18** | hybrid — Cycles beam, neural scene | Beams and caustics are light transport, which G-buffers do not carry. Flagged open, not solved |

## Risks, each with the measurement that retires it

| Risk | Retired by |
|---|---|
| Neural render is not actually more photoreal | **Phase 1a**, one GPU-day, before any pipeline investment |
| G-buffer encoding mismatch (normal space, depth direction) | Calibration against the inverse renderer's own dump — empirical, not guessed |
| 80 vs 57 frames; square vs 704×1280 | Explicit Phase-1a checks; overlap-window fallback |
| Diffusion drifts the trajectory | The Phase-0 gate with reject-resample; VACE admitted only behind it |
| Colour identity lost → evaluators break | O-17 carve-out; albedo conditioning preserves colour by input; natural-domain detector layer in Phase 4 |
| NVIDIA Open Model License on weights | Check redistribution terms **before** publishing frames, not after |
| GPU contention | Phases 0–2 use the generic `nvidia.com/gpu` lane (A6000/L40S/V100). Only Phase 3 needs A100/H100 |

## Sequence

```
Phase 0  gate + AOVs        CPU        2-3 d   ── gate validated on existing 1000 clips
Phase 1a round-trip         1x A6000   1 d     ── GO / NO-GO on the whole route
Phase 1b exact buffers      1x A6000   1 d
Phase 2  first frames       1x A6000   1-2 d   (parallel with 1)
Phase 3  VACE               1x A100    2-3 d   (after v4 LoRA clears)
Phase 4  freeze + scale     sharded    ~1 wk
```

Phase 1a is the real decision point and it is cheap. Everything before it is code that we
need regardless of which route wins.

## Open decisions for the owner

1. **Gemini API key for Nano Banana** — the editor VIPE actually used. Without it Phase 2
   runs on `gpt-image-1` and open weights.
2. **Scope of the natural set** — all ~34 stageable families, or deepen the current 5
   first?
3. **Public release** — if the bench ships publicly, the NVIDIA Open Model License needs
   reading before Phase 4, and it may push us toward VACE (Apache-2.0) for shipped
   frames.
