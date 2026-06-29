# Wan2.2-TI2V-5B — architecture background brief

**Purpose.** A ground-up explanation of the model we are fine-tuning, written for
someone who knows ML but not this model. Every architectural number here is
**confirmed against primary sources** (the HF configs, the DiffSynth/official DiT
source, and the Wan tech report) — not inferred. The companion design doc
[`vlm-wan-conditioning-plan.md`](vlm-wan-conditioning-plan.md) assumes this
material; read this first.

Sources: [Wan2.2-TI2V-5B config.json](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B/resolve/main/config.json),
[Diffusers transformer config](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers/resolve/main/transformer/config.json),
[Diffusers VAE config](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers/resolve/main/vae/config.json),
[Wan2.2 README](https://github.com/Wan-Video/Wan2.2),
[Wan tech report arXiv:2503.20314](https://arxiv.org/abs/2503.20314),
[DiffSynth `wan_video_dit.py`](https://github.com/modelscope/DiffSynth-Studio/blob/main/diffsynth/models/wan_video_dit.py).

---

## 0. TL;DR — the one-paragraph mental model

Wan2.2-TI2V-5B is a **latent video diffusion model** with three parts: a frozen
**umT5-XXL** text encoder, a heavily-compressing **3D causal VAE** (Wan2.2-VAE,
64× compression), and a **Diffusion Transformer (DiT)** — a stack of **30
transformer blocks** (hidden dim **3072**, **24 heads**) that is the only part
we train. The DiT is trained by **flow matching**: given a noisy video latent and
a timestep, predict the velocity that points from noise toward the clean latent.
Each block does **self-attention** (over all space-time tokens, with 3D rotary
position embeddings), **cross-attention to the text**, and an **FFN**, with every
block modulated by the diffusion timestep through **AdaLN**. "TI2V" = it natively
handles both **T**ext-**I**mage-**to**-**V**ideo and pure text-to-video in one
model. Conditioning enters at exactly three places — **text → cross-attention**,
**timestep → AdaLN**, **first frame → the latent channels** — and those three
places are what the VLM-conditioning experiment has to hook into.

---

## 1. The pipeline: three models in a trench coat

A forward pass for "(first frame + prompt) → video":

```
prompt ──► umT5-XXL ─────────────► text tokens  [B, ≤512, 4096]
                                        │
first frame ─► Wan2.2-VAE.encode ─► first-frame latent  [B, 48, 1, H/16, W/16]
                                        │
noise ────────────────────────────► noisy video latent [B, 48, T', H/16, W/16]
                                        │
                          ┌─────────────▼──────────────┐
                          │   DiT  (30 blocks, dim 3072)│  ◄─ timestep t (AdaLN)
                          │  patchify → blocks → head    │  ◄─ text tokens (cross-attn)
                          └─────────────┬──────────────┘
                                        │ predicted velocity (48-ch latent)
                       flow-matching sampler iterates t = 1 → 0
                                        │
                          Wan2.2-VAE.decode ──► RGB video, 24 fps
```

### 1a. Text encoder — umT5-XXL
- **What:** UniMax multilingual T5-XXL, an **encoder-only** text model (~11.4 GB
  bf16). Multilingual coverage is why Wan picked it over CLIP/Llama.
- **Output:** `[B, ≤512, 4096]` — up to 512 token embeddings of width 4096
  (`text_len=512`, `text_dim=4096`). This is **frozen** in our training.
- **Important contrast for the experiment:** umT5 is an *encoder* trained for
  text representation. The VLM we want to inject (Qwen2.5-VL) is a *decoder* LLM
  trained for next-token prediction — its hidden states have very different
  statistics, which is why the conditioning plan calls for renormalization. (More
  in the injection section.)

### 1b. The VAE — Wan2.2-VAE, the high-compression part
This is the single biggest change from Wan2.1 and the reason a 5B dense model is
viable.

| Property | Value | Note |
|---|---|---|
| Latent channels `z_dim` | **48** | (Wan2.1-VAE was 16) |
| Spatial compression | **16×** each of H, W | `scale_factor_spatial=16` |
| Temporal compression | **4×** | causal, `temperal_downsample=[F,T,T]` (2·2·1) |
| Total VAE compression | **4 × 16 × 16 = 1024×** in voxels | (×3 RGB ≈ 3072× in floats) |
| Type | 3D **causal** conv autoencoder | first frame is its own latent slot |

The DiT then patchifies with a `(1,2,2)` patch, adding another **4×** spatial
compression, for a **total 4 × 32 × 32 = 4096×** reduction from pixels to DiT
tokens. High compression = fewer tokens = a 5B model can do 720p/5s on a single
4090. The cost is that the VAE must pack a lot into 48 channels, so VAE quality
is a real ceiling on fine spatial detail.

### 1c. The DiT — the only thing we train
See §3 for the block internals. Top-level config:

| Param | Value |
|---|---|
| hidden `dim` | **3072** |
| `num_layers` (blocks) | **30** |
| `num_heads` | **24** |
| `head_dim` | **128** (= 3072/24) |
| `ffn_dim` | **14336** (≈ 4.67× dim) |
| `in_dim` / `out_dim` | **48 / 48** (= VAE z_dim) |
| `patch_size` | **(1, 2, 2)** (no temporal patching) |
| `text_dim` / `text_len` | **4096 / 512** |
| `freq_dim` | **256** (timestep sinusoid width) |
| `qk_norm` | RMSNorm on Q,K (`rms_norm_across_heads`) |
| `cross_attn_norm` | `true` |
| `model_type` | **`ti2v`** |

---

## 2. The training objective: flow matching (what the DiT actually learns)

Not the classic DDPM noise-prediction. Wan uses **flow matching / rectified
flow**:

- Define a straight-line path between a clean latent `x₁` and Gaussian noise
  `x₀`: `xₜ = (1−t)·x₁ + t·x₀` for `t ∈ [0,1]`.
- The DiT `v_θ(xₜ, t, text, img)` is trained to predict the **velocity**
  `dx/dt = x₀ − x₁` (the constant direction along that path).
- Loss is a simple MSE between predicted and true velocity. Sampling integrates
  the learned velocity field from `t=1` (noise) to `t=0` (clean), typically with
  a **UniPC** multistep solver (`flow_prediction`, `use_flow_sigmas=True`).

Why this matters for us: (1) it is the same objective the VBVR reference and
VideoRLVR build on, so the SFT→RL arc is consistent; (2) flow-matching RL methods
(Flow-GRPO, DanceGRPO, VideoRLVR's SDE-GRPO) are *architecturally aligned* —
they convert the deterministic flow ODE into an SDE to get the per-step log-probs
GRPO needs. The "velocity field is the policy" framing in the RL stage comes
straight from this.

---

## 3. Inside a DiT block (the heart of the model)

All 30 blocks are identical in shape. One block, in exact execution order:

```
              ┌─ timestep t ─► sinusoid(256) ─► MLP ─► t_mod [B, 6, 3072]
              │                                          (+ per-block learned
              │                                           modulation [1,6,3072])
              │   split into 6:  shift_msa, scale_msa, gate_msa,
              │                  shift_mlp, scale_mlp, gate_mlp
   x  ───────►│
 (video       │  1) SELF-ATTENTION  (the spatio-temporal mixer)
  tokens      │     h = LayerNorm_noaffine(x) * (1+scale_msa) + shift_msa
  [B,L,3072]) │     q,k,v = Linear(h);  RMSNorm(q), RMSNorm(k)
              │     q,k ← apply 3D RoPE (time/height/width)
              │     a = softmax(qkᵀ/√d) v   ← FULL attention over all L tokens
              │     x = x + gate_msa * Linear_out(a)
              │
              │  2) CROSS-ATTENTION  (where the text gets in)   ← NO modulation
              │     h = LayerNorm_affine(x)
              │     q = Linear(h);   k,v = Linear(text_context)   ← umT5 tokens
              │     RMSNorm(q), RMSNorm(k)
              │     x = x + softmax(qkᵀ/√d) v
              │
              │  3) FEED-FORWARD
              │     h = LayerNorm_noaffine(x) * (1+scale_mlp) + shift_mlp
              │     x = x + gate_mlp * ( Linear(14336) → GELU_tanh → Linear(3072) )(h)
              └─►  x  (to next block)
```

Three things to internalize:

1. **Self-attention is the world model.** It is *full, dense* attention over
   **every** space-time token at once (no temporal/spatial factorization). This is
   where cross-frame consistency, motion, and causality are computed — the part
   that makes video "reason" about continuity. 3D RoPE (next paragraph) is how it
   knows where/when each token is.

2. **Cross-attention is the only text bottleneck**, and notably it is **not
   AdaLN-modulated** — text influence is constant across timesteps. The video
   tokens are queries; the umT5 text tokens are keys/values. This is the natural
   place to also inject *VLM* tokens (concatenate them onto the K/V), which is why
   the conditioning plan picks it.

3. **AdaLN is the timestep's grip on the block.** A small MLP turns the timestep
   into a `[B, 6, 3072]` tensor — six per-channel vectors: `{shift, scale, gate}`
   for self-attn and `{shift, scale, gate}` for the FFN. `shift/scale` warp the
   normalized activations going *into* each sublayer; `gate` scales the residual
   coming *out*. This is FiLM-by-another-name, and it is the cheapest possible
   place to add a *global* conditioning signal (add to the 6 vectors).

### 3a. 3D RoPE — how the DiT encodes space and time
Position is **rotary**, not additive, and **split three ways** across the 128 head
dims: a **time** band, a **height** band, and a **width** band (each ≈ `dim//3`,
time gets the remainder), each a standard `θ=10000` rotary embedding applied as a
complex rotation to Q and K. So a token "knows" its (frame, row, col) purely
through how its query/key vectors are rotated. Consequence: the model is
resolution/length-flexible (RoPE extrapolates), and **any injected tokens that
should be spatially located need RoPE too** — text/VLM tokens that enter via
cross-attention K/V are *position-free* (they are not rotated), which is fine for
semantic conditioning but means cross-attention cannot by itself carry a precise
spatial plan (relevant to Approach D in the plan).

---

## 4. Token math — how big is the sequence?

VAE: `N` input frames → `T' = ⌊(N−1)/4⌋ + 1` latent frames (causal: first frame
is its own slot, rest compress 4×); spatial `H/16 × W/16`. Patchify `(1,2,2)`
halves H,W again. DiT tokens `L = T' × (H/32) × (W/32)`, each width 3072.

For our **square 384×384** training (`H/32 = W/32 = 12` → 144 tokens/latent-frame):

| Input frames `N` | latent frames `T'` | latent `[B,48,T',24,24]` | DiT tokens `L` |
|---|---|---|---|
| 1 (an image) | 1 | [B,48,1,24,24] | 144 |
| 49 | 13 | … | 1,872 |
| 121 (~5 s) | 31 | … | 4,464 |
| **209** (our `NUM_FRAMES` cap) | 53 | [B,48,53,24,24] | **7,632** |

Self-attention cost is **O(L²)** — this is why long clips are the heavy case and
why training throughput is decode- and attention-bound. Cross-attention is
`L × ≤512` (cheap by comparison). At 720p the per-frame token count is ~6× larger,
which is why TI2V-5B ships as 720p-native but we train square-384 for cost.

---

## 5. The three conditioning entry points (and what's NOT there)

| Signal | How it enters | Modulated by t? | Notes |
|---|---|---|---|
| **Text** | umT5 `[B,≤512,4096]` → `Linear→GELU→Linear` → 3072 → **cross-attn K/V** in every block | no | the only text path |
| **Timestep** | sinusoid(256) → MLP → `[B,6,3072]` AdaLN per block | — | the only timestep path |
| **First frame (I2V)** | VAE-encode the frame → place the **clean latent in the first temporal slot** of the noisy input (48-ch); model denoises the rest conditioned on it | (via the latent) | **no CLIP**, **no mask channels** |

What is deliberately **absent in TI2V-5B** (present in older Wan2.1-I2V):
- **No CLIP image encoder** (`image_dim=null`) — Wan2.1-I2V had a CLIP-ViT +
  `MLPProj` feeding an image cross-attention branch; TI2V-5B does not.
- **No extra input channels for masking** — `in_dim = out_dim = 48` exactly equals
  the VAE `z_dim`. (Wan2.1-I2V used `in_dim=36` = 16 noisy + 16 cond-latent + 4
  mask.) TI2V-5B unifies T2V/I2V by *latent placement*, not channel concat.
- **A dormant image-cross-attention branch exists in the code** (`k_img/v_img` in
  the `i2v` cross-attention class) but is **not instantiated for `model_type=ti2v`**
  (`added_kv_proj_dim=null`). It is a ready-made template if we want a *separate*
  (decoupled, IP-Adapter-style) cross-attention branch for VLM tokens — see the
  injection section.

> ⚠️ The exact first-frame *latent-assembly* code for TI2V-5B was inferred from
> the configs (48==48, no CLIP, "unified" README wording), not quoted line-by-line
> from the official loader. The direction is solid; confirm the literal tensor
> assembly in the installed DiffSynth pipeline before building Approach D on it.

---

## 6. TI2V-5B vs A14B vs Wan2.1 — why we chose the 5B

| | **TI2V-5B (ours)** | A14B (T2V/I2V) | Wan2.1 (1.3B / 14B) |
|---|---|---|---|
| Params | **5B dense** | **MoE 27B total, 14B active/step** | 1.3B / 14B dense |
| Experts | none | **high-noise** (early steps, layout) + **low-noise** (late steps, detail), switch when SNR < ½·SNR_min | none |
| VAE | Wan2.2-VAE, z=48, 64× | Wan2.1-VAE, z=16, 32× | Wan-VAE, z=16, 32× |
| Image cond | first-frame latent, no CLIP | conditioning-latent concat | CLIP + mask-concat (I2V) |
| Modes | **T2V + I2V unified** | separate T2V & I2V | separate T2V & I2V |
| Why us | **full-FT fits 4×A100-80GB**, is the VideoRLVR RL base, sets up SFT→RL | LoRA-only under our budget; SOTA-open reference (0.685) | 1.3B = smoke-test only |

The A14B **MoE high/low-noise split** is worth understanding even though we don't
use it: it formalizes that *early denoising steps decide coarse layout/structure
and late steps fill detail* — a recurring theme (it reappears as VideoRLVR's
"Early-Step Focus" and in the depth-specialization discussion below).

---

## 7. Injection for video reasoning (ThinkJEPA → Wan)

This is the part most relevant to the project's thesis. "Which layers do we
inject into?" is really **three** separate questions, and the literature answers
each differently. Confidence tags: **[H]** = read from paper text/code, **[M]** =
abstract + code, **[L]** = single/secondary source.

### 7.1 The three questions

| Question | Short answer |
|---|---|
| **SOURCE** — which *VLM* layer(s) to read reasoning *from*? | Multiple intermediate layers; if one, the **penultimate / third-to-last**. **Never the final layer.** |
| **OPERATOR** — FiLM vs cross-attn vs AdaLN vs concat? | Among the first three it **barely matters** (±0.004). Pick the cheapest WAN-native one (cross-attn concat). |
| **DEPTH** — which *DiT* block(s) to inject *into*? | The **early ~⅓** of blocks (≈ blocks 6–12 of 30). **Not** the mid-depth semantic-peak block. ← the load-bearing, least-obvious finding. |

### 7.2 SOURCE — which VLM layers (read reasoning out of the VLM)
Tap **several intermediate decoder layers**, plus the ViT visual tokens; never the
final layer.

- **Multi-layer ≫ single, by a lot.** ThinkJEPA's own ablation (Table 6): all-8-
  layers vs a single layer is **~10× on accuracy (0.099 → 0.596)** — *not* the
  "~2×" our earlier notes claimed [H]. It taps LM layers `{0,4,8,12,16,20,24,27}`
  of a 28-layer **Qwen3-VL-2B-Thinking**, and needs **both** ViT tokens *and* LM
  hidden states (either alone ≈ 0.10) [H]. ([arXiv:2603.22281](https://arxiv.org/abs/2603.22281),
  [repo](https://github.com/Hai-chao-Zhang/ThinkJEPA))
- **If you must pick one layer, pick the penultimate / third-to-last.** LI-DiT
  ("third-to-last transformer block"), HunyuanVideo (`hidden_state_skip_layer=2`
  → `hidden_states[-3]`, i.e. *third-to-last* — our earlier "second-to-last" note
  was wrong), and Bernini (penultimate Qwen2.5-VL-7B) independently converge [H].
  ([LI-DiT 2406.11831](https://arxiv.org/abs/2406.11831),
  [HunyuanVideo 2412.03603](https://arxiv.org/abs/2412.03603),
  [Bernini 2605.22344](https://arxiv.org/abs/2605.22344))
- **The maximalist option works too:** Playground v3 replicates *every* LLM block
  and feeds DiT block *i* from LLM layer *i* — "knowledge spans all layers" [H].
  ([2409.10695](https://arxiv.org/abs/2409.10695))
- **Why never the final layer:** a decoder LLM's last layer is optimized for
  *next-token prediction*, not for representing the current text, so its states
  are non-discriminative. LLM2CLIP: raw final-layer Llama-3-8B embeddings score
  **5.2%** retrieval (CRA, MS-COCO-5K) vs **29.5%** after contrastive tuning [H].
  LI-DiT attributes it to the next-token objective + causal positional bias and
  adds a bidirectional refiner [H]. ([LLM2CLIP 2411.04997](https://arxiv.org/abs/2411.04997))
- **Caveat on the "bell-shaped curve":** the mid-to-late probe peak is solid for
  *reasoning* tasks (2404.07066) but is **not** universal; tuned-lens actually
  shows *monotonic* improvement toward the final layer, so don't cite it for
  "final < middle." Safe claim: **intermediate > final**, multi-layer best. [H]

### 7.3 OPERATOR — barely matters
ThinkJEPA Table 8: FiLM 0.471 / cross-attn 0.475 / AdaLN 0.474 accuracy — within
noise [H]. So **choose by engineering cost**, not quality. For WAN that means
**concatenating the projected VLM tokens onto the umT5 cross-attention K/V**
(§3, step 2) — a ~3-touch-point change that reuses an existing module.

Two real (non-trivial) operator axes the "barely matters" result does *not* cover:
- **Decoupled cross-attention (IP-Adapter style):** add a *parallel* cross-attn
  with new K′/V′ summed into the residual. Correction to our earlier note: IP-
  Adapter **initializes K′/V′ from the text cross-attn weights**, it is *not* a
  zero-init gate (that's ControlNet's zero-conv). This is more isolated/stable than
  concat and is exactly what WAN's **dormant `k_img/v_img` branch** (§5) is shaped
  for. [H/M] ([IP-Adapter 2308.06721](https://arxiv.org/abs/2308.06721))
- **Shared-self-attention deep fusion (FUSE-DiT):** best text-alignment but *worse*
  FID — a genuine alignment-vs-quality trade, not free. [H]
  ([2505.10046](https://arxiv.org/abs/2505.10046))

### 7.4 DEPTH — inject into the EARLY blocks (the key finding)
**This is the part our prior docs did not cover, and it has the strongest, most
mutually-corroborated evidence.** A DiT specializes by depth:

| DiT depth fraction | Role | Evidence |
|---|---|---|
| **front ~0.0–0.35** | outline, **global composition / layout**, camera & motion, low-freq | Δ-DiT [H], AC3D [H], BlockDance [H] |
| mid ~0.4–0.7 | semantics *mature* — linear-probe accuracy peaks here | REPA probe peak ≈0.71 [H], VideoREPA depth 18 [H] |
| rear ~0.7–1.0 | fine detail, texture, color, high-freq | Δ-DiT, REPA "high-frequency details" [H] |

The counter-intuitive result: **inject where structure is *formed* (early), not
where semantics are *richest* (mid).**

- **REPA (ICLR'25 oral):** aligning external semantic features works best at
  **block 8 of 28 (≈0.29)** and gets **monotonically worse** when applied deeper —
  *even though* linear-probe accuracy keeps climbing past block 8. Regularizing
  just the first few blocks is sufficient; later blocks then specialize to detail.
  [H] ([2410.06940](https://arxiv.org/abs/2410.06940))
- **AC3D (video DiT, the direct analogue):** injects camera conditioning into only
  the **first 8 of 32 blocks (0.25)** → 4× fewer cond-params, 15% faster, **10%
  *better* quality** than conditioning all blocks; conditioning past the structure-
  formation band actively interferes. [H] ([2411.18673](https://arxiv.org/abs/2411.18673))
- **VideoREPA:** aligns CogVideoX at depth ≈0.43–0.60 — video precedents sit a bit
  deeper than image-REPA's 0.29, so the **band to ablate is ≈0.25–0.5**. [H]
  ([2505.23656](https://arxiv.org/abs/2505.23656))
- **Consistent with how bolt-on adapters are wired:** ControlNet variants are
  early-biased (SD3-ControlNet first 6/24 ≈ 0.25; FLUX-ControlNet first 2–6).
  Native *text* conditioning is depth-uniform (every block, incl. WAN) because it
  is trained in from scratch — but a *bolted-on* signal should be early. [H]
- **Two caveats:** (1) *spatial-control* signals (ControlNet masks) may want
  middle-to-deep blocks (RelaCtrl) — so a spatial plan-latent (Approach D) is a
  different depth question than semantic VLM features. (2) Don't assume a
  "redundant middle": that holds for skip-connected U-ViTs, **not** flat DiTs like
  WAN (Learning-to-Cache: ~47% cacheable for plain DiT). [H]

### 7.5 Connector & stability recipe (decoder-VLM states → WAN)
The composite the literature supports:

1. **Renormalize.** Decoder-LLM hidden states have variance orders of magnitude
   larger than T5's → NaN loss. **RMSNorm to variance 1.0 + a learnable scale
   initialized at ~0.01** (Sana). This is the citable fix for our umT5↔Qwen
   statistics mismatch. [H] ([Sana 2410.10629](https://arxiv.org/abs/2410.10629))
2. **Zero-init the projector** (Bernini: penultimate MLLM states → zero-init MLP →
   concat with T5) so the new signal enters gently and the base path is untouched
   at step 0. [H]
3. **Preserve patch/spatial structure** of the VLM features — iREPA finds the
   *spatial layout* of the conditioning target predicts generation quality far more
   than its global semantics (|r| 0.85 vs 0.26). Use a spatially-aware projector,
   **don't flatten-and-pool** to a single vector. [H] ([iREPA 2512.10794](https://arxiv.org/abs/2512.10794))
4. **Resample to a fixed token budget** and optionally make the connector
   **timestep-aware** (ELLA: Perceiver-Resampler + AdaLN, frozen LLM+UNet, only the
   connector trains). [H] ([ELLA 2403.05135](https://arxiv.org/abs/2403.05135))
5. **Cache the VLM features offline** (ThinkJEPA does) to keep the frozen 7B VLM
   off the training GPUs.

### 7.6 Concretely, for Wan2.2-TI2V-5B (30 blocks)
A first recipe consistent with all of the above:

- **Source:** tap ~6–8 evenly-spaced Qwen2.5-VL decoder layers (exclude the last)
  + ViT visual tokens. Single-layer fallback: third-to-last.
- **Connector:** per-layer `Linear(d_vlm→3072)` → RMSNorm→var1 + 0.01 scale → keep
  patch layout → resample to ~64–256 tokens → (optional) timestep-aware.
- **Operator:** concat onto the umT5 cross-attn K/V (cheapest); escalate to the
  decoupled `k_img/v_img` branch if the DiT under-attends.
- **Depth:** inject into **only the early blocks — start with blocks ~6–12 of 30
  (≈0.2–0.4), and ablate the 0.25 / 0.35 / 0.5 bands** — *not* all 30. This is the
  biggest departure from "wire it into every block like umT5," and the evidence
  (REPA + AC3D + VideoREPA) says it should both train cheaper and score better.
- **Timestep interaction (free extra lever):** reasoning/structure is set in the
  **early, high-noise denoising steps** — VideoRLVR (same TI2V-5B base) gets 40%
  speedup from "Early-Step Focus" (grad on the first 10/20 steps) with no quality
  loss. So **early DiT blocks × early denoising steps** are two independent reasons
  to concentrate the conditioning budget at the front. [H]
  ([VideoRLVR 2605.15458](https://arxiv.org/abs/2605.15458))

### 7.7 Corrections this pass made to the earlier conditioning plan
The design in [`vlm-wan-conditioning-plan.md`](vlm-wan-conditioning-plan.md)
stands, but four numbers/claims in it (and in the memory notes) were verified
**wrong** and should be cited from here instead:

1. ThinkJEPA all-layers-vs-single is **~10×, not ~2×** (Table 6, 0.099→0.596).
2. HunyuanVideo's skip is **third-to-last** (`hidden_state_skip_layer=2`), not
   "second-to-last."
3. LLM2CLIP's number is **5.2% → 29.5% CRA**, not "5.2% vs CLIP 25.2% / 18–19%."
4. IP-Adapter uses **K′/V′ init-from-text-weights**, not a "zero-init gate."

And the plan was **missing the depth question entirely** — it assumed injection
into "all 30 blocks" like umT5. §7.4 says inject **early-only**; that is a concrete,
testable change to the recommended Approach B.

---

## 8. Glossary / quick reference

- **DiT** — Diffusion Transformer: a transformer that denoises latents instead of
  a U-Net.
- **Flow matching** — train to predict the straight-line velocity from noise to
  data; sample by integrating that velocity. Wan's objective.
- **AdaLN (modulation)** — timestep → per-channel `{shift, scale, gate}` applied
  around each sublayer; Wan's `[B,6,3072]` tensor. = FiLM.
- **3D RoPE** — rotary position embedding split over time/height/width; how tokens
  know their (frame,row,col).
- **z_dim 48** — VAE latent channels = DiT `in_dim/out_dim`.
- **Patchify (1,2,2)** — Conv3d that turns the latent grid into the DiT token
  sequence (no temporal patching, 2× spatial).
- **umT5** — the frozen multilingual T5 text encoder (4096-d, ≤512 tokens).
- **TI2V** — unified Text/Image-to-Video; image enters as a clean first-frame
  latent, no CLIP.
