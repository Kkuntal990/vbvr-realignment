# Omni photoreal pass over the final Blender set — analysis and plan

Branch `natural-omni-photoreal` · written 2026-09-25 · status: **building (§0 decisions apply)**

**Goal.** Turn the 500 final VBVR-Natural Blender clips (HF `xvreason/vbvr-natural-2500` @ `44dc965`)
into video that looks **filmed with a real camera**, using Google `gemini-omni-1.1-flash`. The
motion, timing, object count and answer stay those of the task. We have 5 API keys at no charge.

**The one-line change of approach.** Earlier Omni work asked the model to do two jobs: invent a
natural scene, and choreograph the task from an abstract diagram. It is measurably good at the
first and bad at the second. The Blender renders already solve the second job: every clip is a
natural staging with the right objects, camera and motion. So the Blender clip becomes Omni's
**design and motion reference**. Omni films that design for real, and is free to replace the
Blender objects with better real-world versions.

## 0. Owner decisions, 2026-09-25 (they supersede anything below that conflicts)

1. **Output is Omni's default: 16:9, 720p, 24 fps.** The square Blender frame is padded to 16:9
   and the side bands become real scene. The deliverable is not cropped back.
2. **The Blender clip is a design reference, not a copy target.** Omni may replace the
   primitive-looking Blender objects with better naturalistic ones. What must hold is the *task*:
   the same objects in role and number, the same motion and events, the same outcome. The gates
   (§4) therefore compare objects, motion and outcome, not pixels. Where the Blender clip itself
   has the wrong outcome (15 flagged clips), the abstract VBVR answer is the authority.
3. **Realism target:** it should look like a video taken with a camera. No reference examples; the
   owner's verdicts on the first outputs are the anchor.
4. **No Blender fallback.** A failing item is re-iterated until it is right (§3.4 escalation
   ladder), never replaced by its Blender clip.
5. **Tier does not matter; start working.**
6. **Revised after the smoke review (2026-09-25, supersedes the "re-photograph the render" framing):**
   "We do not want to stick to the Blender VBVR videos; we just want to borrow the design." The
   pipeline is now two stages:
   1. **Natural first frame.** Replace the objects in the first frame with natural objects in a
      natural setting and add detail (image model), keeping each task object's place, count and
      role.
   2. **Motion from the reference.** Animate that frame so the objects follow the trajectory and
      timing of the reference video (the Blender clip, or the abstract clip), which is used only
      as a motion reference, never as the look.
   Which Omni request form does stage 2 best is the open research question (§11).
