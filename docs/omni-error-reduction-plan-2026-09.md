# Fewer errors from the Omni recipe: what to pass, how to select — survey and plan, 2026-09-08

**Status:** plan, written before any spend. **Scope:** the Nano Banana Pro → Omni Flash
recipe on `natural-alt-ff` (`o17_themes.py`, `o15_theme.py`, `google_client.py`). The
question is how much and what kind of information to hand the two Google models, and how
to generate several candidates and pick the right one automatically, so that clips stop
needing per-video prompt repair.

## 0. What our own clips show today (measured, no new spend)

Four Omni clips exist from the V3 recipe (`/tmp/omni_steps/`). Measured this morning:

| clip | end state vs target | background (border strips, phase corr.) | motion vs guide |
|---|---|---|---|
| O-17 glass_filters | 316 px vs 316 | < 1 px shift | discs follow the guide |
| O-17 sunglass_lenses | 315 vs 316 | < 1 px | follow |
| O-17 clay_discs | 321 vs 316 | < 1 px | follow |
| O-15 dek_hockey | **29 px — PASSES the end-state gate** | < 1 px | **frame 0 ball is 452 px from `<IMAGE_REF_0>`; 35 direction flips vs the guide's 4; position error 210–786 px for 75 % of the clip** |

Two conclusions the plan is built on:

1. **The O-17 recipe is not the problem; O-15 is a different failure class.** Two discs
   gliding together is one event; six rebounds are a trajectory, and Omni did not follow
   it even though the first plate, ground plate and final plate all agreed with the guide
   to within 2 px. It did not even start on the first plate.
2. **The end-state reading (`end_state()`) is blind to that failure**, exactly as
   `check_guided_answer` was blind to G-12's un-collected markers on 2026-09-04. The
   per-frame object gate that would have rejected it (`gate_objects.py`, calibrated on
   the composites) is not wired into either theme runner. **This is the first fix and it
   costs nothing.**

Not a finding: the panel-edge "drift" visible on the glass_filters contact sheet was a
sampling artefact; border-strip phase correlation reads < 1 px across all four clips.

## 1. What the literature and Google's docs say

### 1a. How much to tell the video model

- **Google, verbatim** (Omni docs): "Simple prompts work best for video editing. Overly
  descriptive prompts can lead to unintended changes." Close with "Keep everything else
  the same." Timed clauses are documented in integer seconds only (`[0-3s] …`,
  "After 3 seconds …"); our fractional `[0.2-4.8s]` form is undocumented.
- **Omni has explicit frame roles we are not using.** `<FIRST_FRAME>` and `<LAST_FRAME>`
  tags with a `[# Sources <FIRST_FRAME>@Image1 <LAST_FRAME>@Image2]` declaration, and a
  `generation_config.video_config.task` field (`edit`, `image_to_video`, …). Our client
  sends generic `<IMAGE_REF_0>`/`<IMAGE_REF_1>` and no task — the model is told the plate
  is *a* reference, not *the* first frame. The O-15 clip ignoring frame 0 is consistent
  with that.
- **More keyframes do not help Omni; they hurt.** KeyFrame-Compass (arXiv 2607.14202)
  benchmarks Gemini-Omni-Flash at 3/6/9/12 keyframes: hit-rate 0.62, keyframe similarity
  0.37, and the note that it "re-stages each shot instead of continuing" — semantic, not
  pixel, grounding. Instruction adherence falls with keyframe density across all nine
  models (0.85 → 0.82 → 0.76). The six-plate O-15 keyframe mode in the untracked
  `o15_theme.py` is predicted to be *worse*, not better; run it only as the control arm.
- **Negative instructions fail about one time in three** on open T2V models (NEGATE,
  arXiv 2603.06533: 36–38 % violation). Unmeasured on Gemini, but the prior is against
  "must never appear" clauses doing work; positive framing ("the surface is plain there")
  is Google's own advice.
