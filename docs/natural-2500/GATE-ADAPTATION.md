# natural-2500 — gate adaptation: an answer gate and an appearance report

**Status:** plan. No production code changed by this document. Everything below is anchored to
`file:line` in this worktree (`vbvr-bench500-blender`, branch `bench500-blender`) and every number
is computed from the 1,813 gate records under `outputs/bench500-blender/gates/` or from
`configs/bench500/{families,objects}/`. Where a premise in the commissioning brief disagrees with
the code or the data, §0 says so.

**The rule this serves** (owner, 2026-09-16, restated in `docs/natural-2500/DESIGN-SPEC.md:30`): a
staging is judged first by whether a person would recognise the place and the things in it, and only
then by gate scores; **if a constraint makes the scene less recognisable, the constraint changes, not
the scene.** Answer preservation is never negotiable.

**The one-sentence design.** Split `gate_render.py`'s ten hard gates into a small **answer gate**
that vetoes (format, technical, placement, presence, embodiment, identity, answer-colour,
asset_provenance — all read off geometry, the ID pass, the material pass and the albedo AOV, never
off beauty pixels) and an **appearance report** that measures and ranks but never rejects
(visibility, silhouette, decorative colour, stability). Contrast and legibility move from a
post-hoc veto to a **compile-time guarantee** (`real_compile.py:824` carriers, `:702` contrast) that
is already built and already refuses a plan before a GPU-hour is spent.

---

## 0. Premise check — five corrections, all measured

| # | brief said | measured | where |
|---|---|---|---|
| 1 | "410 of 571 failing marks (72%)" | 410 of **574** = **71.4%**. visibility 273 ✓ and colour 137 ✓ are exact; the denominator omitted 3 `technical` failures. Over all 1,868 local records: 447 of 627 = 71.3% | 1,813 files under `outputs/bench500-blender/gates/` |
| 2 | "`visibility` ring test takes a MEAN over a 12 px ring … measured failures sat at dL\* ~5.9 / dE00 ~24.5, just under, every time" | **The ring test is not the dominant failure.** Of 659 failing visibility layer-entries, **488 (74%) fail the thin-mark test at 256 px viewing scale with no Weber or ΔE00 measured at all** — a geometry/scale failure. Only **171 are contrast-measured**, and of those only **41 fail both floors at the median** (median failing `median_weber` 0.49 against a 0.06 bar, median `median_de00` 15.7 against 10.0). The typical contrast failure is *a few bad frames*, not a uniformly invisible object: failing `value` median 0.839 against the 0.95 frame-fraction bar, and 94 of 659 sit within 0.05 of it | `gate_render.py:2945-2965` (ring, `l_obj/l_ring` are `.mean()` at `:2958`), `:509-628` (`mark_visibility`), `:3241-3292` (verdict selection) |
| 3 | "`aggregate()` … a candidate carries a median of 6 marks — so 55% per-mark clearing passes ~2.8% of candidates" | The **mark count is larger** and the **clearing rate is much higher** than that. Median **11 gated layers** per record (mean 19.4, max 209); median **36 measured marks** across the five per-layer gates (mean 66.8, max 803); median **7 measured visibility marks** (mean 13.0, max 193). Measured per-mark clearing: placement **0.99587**, presence **0.99850**, silhouette **0.99656**, colour **0.98644**, visibility **0.97596**, thin-mark subset **0.9135**. Observed candidate pass is **75.5%**, not 2.8%. The "55% / ~2.8%" line in `docs/natural-2500/README.md:76` came from a gate-calibration pass, not from the shipped corpus, and must not be quoted as the campaign's baseline | computed over 181,575 per-layer entries |
| 4 | "The v2 path … already replaces silhouette with `embodiment` for `model:` assets" | True, and **it is keyed on `build == "model"` everywhere** (`gate_real.py:1108,1110,1114`, `gate_real_unit.py:416,486`). The natural-2500 catalogue is `proc:<key>`, not `model:<asset_id>` (`README.md:47`, `archetypes.py:1971`), so **none of the real-v2 relief engages for this campaign as written.** Worse, `proc:` is routed to the *strictest* silhouette bar: `gate_render.py:2636-2640` gives `build == "proc"` `SILHOUETTE_MIN_EXACT = 0.75` instead of `SILHOUETTE_MIN = 0.50` | — |
| 5 | (implicit) the v2 gate has been exercised | **Zero `bench500-gate/v2` / `real-v2.0` records exist on disk**; all 1,868 are `bench500-gate/v1`. And **no test or job ever passes `real_v2=True`** — `gate_controls_real.py` (782 lines, 11 controls) has zero coverage; `SyntheticSpec.real_v2` defaults False at `gate_controls.py:110` | — |

Two further facts that shape everything below:

- **`geometry.npz` is already written for every rigid solid, `proc:` included** — `blender_engine.py:1911-1975` skips only decals, on-surface archetypes and non-rigid solids, and records `anchor_mode: "centroid"` for `proc:` (`:1961`). The footprint channel the answer gate needs **exists today for this campaign's objects.** What is missing is the routing, not the data.
- **`descriptor_for()` already resolves a `proc:` key** (`gate_real.py:488-489`), and `layer_expectation` already emits a `silhouette.expected` from `descriptor.footprint[camera].iou` for every non-`model` build (`gate_real.py:1013-1015`), surfaced as `declared` at `gate_real_unit.py:518`. **But of 57 descriptors in `configs/bench500/objects/`, 43 carry a `measured.view_class` and all 43 have `gate_version: null` with `cover`/`ratio` hand-asserted at 1.000** — never produced by `measure_model.py` through the gate's own instrument. Embodiment bars built from those are assertions, not measurements (`gate_real.py:545-563`).

---

## 1. The split