7. **Acceptance is not pixel-exact (2026-09-25):** "we do not need pixel perfection in color or
   even the motion. Only it should be similar to the abstract/blender videos motion and physically
   should make sense. The motion in abstract videos is guide." Gates catch only gross failures; the
   semantic judgment (similar event sequence and path, same outcome, no added/lost task objects,
   plausible physics) is a paired review over frame strips. A physical ending beats a non-physical
   source ending (O-62's ball lands and rolls).

---

## 1. What the earlier Omni work did, and why it was erratic

There were two independent lines. Both have been archived; see §9 for where each lives.

| | Claude line (`natural-alt-ff`) | Codex line (`natural-omni-v2v-codex`) |
|---|---|---|
| Edit source | Abstract VBVR clip, upscaled, plus a 1 s end hold (the Blender render was the source only in gpipe-v1/v2) | Abstract clip padded into 1280×720 with black margins |
| Appearance anchor | Nano Banana Pro first plate. The final plate is built **deterministically** (sprites shifted by the abstract displacement). Sent as `<FIRST_FRAME>`/`<LAST_FRAME>` | Nano Banana 2 first-frame edit sent as `<IMAGE_REF_0>`; a 150–260-word plan written by 3.1-pro |
| Prompt | About 75 words, "Edit this video so it looks like the photographs…" | 150–260 words plus a fixed rules block. Contained numbers such as `radius=56.66px` |
| Gates | Colour-keyed trackers against the abstract (`score_clip` trajectory mode, `gate_track`, `gate_objects`) | VLM "specialist" review; measured vetoes for G-131/G-134/G-158 only |
| Scale reached | Pilot 8/30 accepted (G-24, O-43); the full 2,500 was never launched | 654/2,500 videos and 112/500 selections, then stalled; 51 items blocked |
| Earlier yield | 27/40 over 10 hand-picked families (trajectory rule) | 56/200 usable (100-family run, seed 202) |

### Failure catalogue (measured) and the root cause behind each

| Failure | Evidence | Root cause |
|---|---|---|
| Invents the path of small movers | O-15 **0/28** on abstract guides, path error about 415 px; overshoot 2.2× even with FIRST+LAST frames (robot-home v8) | Omni was asked to *choreograph*. A photographic composite guide cut O-15's path error from 415 px to **28 px** |
| Re-stages or reframes frame 0 | Ball 452–486 px from the plate; G-131 top row y 180→314 px, widths about 2× | Omni is **multi-shot by default** (official docs); the source frame 0 was a diagram |
| Adds or duplicates objects | Second mower ×2; G-158 5 rings vs 4; O-24 all 5 settings; raw polish had a 2nd object in 82/168 frames | "Keep everything" polish on a sparse diagram leaves room for the model to fill |
| Small objects grow | Robot 0.35→1.5–2 tiles at every reference size; O-15 ball 1.8× | Small objects lose identity at the 720p working scale; references carry appearance only |
| Numbers drawn into the frame | 5 G-131 videos show "56.66 pix"; O-18 axes; "16 m" text | Numbers in the prompt |
| Physics substitution | O-55 orbit→object rotation 0/18; O-24 chain crosses the gap; robot pushes instead of collecting | Plausible-physics prior beats an abstract instruction |
| Un-merges or drifts during the hold | O-17 XOR 0.44; merged lump 188 px off | The hold gate is inert in trajectory mode |
| Colour drift or "correction" | 66 Lab darker; O-17 cyan→pink | Expected in natural imagery; must be gated *relatively* |
| Gates blind or wrong | 7 tracker mislocks; kraft-paper colour collision; VLM reviewer passed 2 wrong G-131s and the wrong-colour control | Colour-keyed tracking against an abstract reference; VLM judges near chance on physics |
| API instability | Codex snapshot: Omni **10 ok / 48 failed** (37× spurious 401, 7× 500); Sept 5–7 every call 500'd after about 12 min; hangs over 39 min | Platform capacity; the **Sept 21+ GET bug on background interactions** (a likely source of the spurious 401s); all 5 keys in one quota group |
| Same seed, different video | 5 identical requests → 5 distinct hashes | Seeds are not controls; every call is an independent draw |

### The evidence that points at Blender-render-as-source

- **gpipe-v1 (Sept 4):** with the Blender render as the edit target plus a plate reference, the
  answer held in **3/5** families. The same model with no reference held it in 0/5. v2 reached 4/5.
- **Method ranking (Sept 11, 176 clips, weak n):** "Rendered video only" (C0) scored highest on the
  core 5 families (28.75). **"Natural reference + rendered video" was worst (18.75, n=5).** A
  second appearance source can conflict with the render, so the plate goes in as an ablation arm,
  not into the baseline.
- **Composite guides were the only thing that held small movers** (O-15: 28 px). A Blender render is
  a far better composite: real 3D, shadows, contact and occlusion are already solved.
- **Risk to manage:** too tight a hold on the source reads as "flat material composites" (Codex
  composite pilot; owner rejected A2 as "half baked"). VIPE's unnatural-texture control says 3D
  alone gives no gain. So **realism is measured** (§4 G7), not assumed.

---

## 2. What we start from: the final Blender set

- **500 clips = 100 families × 5 samples × 1 design**; local snapshot at
  `outputs/natural-eval/hf-44dc965/`. Per-clip `render.json` (camera, units/px, per-family extras) is
  in the render directories. Latent state `input.json` is under `outputs/selected-renders-20260921/input/` and
  on the PVC at `/outputs/natural-evalkit-data/state-44dc965`. Frozen render bundles are on HF under `rendering/bundles/`.
- **Clip format:** 1024×1024, native fps (10 fps for 299 clips, 30 for 120, …), 11–228 frames,
  0.83–15.2 s (median 3.5 s). **143 clips are under 3 s** (Omni's minimum) and **10 are over 10 s**
  (the maximum edit input).
- **No render passes exist** for the final set: no masks, depth or object index. A re-render from
  the frozen bundles costs about **12.5 GPU-hours** for all 500 and can emit them.
- **The camera record is wrong for 8 families** (identity rotation captured before update): O-15,
  G-158, G-206, G-131, G-134, G-161, G-167, O-65. Anything that projects must recompute a look-at.
- **Look (checked on 6 clips):** structurally right but plainly CG. Flat light, a grey void past the
  O-24 table, a clean synthetic pool table, G-31 still a diagram on a board. This is the realism
  headroom. It is also where Omni's weak spots sit: small movers (O-15 ball), thin structure (O-39
  maze, G-31 rods) and legible text (O-62 mast labels, O-15 chalkboard).
- **Known render defects to fix before spending, since Omni would faithfully copy them:** 241 clips
  in 68 families carry `render_flags`. The wrong-outcome ones are O-29 ×5, G-221 ×3, O-54 ×3,
  G-240, O-23, O-38 and O-55. Also O-15's "5 CUSHIONS" chalkboard on samples that stop earlier, and O-39's open maze edges.

---

## 3. The new recipe (R2P, render-to-photo)

### 3.1 Source preparation (deterministic, no API)

1. **Match Omni's native input.** Google's skill says Omni is "optimized for editing 10 s videos at
   720p/24fps", and output is 16:9 or 9:16 at 24 fps. Two variants are compared in the pilot:
   - **P (pad):** scale 1024²→720², centre it in 1280×720, and fill the side bands with a
     **static outpaint of frame 0** (the camera is locked, so a static band is valid for every
     frame). No black bars. Output is cropped back to the centre square.
   - **W (wide re-render):** re-render at 1280×720 from the frozen bundle, keeping the vertical
     framing so the centre square equals the published frame. Object-index and depth passes are
     emitted in the same run. This costs GPU time and per-family set dressing where 16:9 shows
     empty void (e.g. O-24).
2. **Retime to 24 fps** by nearest-frame repetition, and record the exact time map. After
   generation, sample the output back at the native timestamps, so the native frame count and fps
   are restored exactly for scoring.
3. **Holds.** Add a 1 s end hold (measured: without it, endings drift). Clips under 3 s also get a
   start hold of up to 0.5 s and a longer end hold to reach 3 s; both are cropped back out.
4. **Clips over 10 s (10 of them)** are deferred from the pilot. Later they are split at a static
   moment into 2 segments ≤10 s, each edited separately, with the seam gated.

### 3.2 Request

- Parts: `[# Sources <VIDEO_0>@Video1]` + the prepared video. This is the *documented* way to
  declare the edited video; `<FIRST_FRAME>` is not.
- `task=edit`, `resolution=720p`, and no `aspect_ratio` (400 with edit).
- **Synchronous** (`background=false`) until the Sept 21 GET bug is fixed.
- `store=true`, so one correction turn is possible.
- **Never send a second video** ("reasoning across multiple videos… degraded").
- **Prompt, at most 60 words, linted:**

  > Film Video1 for real: make it look like real video footage taken with a real camera on a
  > tripod. The scene: {scene}. Keep the camera view, the layout, the timing and the way every object
  > moves exactly as in Video1. Make each object a convincing real-world object of its kind, with
  > real materials, real light and natural shadows. Keep the same number of objects. Add nothing
  > and remove nothing. One continuous shot, no scene cuts.

  (Revised per §0.2: objects may be upgraded, motion and count may not.)

  `{scene}` is one sentence from the card or `render.json` caption naming the place and each
  object class with its count **in words**. Example: "ivory dominoes standing on end on a wooden
  game table beside a score pad".

- **Linter rules:**
  - no digits;
  - no task verbs (bounce, collect, solve, refract, fall in sequence…);
  - no camera-move words;
  - no realism meta-prompts ("plenty of detail in the background"), which invite added objects;
  - every object class in the render's inventory must be named.

### 3.3 Optional appearance anchor (pilot arm, not baseline)

Nano Banana Pro edits the render's frame 0 into a photograph with the same short
change-only-materials instruction. It is gated before any video spend:
- edge-map agreement with the render;
- the same object count;
- every object within ±15 % of its render size and inside its render footprint.

It is sent as `<IMAGE_REF_0>` with "use Image1 for appearance only; do not use it as a literal first
frame" (the official wording).

### 3.4 Adaptive best-of-N plus at most one repair

- Draw **2**. If at least one passes every hard gate, stop.
- Otherwise draw up to **4**. The literature puts most of the best-of-N gain by N=4.
- If all 4 fail **in one repairable class** (e.g. an added object), try one
  `previous_interaction_id` correction turn on the nearest miss. GEARS finds that repair beats
  resampling at equal compute; this was never exercised here, so it is a pilot arm.
- **No fallback (§0.4): an item that still fails climbs an escalation ladder** until it passes.
  Each rung changes one input, chosen by the failure class:
  1. resample (independent draws);
  2. one correction turn on the nearest miss;
  3. a failure-specific prompt clause (e.g. name the exact object count, forbid the added object
     class, spell out the ending);
  4. a photographic `<IMAGE_REF_0>` plate of the design's first frame;
  5. a simplified or re-staged guide (e.g. a larger mover, a closer camera, a re-rendered Blender
     clip with the flagged outcome fixed);
  6. the family's next-ranked design concept (`outputs/family-review-selection-20260919/selected-500.json`
     has five per family).

  Every rung and its readout is logged, and the owner sees items that reach rung 5.
