# What our own Omni staging runs have MEASURED — failure lessons for real-omni-v3

**Scope.** Every number below comes from this repo's own runs on the Nano Banana Pro → Omni
Flash recipe (branch `natural-alt-ff`, 2026-09-04 → 2026-09-15), plus the two archive
assessments of those outputs. No speculation; each claim carries its date and its source file.
This is the evidence base the new VIPE-grade variant plans must not contradict.

**Sources.** `experiments.md` (entries 2026-09-04 → 2026-09-12),
`docs/omni-error-reduction-plan-2026-09.md`, `docs/natural-omni-family-notes.md`,
`docs/natural-domain-quality-gate.md`, `docs/natural-production-improvement-research.md`,
`docs/natural-domain-variants-contract.md`,
`outputs/analysis/omni-method-ranking-20260911-final/` (176 clips re-scored),
`outputs/analysis/video-acceptance-20260910-final/` (72 clips under a frozen contract),
`outputs/analysis/ideation_v1/` (16 families ideated),
`outputs/analysis/natural_variants_pilot.json` / `natural_variants_used.json` (13 stagings),
`outputs/bench500/out/G-24/00001/` (the only bench-scale item that has run end to end),
and the project memory files.

---

## 1. Families staged on this recipe — what worked, what failed

### 1a. Worked (with the measured per-draw yield)

| family | task | staging | measured | source |
|---|---|---|---|---|
| **O-17** colour mixing | two discs slide together and merge | stage spotlights / glass filters / sunglass lenses / clay discs | end state 315–321 px vs target 316; **8/8** in the Stage-1 ablation (arms A and C, n=4 each); Stage-2 best-of-4 **2/4, 1/4, 3/4** | exp. 2026-09-07, 09-08 |
| **G-24** tiles → pencil outlines | two movers slide into outlines | puzzle board | **4/4** under the trajectory rule | exp. 2026-09-10 |
| **G-5** objects → star stickers | 3 movers, each to its own sticker | playroom floor | **4/4** | exp. 2026-09-10 |
| **G-273** buoyancy | float vs sink in two jars | two jars | **4/4** | exp. 2026-09-10 |
| **O-43** sinking odd-one-out | one object vanishes | floating shapes | **3/4** | exp. 2026-09-10 |
| **O-32** ball on a curved rail | one mover, curved path | marble rail | **3/4** | exp. 2026-09-10 |
| **G-21** occlusion | tray passes over three objects | tray over table | **3/4** | exp. 2026-09-10 |
| **O-27** two targets | 2 movers, each to its own bay | marbles + chalk circles | **2/4** | exp. 2026-09-10 |
| **O-46** shape sorter | match + insert, 3 movers in sequence | wooden puzzle tray | **2/4**; composite route 84/85 frames polished, end 2.1–4.1 px | exp. 2026-09-10 |
| **O-62** gravity | vertical fall, mover leaves frame | sports hall + tape measure | **1/4**; composite route end state correctly ABSENT | exp. 2026-09-10 |
| **G-8** parcel under the mat | one very slow mover (~1 px/frame) | parcel counter | **1/4** | exp. 2026-09-10 |
| **O-39** maze path | trail appears cell by cell | hedge maze / light maze | **4/4** with `layout="dark_walls"` (wall IoU 0.93 rebuilt, 0.92 polished); earlier composite route 0/112 frames with a second mover | exp. 2026-09-08, 09-12 |
| **O-18** refraction | beam bends at an interface | laser block | **4/4 at 3°**, **2/4 at 2°**; refracted angle 1.0–2.9° error on a 3.8° answer, far end 8–48 px | exp. 2026-09-12 |
| **G-24 / 00001 (bench scale)** | the one bench500 item run end to end | puzzle board | plates OK (3/3 candidates passed), **2/2 draws ACCEPT** | `outputs/bench500/out/G-24/00001/item.json` |

**Ten-family aggregate under the trajectory rule: 27/40 accepted draws (67.5 %), and every one
of the ten families has at least one accepted draw at N = 4** (exp. 2026-09-10).

### 1b. Failed, with the recorded reason

