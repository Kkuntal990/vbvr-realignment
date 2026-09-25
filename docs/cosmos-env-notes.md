# Cosmos3-Nano — verified API and environment notes

**Date:** 2026-08-27 · **Status:** primary-source verification for `scripts/natural_alt/backends/cosmos.py` and `k8s/natural-alt/job-cosmos-probe.yaml` · **Implements:** `docs/model-family-decision.md` §2.2 and §5

Everything below was read off a primary source, not inferred from the decision doc. Where a
claim is still unverified it says so. The point of this file is that nobody has to re-derive
it — and that three statements in the decision doc's summary turned out to be wrong.

---

## 0. Where the sources are

| Source | Where | Read on |
|---|---|---|
| Model card | `/outputs/models/Cosmos3-Nano/README.md` (mirror of <https://huggingface.co/nvidia/Cosmos3-Nano>) | 2026-08-27 |
| Checkpoint self-description | `/outputs/models/Cosmos3-Nano/{model_index,modular_model_index}.json`, `transformer/config.json`, `vae/config.json`, `scheduler/scheduler_config.json` | 2026-08-27 |
| Pipeline source | <https://github.com/huggingface/diffusers/blob/main/src/diffusers/pipelines/cosmos/pipeline_cosmos3_omni.py> | 2026-08-27 |
| Pipeline exports | <https://github.com/huggingface/diffusers/blob/main/src/diffusers/pipelines/cosmos/__init__.py> | 2026-08-27 |
| diffusers Cosmos docs | <https://huggingface.co/docs/diffusers/main/en/api/pipelines/cosmos> | 2026-08-27 |
| Guardrail checkpoint | <https://huggingface.co/nvidia/Cosmos-Guardrail1> | 2026-08-27 |
| Licence | <https://openmdw.ai/license/1-1/> | via the card's `license_link` |
| Node drivers | `kubectl get nodes -o json` label survey (command in §5) | 2026-08-27 |

Re-read the checkpoint's own files with the cheap monitor pod, never a GPU pod:

```bash
kubectl exec -n svcl-self-improve think-gen-mon -- \
  sh -c 'cat /outputs/models/Cosmos3-Nano/model_index.json'
```

---

## 1. Three corrections to `docs/model-family-decision.md`

**These change code, so they are first.**

### 1.1 The pipeline class name is right, the checkpoint's is not the same string

The decision doc says `Cosmos3OmniPipeline` via diffusers. **Confirmed as the import name** —
it is exported from `diffusers/pipelines/cosmos/__init__.py` on `main`, alongside
`Cosmos2_5_PredictBasePipeline`, `Cosmos2_5_TransferPipeline`, `Cosmos2TextToImagePipeline`,
`Cosmos2VideoToWorldPipeline`, `CosmosTextToWorldPipeline`, `CosmosVideoToWorldPipeline` and
the helper `CosmosActionCondition`.

But the staged checkpoint's `model_index.json` declares something else:

```json
{"_class_name": "Cosmos3OmniDiffusersPipeline", "_diffusers_version": "0.37.1", ...}
```

`Cosmos3OmniDiffusersPipeline` is **not** exported by diffusers. So
`DiffusionPipeline.from_pretrained("/outputs/models/Cosmos3-Nano")` cannot resolve this repo —
**the concrete class must be named explicitly**. `model_index.json` also lists a
`vision_encoder` (`transformers.Qwen3VLVisionModel`) and a `sound_tokenizer` that the
pipeline's `__init__` does not take as required components; the vision encoder is simply not a
constructor argument. `modular_model_index.json` is a *third* description
(`Cosmos3OmniModularPipeline` / `Cosmos3OmniBlocks`, `_diffusers_version: 0.39.0.dev0`) for the
modular API, which we do not use.

`backends/cosmos.py` resolves the class by trying `Cosmos3OmniPipeline` then
`Cosmos3OmniDiffusersPipeline`, and records which one loaded plus the mismatch in provenance.

### 1.2 The native frame rate is 24, not 16

The decision doc says "native 1:1 aspect, native 16 fps". **The 16 is wrong.** Three
independent confirmations:

* `transformer/config.json`: `"base_fps": 24`, `"enable_fps_modulation": true`.
* `Cosmos3OmniPipeline.__call__` signature: `fps: float = 24.0`.
* The card's default 189 frames pairs with `"sound_duration": "7.875"` in the audio example —
  189 / 24 = 7.875 s exactly. Every README example (`vLLM-Omni`, SGLang, diffusers) passes
  `fps=24`.

Consequence for us: our Goal Force arm is 81 frames at 15 fps = 5.4 s. Matching *duration*
rather than *frame count* across arms is what keeps the two GT families comparable, which is
why `render_prefix_frames.py` is parameterised by duration and target fps, not by frame index.

### 1.3 The VAE is Wan's — the family independence is partial

`vae/config.json`:

```json
{"_class_name": "AutoencoderKLWan", "_name_or_path": "Wan-AI/Wan2.2-TI2V-5B-Diffusers",
 "z_dim": 48, "scale_factor_spatial": 16, "scale_factor_temporal": 4, ...}
```

**Cosmos3-Nano decodes through the VAE of the model under test.** The transformer tower is a
genuinely independent NVIDIA Mixture-of-Transformers pretrain, and that is where the physics
prior lives — but the latent space and the pixel decoder are shared with Wan2.2-TI2V-5B. The
text side is Qwen-lineage too (`text_tokenizer: Qwen2TokenizerFast`, transformer
`model_type: qwen3_vl_text`, `vision_encoder: Qwen3VLVisionModel`).

This does **not** sink the plan: §3 of the decision doc discharges the validity rule
empirically, by running both arms on the same items and reporting per-item agreement, and that
argument is unchanged. But "GT came from an independent model family" must be stated as a
claim about the *generator*, not the whole stack, and the shared VAE belongs in the dataset
card. `CosmosBackend` writes this into every clip's provenance (`vae_name_or_path` plus a
`SHARED PRIOR:` note) so a run cannot quietly lose it.

