# Beyond natural themes: other rendering interventions for visual reasoning

**Date:** 2026-08-10 · **Status:** literature review, nothing run.
**Companions:** [`realistic-theming-literature.md`](realistic-theming-literature.md) ·
[`family-classification.md`](family-classification.md) ·
[`dataset-realignment-plan.md`](dataset-realignment-plan.md)

The theming discussion so far has assumed "theme = photorealism". That is one
point in a much larger design space, and **it is not the point with the best
evidence.** This surveys the alternatives.

## The headline finding

**The best-controlled rendering intervention in this literature is not realism —
it is spatial separation, and its effect is larger.** In "VLMs are blind"
(arXiv:2407.06581 v6), pushing shapes apart took Sonnet-3.5 from **0.66 → 1.00**
on overlapping circles and **0.78 → 1.00** on pentagons. Compare VRIQ's realism
gap of ~15pp measured between *non-matched* sets. The separation result is a
single parameter varied *within one procedural generator* — methodologically far
stronger than any abstract-vs-realistic comparison in the literature.

Two consequences reshape the plan:

1. **Layout hygiene is cheaper and safer than re-skinning.** Element spacing is a
   generator *parameter*, not a rendering rewrite. It leaves colours and shapes
   intact, so it does **not** break the 86-of-100 EvalKit evaluators that
   threshold on HSV colour. Theming breaks them; spacing does not.
2. **Inference-time visual prompting is free of metric risk.** Marks or crops
   applied to the first frame before the *VLM* sees it never enter WAN's training
   data, never change what WAN generates, and never reach the scorer.

## Ranked summary

| # | Intervention | Evidence | Works on open ~10–32B? | Metric risk | For us |
|---|---|---|---|---|---|
| **1** | **Spatial separation / decluttering** | **Strong** — controlled parameter sweep, dose-response curve | Untested on open models (frontier only) | **None** — no colour/shape change | ★★★ Best ratio |
| **2** | **In-image text labels** | **Moderate** — one controlled comparison, large effect | Untested | Low–medium | ★★ |
| **3** | **Trajectory / motion-trace overlay** | **Moderate-strong**, and it is a *training* intervention | Yes — 4B and 7B models | Medium–high | ★★★ Most relevant to WAN |
| **4** | **Visual CoT (sketchpad / whiteboard)** | Strong effect, frontier-only, **inference-time** | No evidence | **None** (never touches data) | ★★ For the planner |
| **5** | **Set-of-Mark / marks & masks** | Strong on GPT-4V, **fails on open models** | **No — actively harmful** | Medium | ✗ Not for our stack |
| **6** | **Coordinate / dot-matrix scaffold** | Weak — GPT-4V only, no numbers in abstract | Unknown | Low | ? Cheap to try |
| **7** | **Photorealistic theming** | **Contested** (see companion memo) | Effect absent in sub-10B | **High** — breaks EvalKit | ★ Pilot only |

---

## 1. Spatial separation and decluttering — the strongest result

**Source:** "Vision language models are blind", arXiv:2407.06581 (ACCV 2024), §5.
Critically, this is framed by the authors as a **hypothesis-adjudicating
control**, not a proposed method: *"To tease apart hypotheses (1) & (2) from (3),
we increasingly add more space between letters and shapes."*

| Task | Manipulation | Result |
|---|---|---|
| Overlapping circles | shapes pushed apart | Sonnet-3.5 **0.66 → 1.00** |
| Overlapping pentagons | shapes pushed apart | Sonnet-3.5 **0.78 → 1.00** |
| Circled letter | 0 → 3 inserted spaces | GPT-4o .74 → .87 · Sonnet-3 .72 → .92 · Sonnet-3.5 .88 → .95 |
| Subway maps | straight-move probability 0.33 → 0.9 | several models reach 0.95–0.99 |

The supporting **dose-response curve** (two circles, varying the boundary gap
`d`) is the cleanest measurement in any of these papers: GPT-4o scores .98 at
d = −0.25, collapses to **.18** at d = +0.05 (near-tangency), and recovers to .96
at d = +0.5. Accuracy tracks a geometric parameter monotonically, and every item
comes from one generator, so the "different items" objection cannot apply.

**The invariance results matter as much as the effect.** The same paper swept
resolution, colour, and font and found **no effect** from any of them. So what
helps is *where elements sit relative to each other*, not how they are painted —
which is an argument against skin-deep restyling in general.

**Transfer to us.** Direct and cheap. Several VBVR families plausibly sit in the
bad regime — overlapping-area (G-137), tangent-point (G-165), line intersections
(G-199), dot counting (G-143), hollow points (G-158), and dense 10×10 grids.
Increasing minimum element separation is a generator parameter change.