| family | verdict | recorded reason |
|---|---|---|
| **O-15** bouncing ball | **0/28 abstract-guided draws** (Stage 1 arms A–E 0/4 each; Stage 2 0/4; generic recipe 2026-09-12 0/4) | a 60 px ball on a large field is not legible enough for Omni to track. Mean path error 415 px (abstract clip + plates), 364 px (6 keyframe plates + timed clauses), **28–30 px only with a photographic composite guide**. Rebounds invented, start position wrong, 3–5 of 6 waypoints hit, misses 180–700 px, still moving at the end |
| **G-12** collection / navigation | 0 PASS / 20 FAIL / 1 REVIEW under the frozen contract judge | reward count 4, 5 or 7 instead of 3; rewards in the wrong cells; reward colours re-bound (purple→orange); agent duplicated; rewards **pushed along** instead of collected; collected reward reappears at the end; agent teleports between 5.458 s and 5.500 s; goal marker missing at t=0 and appearing at 5.0 s. Never built on the generic recipe — "hardest of the five: a mover **plus** disappearing objects" |
| **O-55** camera orbit | trajectory scored 2 in five separate audits | the object rotates while the room, table and fence stay fixed — object rotation in a static scene, not a camera orbit |
| **O-24** dominoes | **rejected as a family before spend** (2026-09-09) | dominoes change colour as they fall, so the colour tracker cannot follow them. When staged anyway in the archive cohort: extra domino-like objects, repeated number labels, and a final configuration with extra leaning dominoes |
| **O-31** | rejected as a family | the black "eater" is untrackable (`object_mask` keys on saturation) and the red balls are identical |
| **O-64** | rejected as a family | cartoon faces fragment into a dozen tracks |
| **G-25** | rejected as a family | the clip is 1.7 s, under Omni's 3 s minimum |
| **G-160** | **not stageable** (ideation) | the task IS reading two-digit numerals; the contract bans text and digits, and "the answer must not depend on reading text" |
| **G-13** | stageable but **UNMEASURABLE as specified** | under `abstract_state.HUE_TOL 18` the orange agent (hue 20) and the yellow cells (hue 30) are one colour: the agent's track stays on the cell it leaves and is re-born under a new id, so a `mover`/`largest` binding takes a track that **ends on the first yellow cell in 5/5 samples**, and the deterministic final plate is wrong. Remedy measured: re-track at HUE_TOL 6–9 and chain same-hue fragments (≤3 frames, ≤145 px) — reconstructs the route in 5/5 |
| **O-52** | out of scope for the leak instrument, and a standing warning | parse coverage failed at 640, 2048 and 3072 thinking tokens |

Two route-level negatives for context: the unconstrained **VACE** route scored **2 ACCEPT /
13 REVIEW / 35 REJECT on 50 clips (4 % yield)**, and the **Blender** 500-run was killed by the
owner on 2026-09-16 — "our videos are not good enough… flat diagrams executed in real
materials" — because every staging rule existed to pass a gate.

---

## 2. Plate-stage failure modes (what makes Nano Banana produce a rejected plate)

1. **It draws an extra object of a tracked hue.** A **third sunglass lens** passed a
   position-only gate (2026-09-07) → the gate now counts objects per hue exactly. In the
   outpainted "worlds" run, wooden chairs and a stained apron were counted as clay → the clay
   gate now requires saturated **and** round **and** disc-sized.
2. **It simplifies static structure.** A 15×15 maze came back at **wall IoU 0.72** with unlit
   lights scattered over the floor, so the lit route landed on walls → `layout="dark_walls"`
   rebuilds the plate on the abstract's exact dark mask and keeps it only at **IoU ≥ 0.90**
   (measured 0.927 rebuilt / 0.916 polished).
3. **It will not respect a placement box.** Asked to replace the mower inside a flat grey
   rectangle, it drew a rover two cells wide over the hedge in **10 of 10 draws** (4–10 wall
   cells opened) → render the mover alone on a blank canvas, cut it out, place it by code.
4. **Its removal pass moves what it removes.** It **relocated the charging pad** while removing
   the mower → the ground plate is the first plate with the mover inpainted from its own pad.
   A generic removal instruction ("remove the two round coloured objects") would have removed
   the pad and the flag → per-family removal text.
5. **It cannot place a thin line to the pixel.** Beams are never asked for: they are removed
   from the first plate and drawn deterministically as a glow along the abstract mask.
   Likewise a 6 px marker ring is **severed by h264 chroma subsampling** (red pixel count
   1005 → 977, but the scored contour area collapses 4059 → 340/270) → `MARK_STROKE_PX = 14`
   and judge on frames extracted from the encoded mp4, never on an uncompressed probe.
