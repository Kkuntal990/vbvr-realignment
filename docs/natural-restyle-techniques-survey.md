# Natural-restyle techniques survey — routes beyond the Cycles/composite pipeline

**Date:** 2026-08-23. **Trigger:** the Blender agent layer + plate/sprite composite still
reads as synthetic motion on a photoreal plate ("not up to the mark"); owner asked for a
sweep of video-to-video models, image editing/rendering, and any other published technique
that can produce a natural-themed eval set **while preserving the answer**.

**Companion docs:** `docs/vipe-quality-survey.md` (how VIPE works; why the pure Cycles route
is ablation-closed), `docs/natural-domain-transfer-plan.md` (Component 3 plan). This survey
supersedes the R1–R4 route table in the VIPE survey where they conflict.

---

## 0. Where realism is actually load-bearing

Before ranking techniques, be precise about which pixels must look natural:

1. **The first frame** — the only image WAN ever conditions on at eval time. This is where
   VIPE spends 100% of its effort, and where ours is already strongest (edited plate).
2. **The GT video** — needed to (a) define the answer's final state, (b) validate the
   natural-domain EvalKit detection layer (GT fed back must score at the ~0.92 ceiling),
   and (c) make the paired abstract↔natural claim credible. It must be **correct and
   detectable**, and natural *enough* that the detection layer tuned on it transfers to
   WAN's actual outputs. It does not need to be cinematic.
3. **WAN's own generations** are what get scored — their realism is WAN's problem, not the
   benchmark's.

So the standing question for every technique below is not "does it look real?" but "does it
keep (2) true while improving how natural the clip reads?"

Our three constraints that no off-the-shelf paper shares:

- **Item-matched GT** — final state, trajectory and count must match the abstract twin.
- **Answer preservation is checkable, so it must be checked** — pixel-level for colours
  (86/100 EvalKit evaluators hardcode colour), trajectory-level for paths (CoTracker3),
  segmentation-level for object state (SAM2).
- **O-17's mixed colour is non-physical** (measured: 4/5 samples have R=0). Any model
  told to be "realistic" will physically correct it and silently destroy the label. The
  mixed patch is **copied, never generated** — in every class below.

---

## 1. Class 1 — Deterministic propagation (motion copied, appearance edited)

The motion pixels come verbatim from the abstract clip's kinematics; only appearance is
edited. Answer preservation is **by construction**. Our plate+sprite composite is a
hand-built two-layer special case of this class.

| Technique | What it is | Fit |
|---|---|---|
| **Layered Neural Atlases / Text2LIVE / StableVideo** (arXiv 2109.11418, 2204.02491, 2308.09592) | Decompose video into per-layer canonical atlases + UV mapping; edit the atlas with any image editor; recomposition propagates the edit exactly | Our clips are the *degenerate best case*: static ortho camera + rigid translation ⇒ atlas fitting is unnecessary — the decomposition is exact and already in hand |
| **CoDeF** (arXiv 2308.07926) | Canonical content field + temporal deformation field; "lift" image edits through the deformation | Same story: our deformation field is known analytically. CoDeF earns its keep only when we *don't* know the motion — e.g. natural GT recorded from a real camera later |
| **EbSynth** (github.com/jamriska/ebsynth) | Patch-based keyframe stylization propagation | Useful only if a *stylized keyframe* diverges from the source structure; our edit is already per-layer, so it adds nothing over the composite |
| **ProPainter** (arXiv 2309.03897) | Flow-guided video inpainting | Drop-in replacement for the hand-built corridor-donor healing if healing ever has to happen on *video* rather than one plate |