| gate | today | v3 role | why |
|---|---|---|---|
| `format` | hard | **answer, hard** | frame count / fps / resolution = timing, an answer quantity |
| `technical` | hard | **answer, hard (bars widened)** | decodability; its luma window is appearance-coupled — see §2.2 |
| `placement` | hard | **answer, hard (channel changed)** | position, an answer quantity; the *measurement* is appearance-coupled and must move to the footprint channel |
| `presence` | hard | **answer, hard** | counts and appear/vanish timing |
| `embodiment` | `model:` only | **answer, hard, extended to `proc:`** | size (`extent`) is a state quantity; `cover`/`inside` tie rendered pixels to the recovered geometry |
| `identity` | *does not exist* | **answer, hard, new** | which object is the answer object: one 8-connected ID region per gated pass. Today this is only a build-time smoke assertion (`smoke/real_objects_smoke.py:426-447`) |
| `colour` (answer-bearing `keep_exact`, and `keep_hue` on a hue-keyed family) | hard, off beauty pixels | **answer, hard, read off the albedo AOV** | for O-17/O-16/O-52-class families the recovered hue *is* the answer, and 77 of 100 EvalKit evaluators key on colour. This is the one place the brief's split needs amending — see §3.1 |
| `asset_provenance` | `model:` only | **hard, unchanged** | licence/sha/attribution; shippability, not appearance |
| `colour` (every other slot) | hard | **report** | |
| `visibility` | hard | **report** | replaced as a *veto* by the compile-time contrast + carrier refusals that already exist |
| `silhouette` | hard | **report** (embodiment supersedes it wherever a measured footprint exists) | a teapot is not a disc |
| `stability` | hard | **report until its noise floor is measured at 16 spp** | see §3.4 |

**One amendment to the brief.** The brief puts `colour` wholly in the appearance report. That cannot
stand for every family: `keep_exact` bindings and `keep_hue` bindings on colour-keyed families carry
the answer in their hue. The correct move is not to demote colour but to move its **measurement**
off beauty pixels and onto the albedo AOV — which is exactly what §3.1 specifies. Decorative colour
(`colour_rule: free`, and `keep_hue` on non-answer layers) does become a report.

---

## 2. The answer gate — mark by mark

### 2.1 `format` — measures the answer. No change.

`gate_render.py:2040-2072`. Compares decoded `(h, w)`, fps (`FPS_ABS_TOL`/`FPS_REL_TOL`,
`:72-73`) and frame count against the plan's native geometry, plus `render status` and a
`plan_sha256` match. Nothing here reads a pixel value. Measured: 4 failures in 1,868 records.
**Keep hard, unchanged.**

### 2.2 `technical` — measures appearance. Widen the window.

`gate_render.py:2073-2092`, bars `LUMA_MIN = 0.08` / `LUMA_MAX = 0.92` (`:75-76`) on
`display_luma` (`:629-638`). This is a black/white-frame detector, and on the old flat-diagram
staging it never bit (3 failures in 1,868). Under the new standard it will: a dim heritage-cafe
interior lit by a window, or a floodlit white-tile pool, legitimately sits outside a 0.08–0.92
**mean** window. The mark is still answer-relevant (a frame that decodes to black carries no
answer), so it stays hard, but the bar must test *degeneracy*, not *exposure*:
frame fails only when it is **uniform** — `p99(luma) - p1(luma) < 0.02` — or when it decodes to
literal 0/255 clipping over more than 95% of pixels. The existing per-frame exclusion of such
frames from the other gates (`kept`) is unchanged.

### 2.3 `placement` — measures the answer, measured through appearance. Fix the channel.

`gate_render.py:2380-2562`; bar `max(PLACEMENT_MIN_PX 6.0, PLACEMENT_DIAG_FRAC 0.015 × diag)`
(`:80-81`), i.e. 21.7 px at 1024². The error is
`hypot(project(state.cx, state.cy) − idpass.centroid)` at `:2426-2427` — the **ID-pass silhouette
centroid** against the **abstract footprint centroid**. `channel_for` confirms this is the `object`
channel for anything that is not `model:` (`gate_real.py:1108`).

The brief is right: an asymmetric detailed body's rendered centroid is not the abstract centroid. A
teapot's handle and spout pull the silhouette centroid several percent of the diagonal toward the
handle; a 30°-tilt view pulls it toward the top face. Neither is a displacement.

**Fix — two reads, both hard, both from `geometry.npz`:**

1. **Geometry read (the answer).** Rasterise `geometry.footprint_poly[f, col]`
   (`gate_real.py:215-219`) into an `IdPass` (`footprint_idpass`, `gate_real.py:391-435`, already
   written) and compare *its* centroid to the projected state centroid through
   `plane_homography(offset = 0)`. This is the engine's transform against the plan's, with no pixels
   in it. Bar unchanged at `max(6, 0.015·diag)`; expected value 0.0
   (`gate_real.py:1030` already declares it).
2. **Pixel read (the tie).** The ID-pass centroid against the **predicted rendered centroid** — the
   centroid of `raster_quarter(geometry.hull(f, col))` (the projected OBB hull, `gate_real.py:227`),
   which is where a correctly built body's silhouette centroid actually lands. Bar
   `max(6, 0.015·diag)` on the *difference of the two offsets*, so a handle that shifts both the
   predicted and the measured centroid by the same amount cancels exactly.

Read 2 is the brief's proposal, made concrete. It subsumes what `embodiment.inside` half-does today
and is strictly cheaper than a second silhouette test. `PARTIAL_AREA_FRAC`, the speck rule
(`:2482-2495`), the stroke-box rule (`:2438-2465`) and the `partial` recentre (`:2496-2517`) all run
unchanged on read 2.

Measured today: placement fails 101 of 574 failing marks; per-layer clearing 0.99587. The corpus
cannot tell us how much of that 0.41% is the centroid coupling, because the corpus objects are
primitives. **That is the point of the change: it removes a failure mode the corpus could not see.**

### 2.4 `presence` — measures the answer. Keep hard; change one excuse.

