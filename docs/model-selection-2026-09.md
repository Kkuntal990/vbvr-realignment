# Model selection for the 3-stage natural-domain pipeline — 2026-09-03

**Trigger:** owner named the pipeline that has worked best so far and asked for better models
for stages 1 and 2.

    1. abstract first frame  --[image editor]-->  photographic natural first frame
    2. natural first frame + text + VBVR GT clip (motion control)  --[video model]-->  natural video
    3. currently Wan2.2-VACE-Fun-A14B for stage 2

**Companion:** `docs/natural-restyle-techniques-survey.md` (technique classes, 2026-08-23).
This doc is the *model* layer of that survey, refreshed against what shipped since.

---

## 0. The filter that decides everything

Stage 2 needs a video model that accepts **a driving video as a structure/motion constraint**.
That is a much narrower capability than "video-to-video", and the distinction is where most of
the 2026 headline models fall out:

| capability | what it means | fits stage 2? |
|---|---|---|
| **structure control** | a control signal (depth/canny/pose) or source clip constrains geometry every frame | **yes** |
| **in-context edit** | model rewrites parts of source footage, preserving framing/motion by design | yes, weaker guarantee |
| **extend / conversational edit** | video input only continues or edits the model's own generation | **no** |
| t2v / i2v / reference-image | no video input at all | no |

Rank by that column first, resolution and realism second. A more photoreal model that cannot
take our motion is not an upgrade — it is stage 2 deleted.

---

## 1. Stage 1 — image editing (first frame)

| model | id / weights | licence | notes |
|---|---|---|---|
| **Nano Banana Pro** *(recommend, primary)* | `gemini-3-pro-image` | API | GA June 2026. Surgical instructed edits, best-in-class text rendering, 1K/2K **$0.134/img**, 4K **$0.24/img**. Same call shape as the Nano Banana we already use — drop-in. |
| **Qwen-Image-Edit-2511** *(recommend, bulk)* | `Qwen/Qwen-Image-Edit` (20B) | **Apache 2.0** | Best open editor. On-cluster ⇒ no per-image cost, no rate limit, reproducible, unlimited best-of-N. Accepts up to 3 reference images; 2511 improves cross-edit drift over 2509. |
| FLUX Kontext Max | API | closed | Wins on *fine-detail / identity preservation* (BFL benchmarks Feb 2026). Worth a bake-off on the sprite-scale edits where Kontext's consistency property is the whole point. |
| Nano Banana (current) | `gemini-2.5-flash-image` | API | superseded. |

**Why two:** 500 bench items × best-of-N × reruns is where per-image cost and rate limits bite.
Use Nano Banana Pro to *find* the recipe, Qwen-Image-Edit-2511 to *mint* at scale.

---

## 2. Stage 2 — video generation under motion control

### Tier A — real structure control, open weights

**A1. LTX-2.5 + IC-LoRA control adapters — the best fit, and we already run LTX-2.5.**

IC-LoRA conditions generation on a control video: **Depth**, **Canny**, **Pose**, or **Union**
(all three at once). It separates motion/structure from appearance, which is exactly the
decomposition this project needs.

The property that makes it better than anything else on this list, for us specifically:
**you can supply your own precomputed depth pass instead of estimating one.** Lightricks
confirmed it directly — bypass DepthCrafter, wire the depth video into the reference-injection
node; only constraint is width and height each divisible by 64 (the reference is halved
internally and must land on 32). We render in Blender, so we can emit an **exact analytic depth
pass** rather than a monocular estimate. Every other route feeds the model an *approximation*
of our geometry; this one feeds it the geometry.

Caveats, in order of cost:
- Adapters are published for `LTX-2-19b` and `LTX-2.3-22b`, not 2.5. Lightricks state most 2.3
  IC-LoRAs run on 2.5 unchanged, with exceptions — **validate before committing**.
- Runs through `ICLoraPipeline` (ltx-pipelines / ComfyUI), **not** the `diffusers` pipeline our
  `backends/ltx.py` and `ltx_condition.py` are built against. That is the integration cost.
- IC-LoRA requires the **distilled** transformer (`ltx-2.5-22b-distilled-transformer-bf16`).

**A2. Official `Wan-AI/Wan2.1-VACE-14B` — as a diagnostic, not an upgrade.**

Worth knowing what we are actually running: `alibaba-pai/Wan2.2-VACE-Fun-A14B` is a community
port whose own model card says it is *"an implementation of the VACE architecture as a Control
model, but different from the official VACE."* The official VACE line stopped at Wan2.1. If
control fidelity is the suspected failure, the official 2.1 VACE is the apples-to-apples check —
older base, but the reference implementation.

**Do not plan around Wan 2.5/2.6/2.7.** Wan-AI's HF org publishes nothing past Wan2.2
(newest: `Wan2.2-Animate-14B`, Nov 2025). The "Wan 2.7, Apache 2.0, open weights" pages are SEO
content with no corresponding artifact on HF, GitHub or ModelScope. Wan 2.5+ is API-only.

### Tier B — closed v2v APIs that preserve motion by design

**B1. Luma Ray3 Modify Video — best closed option, because it has the dial we need.**