---

## 2. The verified API

### 2.1 Construction

```python
Cosmos3OmniPipeline(
    transformer: Cosmos3OmniTransformer,
    text_tokenizer: AutoTokenizer,
    vae: AutoencoderKLWan,
    scheduler: UniPCMultistepScheduler,
    sound_tokenizer: Cosmos3AVAEAudioTokenizer | None = None,
    safety_checker: CosmosSafetyChecker | None = None,
    enable_safety_checker: bool = True,
    default_use_system_prompt: bool = True,
    use_native_flow_schedule: bool = False,
)
```

`_optional_components = ["sound_tokenizer", "safety_checker"]`,
`_exclude_from_cpu_offload = ["safety_checker"]`.

The card's own diffusers recipe:

```python
pipe = Cosmos3OmniPipeline.from_pretrained(
    "nvidia/Cosmos3-Nano", torch_dtype=torch.bfloat16,
    device_map="cuda", enable_safety_checker=True,
)
pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=10.0)
```

**`flow_shift=10.0` is not the checkpoint default.** The staged `scheduler/scheduler_config.json`
ships `"flow_shift": 1.0`, so the scheduler must be rebuilt explicitly or the sampling schedule
is not the one NVIDIA tested.

### 2.2 Call signature (verbatim from the source)

```python
__call__(
    prompt, negative_prompt=None,
    image=None,                                  # PIL | np | tensor
    video=None,                                  # list[PIL] | tensor | np
    condition_frame_indexes_vision=(0, 1),
    condition_video_keep="first",                # "first" | "last"
    num_frames=None, height=None, width=None, fps=24.0,
    num_inference_steps=35, guidance_scale=6.0,
    enable_sound=False, generator=None,
    latents=None, sound_latents=None, action_latents=None, action=None,
    output_type="pil", return_dict=True, use_system_prompt=None,
    callback_on_step_end=None, callback_on_step_end_tensor_inputs=["latents"],
    add_resolution_template=True, add_duration_template=True,
    enable_safety_check=True,
) -> Cosmos3OmniPipelineOutput
```