`gate_render.py:2295-2380`, bar `PRESENCE_MIN_AGREE = 0.98` (`:87`). Present-per-frame agreement
between ID pass and state, with four excuses: abstract occlusion (`occluded`, `:2145`), same-colour
cover (`:2238`), render occlusion capped at `RENDER_OCCLUDED_MAX_FRAC = 0.25` (`:94`, `:2316`), and
sub-resolution (`PRESENCE_MIN_AREA_PX = 12`, `PRESENCE_MIN_THICKNESS_PX = 1.0`, `:88-89`).

This is the purest answer mark in the file: counts and timings, read off the ID pass, which carries
no shading. Per-layer clearing 0.99850 — the best of the five. **Keep hard.**

One change: the 25% render-occlusion cap (`:2326`) is a v1 excuse that the natural staging will
exhaust. A jar in front of a tile, a rim of the pastry board across a domino — these hide an
answer body on *most* frames from an oblique camera, legitimately. For every binding with a
`geometry.npz` row, replace the cap with the **predicted** occlusion already implemented at
`gate_real.py:595-663` (`predict_visibility`) and applied for models at `gate_render.py:2674-2680`:
a frame the geometry predicts ≥50% hidden is not evidence; a frame it predicts clear and the ID pass
shows nothing is a FAIL. The plan-side refusal `blocked_occlusion`
(`real_predict.py:84-86`, `OCCLUSION_MIN_VISIBLE 0.5` / `OCCLUSION_MAX_HIDDEN_FRAME_FRACTION 0.02`)
already stops the unacceptable case before rendering.

### 2.5 `embodiment` — extend from `model:` to `proc:`. Hard.

`gate_real_unit.py:409-478`, quantities at `gate_real.py:692-736`, verdict at `:738-800`, bars at
`:545-563` (`cover ≥ declared − 0.10` floor 0.60; `extent ∈ [0.80, 1.25] × declared ratio`;
`outside ≤ 0.05` of the OBB hull grown 2 cells; layer fails when >2% of measured frames miss).

This is the mark that lets a rich object be rich. `extent` catches a wrongly scaled object (a size
change *is* an answer change); `cover` catches a body that is not on its footprint; `inside` catches
a body that is not where the geometry says. None of the three cares about bevels, coats, grain or
key light.

**Three changes:**

1. **Drop the `build != "model"` guard** at `gate_real_unit.py:416` and gate every binding that has
   (a) a `geometry.npz` row and (b) a descriptor with a **measured** `view_class`
   (`measured.gate_version` non-null and equal to the running `GATE_VERSION`). A `proc:` binding
   without that falls back to today's silhouette-with-declared-iou (§3.3) — never to a FAIL, which
   is what `gate_real_unit.py:434-441` does now.
2. **Fill the descriptors.** All 43 measured blocks carry `gate_version: null` and hand-asserted
   `cover = ratio = 1.000`. Run `measure_model.py` over every catalogue key on its own proxy at
   tilt 0/12/30 (`gate_real.py:495-544` interpolates in tilt) and write real values. **This is the
   critical path**: an embodiment bar derived from an assertion is not a measurement, and
   `unexpected_reason` (`gate_real.py:1053-1058`, `NOISE_EMBODIMENT = 0.05`) will flag every render
   against it.
3. **Declare overhang.** `BUILDER-BRIEF.md:63` currently forbids the thing the owner's rule
   protects: *"A handle, spout or overhang that leaves the footprint will fail both the smoke test
   and the silhouette gate. If the real object genuinely has one, model it within the footprint or
   choose another object."* That is a constraint making the scene less recognisable, so **the
   constraint changes**: add `footprint.<view>.overhang_frac` to the descriptor (measured by the
   same tool as `1 − |M ∩ F| / |M|`), let `extent` cover it (it is already a ratio band around the
   *measured* ratio, so a 1.18 teapot reads 1.18 and passes), and grow the `inside` hull by the
   declared overhang instead of the fixed `EMBODIMENT_HULL_GROW_CELLS = 2` (`gate_real.py:72`).
   The smoke test's 2 px allowance becomes `max(2 px, overhang_frac × footprint)`.

### 2.6 `identity` — new hard mark, ~25 lines.

Nothing in `gate_render.py` checks that a gated pass is *one object*. Today a detached lid, a
floating label or a part that lost `spec.pass_index` reads as a partly-present object and is caught
only by luck, and only at build time (`smoke/real_objects_smoke.py:446`). With layered construction,
booleans and emitted parts this becomes the most likely new defect class.

Add `identity` to `HARD_GATES_V2`: per gated layer, on every measured frame, the ID mask
`u.idpass.mask(f, col)` must have **exactly one 8-connected component** holding
≥ `1 − PARTIAL_BAD_MAX_FRAC` of the layer's pixels, on ≥ 98% of measured frames.
`real_object_shapes.connected_components` (`:885-900`) is the implementation and is already
unit-tested. Cost: one `cv2.connectedComponents` per layer per sampled frame at quarter resolution.
Layers whose *state* mask is multi-component (a scatter of dots bound as one layer, O-27) declare
`components_expected: n` in the binding and are compared to that.

### 2.7 `colour` when colour is the answer — hard, read off albedo.

See §3.1 for the mechanism (it is shared with the report). The hard subset is:
`colour_rule == "keep_exact"`, or `colour_rule == "keep_hue"` **and** `answer_bearing` **and** the
family's EvalKit evaluator keys on colour. Bars unchanged (`DE00_MAX_EXACT`, `HUE_MAX_DEG = 18.0`
at `:104`, `ACHROMATIC_MAX_CHROMA = 20.0` at `:107`). The change is the pixels, not the bar.

### 2.8 `asset_provenance` — hard, unchanged.

`gate_real_unit.py:480-511`, `gate_real.py:822-897`. Licence ∈ `ALLOWED_LICENCES` (`:82`), sha match,
attribution for CC-BY, `generated: false`. No pixels. Wave 0 of this campaign is procedural, so this
mark SKIPs for `proc:` and bites only when fetched models arrive.

---

## 3. The appearance report