- Every rejection is stored with its gate readout. The REJECT-cached-forever bug of `bench500.py`
  is not carried over: retries are explicit.

---

## 4. Gates: render-referenced and family-agnostic

Output and source share the camera and clock, so every frame has a spatially aligned reference.
That replaces the colour-keyed abstract trackers, which are the source of the seven mislocks.
**Per §0.2 object appearance may change**, so the gates compare at object level: where each mover
is, when it moves, how many there are, and how it ends. Pixel-level terms (G3 edges, G4 point
tracks, G5 area ratio) apply only to the static layout and to object centroids, with tolerances
that allow a better-looking object of a different silhouette. **Every gate is calibrated on the
control battery (§4.1) before it may reject anything.** This repo already shipped one blind gate
(see `think-gen-gate-blind-on-photographic-plates`).

| # | Gate | Measure | Catches |
|---|---|---|---|
| G1 | Framing | Similarity fit (ECC/ORB-RANSAC on edges) of output frame 0 to render frame 0: \|scale−1\|, shift, rotation | Reframing, zoom, re-staged opening |
| G2 | Continuity | The fit is stable over time; no shot boundary (luminance-histogram and SSIM jump) | Scene cuts (the multi-shot default), camera drift |
| G3 | Structure | Per-frame dilated-edge F-score vs the render on the static region. For structure-critical families, wall/rod/rail mask IoU ≥ 0.90 (masks from W passes, or from render luminance) | Simplified mazes, edited static structure, garbled boards |
| G4 | Motion | CoTracker3 point tracks seeded on the render's moving pixels, run on both clips: mean/max track distance, visibility (appear/vanish) timing agreement | Invented or late paths, size growth, vanished objects re-instated |
| G5 | Inventory | Output motion mask outside a halo of the render's motion tube (added movers). Per-object area ratio ±25 %. Frame 0 and final-frame object count vs render (the VLM count is advisory) | Added, duplicated and ballooning objects |
| G6 | Answer | Natural EvalKit with the Blender clip as reference, after the restyle-aware change below | Wrong final state, broken process |
| G7 | Realism (rank, not gate) | 2AFC "which is a real photograph" against the render, plus a no-reference quality score. Validated against owner labels on the pilot | "Flat composite" outputs that pass G1–G6 but did not get more real |