Docstring facts that constrain us:

* **`image`** — "The pipeline anchors frame 0 to this image and denoises the remaining frames.
  The image is resized while preserving its aspect ratio, then **center-cropped** to `height`
  and `width`. … **Mutually exclusive with `video`**."
  → A 832×480 plate asked for a 1:1 output would silently lose its left and right thirds —
  on O-24 that is dominoes 1 and 8, i.e. the answer. `check_aspect()` **raises** on an aspect
  change unless the caller passes `allow_aspect_change=True`, and `fit_image()` then resizes
  the plate to the exact output size so the pipeline's own crop is a no-op. The environment
  probe opts in (it is testing the 1:1 format claim); a GT run must not.
* **`video`** — "The leading frames are kept clean at the **latent indexes** given by
  `condition_frame_indexes_vision` and the remaining frames are denoised."
* **`num_frames`** — default 189 (≈7.9 s at 24 fps) for non-action modes.
* **`height`/`width`** — default 720/1280 for non-action modes.

### 2.3 Why "up to 5 conditioning frames" is exactly latent indexes (0, 1)

The card's input limits say: *"Video: 256p, 480p, and 720p resolution at one of these aspect
ratios (16:9, 4:3, 1:1, 3:4, 9:16). **Max number of frames = 5.**"*

That number is not arbitrary. The VAE has `scale_factor_temporal: 4` with the first frame in
its own latent, so latent 0 covers frame 0 and latent 1 covers frames 1–4 — five frames. The
default `condition_frame_indexes_vision=(0, 1)` is therefore precisely the documented maximum.
`condition_frame_indexes(n)` in the backend returns `(0,)` for one frame and `(0, 1)` for two
to five, and `trim_prefix` drops from the **tail** so frame 0 stays the plate (which the G1
anchor gate requires).

> INFERRED, not stated by NVIDIA: the mapping from "5 frames" to "latents 0 and 1". It follows
> from the VAE config and the default argument value and is consistent with both, but the card
> does not spell it out. If a 5-frame prefix behaves oddly, test `(0,)` with 1 frame first.

### 2.4 Legal sizes and frame counts

| Constraint | Value | Source |
|---|---|---|
| dtype | **bf16 only** — "Other precisions like FP4, FP8, and FP16 are not officially supported" | card, Software Integration |
| pixel multiple | 32 (`scale_factor_spatial` 16 × `latent_patch_size` 2) | `vae/config.json`, `transformer/config.json` |
| frame count | 4k+1, in **5…400** (default 189); 397 is the largest legal value inside the range | `vae/config.json` `scale_factor_temporal: 4`; card, Output properties |
| aspects | 16:9, 4:3, **1:1**, 3:4, 9:16 at 256p / 480p / 720p | card, Input size limits |
| max text | 4096 tokens (generator); 256K (reasoner) | card |

Our fitted plate is **832×480**, which is 26×32 by 15×32 — already legal, already a supported
480p 16:9 shape. So the paired Cosmos-vs-Wan arm can run at the *identical* size to the Goal
Force arm with no crop, stretch or resample. The probe deliberately runs **1:1 480×480**
instead, because the 1:1 claim is the format argument the decision doc leans on and it is the
cheapest legal shape to test.

### 2.5 Output

The card's diffusers example uses `export_to_video(result.video, ...)`; most diffusers video
pipelines expose `result.frames[0]`. `_extract_frames()` accepts either and **records which
attribute held the frames**, because guessing wrong returns a list-of-lists that looks like a
frame list.

### 2.6 Prompt format — a real caveat

NVIDIA's own recipe **JSON-upsamples** prompts into a structured object before generation
(`assets/example_i2v_prompt.json` has `subjects`, `background_setting`, `lighting`,
`cinematography`, `physical_realism`, `temporal_caption`, `resolution`, `aspect_ratio`,
`duration`, `fps`), and the server examples then pass
`extra_params={"use_resolution_template": false, "use_duration_template": false}` because the
JSON already carries those fields. The upsampler itself is an LLM call
(`cosmos_framework.inference.prompt_upsampling`).