**Why this class alone fell short (the user's verdict, diagnosed):** copied motion copies
the *lifelessness* — a translating cutout has no wheel rotation, no chassis bounce, no
dust, no ground-contact deformation. The shadow and ruts (done) address the ground; the
vehicle itself still moves like a token.

**Remaining headroom inside Class 1, cheapest first:**

- **Wheel rotation is exact under the ortho straight-down camera** — in-plane rotation of
  a wheel sub-sprite, driven by distance travelled. Zero answer risk.
- **Edit the agent sprite itself through the image editor** (Nano Banana / FLUX.1 Kontext
  arXiv 2506.15742 / Qwen-Image-Edit) with best-of-5 + an identity gate, exactly as the
  plate was edited. Kontext's headline property — object consistency across iterative
  edits — is what a 30 px sprite needs.
- **A low-strength video-restoration pass over the finished composite** (SeedVR2,
  arXiv 2506.05301 — one-step diffusion restoration) as a "de-CGI unifier": it re-textures
  seams and unifies grain. **Gate:** paired pixel deltas on answer-bearing regions
  (colour patches, lamp states, marker cells) must stay inside EvalKit detection
  tolerance; O-17's patch excluded from the pass entirely.

---

## 2. Class 2 — Generative reanimation under motion constraints (soft preservation + hard gate)

A video model re-renders the clip; the abstract clip's motion enters as a *constraint*,
not as pixels. Naturalness ceiling is much higher (the model adds micro-motion, contact,
secondary animation); answer preservation drops from "by construction" to "verified per
clip" — acceptance sampling with hard gates, VIPE's m=5 pattern but with geometric gates
instead of a VLM soft filter.

| Technique | Mechanism | Notes for us |
|---|---|---|
| **AnyV2V** (arXiv 2403.14468, TMLR) | Training-free: edit the first frame with any image editor, then an I2V model regenerates the video with temporal feature injection from the *source* video | **We already possess both inputs** — the edited plate IS the first frame, the abstract clip IS the source. The closest published match to our exact situation |
| **I2VEdit** (arXiv 2405.16537, SIGGRAPH Asia) | Same goal; coarse motion extraction + fine attention matching for appearance | Stronger appearance control than AnyV2V; heavier (per-video fitting) |
| **Go-with-the-Flow** (arXiv 2501.08331, CVPR) | Fine-tune a video model on optical-flow-**warped noise**; at inference, warp noise with the abstract clip's flow field to transfer its motion | Architecture-agnostic (a data trick, not a surgery); community fine-tunes exist for several backbones. Our flow fields are *analytic*, not estimated — cleaner than the paper's own inputs |
| **VACE / Wan-VACE** (arXiv 2503.07598) | Unified reference + editing + masked repaint on a DiT; Wan-native, open weights (1.3B / 14B) | The R3 of the previous survey. Sits inside our existing Wan/DiffSynth stack; conditioning on the abstract clip's depth+flow with the photoreal plate as reference image. 14B fits the A6000 lane for inference |
| **Señorita-2M-class instruction editors** (arXiv 2502.06734) | 2M expert-built editing pairs; end-to-end instruction-driven editor trained on them | The open-source approximation of Aleph; less controllable than VACE for structure |

**The mandatory gate stack for anything in this class:**

1. CoTracker3 trajectory check on the agent/object against the analytic path (per-frame px tolerance).
2. SAM2 segmentation of answer-bearing state (lamps lit, cells visited, objects collected) on the final frame + keyframes.
3. GT-at-ceiling: the accepted clip fed back through the natural EvalKit layer must score ≥ the abstract GT's ~0.92 ceiling-equivalent.
4. O-17: mixed patch composited back verbatim post-generation.
5. Best-of-N (N≈5) with rejection; a family whose acceptance rate is ~0 is evidence the class is wrong for it, not a licence to loosen the gate.

### 2.1 Verification spec — how the gates actually measure (2026-08-23)

Design principle: **conditioning is never trusted** — it exists only to make the acceptance
rate non-zero; every constraint that matters is measured on the output against the analytic
reference. We hold, per clip and per frame: agent world position (→ pixels via the
**calibrated per-family ortho projection**, ortho_scale 11.2–11.4 — never the naive
WORLD_SIZE mapping), the event schedule, object dimensions under a locked ortho camera
(no perspective ⇒ any size change is generator error), and the final state.

| Constraint | Instrument | Check | Starting tolerance |
|---|---|---|---|
| Trajectory | CoTracker3, queries seeded on the agent in frame 0 (position known — we placed it) | per-frame centroid vs analytic path, then quantize to cells: **cell sequence exact** | ≤ 15 px (cell_px/4 at 61 px); cells exact |
| Track validity | bidirectional tracking (fwd from 0, bwd from N−1) | tracks must agree or the trajectory number is meaningless | ≤ 5 px |
| Camera lock | CoTracker3 on static background points | scene points must not move (drift corrupts the projection) | ≤ 2 px, else reject / homography-correct |
| Dimensions | SAM2 agent mask, box-prompted from the analytic position | mask area + bbox vs frame 0 | ±15% area |
| Count / permanence | SAM2 on answer-bearing classes | nothing spawned/deleted; collected object vanishes at its scheduled frame, not before | exact |
| Scene structure | edge-map IoU / SSIM vs the plate, travel tube masked out | catches maze-repaint (the DiffusionRenderer failure mode = answer change) | SSIM ≥ 0.95 outside tube |
| Timing | DTW tracked-vs-analytic trajectory | right path at wrong speed is wrong GT | warp ≤ 2 frames |
| Final state | natural EvalKit + direct compare | quantized final cell == metadata; GT-at-ceiling | ceiling-equivalent |
| O-17 colour | none — enforced, not measured | patch composited back verbatim | byte-exact |

Two design moves that raise acceptance rather than loosen gates:

- **Masked repaint shrinks the audited surface.** VACE masked-v2v: freeze everything to the
  plate except the agent's travel tube + margin. Most of the frame returns to Class-1
  certainty by construction; the gates police only the tube. Class 1 and 2 are not
  either/or — repaint-in-a-tube is the hybrid with the smallest damageable surface.
- **Condition on the analytic signal, not the abstract pixels.** Render exact depth /
  segmentation / flow condition videos from the Blender scene (EEVEE-cheap — they are
  inputs, not outputs). Cleaner constraints in ⇒ higher acceptance out.

**Instrument calibration is mandatory before any generated clip is judged** (standing
project lesson): a positive control (abstract GT + our deterministic composite must pass
~100% — if CoTracker3 can't track our own composite, the tolerance is wrong, not the clip)
and negative controls per corruption class (agent shifted one cell, lamp toggled, 10%
resample, wall repainted — each must be caught). Tolerances above are starting values,
frozen by the control runs. Acceptance is best-of-5 with **per-gate reporting**, so
failures are diagnosable: trajectory failures ⇒ weak conditioning; structure failures ⇒
wrong class for the family.

**Family fit:** O-15 / O-18 (the moving object IS the answer; Class 1 cannot make a
bouncing ball or a refraction ray natural) live here or nowhere. O-39 / G-12 can use this
class as an upgrade over Class 1 if P1 (below) passes its gate.

---

## 3. Class 3 — Photorealism enhancement of the render (G-buffer conditioned)

Keep Cycles' exact geometry; a network crosses the photorealism line.

- **Enhancing Photorealism Enhancement** (Richter et al., arXiv 2105.04619, TPAMI): convnet
  conditioned on G-buffers, adversarial against a real-image dataset, patch-sampling fix
  for layout mismatch, "substantial gains in stability". The canonical GTA→real result.
  **Cost:** training a model per target domain against a *real* dataset we'd have to
  assemble (corn fields, billiard halls…). Months, not days.
- **DiffusionRenderer forward pass from exact Blender G-buffers** — Phase 1b of the
  earlier plan. The measured NO-GO was the *inverse* route (G-buffers guessed from
  pixels); the forward route from exact buffers is untested but the prior worsened.

**Verdict:** this class fights for the same territory as Class 2 with strictly worse
economics (per-domain training vs per-clip inference). Keep 1b as a someday-probe; do not
start EPE.

---

## 4. Class 4 — Commercial v2v (closed weights)

- **Runway Aleph** (runway.com/research/introducing-runway-aleph): in-context video model —
  add/remove/transform objects, restyle, relight; "available for all paid users".
- **Luma Modify Video** (lumalabs.ai, Dream Machine/Ray2): explicit restyle-preserving-motion
  product with **adhere / flex / reimagine** strength presets; first-frame image guidance
  (we have that). Caps: 10 s, 720p 16:9 — our clips are 6 s 1024² square ⇒ letterbox+crop
  round-trip.
- Kling restyle / Pika: same category, less documented control.

**Role: a ceiling probe, not a pipeline.** 5 clips through Aleph and Luma-adhere answers
"how good does the best v2v on Earth get on our footage?" for a few dollars, before any
open-source integration effort. **Not shippable as the benchmark's production path:** no
seed control (reproducibility), redistribution ToS unresolved, and no mechanism to hold
answer-bearing colour.

---

## 5. Ranked ladder (supersedes R1–R4 of the VIPE survey)

| # | Action | Cost | Gate |
|---|---|---|---|
| **P0** | Class-1 headroom: wheel-rotation sub-sprite (exact), image-editor pass on the agent sprite (Kontext/Nano Banana, best-of-5 + identity gate), low-strength SeedVR2 unifier over the composite | hours, 1 GPU (A6000 lane) | paired pixel deltas on answer regions; O-17 patch excluded |
| **P1** | AnyV2V-pattern probe on O-39/00: edited plate as first frame + abstract clip as motion source into a Wan I2V backbone (training-free feature injection; fall back to Go-with-the-Flow warped noise if injection is weak on Wan) | ~1 day, 1 GPU | full Class-2 gate stack |
| **P2** | VACE-Wan-14B with analytic depth+flow conditioning + plate reference — the O-15/O-18 route; also the O-39 route if P1's acceptance rate is poor | days | full Class-2 gate stack |
| **P3** | Commercial ceiling probe: 5 clips × (Aleph, Luma-adhere) | ~$ + an afternoon | scored with the same gates, reported as a ceiling measurement only |
| — | **Do not start:** EPE training (per-domain real dataset, months), DiffusionRenderer inverse (measured NO-GO), further Cycles realism tuning (ablation-closed), atlas/CoDeF fitting on clips whose motion we already know analytically | | |

**Decision rule:** P0 is unconditional (it improves the current deliverable regardless of
what wins). P1 vs P2 is an acceptance-rate contest on the same 5 samples with the same
gates; whichever passes more clips at equal naturalness becomes the production route for
static-grid families, and P2 alone contends for the dynamic ones.

## 6. Family mapping

| Families | Class | Why |
|---|---|---|
| O-39, G-12 (static grid, moving agent) | 1 now, 2 if P1/P2 gates pass | motion is rigid translation; Class 1 is exact but lifeless |
| O-15 (collision), O-18 (refraction) | 2 only | the moving object IS the answer; no deterministic route makes it natural |
| O-17 (colour mixing) | any, with the patch copied verbatim | the answer colour is non-physical; every generative/restoration model will "correct" it |

## 7. Sources

- AnyV2V — arxiv.org/abs/2403.14468 · I2VEdit — arxiv.org/abs/2405.16537
- Go-with-the-Flow — arxiv.org/abs/2501.08331 · VACE — arxiv.org/abs/2503.07598
- Señorita-2M — arxiv.org/abs/2502.06734 · CoDeF — arxiv.org/abs/2308.07926
- Layered Neural Atlases 2109.11418 · Text2LIVE 2204.02491 · StableVideo 2308.09592
- EPE (Richter) — arxiv.org/abs/2105.04619 · SeedVR2 — arxiv.org/abs/2506.05301
- FLUX.1 Kontext — arxiv.org/abs/2506.15742 · ProPainter — arxiv.org/abs/2309.03897
- Runway Aleph — runway.com/research/introducing-runway-aleph
- Luma Modify Video — lumalabs.ai/blog/news/introducing-modify-video