A reported mark writes the same per-layer record it writes today — `status`, `value`, `threshold`,
`per_layer`, `expected`, `attribution` — into `record["appearance"]` instead of `record["hard"]`,
contributes to `record["appearance_failed"]` and to the selection margin
(`select_best.gate_margin`, `:107-138`), and **never to `record["verdict"]`**.

### 3.1 `colour` — off `DiffCol`, on colourable slots only

**Where it reads today.** `gate_render.py:2820-2916`. For a non-`model` build the pixel set is the
ID region eroded 1–2 cells (`:2834-2841`), from the **beauty frame**. For `keep_hue`, the surviving
pixels are `s ≥ pastel_sat_floor(t_s)` ∧ `v ≥ diffuse_val_floor(t_v)` ∧
`second_largest_channel < DIFFUSE_CLIP_LEVEL (250.0)` (`:2901-2909`, constant `:123`), and the frame
contributes nothing when fewer than `COLOUR_MIN_PIXELS = 6` (`:124`) survive.

**The brief's premise is right, and here is its size.** Of 273 failing colour layer-entries,
**55 (20%) carry `value: null` with the note "no diffuse-colour pixels (object lost its colour)"** —
that is precisely the starvation the brief predicts, already visible on *primitives*. A clear coat,
a glaze or a chrome bead will drive it up. Note the clip applies only to the non-emissive `keep_hue`
branch; `keep_exact` uses a different filter (`:2884-2887`) and the achromatic path uses
`achromatic_core` (`:422-454`) — worth stating so the fix is scoped correctly.

**The AOV already exists in the reader, not in the writer.** `gate_real.diffcol_frame`
(`:909-943`) looks for `<render_dir>/diffcol/<f:04d>.(exr|png)`;
`gate_real_unit.albedo_hue_distance` (`:252-289`) runs the identical hue read on it. Today it is
called **only for `model:` builds** (`gate_render.py:2917-2928`, guarded by `if model:`), the result
is `albedo_ok` (`:2558`, `:3176-3177`), and it is used only for attribution
(`gate_real.attribution_for`, `:1075-1103`). **And nothing writes the AOV**: `blender_engine.py`
never creates a `diffcol/` directory, so on every existing render `diffcol_frame` returns `None` and
the whole attribution branch is dead.

**v3 form.**

1. **Engine writes it.** `use_pass_diffuse_color = True` and a file output node for the 24 sampled
   frames only (`SAMPLE_FRAMES`, `:168`), to `<render_dir>/diffcol/<f:04d>.exr`. Cost is one extra
   AOV on 24 of ~50–200 frames; no extra sampling.
2. **Albedo becomes primary, beauty becomes attribution** — the exact inverse of today. `value` is
   the hue/ΔE00/chroma distance measured on `DiffCol`; the beauty read is recorded as
   `video_value`. `attribution` is then mechanical: albedo fails ⇒ `asset` (the material is wrong);
   albedo passes and video fails ⇒ `lighting` (HDRI tint, warm key, bounce, AgX/PBR-Neutral
   transform) — which under the owner's rule is **not a defect**.
3. **Colourable slots only.** Intersect with the material pass (`matpass == pass_index`, eroded
   `MATERIAL_ERODE_CELLS = 1`, `gate_real.py:899-907`), as the model path already does at
   `gate_render.py:2818-2828`. A `proc:` object must declare its colourable material slots the way
   `descriptor.colour.colourable` already does (`configs/bench500/objects/*.json`; 50 of 57 are
   `colourable: true`). Trim — tyre, glass, chrome, wick, rim, seam, pip — never enters the read.
4. **Drop `DIFFUSE_CLIP_LEVEL` from the albedo read.** Albedo has no specular, so the second-channel
   clip has nothing to protect against; keep it on the beauty (`video_value`) read.
5. `COLOUR_MIN_PIXELS = 6` stays, but on albedo a `keep_hue` body will rarely starve; when it does,
   the record says `starved: true` rather than FAIL.

### 3.2 `visibility` — a measurement, with the guarantee moved to compile time

**Where it reads today.** Two tests, chosen at `gate_render.py:2931` / `:3230`:

- **ring test** (`:2945-2965`, selected at `:2940`): `weber = |mean(luma[obj]) − mean(luma[ring])| / max(mean(luma[ring]), WEBER_FLOOR 0.02)` over a `VIS_RING_PX = 12` ring at a `VIS_GAP_PX = 3` gap, passing when `weber ≥ VIS_WEBER_MIN 0.06` or `de00 ≥ VIS_DE00_MIN 10.0`, on ≥ `VIS_MIN_FRAC 0.95` of frames. The brief is right that a **mean** over a ring at a 3 px gap swallows contact AO and a soft shadow — but this path produces only **171 of 659** failures.
- **thin-mark test** (`mark_visibility`, `:509-628`): 256 px view, chroma halved to imitate 4:2:0, per-cell p20 over 8 directions against bars `MARK_VIEW_DELTA_L 8.0` / `MARK_VIEW_CHROMA_DE00 25.0`, passing on `MARK_VIEW_MIN_DISTINCT 0.5` of cells. This produces **488 of 659** failures, at a per-mark rate of **0.9135** across 4,926 entries, and **68 of 88 families carry at least one thin answer mark.**
- A third path already exists and is the right one for a real body: the **v2 body test** (D16,
  `gate_render.py:2967-3040` + `gate_real_unit.body_verdict:321-401`), which excludes
  `shadow_poly` and the OBB hull from the neighbour set and adds a body-median rule for a hard key
  light. It engages when `body_test_applies` (`gate_real.py:181-187`): kind `solid` and
  `height_world ≥ 0.25 × footprint_world`. It is **not** `model:`-gated — it already works for
  `proc:`.

**v3 form.**

1. **Report, never veto.** The record keeps `distinct_fraction`, `median_delta_l`, `median_de00`,
   `median_weber`, `median_coverage`, `predicted_delta_l`, `measured_minus_predicted_l` and
   `attribution`. `status` becomes `OK` / `LOW` / `UNREADABLE` and feeds ranking only.