Our CCNF captions are deliberately **outcome-free plain prose** — that is a route requirement
(`docs/natural-route-alt.md` §3 step 3), not an oversight. So the backend passes plain text and
leaves `add_resolution_template` / `add_duration_template` at the diffusers defaults (`True`),
recording `prompt_format: "plain"`. `assets/negative_prompt.json` ships with the checkpoint and
is used verbatim as the default negative prompt when the item does not supply one.

**Unmeasured:** how much quality the missing upsampling costs. If Cosmos underperforms the Wan
arm on the same items, run the prompt-format A/B before concluding anything about the model —
this is the same class of confound as the H100-vs-A100 artefact.

---

## 3. The guardrail — not optional, and gated

* Cosmos3 ships under **OpenMDW-1.1** (`license_link` on the card). The decision doc's §4
  records, VERIFIED, that **bypassing the guardrail auto-terminates the licence**.
* In diffusers the guardrail is the pip package **`cosmos_guardrail`**, providing
  `CosmosSafetyChecker`. The pipeline source:

  ```python
  if is_cosmos_guardrail_available():
      from cosmos_guardrail import CosmosSafetyChecker
  else:
      class CosmosSafetyChecker:
          def __init__(self, *args, **kwargs):
              raise ImportError("`cosmos_guardrail` is not installed. …")
  ```

  so `enable_safety_checker=True` **without the package installed raises ImportError at
  `from_pretrained`** — a loud failure, which is what we want. The SGLang section pins
  `cosmos-guardrail==0.3.1`.
* At call time the checker runs twice: `check_text_safety(prompt)` before denoising (raising
  `ValueError` on an unsafe prompt) and `_apply_video_safety_check(video)` after.
* **`nvidia/Cosmos-Guardrail1` is GATED** — "You need to agree to share your contact
  information to access this model" — and carries the **NVIDIA Open Model License** (not
  OpenMDW), which is the licence with the guardrail-circumvention prohibition. Its card
  describes an `Aegis-AI-Content-Safety-LlamaGuard-LLM-Defensive-1.0` component (a Llama-2-7B
  derived Llama-Guard) and references the Llama 2 Community License, so **a second gated
  dependency is possible**.

**Policy encoded in code:** `backends/cosmos.py` has no disable switch;
`assert_no_guardrail_bypass()` refuses to run if `COSMOS_DISABLE_GUARDRAIL`,
`COSMOS_DISABLE_SAFETY_CHECKER`, `DISABLE_COSMOS_GUARDRAIL` or `COSMOS_ENABLE_SAFETY_CHECKER=0`
is set; `tests/test_cosmos_backend.py` parses the module's AST and fails if any call passes a
falsey safety flag. If the guardrail cannot be obtained, **Cosmos is not shippable and MAGI-1
takes the slot** (decision doc §7 Q3) — that is the correct response, not a bypass.

**NOT YET VERIFIED:** which repo ids the installed `cosmos_guardrail` actually fetches, and
whether our HF account has been granted access. The probe's stage S4 discovers both (it greps
the installed package for HF-shaped ids and calls `HfApi().model_info()` on both
`nvidia/Cosmos-Guardrail1` and the decision doc's `nvidia/Cosmos-1.0-Guardrail`). Nothing is
staged on the PVC today — `/outputs/models/` has no guardrail directory.

---

## 4. Weights actually staged (verified 2026-08-27)

`/outputs/models/Cosmos3-Nano`, 33 GB:

| Component | Size (GiB) | Note |
|---|---|---|
| `transformer/` (7 shards) | **28.26** (30.35 GB) | `Cosmos3OmniTransformer`, 36 layers, hidden 4096, MoE, `base_fps 24` |
| `sound_tokenizer/` | 1.85 | `Cosmos3AVAEAudioTokenizer` — optional component, unused by us |
| `vae/` | 1.31 | `AutoencoderKLWan` (see §1.3) |
| `vision_encoder/` | 1.07 | `Qwen3VLVisionModel` — in `model_index.json`, not in the pipeline `__init__` |
| `text_tokenizer/`, `scheduler/`, tokenizer files | small | `Qwen2TokenizerFast`, `UniPCMultistepScheduler` |
| `assets/` | 0.06 | includes `negative_prompt.json` and the upsampled prompt examples |

