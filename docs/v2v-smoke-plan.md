# Approach-3 (v2v) smoke-test plan — routes, harness, decision rules

**Date:** 2026-08-24. **Scope:** Component 3, generative reanimation of the natural
stagings (Class 2 of `docs/natural-restyle-techniques-survey.md`) plus the commercial
ceiling probe (Class 4). **Owner directive:** focus on approach 3; survey the latest
available models; design smoke tests.

**Coordination note:** the VACE-A14B smoke (Wan2.2-VACE-Fun-A14B on four item-matched
controls) is being built in a parallel session — `scripts/themes/prepare_vace_a14b_smoke.py`,
`run_vace_a14b_batch.py`, `k8s/natural-vace/job-a14b-smoke-*.yaml`,
inputs in `outputs/natural-vace-a14b-smoke/`. This plan does **not** duplicate it; it
covers the other Class-2 routes and the shared judging harness, and treats the VACE smoke
as one contestant inside the same contest.

---

## 1. The smoke item set (fixed across every route)

Every route is smoked on the **same items** so acceptance rates are comparable:

| Item | Family trait | Source inputs already in hand |
|---|---|---|
| O-39 / corn maze (Arm C item, 15×15, 88-cell route) | static grid, moving agent | Arm C plate + deterministic layer + abstract clip + analytic route |
| G-12 / solar_farm | static grid, moving agent + collectibles | Arm C composite + abstract clip + analytic route |
| O-15 / billiards_table | the moving object IS the answer | Arm C composite + abstract clip + analytic trajectory |
| O-17 / watercolour_paper | answer is a NON-PHYSICAL colour | Arm C composite + abstract clip; **mixed patch composited back verbatim, never generated** |
| O-18 / aquarium_tank | answer is a beam angle | Arm C composite + abstract clip + analytic ray |

Inputs every route can draw on (we hold more than any published method assumes):
the edited photographic plate (= first frame), the abstract clip (= motion source), the
Arm C composite (= appearance + motion reference), analytic per-frame positions, and
EEVEE-cheap exact depth / segmentation / flow / tracking condition videos renderable from
the Blender scene on demand.

## 2. The shared judging harness — build ONCE, judge every route with it

Standing project lesson: eyeball verdicts keep burning us; and per the survey, Class-2
work is invalid without the gate stack. The harness is therefore the first deliverable,
before any new generation:

1. **Trajectory (exists):** `scripts/themes/gate_trajectory.py` PAIRED mode — CoTracker
   tracks the same patch through reference and candidate; tracker weakness cancels
   common-mode. Endpoint tolerance 1/15 frame diagonal; visibility ≥ 0.35; a
   sat-on-scenery displacement check.
2. **Answer colour (exists):** `scripts/themes/gate_answer_colour.py` — hue-matched blob
   ratio vs the abstract reference; OCCLUDED / DISTRACTOR / SATURATED / UNMEASURABLE.
3. **Scene reality (exists, queued):** `scripts/themes/gate_scene_reality.py` — VLM
   place_rate with the abstract twin as a live control.