- **Text-bearing families** (O-62 mast, O-15 chalkboard, signs): OCR the text region in render and
  output, and reject if the text changed. Or remove non-essential text from the scene before spend.
- **Colour** is checked relatively (hue ordering between objects is preserved), never in absolute
  bands. This follows `natural-renders-colour-does-not-survive`.

### 4.1 Control battery (built before any gate is trusted)

- **Positives, which must pass:**
  - identity;
  - re-encodes;
  - **Blender "nuisance restyles"**: the same scene re-rendered with swapped materials and HDRI.
    Geometry is identical by construction, so a restyle has ground truth. This is also what
    Natural EvalKit's preservation term is missing today; it has never seen a restyle and would
    likely under-score a correct Omni output.
- **Negatives, which must fail:**
  - frame shift/zoom;
  - a copy-pasted duplicate object;
  - time-warped motion;
  - mutated-state re-renders (already in the Natural EvalKit battery);
  - a spliced cut;
  - known-bad Omni draws from the pilot, labelled by the owner.
- **Report per gate:** false-reject rate on positives and miss rate on negatives, before and after
  each threshold change.

---

## 5. Family triage (computed, before spend)

Tier every family from measured features of its render and state:
- minimum mover size in px at 720p;
- thin-structure pixel fraction;
- text present in the answer region;
- object count;
- event count;
- camera elevation;
- clip length.