2. **The guarantee is design-time and already coded.** SPEC §4.3's three tiers are implemented:
   *(1) promote to solid* — `hoop`, `o_ring`, `rope`, `rod`, `tape_strip`, `push_pin` in
   `real_object_shapes.CATALOGUE`, gated as a body under §2.5 + the body test;
   *(2) light on dark* — the emissive-ink path, `presentation.mark_presentation:262-334`, `ink:
   "emissive"` at `:305-312`; *(3) mark + carrier* — `carrier_waived` / `rim_px` / `rim_rgb` /
   `plate_margin_px` / `plate_rgb` (`real_object_shapes.py:816-860`) applied at
   `real_compile.py:824-884`, with the refusal `blocked_carrier` at `:878`. The contrast predictor
   (`real_predict.py:29-30`, `CONTRAST_MIN_DELTA_L 20.0` / `CONTRAST_MIN_DE00 40.0`, applied at
   `real_compile.py:702-780`) refuses `blocked_contrast` before rendering, and it already applies
   the engine's auto-exposure gain (`real_predict.py:33-38`) so it judges the video, not the albedo.
   **The whole apparatus exists; what is missing is that the gate still vetoes on top of it.**
3. **Tier 3 must become rare, by count not by hope.** The compiler already records
   `presentation.v1_mark_risk` for tier-3 marks. Make the design validator
   (`scripts/natural2500/validate_designs.py`) refuse a design whose tier-3 mark count exceeds the
   budget §4 sets for that family.
4. **Widen the body test's reach.** Lower `BODY_HEIGHT_FRACTION` from 0.25 to 0.15 so a low tile,
   coaster or card takes the shadow-excluded body test rather than the ring test, and route every
   remaining `solid` with a `geometry.npz` row to the body test regardless of height.

### 3.3 `silhouette` — superseded by embodiment wherever a measured footprint exists

`gate_render.py:2695-2800` (aggregated at `:3356`); bars `SILHOUETTE_MIN 0.50` / `SILHOUETTE_MIN_EXACT 0.75` (`:97-98`),
`EXACT_FOOTPRINT_ARCHETYPES` (`:99`). The `proc:` routing at `:2636-2640` gives a *procedural
object* the exact 0.75 bar on the reasoning "a `proc:` solid's widest band IS its footprint" (D2) —
true for wave-0 primitives, false for a teapot, a jug, a domino with a brass pin, a bowling pin.

**v3 form:** `silhouette` reports, and for any layer with a measured descriptor footprint its
threshold is **the declared value**, not a constant: `max(0.50, declared_iou − 0.10)`, where
`declared_iou` is `descriptor.footprint[camera_mode].iou` — already surfaced as `expected`
(`gate_real.py:1013-1015`) and as `declared` (`gate_real_unit.py:518`). Today's catalogue declares
min 0.85 top-down / 0.80 oblique (`toy_car`); the new catalogue will declare lower values, and the
bar follows the object rather than the object following the bar. Where §2.5's embodiment runs,
silhouette is `SKIP` with the existing note (`gate_real.py:123`), extended from `model:` to any
build with measured `cover`/`ratio`.

Measured: silhouette is already the least active gate — 27 of 574 failures, 77% of its per-layer
entries SKIP.

### 3.4 `stability` — report until its noise floor is measured at 16 spp

`gate_render.py:3376-3410`; bar `STAB_P95_MAX = 0.02` (`:160`) on the p95 over frame pairs of the
p95 |Δ luma| over static 16 px blocks (`:1966-2017`), with movers dilated `STAB_DILATE_PX 16` /
`STAB_DILATE_DIAG_FRAC 0.04` (`:162-163`) and a 4 px fallback (`STAB_FINE_MIN_FRAC 0.02`, `:164`).
The v2 shadow exclusion is already wired in (`:1945`).

**The exposure is the sample count.** The campaign's plans render at **`samples: 16`,
`adaptive_threshold: 0.02`, `denoise: true`, `denoise_prefilter: "FAST"`, `bounces.max: 4`,
`view_transform: "Khronos PBR Neutral"`** (`outputs/blender-natural-2500-20260917/pilot-realv2/plans/*/*/*.json`).
16 spp with a per-frame (non-temporal) OIDN pass leaves residual denoiser variance that is
*uncorrelated between frames* — exactly what a p95 |Δ luma| over static blocks measures. The gate's
own noise column asserts `NOISE_STABILITY = 0.003` (`gate_real.py:94`) and its own docstring says it
"was never measured on [production grain]". The synthetic control is temporally **identical** by
construction (same `rng` state each frame, `gate_controls.py:657-662`, plan hardcodes
`samples: 1, denoise: False` at `:571-572`), so the harness has never seen grain at all.

**v3 form:** (a) report, not veto, until measured; (b) measure it — render one pilot scene at
16 / 32 / 64 / 256 spp with a fixed seed and record the p95 for each; (c) set
`STAB_P95_MAX = max(0.02, 3 × p95(16 spp))` and record `samples` and `denoiser` in the record so a
bar is never compared across sample counts; (d) add a grain control (§6).

---

## 4. The compounding arithmetic, done

`aggregate` (`gate_render.py:1492-1522`) takes the worst layer and FAILs the gate if any layer
fails; `record["verdict"]` is PASS only if every gate passes (`:3427`, `:3443`). So a candidate's
pass probability is `Π p_mark` and the bar each mark must clear is
**`p_required = target^(1/marks)`**.

**Mark counts, measured over 1,813 records** (a mark = one non-SKIP per-layer entry):

| | min | p25 | median | mean | p75 | p90 | max |
|---|---|---|---|---|---|---|---|
| gated layers / candidate | 1 | 6 | **11** | 19.4 | 19 | 45 | 209 |
| all five gates, measured marks | 3 | 23 | **36** | 66.8 | 62 | 149 | 803 |
| visibility marks | 1 | 4 | **7** | 13.0 | 12 | 27 | 193 |
| answer marks (placement+presence) | 2 | 12 | **21** | 38.0 | 38 | 90 | 418 |
| thin answer marks (1,098 of 1,813 records carry ≥1) | 1 | 1 | **2** | 4.5 | 5 | 11 | 40 |