Resident bf16 budget ≈ **32.5 GiB (34.9 GB)** — and only ~29.6 GiB of that is actually needed
(the sound tokenizer is an optional component we never call). Either way it is why the probe
pins the 48 GB lane. Whether it fits **with activations** at 189×480×480 is precisely open
question 1 and is what the probe measures.

---

## 5. The environment — one risk is already retired

### 5.1 Node drivers: NOT the blocker (measured)

The decision doc's open question 2 asks whether the Nautilus drivers support cu128. Answered
from node labels, no GPU time spent:

```bash
kubectl get nodes -o json | python3 -c "
import json,sys
d=json.load(sys.stdin); seen={}
for n in d['items']:
    l=n['metadata']['labels']; p=l.get('nvidia.com/gpu.product')
    if not p: continue
    k=(p, l.get('nvidia.com/cuda.driver-version.full','?'),
          l.get('nvidia.com/cuda.runtime-version.full','?'), l.get('nvidia.com/gpu.memory','?'))
    seen[k]=seen.get(k,0)+1
for k,v in sorted(seen.items()): print(k, v)"
```

| Product | VRAM (MiB) | Driver | CUDA runtime | Nodes |
|---|---|---|---|---|
| NVIDIA-RTX-A6000 | 49140 | 595.71.05 / 595.91.07 | 13.2 | 10 |
| NVIDIA-L40 | 46068 | 595.71.05 | 13.2 | 17 |
| NVIDIA-L40S | 46068 | 595.71.05 / 610.43.02 | 13.2 / 13.3 | 4 |
| NVIDIA-A40 | 46068 | 595.71.05 / 595.91.07 | 13.2 | 3 |
| NVIDIA-A100-SXM4-80GB | 81920 | 595.71.05 | 13.2 | 22 |

**Every candidate node runs driver 595.x with CUDA runtime 13.2.** cu126, cu128 and even cu130
are all inside that driver's range, so the `--torch-backend=cu126` fallback in the decision doc
is a conservative floor, not a workaround, and the driver is *not* the risk. (The only nodes
below that are the GTX-1080/1080-Ti at driver 580.x, which are excluded anyway for lacking
native bf16.)

### 5.2 What IS the risk: the python/package axis

NVIDIA's own instructions build a **python 3.13** interpreter and install `torch` fresh:

```bash
uv venv --python 3.13 --seed --managed-python
uv pip install "diffusers @ git+https://github.com/huggingface/diffusers.git" \
  accelerate av cosmos_guardrail huggingface_hub imageio imageio-ffmpeg torch torchvision transformers
```

Our base image is `pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel` — python 3.11, torch 2.4,
cu124. Two known hazards:

1. **`Cosmos3OmniPipeline` is only in diffusers `main`.** The published docs page
   (`/docs/diffusers/main/en/api/pipelines/cosmos`) documents Cosmos 1, 2 and 2.5 and stops at
   `Cosmos2_5_PredictBasePipeline`; the class exists in the `main` source tree but has no docs
   page yet. A released wheel is therefore expected to fail the class check.
2. **transformers ↔ torch.** The checkpoint needs `Qwen3VLVisionModel`, which is recent
   transformers, and recent transformers drop torch < 2.5 (`transformers<5` was pinned in
   `job-ccnf-smoke-indexed.yaml` for exactly this reason). This is the most likely rung to
   break on python 3.11 / torch 2.4.

Cosmos does **not** need apex or a flash-attn source build — the SeedVR2 failure class does not
apply here. That was a selection criterion, per decision doc §5.

`job-cosmos-probe.yaml` walks S0→S8 and prints `COSMOS_PROBE_S<n>=` at each rung so the failure
is localised rather than reported as "Cosmos doesn't work". The uv/python-3.13 fallback is
written into that manifest's header and deliberately **not** implemented in the same run.