**Caveat, and it is a real one.** All measurements are frontier closed models.
There is no evidence for sub-10B open VLMs, and this is precisely where the
realism effect vanished in VRIQ. Also, **separation changes the task
distribution** — if VBVR-Bench keeps its original tight spacing, training on
decluttered clips is a distribution shift, not an improvement. It has the same
train/eval-mismatch structure as the reorg prompt experiment, which cost 0.0130
Overall on the stock bench.

## 2. In-image text labels

Same paper: grid-counting accuracy roughly **doubled (34.37 → 60.33)** when cells
contained text. The authors report this as *contamination of their own benchmark*
— evidence that models lean on text rather than counting — not as a
recommendation.

**That framing is the important part for us.** If labels help because the model
reads instead of perceiving, adding labels to VBVR would create a **shortcut**,
which is precisely what the de-leaking workstream is trying to remove. Labelling
grid coordinates on G-12…G-18 might raise scores while *reducing* the visual
reasoning demanded. Treat as a diagnostic, not an intervention.

## 3. Trajectory / motion-trace overlays — the one built for video

**TraceVLA** (arXiv:2412.10345) overlays a robot's recent state-action trajectory
as a visual trace on the observation frame. Two properties make it the most
relevant result in this document:

- **It is a training-data intervention, not a prompting trick.** The model is
  *fine-tuned* on the overlaid images — 150K trajectories — which is structurally
  identical to what we would do to WAN's training data.
- **It works on open models at our scale.** Built on OpenVLA (7B), with a 4B
  Phi-3-Vision variant that "rivals the 7B OpenVLA baseline".

Results: **+10% on SimplerEnv** (137 configurations) and **3.5× on real WidowX
robot tasks** versus OpenVLA.

A reported ablation — visual traces **+6.4%** versus text-only **+2.4%** — would
directly support "showing motion in pixels beats describing it in text", which is
our exact plan-conditioning question. ⚠ **I could not verify that ablation in the
paper's abstract; it comes from secondary sources. Verify against the full text
before citing it.** Related: **RT-Trajectory** conditions policies on coarse
trajectory sketches for generalization to novel scenarios.

**Transfer to us.** Speculative but well-motivated. VBVR is *about* motion, and
several of our worst families are motion-prediction tasks (bouncing, domino
chains, occlusion). Overlaying the trajectory into the training frames makes the
dynamics explicit in the modality the model is strongest in. This also connects
to comic/manga motion conventions — speed lines, motion trails, onion-skinning —
which are the human-facing version of the same idea, though I found no controlled
VLM evidence for those specifically.

**Risks.** (a) For *prediction* tasks, overlaying the future trajectory **is the
answer** — an L3 leak in pixels rather than text. Only past traces are safe. (b)
Trace colours would collide with EvalKit's HSV detectors. (c) It changes what WAN
generates: a model trained on traced video draws traces.

## 4. Visual chain-of-thought — inference-time, for the planner only

- **Visual Sketchpad** (arXiv:2406.09403): the model draws lines, boxes and marks
  as intermediate state. **+12.7% on math, +8.6% on vision tasks**; V\*Bench 80.3,
  BLINK spatial 83.9, visual correspondence 80.8. GPT-4o.
- **Whiteboard-of-Thought** (arXiv:2406.14562): the model writes Matplotlib/Turtle
  code to draw its reasoning, then re-reads the image. **GPT-4o with
  chain-of-thought scores 0%; whiteboard-of-thought reaches up to 92%** on the
  same tasks.

**These are inference-time and change no training data**, so they carry zero
metric risk — and they target exactly the failure our own diagnosis found, where
the VLM cannot conclude on grid pathfinding and rotation. The 0% → 92% figure is
on tasks selected as visual-reasoning-hard for text CoT, so treat it as an upper
bound rather than a typical gain. Both are demonstrated only on frontier models;
whether a 32B open VLM can drive its own sketchpad is untested.

## 5. Set-of-Mark — strong on GPT-4V, and it *fails on models like ours*

**Set-of-Mark** (arXiv:2310.11441) overlays alphanumerics, masks or boxes on
image regions partitioned by SAM/SEEM. Zero-shot GPT-4V + SoM beats the
fully-finetuned state of the art on RefCOCOg.

**But it does not transfer down.** Reported follow-up findings: SoM "is not
effective on LLaVA-based models, and generally decreases the performance" — for
LLaVA-1.5-13B the apparent overall gain came *only* from recognition (+3%), while
other categories dropped, including **−16.2% on REL**. The proposed reason is
that SoM demands OCR ability that open models lack. LLaVA-OneVision is cited as
the first open model with genuinely emergent SoM ability.