6. **A wrong spec is followed faithfully.** "Green disc" was written where the source has a
   green **square**, and the editor drew a disc — G-12 structure 0.32 (2026-09-04). Describe
   what the abstract frame actually shows.
7. **The gate's own false rejections are a plate failure mode too.** Wood grain, linoleum
   flecks and a plate's rim read as extra saturated blobs and **rejected five correct clay
   plates** (fixed in 9932866: the extra-blob floor is disc-sized, and the count is now
   advisory — three false rejections against one true catch). A pastel real object needs
   `SAT_MIN 35` and `HUE_TOL ±12`; a yellow cork coaster on a yellowish birch table is one
   region until the blob cap (`MAX_AREA_FACTOR 6×` the abstract area) separates them.
8. **A prompt defect reaches the API when the binding is generic.** The one bench-scale item
   emitted the same clause **twice** — "Replace each solid coloured shape on the left with a
   flat painted wooden tile of the same colour and shape, of exactly the same size, position
   and shape." ×2 — and a stuttering "the same size, of exactly the same size, position and
   shape" on the outline clauses (`outputs/bench500/out/G-24/00001/prompt_first.txt`). A
   multi-track element must render as ONE clause naming the count.
9. **Sequential edits are measurably worse than one compound edit.** Complex-Edit: step-by-step
   "yields a steady decline" in instruction following, identity and quality; EdiVal-Agent: Nano
   Banana 2 drops 83 → 58 from turn 1 to turn 3. Our O-17 two-pass chain worked, but the
   evidence says one compound prompt with N candidates should do at least as well.
10. **Realism/outpaint passes drift the geometry.** The farm world shrank the task plate to
    **69 %** of scale; an ORB+RANSAC registration gate caught it and the redraw passed at 1.00.
11. **Plate yield and cost.** Stage-2 pilot: **4 / 1 / 2 of 5** candidates passed the hard gate
    on the three O-17 stagings; the bench500 item passed **3 of 3**. The listwise VIPE judge
    **never changed the deterministic pick** in any staging it saw. Nano Banana Pro ≈ $0.13 per
    plate; `gemini-3-pro-image` returns JPEG only; calls ranged **19 s to 13 min** and one hung
    past 12 min → 10-minute client timeout.

---

## 3. Video-stage failure modes (what makes Omni fail the trajectory gate)

1. **Trajectory invention, and it is a function of mover size, not of prompt content.** O-17's
   237 px discs hold; O-15's 60 px ball does not, in **28 consecutive draws** across five
   information arms. Prompt information is not the lever: Stage 1 was pre-declared and no arm
   beat the baseline (A 0/4, B roles 0/4, C minimal 0/4, D timed clauses 0/4, E six keyframes
   0/4). Shorter is directionally better — C's median path error 216 px vs A's 480 px — and
   still five times the 40 px bar.
2. **Wrong start.** A draw put frame 0 **452–486 px** from `<IMAGE_REF_0>` even though plates
   and guide agreed to 2 px. Adding the `<FIRST_FRAME>`/`<LAST_FRAME>` roles with `task=edit`
   removed the frame-0 class of failure (arm B onwards); the path stayed wrong.
3. **Duplicate movers.** Omni **added a second mower twice** in a "keep everything the same"
   polish and parked it wherever generative pixels were allowed; the acceptance cohort shows
   two green balls (up to four visible at once), a ball **splitting into two** at 2.458 s, and
   three vehicles present at t = 0 in a maze. Halo enforcement exists because of this.
4. **Added objects generally, under explicit negatives.** Prior from the literature: negative
   instructions are violated about one time in three (NEGATE, 36–38 % on open T2V). Measured
   here: an extra blue incident ray added to O-18; extra spotlight objects alongside two discs.
5. **Object-permanence violations.** A **collected parcel re-instated** (raw polish REJECT
   10/24 → composite-enforced ACCEPT 24/24); a collected reward reappearing in the final frame;
   a goal marker absent at t = 0 and appearing at 5.0 s; O-39's first vertical run of trail
   marks disappearing later while the rest persists.
6. **Scale drift.** Omni redrew the ball **~1.8×** larger in some polished frames; an audit
   recorded a disc growing into a robot roughly **twice** its initial diameter under a fixed
   overhead camera. Guards: the composite owns the object's core, and a per-frame colour
   footprint outside **±60 %** rejects the frame.