---

## 6. What the backend does with all of this

`scripts/natural_alt/backends/cosmos.py`:

* implements `backends.base.Backend` — `spec` / `generate(..., **options)` / `provenance()` /
  `from_args()` / `load()` / `close()` / `last_stats()` — so it drops into
  `resolve_backend()`. **One line is still needed in `backends/base.py`, which this work did
  not own:** `BACKEND_REGISTRY["cosmos"] = ("cosmos", "CosmosBackend")`. `FAMILIES` already
  contains `"cosmos-3"`;
* pins every path to `/outputs/models/Cosmos3-Nano` with `local_files_only=True` — no run-time
  Hub fetch for the model (the guardrail is the one thing that may download, cached to
  `HF_HOME=/outputs/cache/huggingface`);
* **raises instead of rounding** on an illegal size (`check_size`, via `base.require_multiple`)
  and rounds frame counts **up** to the next `4k+1` then trims the tail to exactly what was
  asked for, recording `frames_trimmed` in `GenerationStats` — rounding down would hand back a
  shorter clip than requested;
* raises on any `**option` it does not recognise, per the base contract: a silently dropped
  control signal is a wrong clip that looks right;
* keeps torch/diffusers imports **inside functions**, so the size/frame legalisation,
  conditioning-index derivation and guardrail policy are unit-tested on a laptop
  (`tests/test_cosmos_backend.py`, 54 checks, no GPU);
* `preflight()` reports a verdict **per precondition** instead of raising on the first one,
  because a failed spike that says which rung broke is the deliverable;
* records in provenance: backend / family / model_id / licence from the spec, pipeline class
  (and the `model_index.json` mismatch), diffusers / transformers / torch versions, dtype,
  guardrail status, GPU and its total VRAM, the `Built on NVIDIA Cosmos` attribution string,
  the Wan-VAE shared-prior note, fps, the frame plan and trim, the size and aspect notes, the
  prefix trim, conditioning mode and latent indexes, seed, steps, CFG, flow shift, peak VRAM,
  wall clock, and which output attribute held the frames.

`scripts/natural_alt/render_prefix_frames.py` builds the 5-frame analytic prefix by re-timing
`ccnf_make_natural_controls.build_frames` (the same builder the gate battery's natural POSITIVE
control uses — no new motion model) onto the generator's fps, then slicing from **measured
motion onset**. That second part is necessary, not decorative: on O-24 the twin's fall begins
at clip fraction 0.173, so a naive `frames[:5]` at 24 fps is five identical plates. Measured
onsets at 24 fps over a 130-frame composite: O-24 frame 23, O-32 / G-21 / O-15 frame 1.

---

## 7. Still unverified

| # | Question | How to settle it |
|---|---|---|
| 1 | Does the resident bf16 model fit a 48 GB card at 189×480×480? | probe S7 — peak VRAM is recorded |
| 2 | Which HF repos does `cosmos_guardrail` fetch, and do we have access? | probe S4 |
| 3 | Does `Cosmos3OmniPipeline` import at all on python 3.11 / torch 2.4? | probe S3/S6 |
| 4 | Does `video=` + `condition_frame_indexes_vision=(0,1)` accept 5 PIL frames as expected? | probe S8 (non-fatal) |
| 4b | Is `enable_safety_checker` accepted as a `from_pretrained` kwarg on a **local** dir, and does the extra `vision_encoder` in `model_index.json` load cleanly against an `__init__` that does not take it? | probe S5/S6 — both are how the card's own example is written, but neither has been run here |
| 5 | What does the missing JSON prompt upsampling cost? | prose-vs-upsampled A/B on identical seeds, after the probe passes |
| 6 | Can `condition_frame_indexes_vision` take **non-contiguous** latents, i.e. can the last conditioning frame be the analytic ANSWER frame? | decision doc §7 Q11(a) — read the source's index handling, then one test clip. This would turn a correctness gamble into an interpolation problem and is the highest-value follow-up in the file |