**`p_required` at the campaign's mark counts:**

| marks | 1 | 4 | 7 | 11 | 22 | 36 | 66 | 150 | 330 | 686 |
|---|---|---|---|---|---|---|---|---|---|---|
| target 0.80 | 0.8000 | 0.9457 | 0.9686 | 0.9799 | 0.9899 | 0.9938 | 0.9966 | 0.9985 | 0.9993 | 0.99967 |
| target 0.95 | 0.9500 | 0.9873 | 0.9927 | 0.9953 | 0.9977 | 0.9986 | 0.9992 | 0.9997 | 0.99984 | 0.99993 |

**Per family (median measured marks; 88 families with records).** Median family: 37 all-marks,
`p_required` **0.9940** at target 0.80 and **0.9986** at 0.95. The tail:

| family | gated | vis marks | all marks | obs pass | p_req@0.80 | p_req@0.95 |
|---|---|---|---|---|---|---|
| G-136 | 173 | 163 | **686** | 64% | **0.99967** | **0.99993** |
| O-39 | 66 | 66 | 328 | 96% | 0.9993 | 0.99984 |
| G-41 | 77 | 67 | 293 | 40% | 0.9992 | 0.99982 |
| O-33 | 111 | 32 | 274 | 56% | 0.9992 | 0.99981 |
| O-25 | 60 | 35 | 172 | 31% | 0.9987 | 0.99970 |
| O-24 | 53 | 28 | 167 | 38% | 0.9987 | 0.99969 |
| O-38 | 56 | 24 | 159 | 40% | 0.9986 | 0.99968 |
| O-45 | 39 | 33 | 155 | 44% | 0.9986 | 0.99967 |
| G-140 | 52 | 21 | 150 | **0%** | 0.9985 | 0.99966 |
| O-22 | 59 | 20 | 146 | 40% | 0.9985 | 0.99965 |
| … | | | | | | |
| G-250 | 2 | 2 | 6 | 68% | 0.9635 | 0.9915 |

**Which families are arithmetically impossible.** The best mark on this instrument reads
**0.99850** (presence); nothing measured over 181,575 entries reaches 0.999 sustained. Taking
0.999 as the ceiling a deterministic geometric mark can hold:

- **Target 0.80, all five gates vetoing: 4 families are impossible** — **G-136, G-41, O-33, O-39**.
- **Target 0.80, answer gate only (placement + presence + embodiment + identity): 1 family** —
  **G-136** (344 answer marks; `p_required` 0.99935 at target 0.80).
- **Target 0.95, all five gates vetoing: 28 families are impossible** — G-136, G-140, G-15, G-168,
  G-189, G-202, G-24, G-25, G-3, G-41, O-18, O-19, O-22, O-23, O-24, O-25, O-27, O-30, O-32, O-33,
  O-36, O-38, O-39, O-45, O-49, O-5, O-60, O-85.
- **Target 0.95, answer gate only: 16 families** — G-136, G-140, G-168, G-202, G-24, G-25, G-41,
  O-22, O-23, O-24, O-25, O-33, O-38, O-39, O-45, O-85.

**Thin marks, the specific case the brief asks about.** At the shipped corpus's thin-mark rate of
**0.9135**, a family's thin marks alone cap its candidate pass:

| family | median thin marks | cap at p=0.9135 | p_required@0.80 |
|---|---|---|---|
| G-41 | 28 | **0.079** | 0.9921 |
| O-33 | 23 | 0.125 | 0.9903 |
| G-24 | 15 | 0.257 | 0.9852 |
| O-30 | 13 | 0.308 | 0.9830 |
| G-25 / O-23 / O-85 / O-38 | 10 | 0.405 | 0.9779 |
| G-15 | 9 | 0.443 | 0.9755 |
| G-140 / O-14 | 6 | 0.581 | 0.9635 |

**G-41, O-33, G-24, O-30, G-25, O-23, O-85, O-38 and G-15 cannot reach a 0.80 candidate pass while
their answer marks stay thin, at any staging quality.** The only levers are tier 1 (promote to a
solid: hoop, rope, rod, tape, pin — gated as a body) and tier 3's carrier. That is the number the
brief asks to exist before a render pass is commissioned, and it says: **promote or carry these nine
families' marks first, and do it in the design pass, not after the render.**

**Campaign yield, 2500 candidates,** using each family's median mark count:

| per-mark rate | all five veto | answer gate only |
|---|---|---|
| 0.99 | 62.3% (1,557) | 74.2% (1,854) |
| 0.995 | 76.7% (1,918) | 84.9% (2,122) |
| 0.998 | 88.9% (2,223) | 93.2% (2,330) |
| 0.999 | 94.0% (2,351) | 96.4% (2,411) |

**Reading.** Moving visibility, colour, silhouette and stability out of the veto is worth roughly
**+12 points of yield at p = 0.99 and +8 at p = 0.995** — 300 and 200 videos. The larger effect is
that the remaining marks are geometric, so their per-mark rate does not fall when the objects get
richer, which is the whole point. And the independence model above predicts a **66%** mean family
pass against an **observed 75.5%** — failures cluster within a candidate, so these numbers are
conservative, not optimistic. G-140's observed **0%** against a predicted 35% is not compounding at
all; it is a systematic defect and must be diagnosed before the campaign, not absorbed into a yield
estimate.

---

## 5. The diff list

**New version.** `gate_render.py:55-56` → `SCHEMA = "bench500-gate/v3"`,
`GATE_VERSION = "natural-v3.0"`. `hard_gates_for` (`:198-204`) gains a third branch; v1 and v2
records keep their tuples byte for byte so the 1,813-record corpus stays readable and comparable.

### The five most important diffs

