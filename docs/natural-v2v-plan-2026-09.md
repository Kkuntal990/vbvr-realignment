# First-frame-edit + reference-guided v2v: the plan, criticised and revised — 2026-09-04

**Owner's proposal.** (1) Take the abstract clip's first frame; have an image editor turn it
into a coherent natural-domain frame, using the natural variants we already defined, with
Google's image models. (2) Feed that edited frame plus the abstract clip *or* the Arm C /
Blender natural clip to a video-editing / v2v model with accurate edit instructions. This is
the recipe the Wan2.2-VACE-Fun-A14B smoke used, and it is the most complete pipeline the
project has run. Owner asked for it to be understood, checked against the literature and the
Google API, criticised, and turned into a final plan.

**Branch:** `natural-alt-ff`. **Companions:** `docs/model-selection-2026-09.md` (model
survey), `docs/v2v-smoke-plan.md` (gate harness, 08-24), `docs/natural-restyle-techniques-survey.md`.

---

## 1. What the approach is, in the literature's terms

It is **first-frame-guided video editing**: edit one frame with an image editor, then
propagate through a video model that takes the source clip for motion and the edited frame
for appearance. AnyV2V and I2VEdit (2024) defined it on SVD-era backbones; LoRA-Edit
(arXiv 2506.10082) and FlowV2V (arXiv 2506.07713) carried it to DiT I2V models; Kiwi-Edit
(arXiv 2603.02175, code released) is the current open formulation — *source video +
reference image + instruction* — with its own reference-fidelity benchmark (RefVIE).

The commercial editors expose the same three inputs. What differs, enormously, is how well
they honour the reference. **OmniEdit-Bench** (arXiv 2608.05049, Aug 2026), the first
benchmark with a dedicated *reference-based* track scored on accuracy × preservation:

| system | reference track | note |
|---|---:|---|
| KlingV3-Omni | **49.9** | source video + up to 4 `@Image` refs + prompt |
| Wan2.7-Edit (API) | 46.4 | Alibaba's hosted editor; no open weights |
| Runway Aleph | 15.1 | strong on in-place spatial edits, **weak at using a reference** |
| Grok Imagine | 13.1 | |
| VIVA / UniVideo / Ditto (open) | ≤ 9.8 | |

Gemini Omni Flash and Luma were not evaluated. Two readings: reference-guided editing is
hard even at the frontier (the best score is ~50/100), and the spread is 3×, so *which*
editor is not a detail.

**What the Google API actually offers for this recipe** (verified on the docs 2026-09-04):

- `gemini-3-pro-image` (Nano Banana Pro) — instructed image editing, 1K/2K/4K, $0.134 /
  $0.24 per image. Stage 1.
- `gemini-omni-1.1-flash` — one interaction may carry **an uploaded video + reference
  images + text together**, refs addressed as `<IMAGE_REF_0>`. So the owner's exact recipe is
  expressible on Omni. Output 16:9 / 9:16 only, 3–10 s, 24 fps, up to 4K; **no adherence
  parameter, no seed, no negative prompt.** ~$0.10/s.
- `veo-3.1-*` — first + last frame + reference images, but video input is for *extension*
  only. Cannot take a motion source; only usable as plain i2v, which is the nb-v1 route.

---

## 2. What the repo already measured about each step

**Step 1 works, and the reference frame is not the problem.**

- Nano Banana web edit of the O-24 abstract frame: plate gate **8/8 dominoes**, max residual
  27 px = 0.7 widths, staging physically realisable (nb-v1, 08-31).
- Arm C plate edits: **222/223** topology cells (O-39, 08-23).
- "Motion quality came free with a photographic conditioning frame" — VIPE's realism-bias
  result reproduced here (nb-v1).

**Step 2 has failed every time, and it has failed the same way every time.**

| run | inputs | result | failure signature |
|---|---|---|---|
| VACE-Fun-A14B smoke (08-25) | ref = Arm C first frame, control = Arm C composite, task-narrating prompt | **0/4** structure gate | every clip below the `bg_erase` control (a third of the scene blurred to mush); G-12 background drifts **1017×** the reference |
| Arm D, VACE-1.3B refine of C (08-23) | control = C | topology **223/223** but **no-go** | softer, greener, less photographic; vehicle appearance changed |
| masked VACE halo (08-27) | control = accepted proxy, halo-only mask | **0/2** on human review | generated outline round the objects; ghost beside the ball; halo leaks through H.264 chroma into the protected core |
| guided LTX-2.5, frames pinned every 8 (09-02) | control = natural-v9 render | **1/5** answers survived | O-17 colour 185, O-18 structure 0.11, G-12 structure 0.08 |
| Omni Flash edit (09-04) | uploaded natural-v9 render + generation-style caption, **no reference** | **0/5** | re-synthesised the scene: refraction ray deleted (O-18), maze redrawn + zoomed (O-39), cell states rewritten (G-12), reframed to a close-up when the caption said "close product shot" (O-15) |
| nb-v1 i2v (08-31) | NB plate only, no motion source | **2/2** wrong outcome | over-cascade; motion free, physics wrong |
| DAR (09-01) | NB plate + 33-ch state control, custom adapter | model ignored the control | 12 clips / 100 steps: copied the first frame and flickered |