7. **Colour drift and colour re-binding.** A draw rendered the red filter **66 Lab units**
   darker than the plate; a polish shifted the ball **43 Lab**; the audits show rewards swapping
   colours and an extra coral square appearing. Bar: `colour_shift_lab ≤ 50`.
8. **The hold is where accepted-looking clips break.** An accepted glass_filters draw
   **un-merged its discs during the 1 s hold** because both gates stopped at the abstract's last
   frame → hold silhouette XOR ≤ 0.30 of final object area and area ratio within 20 %. Measured
   again at bench scale: G-24 draw 1 has `hold_drift_px 127.2`, `xor_frac 1.147`, and the note
   "obj 1 arrives late: 127 px after the abstract end, then settles".
9. **Shadows.** Asking Omni for a contact shadow produced a **detached** shadow under the
   resting ball (it reads as airborne) → bake the shadow into the composite and declare it final.
10. **Layer order.** The realism judge's own reason for demoting bench500 G-24 draw 1: "the
    pencil outlines are incorrectly drawn over the top of the physical tiles" — a flat drawn
    mark rendered above the object that should occlude it.
11. **Teleports and jump cuts.** An agent navigated to [9, 8] at 6.375 s then **teleported** to
    the goal at 6.438 s with the remaining trail appearing all at once.
12. **In-domain physics violations.** 7 and 8 bounces where the task requires exactly 6; a ball
    approaching a wall vertically rebounding diagonally; a mid-air direction change with no
    contact; a refracted ray bending **away** from the normal.
13. **Static structure edited mid-clip.** Billiards pockets and rails change geometry at
    1.333–1.792 s; a maze wall **missing above the goal** so the route cheats through it; an
    abrupt background change mid-video.
14. **Fabricated text.** "16 m" where the source reads 15 m, plus an extra level above it; two
    separate "10 m" labels replacing a 15/10/5 calibration; angle text fluctuating with no
    physical change. This is why the contract bans text and digits outright.
15. **Camera families do not work.** Five audits recorded the object rotating while the scene
    stayed fixed, instead of the camera orbiting — trajectory corrected to 2 in each.
16. **The "realism" failure the owner is complaining about is measured.** Seven O-17 clips were
    held in REVIEW purely on appearance: "digital overlays on a realistic texture", "synthetic
    2D graphics on a textured background", "abstract 2D animation with a simple textured
    background, lacking photographic realism". Two audits add: "retained diagram labels and a
    sparse background limit how strong a domain-transfer claim is warranted", and "the
    diagram-like flat yellow markers remain prominent despite natural foliage textures".
17. **An accepted end state proves nothing about the clip.** The O-15 dek_hockey clip lands
    **29 px from target** and passes the end-state read while its frame 0 is 452 px off, its
    track has **35 direction flips against the guide's 4**, and its position error is 210–786 px
    for 75 % of the clip.
18. **Availability and API limits are part of the yield.** "High demand" 500s for hours on
    2026-09-05/06/07, spurious 401s, two 403 `permission_denied` with a valid key; Omni's
    minimum clip is 3 s; output is 16:9 / 9:16 only (pad the guide, crop back); there is **no
    seed, no candidate count, no adherence knob**; `task=edit` rejects `aspect_ratio`; a
    stateful correction turn needs `previous_interaction_id` + `store=true`. ≈ $0.60–0.70 per
    6–7 s clip; a staging at 5 plates + 4 draws ≈ $3–4.

---

## 4. Pass rates to plan against

| instrument | cohort | per-draw rate |
|---|---|---|
| trajectory gate, generic runner, best-of-4 | 10 families × 4 draws (2026-09-10) | **27/40 = 67.5 %**; per family 1/4 → 4/4; **10/10 families have ≥1 accepted draw at N = 4** |
| trajectory gate | O-39 maze / O-18 refraction / O-15 ball (2026-09-12) | 4/4 · 4/4 at 3° (2/4 at 2°) · **0/4** |
| track+object gate, Stage-2 best-of-4 | 3 O-17 stagings (2026-09-08) | 2/4, 1/4, 3/4 = **6/12 = 50 %** |
| track gate, Stage-1 ablation | O-15 × 5 arms, O-17 × 2 arms | O-15 **0/20**, O-17 **8/8** |
| trajectory gate, bench scale | G-24/00001, the only completed bench500 item | **2/2** (n = 1 item; not a rate) |
| archive re-score, all five dims ≥ 4 | 176 full-sequence originals (2026-09-11) | **36 = 20 %** audited (48 = 27 % before the audit corrected 25 of 44 spot-checked clips) |
| frozen-contract VLM judge | 72-clip gallery cohort (2026-09-10) | **1 PASS / 55 FAIL / 16 REVIEW** — a much stricter instrument on an older, pre-trajectory-rule cohort |
| quality gate, VACE route | 50 clips (2026-08-25) | **2 ACCEPT / 13 REVIEW / 35 REJECT = 4 %** |