1. **Split the record and add `--report-only`** — `gate_render.gate_unit:3422-3470`.
   `HARD_GATES_V3 = ("format", "technical", "placement", "presence", "embodiment", "identity",
   "colour", "asset_provenance")` and `APPEARANCE_MARKS = ("visibility", "silhouette",
   "colour_video", "stability")`. `record["hard"]` holds the first, new `record["appearance"]` the
   second; `record["verdict"]` is computed from `hard` alone, `record["appearance_failed"]` lists
   the rest. `--report-only` (default **on** for the first full pass) additionally forces
   `verdict: "PASS"` whenever only appearance marks fail and records `report_only: true`, so a
   render is never thrown away before a human has seen it. Consumers:
   `make_sheets.py:423` (`"eligible": verdict == "PASS"`) and `select_best.py:166`, `:265` need no
   change once the verdict is answer-only; `select_best.gate_margin:107` should rank on the
   appearance block.
2. **Route placement and presence to the footprint channel for every build, not just `model:`** —
   `gate_real.channel_for:1105-1121` (drop the `build == "model"` conditionals),
   `gate_render.py:2189`, `:2283`, `:2634`, `gate_real_unit.prepare_layers:80-95`. Add the
   second placement read (ID centroid vs `raster_quarter(geometry.hull(...))` centroid) in the
   `placement_layers` loop at `gate_render.py:2426-2560`. Everything it needs —
   `footprint_idpass` (`gate_real.py:391`), `Geometry.hull` (`:227`), `raster_quarter` (`:378`) — is
   already written and already exercised by the model path.
3. **Extend embodiment to `proc:` and make the descriptors real** —
   `gate_real_unit.embodiment_layers:416` (drop `if g.build != "model": continue`),
   `gate_real.declared_view:495` (require `measured.gate_version == GATE_VERSION`),
   `embodiment_bars:545` (add `overhang_frac` to the `extent` band and to
   `EMBODIMENT_HULL_GROW_CELLS`), and a run of `measure_model.py` over all 57 catalogue keys plus
   every new object, writing `measured.view_class` + `measured.gate_version`. Move
   `EMBODIMENT_COVER_MARGIN`/`FLOOR`/`EXTENT_RANGE` (`gate_real.py:68-71`) out of the module and
   into the descriptor as per-object fields with those as defaults.
4. **Write the `DiffCol` AOV and make it the primary colour read** — engine side in
   `blender_engine.configure_render` (near `:2301-2345`): `use_pass_diffuse_color` + a file-output
   node for the 24 sampled frames to `<render_dir>/diffcol/`. Gate side:
   `gate_render.py:2916-2930` (`if model:` at `:2916`, the call at `:2919`), remove that guard and swap the roles so `value` is the
   albedo distance and `video_value` the beauty distance; `gate_real_unit.albedo_hue_distance:252`
   gains `keep_exact` and achromatic modes; `gate_real.attribution_for:1075` becomes mechanical.
   Drop `DIFFUSE_CLIP_LEVEL` (`:123`) from the albedo path only.
5. **Bars become declared, not constant** — `gate_render.py:2636-2640` (`sil_thr` from
   `descriptor.footprint[view].iou` via `g.expected`, never a hardcoded 0.75 for `proc:`),
   `:97-99` (`SILHOUETTE_MIN*` become defaults), `gate_real.py:181-187` + `:65`
   (`BODY_HEIGHT_FRACTION` 0.25 → 0.15 and route every `geometry.npz` solid to the body test),
   `gate_render.py:75-76` (`LUMA_MIN`/`MAX` → the degeneracy rule of §2.2),
   `:160` (`STAB_P95_MAX` from the measured 16 spp floor).

### The rest

| change | anchor |
|---|---|
| `identity` mark (§2.6) | new block in `gate_unit`; `real_object_shapes.connected_components:885` |
| predicted occlusion replaces the 25% render-occlusion cap for any binding with geometry | `gate_render.py:2316`, applied at `:2672-2680`, `gate_real.predict_visibility:595` |
| `--predict` learns the v3 marks and emits the per-family `p_required` alongside `expected` | `gate_real_unit.predict_unit:597`, `gate_render.main:3627-3632` |
| design validator refuses a family over its tier-3 thin-mark budget | `scripts/natural2500/validate_designs.py`, budget from §4 |
| `BUILDER-BRIEF.md:63` overhang prohibition replaced by a declared `overhang_frac` | `docs/natural-2500/BUILDER-BRIEF.md`, `smoke/real_objects_smoke.py:426-447` |
| record `samples` / `denoiser` / `view_transform` in the gate record | `gate_render.py:3428-3460` |

### What must be re-gated

- **Nothing is re-rendered.** The v3 gate reads `video.mp4`, `idpass.npz`, `matpass.npz`,
  `geometry.npz` and `render.json`, all of which existing renders carry — **except `diffcol/`,
  which no existing render has.** So the albedo read is unavailable retroactively: on a render
  without `diffcol/`, `colour` falls back to the beauty read and records
  `colour_channel: "video_fallback"`.
- **Re-gate the full 1,813-record corpus under v3** before the campaign, into a parallel directory,
  and diff: every record whose v1 verdict was FAIL-on-appearance-only must become PASS, and no
  record that passed v1 may fail v3 on an answer mark. Any that does is a v3 bug, not a finding.
- **Re-measure all 57 descriptors** (§2.5) — `measured.gate_version` must equal `natural-v3.0` or
  embodiment refuses to use them.
- The 10 pilot plans under `outputs/blender-natural-2500-20260917/pilot-realv2/plans/` are the
  first v3 units.

---

## 6. Controls — what must pass before v3 is trusted

`gate_controls.py` (1,427 lines, 9 v1 rows) and `gate_controls_real.py` (782 lines, 11 v2 rows).
The verdict rule is `control_matrix:1162-1262`: a row is `ok` when the corrupted unit fails
**exactly** `baseline ∪ CONTROL_EXPECTATIONS[kind]`, plus at most `CONTROL_ALLOWED_EXTRA` (`:84`);
the `clean` row sets the baseline (`:1231-1236`). The test asserts the stricter equality
(`tests/test_bench500_gates.py:162-166`).