The through-line: **appearance freedom bleeds into geometry and state.** Whenever a
generative step may change materials, it also moves walls, deletes rays, rewrites cell
states, adds objects. And when structure is clamped hard enough to stop that (Arm D), the
realism that motivated the step is lost. This is not a VACE property, an LTX property, or
an Omni property; it has shown up on all three and on a trained adapter.

Two things every failed run shares, and neither is the model:

1. **The prompts were generation prompts.** The VACE prompts narrate the task ("collects
   the three markers in scheduled order, stops on the red pad"); my Omni captions describe
   a scene from scratch ("close product shot… shallow depth of field"). Both tell an editor
   to *make* something rather than *change* something, and the O-15 reframe was the model
   doing exactly what it was told.
2. **The reference and the edit target were never the same geometry.** The VACE reference
   was the Arm C *first frame* and the control the Arm C *composite*, which differ in the
   moving object's construction; the Omni run had no reference at all. An editor cannot
   lock structure to a frame that does not match its source video.

---

## 3. Criticism of the proposal, and the changes

**C1. The edit target must be the Blender natural render, not the abstract clip.**
The owner offers either. They are not interchangeable. Abstract → natural is the largest
possible edit — new domain, new materials, new lighting, and the model must *invent* the
staging. CG-natural → photo-natural is a small edit — same objects, same layout, same
colours, only materials and light change. OmniEdit-Bench's preservation dimension falls with
edit magnitude, and our own table above shows it. **The abstract clip's job is upstream:**
it is what the Blender render is reconstructed from, with the answer verified in-manifest.
Use the abstract clip as the edit target only where no render exists (Lane B below).

**C2. The stage-1 source frame should be the render's first frame, not the abstract one.**
Same reason, applied to the reference. Editing the abstract frame asks the image editor to
decide the staging again (which variant, how many objects, where) — a decision the Blender
variant already made and verified. Editing the render's first frame asks only for materials
and light, and — decisively — leaves reference and edit target **pixel-aligned**, which is
what a reference-guided editor needs to lock geometry. The abstract-frame lane stays for
families without a renderer; it is the generalisation path, not the proving path.

**C3. Prompts get a fixed grammar; task narration and camera words are banned.**
Every prompt is four clauses, in order: *change* (materials and light only) → *keep*
(camera, framing, layout, object count and positions, "exactly as they are") → *protect*
(the answer-bearing marks named explicitly: "the thin bright ray keeps its entry point,
angle, bend and exit") → *add nothing*. No shot type, lens, depth of field, "photograph
of". The owner's ask for "accurate and strict" prompts is this grammar, enforced by a test
the way `test_appearance_captions_never_state_the_task` already enforces the LTX captions.

**C4. Non-physical answer marks are composited, never asked of the editor.**
O-18's refraction ray and O-17's mixed patch are overlays a real scene would not contain,
and the Omni run deleted the ray outright. The 09-01 "deterministic task layer over an
appearance-only plate" entry already points this way: restyle the *scene* generatively,
then composite the analytic answer layer from the Blender pass on top, before encoding.
This converts the hardest part of "preserve" into "overlay". O-17 is additionally kept as a
**known-negative control** — its label is non-physical, a realistic editor *should* break
it, and a gate that passes O-17 is a broken gate.

**C5. Three editors, not one, on identical inputs.**
The benchmark spread is 3× on reference fidelity and Omni is unmeasured. Omni, Kling O3
and Luma Modify all take the same three inputs, so the comparison costs only keys.

**C6. Gates first, eyeballs never.** The masked-VACE "accept" was overturned by human
review; the eyeballed G-12 smear did not survive the gate. Every clip is judged by the
calibrated instruments already in the repo, and the *accept rate* is the result.

---

## 4. The plan

### Stage 0 — inputs, no spend

Lane A families, with natural-v9 renders and manifests: **G-12, O-15, O-17 (negative
control), O-18, O-39**, plus **O-24** where its Arm C plate and physical-transfer render
exist. Per item we hold: render first frame, render clip (5.0 s, 16 fps, 1024²), manifest
`key_points_pixels`, and the analytic answer layer.

### Stage 1 — plates with Nano Banana Pro

- `gemini-3-pro-image`, 2K, input = **render first frame**, prompt = C3 grammar.
- Best-of-4 per item. Gate with the existing plate instruments (`gate_ccnf` layout-box
  detection; the O-39 cell-topology gate; O-24 domino gate), then rank survivors by
  `gate_scene_reality` place_rate.
- Also produce the Lane-B plate (abstract first frame → natural) for the same items, so the
  two references can be compared downstream at zero extra video cost.
- Cost: 6 items × 4 × 2 lanes × $0.134 ≈ **$6.50**.

### Stage 2 — reference-guided v2v, three arms, identical inputs

Inputs per clip: edit target = render clip (padded 16:9 where the model requires it,
cropped back after); reference = the accepted Stage-1 plate; prompt = C3 grammar; output
requested at **1080p** so the square content is not downsampled to 720².

| arm | model | control surface | key | cost / clip |
|---|---|---|---|---|
| **O** | `gemini-omni-1.1-flash` | video + `<IMAGE_REF_0>` + text; no dial | have | ~$0.55 |
| **K** | Kling O3 V2V + reference | video + `@Image1` + text; top of the reference track | need | TBD |
| **L** | Luma Modify (`ray-2`) | video + `first_frame` + **adhere_1 → flex_2 sweep** | need | $1.75 |
| I | LTX-2.5 + IC-LoRA depth (owner's lane) | exact Blender depth pass | on-cluster | 0 |

Three seeds (or three modes for L) per item. Omni's reference-image path is a small
addition to `google_client.restyle_video`; Luma is built and waiting on a key; Kling is a
new thin client.

### Stage 3 — gate every clip identically

1. `check_guided_answer.py` — final-frame answer at the manifest's key points.
2. `gate_structure.py` — background frozen outside the motion tube, identity held;
   compared at the smaller native resolution.
3. `gate_trajectory.py` PAIRED — CoTracker on reference vs candidate.
4. For O-18/O-17-class items, the answer layer is composited **before** encoding and the
   gate runs on the composited clip (C4).

Arm score = items with ≥1 accepted clip / items. Per-gate reporting so a failure says
*which* property broke.

### Stage 4 — decision rule, written before the numbers

- **≥ 4/5 on any arm:** that arm mints the Lane-A set; move to the 22-family themeable
  scope with the same gates, and start Lane B on the same arm.
- **2–3/5:** the winning arm's rejects are the input to a mask-and-composite repair
  (accepted regions kept, rejected regions replaced from the render), not to more seeds.
- **≤ 1/5 on every arm:** reference-guided editing at the frontier cannot hold VBVR
  answers, on the same evidence as VACE, LTX and Omni-without-reference. The route becomes
  scene-only generative restyle + deterministic answer layer for *all* families, and the
  benchmark ships on that.

Budget for the whole decision: Stage 1 ≈ $6.50, Arm O ≈ $9, Arm L ≈ $26, Arm K to be
priced. **Under $60**, one afternoon of API time, no cluster GPU.

---

## 5. What is needed from the owner

1. **Approval of C1/C2** — render (not abstract) as edit target and stage-1 source, with
   the abstract lane kept for un-rendered families. This is the one change that alters
   what the pipeline *is*.
2. **A Luma key** (`LUMA_API_KEY`) and a **Kling key**, or a decision to run Arm O alone
   first (~$15 total, today, with the key already in hand).
3. Confirmation that O-17 is carried as a negative control rather than dropped.

---

## Sources

[I2VEdit](https://huggingface.co/papers/2405.16537) · [LoRA-Edit](https://arxiv.org/abs/2506.10082) ·
[FlowV2V](https://arxiv.org/html/2506.07713) · [Kiwi-Edit](https://arxiv.org/abs/2603.02175) ·
[OmniEdit-Bench](https://arxiv.org/abs/2608.05049) · [IVEBench](https://arxiv.org/abs/2510.11647) ·
[Geometry-Instructed Video Editing](https://arxiv.org/abs/2606.24225) ·
[Gemini Omni Flash guide](https://ai.google.dev/gemini-api/docs/omni) ·
[Nano Banana Pro](https://ai.google.dev/gemini-api/docs/image-generation) ·
[Veo 3.1](https://ai.google.dev/gemini-api/docs/veo) ·
[Kling O3 V2V reference](https://fal.ai/models/fal-ai/kling-video/o3/pro/video-to-video/reference) ·
[Luma Modify Video](https://docs.lumalabs.ai/docs/modify-video).
