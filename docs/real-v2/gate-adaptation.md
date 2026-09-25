# Real-v2 gates — what the deterministic gates measure when the objects are real

**Scope.** This section changes `scripts/bench500/gate_render.py` (gate version `2026-09-16.1`,
schema `bench500-gate/v1`) for plan bindings whose archetype is a **real model**
(`model:<asset_id>`, the new archetype the staging section adds). Every other archetype — the 20
primitives, decals, liquids, beams — keeps the v1 gate **byte for byte**, so a plan may mix a real
bowling ball with a decal ring and the v1 calibration (G-219, G-136, G-140, O-27 …) is not lost.
Answer preservation stays *by construction from the recovered state* (position, size, colour,
presence per frame): the gates only verify that the render embodies that state, never that it
looks right. No gate value below is a matter of taste; §7 says where each one is derived from.

**The one-sentence design.** A real object is checked on **three evidence channels** instead of one:
a *footprint* channel (pure geometry from the engine: where the model's ground contact actually
is), an *object* channel (today's object-index pass: where its silhouette is) and a *material*
channel (Cycles' material-index pass: where its colourable body is). Position, size and presence
are read on the footprint, embodiment on object-vs-footprint, colour on the material region, and
visibility on the whole body against true ground with the object's own shadow excluded. Silhouette
IoU against the abstract outline is **not measured for models** — a car is not a rectangle and the
answer never depended on it being one.

## 1. What breaks today, measured against the v1 code

| v1 gate (code) | rule today | breaks on a real object because |
|---|---|---|
| `placement` (`gate_unit`, `homs`, `plane_homography` offset `height_world/2` or ray-compensated 0) | ID-pass centroid within `max(6 px, 1.5 % diag)` (21.7 px at 1024²) of the projected state centroid | the object channel's centroid is the *silhouette* centroid: a 30°-tilted car's roof is tens of px from its footprint; ray compensation slides a tall model off the ground (floats, shadow detaches) |
| `silhouette` (`SILHOUETTE_MIN` 0.50 / 0.75 exact) | centroid-aligned IoU(ID mask, warped state mask) | a car on a `rect` track reads ~0.6, a bowling pin on a `disc` ~0.5, a LEGO brick with studs ~0.8 — none of it answer-relevant |
| `colour` (`HUE_MAX_DEG` 18, diffuse filters) | hue on `footprint ∩ ID region`, eroded 1 px | tyres, glass, chrome and the shadowed underside are in the ID region; a red car reads 40 % black/grey pixels and the saturation-weighted hue survives only by luck |
| `visibility` ring + `mark_visibility` | 12 px ring outside the ID region; thin-mark test at 256 px | the ring lands in the contact/cast shadow, so a light object on a pale ground reads *high* contrast for a wrong reason and a dark object on a dark ground reads none; the "mark" of a real object is the object |
| `presence` (`RENDER_OCCLUDED_MAX_FRAC` 0.25) | ID present ⇔ state present; render-occlusion excused ≤ 25 % of frames | a tall neighbour legitimately hides part of a body from an oblique camera on every frame; the excuse caps out and FAILs correct physics — while a model that never rendered (asset missing) also reads absent and must FAIL |
| `stability` (`STAB_DILATE_PX` 16 / 4 % diag) | p95 luma change of static 16 px blocks outside movers grown by 16 px | a moving object's cast shadow is longer than 16 px and sweeps "static" blocks; a glossy ground carries its reflection |

Parallax, silhouette shape, trim colour, contact shadow and depth occlusion are **expected
consequences of realism**. Missing model, wrong scale, wrong hue on the body, an answer element
hidden that the abstract shows, and a body indistinguishable from its ground are **answer changes**.
The v2 gates separate the two by construction rather than by threshold tuning.

## 2. Evidence channels the engine must write (all deterministic, one render)

| file | schema | content | cost |
|---|---|---|---|
| `idpass.npz` | `bench500-idpass/v1` (unchanged) | object index (`IndexOB`) per frame, quarter-res masks, `count/centroid/bbox` per `pass_index`. Every mesh part of a model (body, wheels, glass, studs) carries the layer's `pass_index` (today's `runtime.primaries()` loop) | 0 (exists) |
| `matpass.npz` | `bench500-idpass/v1` layout, key `material` | material index (`IndexMA`, `view_layer.use_pass_material_index`) per frame: every *colourable* material of a model gets `material.pass_index = layer pass_index`; trim materials (tyre, glass, chrome, rope, wick …) keep 0 | 0 (same render, one more EXR channel) |
| `geometry.npz` | `bench500-geometry/v1` (new) | per frame, per model pass, projected through the recorded camera: `footprint_poly[f,p]` (the proxy polygon = the state polygon under the object's world matrix, on the plane), `obb_base[f,p,4,2]`, `obb_top[f,p,4,2]`, `shadow_poly[f,p]` (OBB top corners projected along `world.sun.direction` onto the plane, hulled with the base; sun disabled ⇒ base grown by `0.5·height_world`), `anchor_depth[f,p]` (camera distance of the base anchor). Computed from transforms only, never from pixels | ~0 (numpy) |
| `diffcol/` | EXR per sampled frame (`SAMPLE_FRAMES` = 24 only) | `DiffCol` AOV (`use_pass_diffuse_color`): lighting-free albedo. **Diagnostic only** — attributes a colour failure to material vs lighting | small |
| `render.json` | `bench500-render/v1` + `models[]` | per model binding: `asset_id`, `asset_sha256`, `licence`, `attribution`, `anchor_mode: base` (no ray compensation for models), `scale_world`, `heading_rule`, `view_class` (`0|12|30` deg tilt bucket used for declared values), `colourable_materials`, `trim_materials` | 0 |

The footprint channel needs no second render: the proxy polygon is exact geometry, and the object
channel ties it to real pixels through the embodiment gate (§3.3) — a recorded camera that did not
render the frame would put the model's mask off its own footprint polygon.

## 3. The v2 gates, one by one

Frame sampling, black/white-frame exclusion, `format` and `technical` are unchanged. For model
bindings the per-layer record gains `channel`, `expected`, `declared` and `attribution` (§7).

### 3.1 `placement` — footprint channel, v1 code path, threshold unchanged

*Measures* the centroid of `footprint_poly` rasterised at quarter resolution (an `IdPass` built by
`cv2.fillPoly`, so `load_idpass`-derived `count/centroid/bbox` come for free) against the state
centroid through `plane_homography(offset = 0)` — the footprint lies **on** the plane, so the
height offset and the ray-compensation branch in `homography()` are bypassed for models.
*Threshold* `max(6 px, 0.015·diag)` as today. The speck, stroke, partial and unmeasurable rules run
unchanged. *Why*: this isolates the plan/compiler geometry — the "identical across unrelated
worlds" 8.7/22 px error on G-136/00000 stays visible here and nowhere else, which is the point: a
footprint placement failure is *never* the asset's fault.

### 3.2 `presence` — footprint channel **and** object channel

Two reads per frame, both required:

| read | rule | FAIL means |
|---|---|---|
| footprint | `footprint_poly` exists ⇔ state present, agree ≥ 0.98 (v1 excuses: state occlusion ≥ 0.90, sub-resolution ≤ 25 %) | the engine did not keyframe the object as the state says |
| object | on every frame the footprint exists and `predicted_visible(f) ≥ 0.5` (§3.6), the object mask must hold ≥ 12 px inside `footprint_poly ∪ obb hull`; agree ≥ 0.98 | **model not rendered** (asset failed to load, scaled to nothing, sunk below the ground, `pass_index` lost on a sub-mesh) |

The v1 `excused_render_occluded_frames` cap (25 %) is replaced for models by the *predicted*
occlusion of §3.6: a frame the geometry predicts hidden is not evidence; a frame it predicts visible
and the object channel shows nothing is a FAIL. Non-model bindings keep the v1 cap.

### 3.3 `embodiment` — new gate, object channel vs footprint channel

The model must *be* its footprint. Per sampled frame with `predicted_visible ≥ 0.5`:

| quantity | definition | bar | source of the bar |
|---|---|---|---|
| `cover` | `|M ∩ F_vis| / |F_vis|`, M = object mask, F_vis = footprint cells not predicted-occluded | `≥ declared_cover(view_class) − 0.10`, floor 0.60 | asset descriptor, measured once per model per view class (§4) |
| `extent` | `|M| / |F|` | within `[0.80, 1.25] × declared_ratio(view_class)` | asset descriptor |
| `inside` | `|M ∖ hull(obb_base ∪ obb_top grown 2 cells)| / |M|` | `≤ 0.05` | geometry only |

Gate value = worst of the three normalised to its bar (same `aggregate` badness rule). Frames
with `cover` under bar: FAIL if more than `PARTIAL_BAD_MAX_FRAC` (2 %) of measured frames.
*Why each bar is certain for a correct build*: `declared_cover/ratio` are measured with **this
same code** on the model rendered alone on its own proxy at the three view classes, so a correctly
scaled, correctly anchored model reproduces them to within alpha-threshold and quarter-cell noise
(< 0.03 on a 100-cell footprint); the 0.10 / 25 % bands are 3–8× that. A 0.6× bowling ball reads
`extent` 0.36 — far outside; a car built 5 % of the width off its footprint reads `cover` ≈ 0.55
against a declared 0.85. A state track whose `area` grows (O-31, G-131) grows `F` per frame, so a
model that does not rescale fails `extent` on exactly the frames the state changed size.

### 3.4 `silhouette` — SKIP for models, v1 for everything else

Per-layer status `SKIP`, note `"real model: embodiment carries shape"`. The v1 IoU keeps running
for decals, slabs, tiles and the 16 other primitives whose footprint *is* their silhouette.

### 3.5 `colour` — material channel

*Pixels*: `matpass == pass_index`, intersected with the object mask, eroded one quarter cell
(edge mixing), on frames where the abstract shows ≥ 50 % of the layer (v1 `visible_centroid` rule)
**and** `predicted_visible ≥ 0.5`. The v1 diffuse filters (`pastel_sat_floor`,
`diffuse_val_floor`, second-channel clip < 250, emissive branch for lamps) apply unchanged.
*Rule*: `keep_hue` hue ≤ 18°; `keep_exact` ΔE00 ≤ 8 (the body keeps today's `exact_material`
emission mix, so O-17/O-16/O-52-class colour-is-the-answer families are unchanged); achromatic
targets chroma ≤ 20 on the v1 core-half rule.
*Extra read*: `colourable_share = |matpass ∩ M| / |M|` must be `≥ 0.5 × declared_colourable(view_class)`
— a body whose paint got assigned to the tyres, or a model whose body material fell back to the
engine's default grey, has the right hue on the wrong pixels or no pixels.
*Attribution* (recorded, not gated): the same hue read on `DiffCol` over the same pixels. Video
fails and albedo passes ⇒ `attribution: lighting` (HDRI tint, coloured bounce, tone transform);
albedo fails ⇒ `attribution: asset`. Trim pixels (windows, tyres, chrome) never enter the read:
the "trim recoloured" control in §8 must **not** fail this gate.

### 3.6 `occlusion` — predicted from geometry, applied to the other gates, refused at compile time

Per frame, for answer element *i*: `hidden_i(f)` = share of `footprint_poly_i` covered by the
projected OBB hulls of models with smaller `anchor_depth` (nearer the camera), plus the v1 state
occlusion. `predicted_visible = 1 − hidden`. Rules:

- **compile time** (`compile_plans.py`, no render): an answer-bearing footprint with
  `predicted_visible < 0.5` on more than 2 % of its frames ⇒ plan `status: blocked_occlusion`.
  The abstract twin shows it; a natural twin that hides it has changed the item. Cameras and
  heights are chosen under this constraint, not measured against it afterwards.
- **gate time**: `presence`, `embodiment`, `colour`, `visibility` read only frames with
  `predicted_visible ≥ 0.5` and use `F_vis`. A frame hidden *beyond* prediction (object mask
  present but `cover` low on a frame predicted clear) is an embodiment FAIL — something unplanned
  (dressing, a shadow-casting prop) is in front of the answer.

Partial occlusion below these bars is recorded (`hidden_frac` per frame) and is not a defect.

### 3.7 `visibility` — body-against-ground at viewing scale, shadow excluded

For models the thin-mark test never runs (a model is never `presentation.mark`). The body test
reuses `mark_visibility` with different inputs, on the 256 px view:

| input | v1 mark test | v2 body test |
|---|---|---|
| `mark` | projected state mask of a stroke | object mask `M` (coverage ≥ 0.5 per cell — a body fills its cells, so no dilution and no reference-clip relaxation is needed) |
| `support` (never a neighbour) | grown stroke, halo, merged arcs, ID region | `M ∪ shadow_poly ∪ every other pass's mask ∪ obb hull`, grown 1 cell |
| `exclude` | same-abstract-colour passes | same (v1 `same_colour_cells`) |
| neighbours | nearest unblocked cell 2–6 cells away, 8 directions | same — by construction these are now **true ground** cells beyond the object's own shadow |
| cell distinct | p20 over directions: ΔL* ≥ 8 or ΔE00 ≥ 25 | same bars |
| frame reads | ≥ 50 % of cells distinct | ≥ 50 % of cells distinct **or** body-median vs neighbour-median ΔL* ≥ 8 / ΔE00 ≥ 25 (a large body under a hard key light has a lit and a shadowed side; the median carries the albedo separation the plan designed) |
| verdict | ≥ min(0.95, reference) of frames | ≥ 0.95 of measured frames, no reference relaxation |

*Why certainty is possible here and was not for thin marks*: the plan carries a **predicted**
separation (`presentation.predicted_delta_l`, `predicted_de00`) computed from the asset's albedo L*
(descriptor), the ground's `expected_rgb` and the plan's exposure; the compiler must reach
**ΔL* ≥ 20 or ΔE00 ≥ 40** (2.5× / 1.6× the bars) for every answer body or pick another ground
(`blocked_contrast`). The gate then reports `measured − predicted`; |Δ| > 10 L* is a
`attribution: lighting` note even on a PASS. The G-43 trade (a near-black and a near-white answer
on one ground) is solved by chroma: a neutral ground at L* 50 gives ΔL* ≥ 25 to both, and any
answer body at L* 40–60 must be chromatic (chroma ≥ 30 ⇒ ΔE00 ≥ 25 against neutral grey) — the
compiler checks this per family from its own palette, per §1 finding 1 of the reseed doc.

### 3.8 `stability` — v1 rule, wider exclusion

p95 ≤ 0.02 unchanged. The moving-object exclusion adds `shadow_poly` of every pass that changed
between the two frames, grown as today, so a sweeping cast shadow is not flicker. Ground finish
`mirror`/wet is already a `ground_hazard`; inside the play area it stays refused at compile time,
so reflections of movers never reach this gate.

### 3.9 `asset_provenance` — new hard gate, no pixels

Every `render.json.models[]` entry: `licence ∈ {CC0-1.0, CC-BY-4.0, CC-BY-3.0}`, `asset_sha256`
equals the descriptor's and the file's, `attribution` non-empty for CC-BY, `source_url` present,
descriptor `generated: false`. FAIL otherwise. Cost nil; it is the rule "assets must be CC0/CC-BY
with recorded provenance" made mechanical, the way `validate_cards.py` makes the card rules.

## 4. What the gates read from the asset descriptor (owned by the asset section)

Fields the gate consumes, all **measured by `scripts/bench500/measure_model.py`** — the model
rendered alone on its proxy (disc/rect/polygon of the classes it accepts) at the three view
classes (tilt 0°, 12°, 30°; the plan's tilt is bucketed to the nearest, and values are
interpolated linearly in tilt), 4 spp, quarter-res ID + material passes, **through
`gate_render`'s own functions** so declared and measured values share one instrument:

| field | per | meaning | example (top-down) |
|---|---|---|---|
| `cover[view]` | view class | share of the proxy footprint the silhouette covers | sphere 0.99, brick 0.98, car 0.85, pin 0.55 |
| `ratio[view]` | view class | silhouette area / footprint area | sphere 1.00 (1.15 at 30°), car 0.88, cone 0.60 |
| `colourable[view]` | view class | share of the silhouette on colourable materials | sphere 1.0, car 0.62, LEGO 1.0 |
| `albedo_lab` | model | mean CIELAB of the colourable materials at unit tint | — |
| `anchor` | model | base point placed on the state footprint centroid; models are **never** ray-compensated | — |
| `accepts` | model | proxy shape classes (`disc`, `rect`…) and the footprint axis the model's length follows | car: `rect`, long axis |
| `roughness_min` | model | lowest roughness on a colourable material; the compiler refuses < 0.35 on answer-bearing bodies | — |
| `licence`, `source_url`, `sha256`, `attribution`, `generated` | model | §3.9 | — |

## 5. Verdict semantics — answer changed vs consequence of realism

| observation | v1 | v2 | class |
|---|---|---|---|
| silhouette IoU vs state 0.55 on a car | silhouette FAIL | not measured; embodiment PASS | realism |
| top-face centroid 35 px off the footprint at 30° tilt | placement FAIL | placement PASS (footprint channel) | realism |
| tyres/glass hue 90° from body | colour FAIL or lucky | colour PASS (material channel) | realism |
| contact + cast shadow darkens the ring | visibility wrong sign | excluded via `shadow_poly` | realism |
| moving car's shadow crosses static blocks | stability FAIL | excluded | realism |
| neighbour hides 30 % of a body from an oblique camera on every frame | presence FAIL (cap) | `predicted_visible` 0.7 ⇒ measured on the visible part | realism |
| neighbour hides ≥ 50 % of an answer body on > 2 % of frames | presence FAIL late, after a render | plan `blocked_occlusion` before rendering | **answer changed** |
| model missing / scaled to nothing | presence FAIL | presence FAIL (object read) | **answer changed** |
| bowling ball 0.6× its disc; brick not rescaled when the track grows | may pass silhouette 0.5 | embodiment FAIL `extent` | **answer changed** (size is a state quantity) |
| body hue 30° off under warm HDRI | colour FAIL | colour FAIL, `attribution: lighting` | **answer changed** |
| body albedo equals ground albedo | visibility FAIL if ring happens to see ground | visibility FAIL, `predicted_delta_l` would have refused the plan | **answer changed** |
| CC-BY model without attribution | not checked | asset_provenance FAIL | **not shippable** |

## 6. The compounding rule and the certainty budget

`aggregate` takes the worst layer, so a candidate with N answer elements passes a gate with
probability p^N. Measured on the first pass: median 6 marks, mean 7.5, max 42; per-mark visibility
clearing 49–55 % ⇒ 1–3 % of candidates.

| N | p for 90 % candidate pass | p for 99 % |
|---|---|---|
| 1 | 0.900 | 0.990 |
| 6 | 0.983 | 0.9983 |
| 8 | 0.987 | 0.9987 |
| 42 | 0.9975 | 0.99976 |

A per-element pass rate near 0.998 is not a tuning target; it is what you get only when a correct
build lands **far** from the bar and the measurement noise is bounded. The budget per gate:

| gate | bar | correct-build expected value | bounded noise sources | margin |
|---|---|---|---|---|
| placement (footprint) | 21.7 px @1024 (8.1 @384) | 0 (same camera, same transform) | quarter-cell rasterisation ≤ 2.8 px; polygon simplification ≤ 1 px | ≥ 2.9× at 384, 7× at 1024 |
| presence (object read) | ≥ 12 px inside hull | model area (≥ 24 px by `MIN_MEASURABLE_AREA_PX`) | alpha threshold 0.5 on the rim | 2× at the smallest gated size, ≥ 10× typical |
| embodiment cover | declared − 0.10 | declared | rim cells ≤ 0.03; interpolation in tilt ≤ 0.02 | 2–3× |
| embodiment extent | ± 25 % of declared | declared | same ≤ 5 % | 5× |
| colour hue | 18° | 0° (albedo = target; PBR-Neutral transform; ground chroma < 10 so no coloured bounce) | HDRI tint after the plan's white balance ≤ 4°; specular at roughness ≥ 0.35 removed by the clip/value filters | ≥ 4× |
| colourable share | 0.5 × declared | declared | ≤ 0.05 | 2× |
| visibility body | ΔL* 8 / ΔE00 25 on 50 % cells, 95 % frames | plan design ΔL* ≥ 20 / ΔE00 ≥ 40 | shading ± 10 L* across the body (median rule absorbs), 4:2:0 chroma at half res (bars were calibrated on it) | 2.5× / 1.6×, plus the median alternative |
| stability | 0.02 | ~0.003 (denoised static blocks) | codec | 6× |
| provenance | exact | exact | none | ∞ |

Thin decal marks that remain in a real world (G-43's painted box, a chalk ring) keep the v1 mark
test and its 55 % per-mark reality — which is why the staging section is asked to promote every
answer mark that can be an object (rope ring, cone, flag, tape roll) to a model, where the budget
above applies. The gates cannot fix a thin mark; they can only measure it honestly.

## 7. Round-trip discipline — every gate value is derivable before the render

| gate | expected value comes from | measured value comes from |
|---|---|---|
| placement | state centroid × `plane_homography(render.json camera, offset 0)` | `geometry.npz.footprint_poly` |
| presence | state `present[f]`, `occluded()`, predicted occlusion (plan geometry) | `footprint_poly` exists; `idpass` count inside hull |
| embodiment | descriptor `cover/ratio[view]`, `F_vis` from state + OBBs | `idpass` mask vs rasterised `footprint_poly` |
| colour | state `frame_rgb[f]` (through recolour events) | video pixels on `matpass == pass_index` |
| visibility | plan `predicted_delta_l / predicted_de00` (asset albedo, ground `expected_rgb`, exposure) | video at 256 px, neighbours outside `support` |
| occlusion | state masks + `obb_*` + `anchor_depth` | — (prediction only; a mismatch surfaces as embodiment) |
| stability | 0 | video static blocks outside movers ∪ `shadow_poly` |
| provenance | descriptor | `render.json.models[]` + file sha |

Two mechanisms enforce it:

1. **`gate_render.py --predict`** — runs on state + plan + descriptors + `render.json` geometry with
   no video and no ID pass, and writes the `expected` block of every per-layer record. A candidate
   whose measured value passes but sits further from `expected` than the noise column of §6 gets
   `notes: unexpected_pass` — it passed for a reason the plan did not design (a hidden model whose
   footprint is fine, a body lit by something the plan does not know about). Unexpected passes are
   ranked last by `select_best.py`, never selected first.
2. **One instrument for declared and measured.** `measure_model.py` imports `gate_render` and
   calls the same `mark_visibility`, `rgb_to_lab`, `warp_state_quarter` and rasteriser. A change to
   a gate function invalidates every descriptor (descriptors record `gate_version`; a mismatch is a
   provenance FAIL until re-measured).

Attribution is recorded per failing layer: `plan` (footprint placement, blocked occlusion/contrast
that slipped through), `engine` (footprint poly disagrees with the object mask, model missing),
`asset` (albedo/colourable/cover off the descriptor), `lighting` (video hue or contrast off while
albedo and prediction agree). One defect, one owner — the v1 principle, with two more owners.

## 8. Controls (`gate_controls.py` v2 rows; the v1 nine stay)

| control | corruption (video and/or passes) | must fail | must not fail |
|---|---|---|---|
| `model_missing` | object + material masks emptied, `footprint_poly` kept | presence | placement |
| `model_shrunk` | object + material masks eroded to 0.6× area about their centroid | embodiment (extent) | placement, presence |
| `model_offset` | object + material masks shifted 5 % of width; footprint kept | embodiment (cover, inside) | placement |
| `footprint_offset` | `footprint_poly` shifted 5 %; masks kept | placement, embodiment | — |
| `body_recoloured` | +40° hue on `matpass` pixels only | colour | visibility |
| `trim_recoloured` | +40° hue on object-mask pixels **outside** `matpass` | — (negative control) | colour |
| `invisible_body` | body pixels take the ground's median colour, shadow kept | visibility | colour if achromatic ground; else attribution only |
| `shadow_only` | ground inside `shadow_poly` darkened 30 % | — (negative control) | visibility, stability |
| `unplanned_occluder` | a neighbour's mask painted over 60 % of an answer footprint on 10 % of frames | embodiment | presence |
| `licence_stripped` | `render.json.models[].licence` removed | asset_provenance | everything else |

The matrix rule stays: a row is `ok` when it fails exactly the baseline plus its target set; a
negative control is `ok` when it fails exactly the baseline. First run it on the engine fixture with
the three models in `/outputs/theme-real-v3-workspace/assets/theme-real-v3` before any 500-sample pass.

## 9. Schema, version, migration

- Gate schema `bench500-gate/v2`, `GATE_VERSION = "real-v2.0"`. `HARD_GATES` adds `embodiment`
  and `asset_provenance`; `silhouette` stays in the tuple (v1 layers). Per-layer records add
  `channel`, `expected`, `declared`, `attribution`, `predicted_visible_frames`.
- Inputs: `load_unit` also loads `matpass.npz`, `geometry.npz` and `diffcol/` when present; a
  model binding without `geometry.npz` is FAIL on placement/presence with note
  `"geometry.npz missing"` (mirrors today's `idpass.npz missing`).
- Reuse: `IdPass`/`load_idpass` (build one from rasterised polygons), `warp_state_quarter`,
  `mark_visibility`, `visible_centroid`, `box_distance`, `aggregate`, the diffuse filters. New code
  is the rasteriser, the OBB occlusion predictor (~80 lines), the embodiment block and `--predict`.
- `select_best.py`: unchanged verdict logic; `unexpected_pass` sorts after clean passes.
- Interface doc §6 gets this file's §3 tables verbatim; §5 gains the three files of §2.

## 10. Risks this section cannot close alone

- **Heading.** A `disc` track has no angle; a car needs one. The compiler's `heading_rule`
  (motion direction, smoothed) is a staging decision; the gates are heading-blind by design
  (footprint proxy is the state disc) — a car driving sideways passes every gate. If heading is
  ever answer-bearing (it is not in the 34 stageable families), add an `orientation` read on the
  OBB.
- **Three models.** Every bar in §3.3/§3.5 is relative to descriptor values; with 3 models the
  descriptor tool is the critical path, not the gates.
- **Non-rigid state tracks** (O-75 liquid, O-31 growth) stay primitives; a model bound to a
  morphing track is refused at compile time (`accepts` excludes `region`).
- **Placement defect.** §3.1 keeps exposing the world-independent 8.7/22 px error; it is a
  `PIXEL_CENTRE`/offset-class bug in the plan or engine transform and belongs to the plan-compiler
  section. The footprint channel will read it identically across worlds, which is the correct
  signature, and `--predict` will show it as `expected 0, measured 8.7` on every candidate.