**Start here, before writing a line of v3: the 11 v2 controls have never run.** Nothing in the repo
passes `real_v2=True` (`SyntheticSpec.real_v2` defaults False, `gate_controls.py:110`); every test
fixture builds a v1 plan, so `plan_is_v2` is false and `V2_CONTROLS` is skipped entirely.
`gate_controls_real.py` has zero coverage. `docs/real-v2/gate-adaptation.md:291` said to run this
matrix before any 500-sample pass; it has not happened.

### Must pass before v3 is trusted

**Existing rows, re-run under v3** (all 9 v1 + all 11 v2), with expectations re-pointed at the new
split: `displaced` → `placement`; `missing` → `presence`; `recoloured` → `colour`;
`frame_count` → `format`; `black_frame` → `technical`; `flicker` → **appearance only**, verdict
still PASS; `invisible` / `faint_mark` → **appearance only, verdict still PASS** (this is the
regression test for the whole split); `model_missing` → `presence`; `model_shrunk` /
`model_offset` / `unplanned_occluder` → `embodiment`; `footprint_offset` → `placement`+`embodiment`;
`body_recoloured` → `colour`; `trim_recoloured` / `shadow_only` / `shadow_ring` → nothing (negative);
`licence_stripped` → `asset_provenance`.

### Seven new rows

| control | corruption | must fail | must not fail |
|---|---|---|---|
| **`specular_blowout`** (the brief's first request) | paint a broad specular sheet over ≥60% of the body in the **beauty** frame — every covered pixel's second-largest channel driven to 252, hue preserved in `DiffCol` | **nothing** (negative control): the albedo read is unaffected | `colour`. Its whole job is to prove `value` no longer comes from beauty pixels. Under **today's** gate this row FAILs colour with `value: null`, "no diffuse-colour pixels" — the same signature as 55 of the 273 measured colour failures, so the row reproduces a real defect before it fixes it |
| **`albedo_recoloured`** | +40° hue on the **`DiffCol`** pixels only, beauty frame untouched | `colour`, `attribution: asset` | `visibility`, everything else. The pair with `specular_blowout` proves the read moved rather than merely loosened |
| **`warm_key`** | multiply the beauty frame by a 3200 K tint (≈ +12° hue on a mid-saturation body); `DiffCol` untouched | **nothing** (negative control) | `colour`; record must carry `attribution: lighting` and a non-zero `video_value − value` |
| **`moulding_body`** (the brief's second request) | replace the proxy solid with one carrying a **declared** handle/spout/moulding: silhouette IoU against the state footprint 0.62, `extent` 1.18, overhang 0.15 of the footprint, descriptor measured accordingly | **nothing** | `silhouette` (reports 0.62 against a declared bar of 0.52, PASS), `embodiment` (extent 1.18 inside `[0.80, 1.25] × 1.18`), `placement` (both reads cancel the handle). Under today's gate this fails `silhouette` at the `proc:` 0.75 bar (`gate_render.py:2636-2640`) — that FAIL is the before-picture |
| **`moulding_overclaimed`** | the same body, but the descriptor declares `iou: 0.95`, `ratio: 1.00`, `overhang: 0` | `silhouette` **and** `embodiment` (extent) | `placement`, `presence`. Proves a declared bar cannot be used to wave anything through — the necessary companion to `moulding_body` |
| **`grain_16spp`** | add per-frame uncorrelated Gaussian noise at the σ measured from a real 16 spp + OIDN-FAST render (§3.4) to every pixel, static background included | **nothing** | `stability`. Until this row passes, `STAB_P95_MAX` is unvalidated against the campaign's own render settings |
| **`detached_part`** | move 12% of the target's ID pixels into a disconnected blob 30 px away, keeping total area and centroid | `identity` | `presence`, `placement`, `embodiment` (all four of which absorb it today) |

### Harness changes the new rows need

- `SyntheticSpec` (`gate_controls.py:94-110`) gains `real_v2=True` fixtures in CI (one line in
  `tests/test_bench500_gates.py:145`), plus `marks: int` and `grain_sigma: float`.
- **A multi-mark fixture.** `MARK_BINDING` is a single dict (`gate_controls.py:513-524`) and
  `mark_target` returns the first match (`:870-877`), so the harness carries **at most one answer
  mark** and cannot see compounding at all. Parameterise it to `marks ∈ {1, 6, 11, 36}` and assert
  the measured candidate pass matches `p^marks` — §4's arithmetic becomes a test rather than a memo.
- `render_synthetic_v2` (`gate_controls_real.py:324-473`) writes `diffcol/` so the albedo rows have
  something to corrupt; `_hue_shift` (`:542`) already does the shifting.
- Reuse: `_unpacked`/`_save_unpacked` (`gate_controls.py:1122-1141`), `_restat`
  (`gate_controls_real.py:507`), `_shift_q` (`:535`), `real.save_geometry`, `gr._kernel`.

**Acceptance.** v3 ships when: all 9 v1 rows, all 11 v2 rows and all 7 new rows are `ok` on the
`real_v2` fixture at all four camera classes; the 1,813-record re-gate shows no answer-mark
regression; and the 57 descriptors carry `measured.gate_version == "natural-v3.0"`.

---

## 7. Two risks this document does not close

- **G-140 passes 0 of 25 records** under the current gate, against an independence model predicting
  35%. That is a systematic defect, not compounding, and it is unexplained. Diagnose it before the
  campaign; a gate change that silently turns it green would hide it.
- **`diffcol/` cannot be recovered retroactively.** Every render made before the engine change reads
  colour off beauty pixels. If the first natural-2500 pass renders before the AOV lands, the colour
  answer-mark is measured on the wrong pixels for 2,500 videos and cannot be re-measured without
  re-rendering. The engine diff (#4) must land **before** the render pass, not with the gate.