4. **Structure + identity (BUILT and CALIBRATED 2026-08-25):**
   `scripts/themes/gate_structure.py`, controls by `scripts/themes/make_corruptions.py`,
   13 tests. Four verdicts: `BACKGROUND_DRIFT` (a provably-frozen scene is moving),
   `BACKGROUND_MISMATCH` (SSIM < 0.95 outside the tube — maze repaint),
   `BACKGROUND_RECOLOUR` (structure held, colour changed — expected of a realify pass),
   `IDENTITY_DRIFT` (the moving object is re-imagined frame to frame; silhouette-masked,
   saturation-aware, bar 1.5× the reference's own floor).
   **Two rules this gate had to learn the hard way, and they bind every future gate:**
   (a) **compare at the smaller of the two native resolutions** — round-tripping the
   reference through 512 costs SSIM 0.747/0.873, so an upscaled candidate is condemned for
   resampling, not repainting; (b) **SSIM cannot see a constant colour offset** (a
   (+14,−10,+8) shift moved it 0.0002), so colour needs its own term or the Arm D
   "softer, greener" failure passes.
5. **State / permanence (to build, SAM2):** answer-bearing object masks on final frame +
   keyframes — nothing spawned or deleted; collected objects vanish at their scheduled
   frame; agent mask area within ±15% of frame 0.
6. **Timing (to build):** DTW of tracked vs analytic trajectory; warp ≤ 2 frames — the
   right path at the wrong speed is wrong GT.

**Calibration before any generated clip is judged (non-negotiable):**

- **Positive control:** the deterministic Arm C composite must pass all gates ~100%. If
  CoTracker cannot track our own composite, the tolerance is wrong, not the clip.
- **Negative controls, one per corruption class:** agent shifted one cell · a collectible
  removed · 10% temporal resample · wall/maze repaint · answer patch recoloured. Each
  must be CAUGHT by the gate built for it. Tolerances freeze after these runs.
- Per-gate reporting on every clip, so failures are diagnosable (trajectory failure ⇒
  weak conditioning; structure failure ⇒ wrong class for the family).

**Acceptance protocol per route:** best-of-5 seeds per item; a route's score is
(items passed all gates) / 5, plus gate-2 place_rate on the passing clips. A route with
~0 acceptance on a family is evidence the class is wrong for that family — never a
licence to loosen a gate.

## 3. Literature refresh (2026-08-25) — what changed since the 08-23 survey

Verified against primary sources (HF cards, GitHub, arXiv, DiffSynth docs):

- **No VACE-2 and no open-weight Wan2.5 exist.** Wan2.1-VACE-1.3B/14B (Apache-2.0,
  DiffSynth inference + LoRA/full training) and the unofficial Wan2.2-VACE-Fun-A14B
  (Alibaba PAI, Apache-2.0, DiffSynth-supported) are still the VACE frontier. PAI's same
  drop includes **Wan2.2-Fun-5B-Control** — a control-video model on the *same TI2V-5B
  backbone we already train* (VideoX-Fun/ComfyUI, not DiffSynth).
- **AnyV2V / I2VEdit are dormant** — still I2VGen-XL/SVD backbones, no DiT/Wan port
  anywhere. The survey's P1 as written is dead. Its 2026 successor is **Time-to-Move
  (TTM)** (ICLR 2026, arXiv 2511.08633): *training-free* dual-clock denoising on
  **Wan2.2-I2V-A14B** — first frame + a crude motion-conveying warped video + region
  mask; strong adherence inside the motion region, freedom outside. We can supply the
  "crude warped video" **exactly** (our deterministic composite IS one), a strictly
  cleaner input than the paper's cut-and-drag. Already in ComfyUI-WanVideoWrapper.
- **Editto (Ditto-1M)** (Oct 2025, CVPR'26 highlight): instruction video editor built
  **on Wan2.1-VACE-14B**, trained on 1M synthetic triplets, with a demonstrated
  **"turn it into the real domain"** instruction — the literal de-CGI operation. Primary
  framework is DiffSynth; an 11 GB quantized ComfyUI path (832×480×73, ~4 min/A6000)
  exists for cheap triage. License CC BY-NC-SA + academic-only code — fine for a research
  benchmark, must be flagged in the paper.
- **Lucy Edit** (Decart, Wan2.2-TI2V-5B backbone): instruction editor, but its model card
  admits colour changes are "mixed reliability" — its failure modes sit exactly on our
  scored attributes. Skip.
- **Wan2.2-Animate-2** (2026-08-07) now consumes a driving video directly (no skeleton),
  but is still character-scoped. Not our tool; watch for object generalization.
- **Trajectory-conditioned**: ATI (ByteDance, sparse point tracks on Wan2.1-I2V-14B,
  480p, ComfyUI-only) is a fallback for single-object families; **Diffusion-as-Shader**
  (SIGGRAPH 2025) takes Blender-rendered 3D tracking videos as a first-class input —
  the most literal match to our setup — but on CogVideoX-5B (lower realism ceiling,
  ~480p): a control-fidelity baseline, not the production route. **Go-with-the-Flow has
  no Wan fine-tune** — closed for us. Video-As-Prompt is explicitly semantic, not exact.
- **SeedVR2-3B/7B** (Apache-2.0, one-step): the de-CGI unifier candidate; authors warn
  it **oversharpens clean input** (our case) — low strength + gates mandatory.
  FlashVSR v1.1 is fidelity-upscaling only, less unifier headroom.

## 4. Ranked smoke ladder

Two distinct smoke classes, judged by the same harness:

**Class R — "realify the composite."** Input = the finished Arm C clip; motion is already
exact; the model only translates appearance (and may add micro-motion). Smallest
damageable surface; directly attacks Arm C's residual defect (CGI foreground on a
photographic plate).

**Class M — "reanimate under constraint."** The model owns the motion pixels under our
conditioning. Highest naturalness ceiling (true micro-motion, contact, secondary
animation); largest verification burden.

| # | Smoke | Class | Model | Cost | Status |
|---|---|---|---|---|---|
| S0 | **Gate harness + calibration** (§2) | — | CoTracker/SAM2/gates | ~1 day, 1×48 GB | prerequisite for judging every row below |
| S1 | **Editto de-CGI pass** over the 5 composites — instruction "turn it into the real domain" (+ variants), best-of-5; O-17 patch excluded and composited back verbatim | R | Editto (Wan2.1-VACE-14B base) | quantized triage on A6000, then full via DiffSynth | **this session** |
| S2 | **SeedVR2-3B low-strength unify** over the same 5 | R | SeedVR2-3B | hours, 1×48 GB | this session |
| S3 | **VACE-Fun-A14B** control-video + reference smoke | M | Wan2.2-VACE-Fun-A14B | done | generated by the parallel session; **gated 2026-08-25: 4/4 FAIL** (G-12 BACKGROUND_DRIFT 1017×, other three BACKGROUND_MISMATCH below their resolution floor and below the blurred-block control). Run was 512²/16 steps on a 3090 — off the model's operating point, so this condemns the outputs, not the route. |
| S4 | **TTM dual-clock** on Wan2.2-I2V-A14B: first frame = plate, warped video = our composite, mask = travel tube | M | Wan2.2-I2V-A14B (training-free) | ~1–2 days integration, 1×48 GB (offload) | after S1/S2 |
| S5 | **Wan2.1-VACE-14B masked repaint-in-a-tube** (freeze plate outside tube) | M | Wan2.1-VACE-14B | 1 day | conditional — only if S3 quality disappoints |
| S6 | **Commercial ceiling probe**, 5 clips × 2 services — **Runway Aleph 2.0 + Kling 3.0 Omni** (see §5) | — | closed | ~$10–25 + afternoon | after S0; measurement only |
| S7 | Diffusion-as-Shader control-fidelity baseline; ATI for O-15 | M | CogVideoX-5B / Wan2.1-I2V | optional | wave 2, only if S3/S4 both fail their gates |

**Why this order.** S1/S2 need zero motion construction — they consume the composite we
already trust, so they are the cheapest test of the central Class-2 question (*can a
generative pass add realism without moving answer pixels?*) and their per-gate failure
modes calibrate the harness on real generated video. S4 is the modern P1 and the
cheapest true reanimation route (no training, no new weights). S5 exists because the
agent-verified ecosystem favours Wan2.1-VACE-14B (official, Apache, biggest ecosystem,
DiffSynth-trainable — we could later LoRA it on our domain) over the unofficial Fun
build; but S3 is already running, so S5 waits for its verdict — one change per run.

**Decision rule** (unchanged from the survey, now with real contestants): per item,
acceptance = passed all gates, best-of-5. Class-R winner becomes the default finishing
pass for every family. Class-M routes are scored per family; a Class-M route only
replaces Class R where its gate-2 place_rate is higher **at equal acceptance**. O-15 and
O-18 are Class-M-or-nowhere for their moving object; G-12/O-39 accept Class R alone.
O-17's mixed patch is composited back verbatim in **every** row of this table.

## 5. Commercial ceiling probe — verified 2026-08-25

The hard filter is **square 1024² passthrough without letterboxing**, then API access:

- **Runway Aleph 2.0** — in-context v2v; preserves the input's native resolution (≤1080p),
  input 2–30 s ≤30 fps, first-party API (`POST /v1/video_to_video`); ~140 credits/5 s ⇒
  ≈$2–3 per 6 s clip at Pro rates. Seed control not found in docs — record request IDs.
- **Kling 3.0 Omni** — instruction v2v + reference mode; 3–15 s, 1:1 at 1080p (clean fit
  for 1024²); own dev portal was geo-blocked, but live via the Replicate mirror
  (`kwaivgi/kling-v3-omni-video`); ≈$0.50–2/clip (confirm with one $1 test call).
- **Excluded:** **Luma Modify Video** — its ToS forbids publishing "benchmarks or
  performance information about the Services", which is exactly what a ceiling probe
  produces; also duration is quantized to 5 s/9 s (a 6 s clip won't survive at length).
  **Sora 2** — v2v `edits` endpoint exists but 16:9/9:16 only. **Veo 3.1** — no
  arbitrary-clip v2v at all. **Higgsfield** — strongest structure-preservation claims but
  web-only, no API. **MiniMax H3** — no v2v endpoint.
- Optional third arm: Grok Imagine `edit-video` via fal.ai (real v2v, least-verified).
- **Before spending:** confirm Runway/Kling ToS in a browser (both terms pages were
  unreachable to automated fetch), and one paid test call per service to pin price and
  the letterbox behaviour empirically.

## 6. Cluster execution

**Weights inventory (PVC `/outputs/models/`, checked 2026-08-25):** Wan2.2-I2V-A14B
(118 G — **S4 needs zero staging**), Wan2.2-TI2V-5B, Wan2.1-VACE-1.3B, Wan2.1-T2V-1.3B.
To stage: Editto (QingyanBai/Ditto_models — S1), SeedVR2-3B (S2), Wan2.1-VACE-14B (S5,
only if triggered). VACE-Fun-A14B staging belongs to the parallel session.

- Inference smokes go on the **48 GB generic lane** (`nvidia.com/gpu` + product affinity
  In [NVIDIA-L40, NVIDIA-RTX-A6000, NVIDIA-A40]) — never compete with training A100s;
  A100 priority-0 as fallback for models that need 80 GB; H100 only with
  `priorityClassName: opportunistic`; **no tolerations ever**.
- Decode-heavy CPU phases (frame extraction, gate preprocessing) run on CPU-only jobs or
  cache to the PVC first — holding a GPU through a CPU phase is what triggered the
  account-level admission throttle.
- One change per run (owner rule). Each smoke job = one route × one item-set × one seed
  batch, teeing to the PVC with `set -e` + `set -o pipefail`.