**Verdict for our stack: do not adopt.** We use open Qwen-VL models, which is the
class where this actively hurts. This is the same pattern as VRIQ's realism
effect, and it is becoming a theme worth naming: **most published visual-prompting
gains are frontier-model phenomena, and our model class is the one where they
evaporate.** Related and better-behaved for open models: **red-circle prompting**
(arXiv:2304.06712) — drawing a red circle steers CLIP's attention to a region, an
emergent capability, though the paper reports no clean numeric table in its
abstract and does not explain the mechanism.

## 6. Coordinate / dot-matrix scaffolding

**Scaffold prompting** (arXiv:2402.12058) overlays a dot matrix as visual anchors
with coordinates as textual references. The abstract claims superiority over
GPT-4V with textual CoT but **states no numbers**, and only GPT-4V is named.
**Weak evidence.** Cheap to try on grid families, where a coordinate overlay is
natural — but note the shortcut concern from §2 applies.

## 7. What is actually *in* the pretraining distribution — the mechanism behind theming

Choosing a theme is really choosing a target distribution, so it matters what
video pretraining corpora actually contain. This is the strongest mechanistic
support the theming hypothesis has, and it arrived late.

**A frontier lab explicitly filters out content that matches VBVR's description.**
Cosmos (arXiv:2501.03575) states its exclusion policy in plain language:

> "We refine our data by excluding specific video types that could lead to poor
> generation quality or unrealistic dynamics, such as **abstract visual patterns,
> video game footage, animated content**, etc."

"Abstract visual patterns" is a near-verbatim description of VBVR. Cosmos's
published composition puts synthetically-rendered content at **4%** of ~100M
clips, against nature dynamics 20%, hand/object manipulation 16%, spatial
navigation 16%, driving 11%, human motion 10%.

**Filter policies are inconsistent across labs, which is itself the finding:**

| Model | Policy toward synthetic / screen / animated content |
|---|---|
| **Cosmos** | Explicitly **excludes** abstract patterns, game footage, animation |
| **CogVideoX** (2408.06072) | Six classifiers on 20K hand-labelled videos, including **"Noisy Screenshots"** and **"Text Dominated"** filters |
| **HunyuanVideo** | **Explicitly retains animation** as a listed domain |
| **Movie Gen** (2410.13720) | Filters only "slideshow videos" |
| **Stable Video Diffusion** (2311.15127) | Filters **none** — cartoon/animation/game/screen/synthetic appear nowhere in its data section |
| **Wan** | Reported to run a synthetic-image classifier ⚠ **secondary sources only, PDF-unverified** |

**Two consequences.**

1. **Game aesthetics are not an unseen domain, so they are not the lever.**
   Gaming is ~5% of InternVid (arXiv:2307.06942, Figure 3) and bounded at ≤8.1%
   of HD-VILA-100M by its own 30K-hour-per-category cap. Present, but nowhere
   near dominant. For calibration on the upstream source, a random-sample study
   of YouTube (McGrady et al. 2023, *JQD:DM* 3; 10,016 videos, 1,000 hand-coded,
   98% coder agreement) found **19.52%** is entirely game footage and **only
   55.86% contains any camera-recorded video at all** — so roughly 44% of YouTube
   has no camera footage. Retrieval strategies then shift this further: InternVid
   selects by action verbs from ATUS/Kinetics/UCF101, biasing hard toward real
   human physical activity.
2. **Abstract flat-2D renders are plausibly not just rare but actively removed** —
   and the text/OCR-area filters used across SVD, Movie Gen, HunyuanVideo, Wan
   and CogVideoX would incidentally suppress exactly the label-and-HUD-heavy
   frames VBVR produces. **No paper reports by how much.**

**Why this matters.** Until now the WAN-side theming argument was "Wan pretrained
on natural video, so natural renders should sit closer to its prior" — an
argument from plausibility. This supplies a *mechanism*: the corpora were
deliberately filtered to exclude content of VBVR's kind, on the stated grounds
that it causes "poor generation quality or unrealistic dynamics". It still is not
a measurement that theming helps, but it is materially better than what we had.

> **The cheap decisive test, and it needs no training.** Encode VBVR clips
> through Wan's **frozen VAE** and measure reconstruction error, against natural
> video as a reference. This is already pattern **P1** (measurement-floor
> control) in [`dataset-realignment-plan.md`](dataset-realignment-plan.md) — the
> control PhyWorld ran before trusting any number. It acquires a second purpose
> here: the same filters that excluded this content from pretraining would have
> excluded it from whatever the VAE was tuned on, so **if the VAE cannot
> faithfully reconstruct abstract 2D renders, the representation is lossy before
> training even begins** — and that would be a far more fundamental problem than
> anything theming addresses, while also being the strongest possible argument
> for it. Inference-only, no cluster training required.