| Tier | Profile | Expectation | Handling |
|---|---|---|---|
| A | Few large movers, rigid dynamics, no answer text | Omni's strength | Full recipe |
| B | Small movers (under about 40 px at 720p) or many objects | Size growth and duplication risk | Pilot 720p vs 1080p; W re-render with a closer camera if needed |
| C | Mazes, graphs, grids, answer-bearing text | Simplification risk (NB wall IoU 0.72; MazeBench) | Pilot first; expect to climb the §3.4 ladder (no Blender fallback per §0.4) |

---

## 6. Pilot (one change per arm, owner-watched)

- **Families:** 12 bench families × sample 00000, 4 per tier. Include ones with Omni history for
  comparability, such as O-15, O-24, O-62, G-21, O-39 and O-32.
- **Arms**, each differing from R0 in exactly one factor, 2 draws per arm:

| Arm | Change vs R0 |
|---|---|
| **R0** | P-padded render, 24 fps + holds, short linted prompt, 720p, edit, render only |
| R1 | + Nano Banana photo plate as `<IMAGE_REF_0>` |
| R2 | W wide re-render instead of P padding (runs once W exists for those 12) |
| R3 | 1080p instead of 720p (small-object fidelity; note that 1080p is upscaled) |
| R4 | Codex-style long descriptive prompt (control for the "simple prompts" rule) |

- **Size:** 12 × 5 arms × 2 draws ≈ **120 clips ≈ 650 output-s** (≈ $66 at list price; $0 on these
  keys). About 13 min at Tier 1 if the 5 keys are 5 projects (as measured), about 1.1 h if one.
- **Decision rule, declared now:** adopt the arm with the highest all-gate pass rate, provided its
  G7 realism is ≥ R0's and the owner's blind gallery verdict does not reject it. Ties go to the
  cheaper arm. **Do not interpret any arm with n=2 per family on its own.** Read pass rates per tier.
- **Owner checkpoint:** a blind-to-arm review page with verdicts in the artifact database. These
  labels also calibrate G7 and the reviewer agent.

### Then scale

1. 100 families × 1 sample on the adopted recipe → owner review.
2. All 500 → selection → publish as a new column or config of the natural dataset. The prompt column
   stays owned by the natural-prompts session, which is never overwritten; see
   `natural-2500-prompt-column-owner`.

---

## 7. Throughput, quota, operations

- **Output volume** (computed from `metadata.csv`): 2,703 output-s per draw of all 500 (≥3 s floor
  + 1 s hold; mean 5.4 s). With adaptive N averaging about 2.5 draws, that is about 6,800 s.