Nine strength modes: `adhere_{1,2,3}` → `flex_{1,2,3}` → `reimagine_{1,2,3}`, spanning "subtle
retexture, output tracks the source closely" to "fundamentally change the world". It also takes
`first_frame.url` — **our edited plate slots straight in**. Models `ray-2` (≤10s) /
`ray-flash-2` (≤15s). ~**$1.75** per 5s 720p clip ($0.01582 / megapixel).

This matters because our measured failure mode is *over-transformation*: the guided LTX pass kept
the answer in **1 of 5** clips. `adhere_1` is a knob pointed straight at that, and it makes the
realism-vs-answer trade-off something we can sweep and measure rather than hope for.

**B2. Runway Aleph 2.0 — strong, but no strength control.**

`aleph2` on `POST /v1/video_to_video`; Gen-4 Aleph was retired June 2026. In-context editor:
preserves framing, cuts and camera motion by design. Takes up to **5 `frameImages` anchored at
chosen frames/timestamps** — the same idea as our LTX frame-pinning, but as image anchors rather
than latent conditions. 2–30s, up to 1080p. **No structure-adherence parameter**, which is the
drawback given the failure mode above. Runway's API also fronts `seedance2_5` and
`gemini_omni_flash` for v2v.

**B3. Kling O3** — has V2V restyle ("restyle, recolor, transform while preserving original
motion and composition") plus Ref2V. Less documented control surface; keep as a fallback.

### Tier C — cannot do stage 2. Named so we do not waste a week finding out.

- **Veo 3.1** (`veo-3.1-generate-preview`, `-fast-`, `-lite-`): video input exists but is for
  **extension**. 4/6/8s, 24fps, up to 4K, $0.40/s standard, $0.10/s fast at 720p. Excellent i2v
  with first+last frame and reference images — no path for a driving clip.
- **Gemini Omni Flash** (`gemini-omni-1.1-flash`) — *this is the "google omni" in play.* Video
  input is **edit / extend only**, ≤10s upload, and the docs state system instructions,
  temperature, top_p and negative prompts are **not supported** — no fidelity knobs at all.
  3–10s output, 24fps, 720p default, ~$0.10/s. Genuinely good model; wrong instrument for stage 2.

---

## 3. Recommendation

1. **Stage 1 → Nano Banana Pro (`gemini-3-pro-image`) now**, Qwen-Image-Edit-2511 staged
   on-cluster as the bulk/rerun engine. Low risk, immediate, uses the Google access we just got.
2. **Stage 2 → run two arms on the same small matched set**, gated by
   `check_guided_answer.py`, not by eye:
   - **Arm L:** Luma Modify, `adhere_1 → flex_2` sweep, `first_frame` = the edited plate.
     Zero integration; buys the realism-vs-answer curve in a day.
   - **Arm I:** LTX-2.5 + Union/Depth IC-LoRA fed a **Blender-rendered depth pass**.
     Higher integration cost, but exact geometry, free at 500-item scale, and reproducible.
3. **Decide by the answer check.** The realism ranking is not the deliverable — a clip that looks
   photoreal and moved the answer pixels is a broken bench item. Whichever arm gives the higher
   answer-survival rate at acceptable realism wins the 500-item mint.

**Cost sanity:** 500 items at Luma ≈ **$875 per full pass**, before best-of-N. That is the
argument for proving the recipe on the API and minting on-cluster.

**Blocker:** there is **no Google API key secret in `svcl-self-improve`** (present: `hf-token`,
`wandb-api-key`, `openai-api-key`, `ghcr-secret`). Note that `openai-api-key` is a **dead
OpenRouter key** and must not be used. A `google-api-key` secret has to be created before any
Gemini/Omni/Nano-Banana-Pro job can run in-cluster.

---

## Sources

Google: [Omni Flash guide](https://ai.google.dev/gemini-api/docs/omni) ·
[Omni Flash model card](https://ai.google.dev/gemini-api/docs/models/gemini-omni-flash) ·
[Veo](https://ai.google.dev/gemini-api/docs/veo) ·
[pricing](https://ai.google.dev/gemini-api/docs/pricing) ·
[Nano Banana Pro](https://blog.google/innovation-and-ai/products/nano-banana-pro/).
Lightricks: [IC-LoRA docs](https://docs.ltx.io/open-source-model/usage-guides/ic-lo-ra) ·
[LTX-2 repo](https://github.com/Lightricks/LTX-2) ·
[Union-Control card](https://huggingface.co/Lightricks/LTX-2.3-22b-IC-LoRA-Union-Control) ·
[precomputed-depth answer](https://huggingface.co/Lightricks/LTX-2.3-22b-IC-LoRA-Union-Control/discussions/1) ·
[Depth-Control card](https://huggingface.co/Lightricks/LTX-2-19b-IC-LoRA-Depth-Control).
Luma: [Modify Video docs](https://docs.lumalabs.ai/docs/modify-video) ·
[API release](https://lumalabs.ai/changelog/modify-video-api-release).
Runway: [API changelog](https://docs.dev.runwayml.com/api-details/api_changelog/) ·
[Aleph 2.0 editing guide](https://runware.ai/docs/models/runway-aleph-2-0/guides/editing-video).
Wan: [Wan-AI org](https://huggingface.co/Wan-AI) ·
[VACE-Fun card](https://huggingface.co/alibaba-pai/Wan2.2-VACE-Fun-A14B).
Qwen: [Qwen-Image-Edit](https://huggingface.co/Qwen/Qwen-Image-Edit).