## 8. What I could not find evidence for

Honest nulls, so these are not silently treated as options:

- **Comic/manga motion conventions** (speed lines, ghosting) — no controlled VLM
  study found. The trajectory-overlay literature is the nearest rigorous proxy.
- **Isometric / 2.5D / shading for physical reasoning** — no controlled
  comparison found against flat 2D.
- **Game-engine aesthetics as a familiar domain** — VideoRLVR and Genie *use*
  game-like rendering but never test it against alternatives. §7 now bounds the
  domain at ~5–8% of pretraining, so it is neither unseen nor dominant.
- **Cartoon/anime style as the nearest pretraining sub-domain for flat 2D** —
  still untested, and §7 makes the picture *worse*, not better: Cosmos excludes
  animated content outright while HunyuanVideo retains it, so whether animation
  is a viable target is model-specific and unmeasured for Wan.
- **Diagrammatic/schematic conventions** — chart and diagram benchmarks exist
  (ChartQA, AI2D) but no analysis isolating *why* some diagram types are easier.

Counterweight already established: **PhyWorld §5.5** warns that "visual ambiguity
leads to significant inaccuracies in fine-grained physics modeling" — added
visual richness can destroy the pixel-level determinacy that makes abstract
renders unambiguous. Every style intervention that adds texture or shading
inherits this risk.

---

## Revised recommendation

The theming pilot in [`dataset-realignment-plan.md`](dataset-realignment-plan.md)
§7.3 should be **widened from "natural themes" to "rendering interventions"**,
because two non-realistic options now look better than realism on evidence,
cost, and metric risk:

| Priority | Intervention | Target families | Why it outranks realism |
|---|---|---|---|
| **0** | **VAE reconstruction check** (§7) | any | Inference-only, hours not days; tests whether abstract 2D even survives Wan's encoder. Decides how much of the problem theming could possibly fix |
| **1** | **Element separation sweep** | G-137, G-165, G-199, G-143, G-158, dense grids | Strongest controlled evidence; a parameter change, not a rewrite; **cannot break the HSV scorer** |
| **2** | **Past-trajectory overlay** | O-15, G-35, G-48 bouncing · O-23/O-24 dominoes · G-21/G-36 occlusion | Only intervention validated as *training data* on *open models at our scale* |
| **3** | **Visual CoT for the 32B planner** | G-12…G-18, O-8, O-44 | Inference-time, zero metric risk, targets our measured planner failures |
| **4** | Natural themes | Group A of the classification | Now has a **mechanism** (§7: pretraining corpora actively filter abstract patterns) but still no measurement. Keep the pilot |

**The unifying insight:** the interventions with the best evidence change
**where things are** or **what is made explicit**, not **what things look like**.
Realism is a change of appearance — the axis the "VLMs are blind" invariance
battery found *doesn't matter* (resolution, colour, font all null) — while
separation, which is a change of layout, produced the largest effect in the
literature.

⚠ **One caveat over everything here.** Nearly every measurement is on frontier
closed models. VRIQ's realism effect vanished in sub-10B open models, and SoM
*inverts* on them. Before adopting any of these, the cheap check is the same:
does it hold for our 32B Qwen-VL? That is an inference-only probe on existing
clips, and it costs no training.

## References

- Vision language models are blind — arXiv:2407.06581 (ACCV 2024). §5 separation control; invariance battery; in-image text
- TraceVLA: Visual Trace Prompting — arXiv:2412.10345
- RT-Trajectory: trajectory-sketch-conditioned policies
- Visual Sketchpad — arXiv:2406.09403
- Whiteboard-of-Thought — arXiv:2406.14562
- Set-of-Mark Prompting — arXiv:2310.11441
- What does CLIP know about a red circle? — arXiv:2304.06712 (ICCV 2023)
- Scaffold prompting (coordinate dot matrix) — arXiv:2402.12058
- ViP-LLaVA (arbitrary visual prompts, open models) — CVPR 2024
- How Far is Video Generation from World Model (PhyWorld) — arXiv:2411.02385, §5.5
- Cosmos World Foundation Model Platform — arXiv:2501.03575 (exclusion policy; 4% synthetic)
- InternVid — arXiv:2307.06942 (Figure 3 category shares; Gaming 5%)
- CogVideoX — arXiv:2408.06072 ("Noisy Screenshots" / "Text Dominated" filters)
- Movie Gen — arXiv:2410.13720 · Stable Video Diffusion — arXiv:2311.15127
- McGrady, Zheng, Curran, Baumgartner & Zuckerman (2023), *Journal of Quantitative Description: Digital Media* 3 — random-sample YouTube composition