- **The binding limit is per-project quota, not money.** Google limits per *project*, not per key.
  **MEASURED 2026-09-25: the 5 keys have 5 isolated file stores**
  (`scripts/omni_photoreal/key_project_matrix.py`). Each key uploaded a 6-byte file, and each key could list and
  GET only its own (a clean diagonal; all files deleted). Keys in one project share one Files store,
  so this is strong evidence of **5 separate projects**. The owner had guessed one project. Two
  caveats: the new `AQ.` auth keys might isolate storage per key, and storage isolation is not proof
  of separate *quota*, so stage 0 confirms quota directly. No API exposes the project number (the
  disabled-API trick returns `CREDENTIALS_MISSING` for `AQ.` keys) or the tier; both are visible
  only in AI Studio to whoever created each key. All 5 keys ran Omni before (the Codex key test was
  15/15), and Omni has no free tier, so each project has billing or credits (≥ Tier 1).
  Omni RPM/RPD are unpublished, and there is a rolling 10-min spend cap by tier:

  | Tier (10-min cap) | ≈ output-s/h per project | Pilot (≈650 s) on 5 projects | Full set (≈6,800 s) on 5 projects | … on 1 project |
  |---|---|---|---|---|
  | 1 ($10) | ≈ 600 | ≈ 13 min | ≈ 2.3 h | ≈ 11 h |
  | 2 ($50) | ≈ 3,000 | minutes | ≈ 30 min | ≈ 2.3 h |

  RPM/RPD may bind before the spend cap; stage 0 measures the real ceiling. Either way, **spend
  quota where it can pay off**: run the triage (§5) before the scale-up, so predicted failures
  (Tier C) cost one pilot draw, not four. Keep 720p as the default (1080p only if R3 wins), and keep
  adaptive N.
- **Retry policy** (keeps what the Codex controller proved and drops what hurt):

| Response | Handling |
|---|---|
| 429 | Cooldown plus halve concurrency for THAT key (one key = one project, pending stage 0); if stage 0 shows the 429s are shared, switch to a pool-wide cooldown |
| 5xx / 408 | Exponential backoff with jitter, at most 6 attempts |
| 400 / 402 / 403 | Never retried |
| Unknown POST outcome | Never automatically re-sent |
| Every interaction | Pinned to its key |
| Concurrency | Starts at 2 per key; raised only after 30 min without a 429 on that key |
| Key choice | Least-loaded key first; a key that returns 400 "API key not valid" or 403 is benched and reported |

- **Runs on a CPU Kubernetes Job**, like the Codex controller. That avoids laptop sleep and the macOS
  `/tmp` purge that already destroyed the Claude line's per-draw outputs. State and outputs go to the
  PVC under `/outputs/natural-omni-photoreal/`, one directory per attempt, with idempotent resume.
- `gemini-omni-flash-preview` shuts down 2026-09-30. Use only `gemini-omni-1.1-flash`.
  Vertex (`gemini-omni-1.1-flash-preview`) is a separate-quota fallback if a GCP project is available.
- **Screening at 360p is not usable for selection.** A 720p re-run of a 360p winner is a new
  independent draw, since seeds do not reproduce.

---

## 8. Build order (code lives in this branch)

| Stage | Deliverable | Spend |
|---|---|---|
| 0 | Quota probe. Validity and file-store isolation are done (5/5 valid, 5 isolated stores). Remaining: drive key-01 to its first 429 and check that key-02…05 still succeed at that moment (separate quotas); record the 429 body's quota metric and limit (these reveal the tier); measure sustained output-s/h per key at concurrency 1→4 | ~$2–5 |
| 1 | `omni_photoreal/prepare.py`: fetch clip + `render.json` + caption; P padding with static outpaint band; 24 fps retime with time map; holds; manifest. `prompt.py` template + linter. Unit tests | 0 |
| 2 | Gates G1–G5 + the restyle-aware Natural EvalKit wrapper (G6) + G7; the control battery, including Blender nuisance restyles, rendered on cluster pods; calibration report | GPU only |
| 3 | `client.py`: request builder ported from `natural-alt-ff:scripts/natural_alt/google_client.py`, key pool and ledger ported from the Codex `credentials.py`/`campaign.py`, synchronous mode. `campaign.py`: adaptive best-of-N controller, K8s Job | 0 |
| 4 | Triage table for all 100 families (§5) | 0 |
| 5 | Pilot §6 → owner review → pick the recipe | ≈ 650 output-s |
| 6 | 100 × 1, then 500 | ≈ 6,800 output-s |

Port code selectively. Do not merge `natural-alt-ff` (133 commits of mixed routes).

---

## 9. Where the prior work lives now