- **Omni's reference-to-video is not evaluated by OmniEdit-Bench**, so we have no
  external number for how well it honours a reference. The best editor on that bench's
  reference track scores 49.9/100. Expect misses; design for selection, not for a
  perfect single draw.

### 1b. How much to tell the image model

- **VIPE (arXiv 2607.25537)** uses one compound VPCT-style instruction (fixed camera →
  one `Replace X with Y of exactly the same size/position` clause per element → "Do not
  add anything else"), **m = 5 candidates**, and a **listwise Gemini filter** that sees all
  five and picks the one that best preserves "spatial layout, element count, element
  correspondence". It never rejects all five, and reports no editor error rate.
- **Sequential single-element passes are measured to be worse than one compound edit.**
  Complex-Edit (arXiv 2504.13143): step-by-step "yields a steady decline" in following,
  identity and quality, even for proprietary editors. EdiVal-Agent (arXiv 2509.13399):
  Nano Banana 2 drops 83 → 58 from turn 1 to turn 3. CoVEBench (video, arXiv 2606.08415):
  joint 30.6 vs sequential 23.7. Our O-17 first plate is a two-pass chain (VIPE
  substitution → "change only the discs into lit pools"); it worked, but the evidence says
  a single compound prompt with N candidates should do at least as well.
- **Detectors beat VLM judges on counts.** EdiVal-Agent: 75 % human agreement VLM-only,
  81 % with Grounding-DINO counting. Our exact-count blob gate (added after Nano Banana
  drew a third lens) is the right instrument; the VLM is for the tie-break.
- Best-of-N on image editing pays out by N ≈ 5–8 (EditScore, arXiv 2509.23909); pairwise
  or listwise judging agrees with humans better than pointwise scores (GEditBench v2,
  arXiv 2603.28547). Nano Banana Pro costs $0.134 per 1K/2K image, so N = 5 is $0.67 per
  plate.

### 1c. Selecting among video candidates

- **The verifier decides everything.** GEOPHYS (arXiv 2606.20707), best-of-16 on
  Physics-IQ: a Qwen2.5-VL yes/no judge adds +1–2 points (near random); non-language
  verifiers built on motion add +14–15; the oracle is ~2× the baseline. Proprio
  (arXiv 2605.28230) and TRAVL (arXiv 2510.07550) say the same: VLM physics judgements
  are entangled with appearance, and GPT-4o scores 51 % on impossible videos *with no
  video shown*.
- **N = 4 captures most of the headroom** when the verifier is decent (Off-Manifold
  Refinement, arXiv 2608.29904: 48.0 → 50.4 at N = 2 → 53.6 at N = 4). N = 8–16 only pays
  with a near-oracle verifier.
- **Point-track motion fidelity agrees with humans at ρ = 0.937** (IVEBench,
  arXiv 2510.11647): CoTracker3 grid tracks in source and edited clip, per-frame position
  + velocity distance, Hungarian matching. That is the strongest human-agreement number in
  the survey, and it is the class of check our O-15 failure needs. We have a cheaper
  version already: the abstract clip *is* the source track (colour blobs, `abstract_state`),
  so the edited clip only needs re-tracking of the same-colour object.
- **Iterative correction exists but degrades.** Omni supports stateful editing via
  `previous_interaction_id` ("applying your changes while preserving elements you did not
  mention", requires `store=true`). Multi-turn editors lose 20–30 points by turn 3
  (EdiVal-Agent, I2EBench 2.0). So: at most **one** correction turn, only for a named,
  measured defect, never a chain.
- **Omni has no seed, no candidate count, no adherence knob** (docs list the unsupported
  set; not-found = not-supported). Best-of-N means N separate interactions at ≈ $0.10/s
  at 720p: about **$0.70 per 7-second clip, $2.80 per staging at N = 4**.

## 2. The plan

Owner rules apply: one change per arm; gates before spend; decision rules written before
the numbers; nothing counts as a result on the end-state reading alone.

### Stage 0 — wire the gates, re-score what exists (no spend)

1. **`gate_objects` on every Omni output.** Call it from `o17_themes.run_theme` and
   `o15_theme.run`; a clip's record carries `objects: ACCEPT/REJECT` beside `end_blobs`.
2. **A track-fidelity gate, `gate_track.py`.** Inputs: the abstract clip's per-object
   tracks (already produced by `abstract_state`) and the Omni clip. Re-track each object
   by its plate colour seed, resample both to common normalised time, report: mean and
   max position error, direction-flip count vs the guide's, frame-0 error vs
   `<FIRST_FRAME>`, end error. Pass bars, pre-declared: mean ≤ 40 px, max ≤ 80 px at
   1024, frame-0 ≤ 30 px, flip count within ±1 of the guide. Calibrate on the four
   existing clips (O-17 ×3 must pass, O-15 must fail) and on the A2 composites (all must
   pass) before it gates anything.
3. Re-score the four clips and the three step-3 O-17 variants. Record in
   `experiments.md`.

### Stage 1 — information ablation on O-15, the family that fails (≈ $15)

Five arms, **N = 4 draws each**, identical plates, identical guide (abstract + 1 s hold),
one change per arm. Scored by Stage 0's gates; the winner is the arm with the highest
pass rate on the *track* gate. End-state pass rate is reported but does not decide.

| arm | change from V3 | prediction |
|---|---|---|
| A | V3 as run today (`<IMAGE_REF_0/1>`, long prompt) | baseline; today's draw 0/1 |
| B | A + `[# Sources <FIRST_FRAME>@… <LAST_FRAME>@…]` roles + `task: edit` | fixes frame 0; motion unknown |
| C | B + **minimal prompt** (≤ 3 sentences: what the scene is, "the ball rolls and rebounds off the boards exactly as the disc does", "Keep everything else the same"; no negatives) | Google's stated best practice |
| D | B + **integer-second timed clauses** at the rebound frames, no extra plates | tests whether text timing does anything Omni honours |
| E | six keyframe plates (the untracked keyframe mode, once its `NameError` is fixed) | **predicted worse** (KeyFrame-Compass); the control for "more references hurt" |

Also carried: O-17 glass_filters under arms A and C only (2 × 4 draws, ≈ $6), so the
change that fixes O-15 is shown not to break the family that already works.

Decision rule, written now: adopt the arm with the best track-gate pass rate **if it beats
A by ≥ 2 of 4 draws**; if B/C/D tie, prefer the shortest prompt (C). If nothing beats A,
the recipe change is not prompt information and Stage 3 moves to LTX-2 latent keyframe
guidance (the only route with pixel-level anchoring, open weights, already brought up on
this branch) for trajectory families.

### Stage 2 — best-of-N production protocol (per staging ≈ $3–4)

1. **Plates.** One compound VPCT-style prompt, m = 5 Nano Banana Pro candidates
   (≈ $0.67). Hard gate first: exact object count, position within 60 px of each abstract
   centroid, no annotation residue, edge IoU floor. Among the passers, a **listwise Gemini
   filter** with VIPE's verbatim structure rubric (layout / count / correspondence) picks
   one. Zero passers → the staging is marked `PLATE_FAIL` and skipped; no video spend.
   Keep the two-pass chain only if Stage 1's O-17 arms show the single compound prompt
   loses the count gate more often (a $3 check, 5 candidates each way).
2. **Ground and final plates** as now (deterministic; the final plate is required where
   the end state has new appearance, O-17, and is kept for the others until Stage 1 says
   the `<LAST_FRAME>` role alone holds the endpoint).
3. **Videos.** N = 4 Omni draws with the Stage-1 winning arm. Order of judgement:
   `gate_objects` → `gate_track` → end-state. **Only clips passing all three are
   candidates.** Among them, one listwise Gemini call ranks realism (tie-break only; it
   never promotes a failed clip). Record every draw's gate numbers so yield per family is
   known.
4. **One correction turn, at most.** If 0/4 pass and every failure names the same
   measured defect (e.g. "ball at rest 60 px left of `<LAST_FRAME>`"), send one stateful
   follow-up via `previous_interaction_id` with that single sentence + "Keep everything
   else the same", re-gate, stop. No second turn; no free-text prompt surgery.
5. **Yield accounting.** Report per family: plate pass rate at m = 5, video pass rate at
   N = 4, correction-turn rescue rate, cost per accepted clip. A family whose accepted
   rate stays < 25 % after Stage 2 is not an Omni family; it goes to the deterministic
   composite (A2) or LTX route, and that is recorded rather than prompted around.

### Stage 3 — scale (5 families × 10 stagings, ≈ $150–200 at N = 4)

Only after Stage 1 has a winner and Stage 2 has run on the five pilot stagings with
yield ≥ 50 %. Same protocol, no per-video edits; the run log records yield, not effort.

## 3. What not to do, with the evidence

- **Do not add keyframes to fix timing.** Omni degrades with keyframe density and
  re-stages shots (KeyFrame-Compass). Arm E is the control that lets us say so on our data.
- **Do not select videos with a VLM judge.** Near-random on physics (GEOPHYS, TRAVL).
  Deterministic gates decide; the VLM only orders passers by realism.
- **Do not chain correction turns.** Editor quality falls 20–30 points by turn 3.
- **Do not lengthen prompts to close a defect.** Google says over-description causes the
  unintended changes we are trying to remove; the ablation is designed to shorten, not
  extend.
- **Do not quote a clip on the end-state reading.** O-15 dek_hockey passes it with a
  wholly wrong trajectory.

## 4. Budget

| item | unit | count | ≈ cost |
|---|---|---|---|
| Stage 0 | — | — | $0 |
| Stage 1, O-15 five arms | $0.70/clip | 20 | $14 |
| Stage 1, O-17 two arms | $0.70/clip | 8 | $6 |
| Stage 2 pilot, 5 stagings | $0.67 plates + $2.80 video + ≤ $0.70 correction | 5 | ≈ $21 |
| Stage 3, 50 stagings | ≈ $4.20 | 50 | ≈ $210 |

Omni pricing: 5,792 tokens per second of 720p output ≈ $0.10/s. Nano Banana Pro $0.134
per 1K/2K image. Omni availability is the schedule risk (500s for hours on 09-05/06/07);
every stage resumes from cached plates and draws.

## 5. Sources

Google — Omni docs https://ai.google.dev/gemini-api/docs/omni · model card
https://ai.google.dev/gemini-api/docs/models/gemini-omni-flash · image generation
https://ai.google.dev/gemini-api/docs/image-generation · pricing
https://ai.google.dev/gemini-api/docs/pricing · Omni 1.1 Flash launch post
https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-omni-1-1-flash/

Papers — VIPE arXiv 2607.25537 · ACE/constitutions arXiv 2602.00092 · KeyFrame-Compass
arXiv 2607.14202 · GEOPHYS arXiv 2606.20707 · Proprio arXiv 2605.28230 · Off-Manifold
Refinement arXiv 2608.29904 · TRAVL/ImplausiBench arXiv 2510.07550 · Each Judge Its Own
Yardstick arXiv 2606.22918 · Video-T1 arXiv 2503.18942 · IVEBench arXiv 2510.11647 ·
CoVEBench arXiv 2606.08415 · NEGATE arXiv 2603.06533 · OmniEdit-Bench arXiv 2608.05049 ·
Kiwi-Edit/RefVIE arXiv 2603.02175 · Complex-Edit arXiv 2504.13143 · EdiVal-Agent
arXiv 2509.13399 · I2EBench 2.0 arXiv 2606.15570 · EditScore arXiv 2509.23909 ·
EditReward arXiv 2509.26346 · GEditBench v2 arXiv 2603.28547.

Flagged as unverified by the survey agents: KeyFrame-Compass per-model per-density
numbers (aggregates only in the text); GEditBench v2 pairwise-vs-pointwise percentages
(figure only); EditScore best-of-N values (read from a plot); any hard cap on Omni image
references when a source video is present (docs silent; largest example uses six).