**Planning numbers.** For a "one event, large legible mover" family staged on the current
recipe, expect **≈ 0.5–0.7 accepted draws per draw** and near-certain acceptance of at least one
of four. For a multi-contact trajectory family under an abstract guide, expect **0** — the
family, not the draw count, is the dominant variable. Budget N = 4 (N = 4 captures most of the
best-of-N headroom when the verifier is decent; N = 8–16 only pays with a near-oracle verifier)
and ≈ $3–4 per staging.

---

## 5. Do / don't for variant design — every item traceable to a measurement

### DO

- **Keep every tracked element's hue, and keep the ground and every prop ≥ 12 hue units away
  from it.** The gates track by colour; a yellow coaster on a yellowish birch table is one blob
  until the 6× area cap separates them, and a rink's yellow kick-plate and red/blue markings
  forced per-hue gates (2026-09-08).
- **Make the tracked mover large and legible.** 237 px discs: 8/8. 60 px ball: 0/28. The
  contract already says "a 20 px object becomes a thumbnail Omni ignores".
- **Put the detail in the PLATE prompt and keep the VIDEO prompt minimal.** Stage 1: the
  minimal arm C halves the path error (216 vs 480 px median) and O-17 is 8/8 under both; the
  plates carry appearance, the abstract clip carries motion, and re-describing the scene in the
  video prompt only competes with them. Google's own guidance: "overly descriptive prompts can
  lead to unintended changes."
- **Expect detail to buy domain appearance, not state fidelity.** In the 176-clip archive,
  "Context-rich natural reference + abstract video (v2)" scored the **highest domain appearance
  of any multi-family recipe (D 3.96 vs a 3.62 mean)** and the most joint-high clips (9 of 30),
  while its initial/final/trajectory means (3.36 / 3.31 / 3.08) were no better than the
  baseline's. Richer prompts are the right fix for the owner's complaint and are **not** a fix
  for trajectory.
- **Place context props outside the task envelope, never in a tracked hue, and never touching a
  tracked object.** `gate_objects` counts an extra only where the clip changes against its own
  frame 0 outside the motion tube, but `score_clip` counts blobs of a tracked colour at the end;
  the O-15 realism pass added rink markings, sponsor banners, a gate and benches with **nothing
  on the floor the ball could hit**, and the ball stayed at 1.4 px.
- **Give every appearing object a physical cause.** O-39's 88 appearing markers became the mown
  stripe a mower leaves; a visible laser beam needs fog, milky water or smoke, because a beam is
  invisible in clear air.
- **Make the answer physically correct in the new domain.** O-17's merged colour follows the
  staging's regime (additive for light, ground × T1 × T2 for filters, mean for clay) and never
  the abstract's teal — a realistic editor physically corrects a non-physical mix and destroys
  the label (colour Δ 198 measured on the O-17 control).
- **Keep the deterministic final plate and the 1 s hold.** Without the hold the pools ended
  offset; with a physics-corrected guide instead of the abstract clip the merged pool ballooned
  **×2.6**.
- **Use the `<FIRST_FRAME>` / `<LAST_FRAME>` roles with `task=edit`.** The frame-0 failure class
  disappeared from arm B onwards and the roles cost nothing.
- **Draw N = 4 and gate before you rank.** A single draw would have shipped the un-merged O-17
  clip; deterministic gates decide and the listwise VLM only orders the passers (VLM physics
  judgements add +1–2 points against +14–15 for motion verifiers).
- **Bake shadows into the guide and declare them final** (Omni's own contact shadow came out
  detached).
- **Describe what the abstract frame actually contains**, shape by shape (the "green disc" that
  was a green square cost G-12 its structure score).
- **Verify through the codec**, on `first_frame.png`/`final_frame.png` extracted from the
  encoded mp4 (a 6 px ring passes uncompressed 5/5 and is severed by h264).