Worktrees were removed 2026-09-25. All uncommitted and ignored text was snapshotted onto
`archive/wt-<worktree>-20260925` branches, and the original branches are untouched. Data dirs moved to
`outputs/archive/worktrees-20260925/<worktree>/` in the main checkout.

- **Claude line:** branch `natural-alt-ff` (plus `archive/wt-natural-alt-ff-20260925`). Key files:
  - `scripts/natural_alt/{google_client,generic_theme,bench500,score_clip,gate_track,gate_objects,enforce_objects,judge}.py`
  - `docs/omni-error-reduction-plan-2026-09.md`, `docs/natural-omni-family-notes.md`
  - `docs/real-omni-v3/research/{pilot-failure-lessons,gates-rulebook,model-prompting-limits}.md`
  - `experiments.md` lines 2081–2780
- **Codex line:** `archive/wt-vbvr-natural-omni-v2v-codex-20260925`.
  - `scripts/natural_omni/` (client with key pool, campaign controller, credentials)
  - `docs/natural-omni-*` (500×5 plan/runtime/veto/early-observations, robot-home v1–v10)
  - 5 GB of outputs at `outputs/archive/worktrees-20260925/vbvr-natural-omni-v2v-codex/outputs/`
- **Method ranking and acceptance** (main checkout, untracked):
  `docs/omni-method-ranking-results-2026-09-11.md`, `docs/video-acceptance-results-2026-09-10.md`.
- **Reusable gate code:**
  - `archive/wt-vbvr-bench500-blender-20260925:scripts/probe/realism_2afc.py` (G7)
  - `natural-alt-ff:scripts/themes/gate_trajectory.py` and `scripts/natural_alt/gate_ccnf.py` (CoTracker, G4)
  - `src/think_gen/natural_evalkit/` (G6)

## 10. Owner questions — all answered 2026-09-25 (see §0)

1. Projects: the 5 keys have isolated file stores (very likely 5 projects); tier "does not matter".
2. Output shape: Omni default, 16:9 at 720p.
3. Failure scope: no Blender fallback; iterate until right (§3.4 ladder).
4. Realism: "look like we are taking a video from a camera"; no examples, owner verdicts anchor G7.
5. Wrong-outcome renders: the Blender clip is a design reference only; the abstract answer is the authority.

## 11. How Omni transfers motion — research, 2026-09-25

Two research passes: Google's docs, skill, notebooks and showcases, plus our own archived
experiments. Sources are in the session report. The findings that set stage 2:

- **Google's motion transfer is an edit.** In the showcase "Apply the pose and motion from input
  video to provided character from this image", the video is the edit source (camera and positions
  kept frame for frame) and the image only supplies the new subject. Documented edits swap objects
  and move the scene into an image's environment while keeping blocking and timing.
- **`<VIDEO_REF_n>` carries likeness, not trajectories** ("use the video as a character or object
  reference"). This matches our v7 probe, where a second large robot did the moving. Video
  references were also unprocessed on the preview model.
- **Undocumented forms:** a natural first frame plus a separate motion video, and
  `[# Sources <VIDEO_0>@Video1 <FIRST_FRAME>@Image1]` in an edit. Our one probe of the latter
  drifted the opening more than an appearance reference (MAE 13.4 vs 3.2, n=1).
- **Why the plates duplicated movers:** every reference image we sent contained the moving object
  at its start; Omni kept that copy and moved another. Google's pattern sends the *environment* and
  each *object* as separate references.
- The only thing that ever made small movers follow the path was a photographic guide video
  (O-15 415 → 28 px), and keyframes, timed clauses and written sizes all failed.
- Limits: output 3–10 s at 24 fps, 16:9/9:16; `response_format.duration` sets length; edit input
  ≤10 s; ≤3 video references of ~3 s; a request that sets `task` cannot chain through
  `previous_interaction_id`.

**Stage 2 design adopted for testing (arm "transfer"):** from the natural first frame, derive (i)
a clean environment plate with the task objects removed seamlessly and (ii) one cut-out per object
kind on white; edit the Blender clip (source = motion) with those as `<IMAGE_REF_n>` and a prompt
that names each replacement, the exact counts and the ending. Controls: the same replacements in
text only (duplication control), and the undocumented first-frame-in-edit form (one probe).