- **Read all five sample prompts and bind by motion class when the colours vary per sample**
  (O-43 removes "the red cone and the two red spheres" in one sample and one odd shape in
  another; G-24 sample 00000's "red hexagon" is a different colour in the others).
- **Write one compound edit instruction with N candidates**, not a chain of single-element
  passes (Complex-Edit; EdiVal-Agent 83 → 58 by turn 3; CoVEBench joint 30.6 vs sequential 23.7).
- **Keep the preserve clause LAST** in the plate prompt — it is the instruction the edit must not
  lose (already encoded in `generic_theme.prompt_first`, which now has a `rich`/`thin`
  `DETAIL_LEVEL` A/B arm in the working tree).

### DON'T

- **Don't add keyframes to fix timing.** Arm E (six keyframe plates at every wall contact):
  0/4, errors like the others; KeyFrame-Compass measures Gemini-Omni-Flash at a 0.62 keyframe
  hit rate and falling adherence with keyframe density.
- **Don't lengthen the video prompt to close a defect.** Longer lost to shorter in the only
  controlled test we ran.
- **Don't rely on negative clauses.** Omni added a second mower under "keep everything the
  same", twice; negatives are violated about a third of the time.
- **Don't ask the image editor to place a thin line, to respect a placement box, or to remove
  something generically.** 10/10 rover failures; a relocated charging pad; a generic removal
  that would have taken the pad and the flag with it.
- **Don't let the generative model own the position of a small object or own the shadow.**
- **Don't put text, digits or readable numerals anywhere in the scene.** Fabricated "16 m" and
  duplicated "10 m" labels; erratic angle text; G-160 is not stageable for exactly this reason.
- **Don't chain correction turns.** One at most, on a single named measured defect; multi-turn
  editors lose 20–30 points by turn 3.
- **Don't accept on the end state alone.** The clip that passes it at 29 px has 35 direction
  flips and a 452 px wrong start.
- **Don't optimise the staging for the instrument.** The Blender 500-run followed every
  gate-shaped constraint (nothing in the play area, no props, no reflections, flat movers, dark
  neutral grounds, matte materials, locked camera) and produced, in our own reviewer's words,
  "flat diagrams executed in real materials". Owner verdict 2026-09-16. If a constraint makes
  the scene less recognisable, change the constraint, not the scene.
- **Don't reuse a domain.** The contract requires a distinct `domain_tag` per family, distinct
  from every entry in the used ledger — no two billiard tables, no two kitchen tables.
- **Don't stage a family whose objects change colour during the event** (O-24 dominoes),
  **whose mover is black, white or grey** (O-31's eater — `object_mask` keys on saturation),
  **which fragments into many tracks** (O-64 cartoon faces), **whose clip is under 3 s** (G-25),
  or **whose answer is a camera orbit** (O-55 — the object rotates instead, five audits).
- **Don't put two objects of the same hue where they can touch.** Two touching same-hue discs
  become one blob whose centroid is neither; the gate refuses to measure co-alive coinciding
  tracks, so those frames are unmeasurable rather than wrong.
- **Don't select videos with a VLM judge**, and don't let a VLM judge promote a clip that failed
  a deterministic gate.
- **Don't emit one clause per bound track for a multi-track element.** The one bench-scale item
  sent the same sentence twice; write "the two flat painted wooden tiles" once.
- **Don't treat a min-aggregated gate as improvable by a small per-item gain.** Measured on the
  Blender route: per-mark clearing 49 % → 55 % moved candidate pass by ~1 point, because a
  candidate carries a median of 6 marks and the gate takes the minimum. Compute
  `p_required = target ** (1 / marks)` before commissioning a pass.

---

## 6. Two standing cautions for the new plans

- **The recipe's realism ceiling is a plate problem, not an Omni problem.** Every appearance
  complaint in the audits ("digital overlays on a realistic texture", "flat yellow markers
  remain prominent", "retained diagram labels") is about what the plate handed Omni. That is
  exactly where the VIPE-grade detail belongs, and where it is cheap to gate before video spend.
- **Nothing upstream predicts which family will work.** O-15 failed 28 draws across five
  information arms; G-24, G-5 and G-273 passed 4/4 on their first attempt. Plan N = 4 draws, a
  gate that runs before the spend, and a per-family yield ledger — and record the families that
  are not Omni families rather than prompting around them.
