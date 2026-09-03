# Rendering realism: where we are, and what is actually left

Written 2026-09-03 on branch `rendering-route`. Covers the Blender path only — the
first-frame-edit and v2v routes are `natural-alt-ff` and `natural-frontier-v2v`.

## 1. What the renderer already does

`scripts/themes/render_real_variants_blender.py` is ~9,100 lines covering 14 families and
96 variants. It is further along than "a Blender script" suggests, and the things it
already gets right bound what is worth doing next.

| Already in place | Where |
|---|---|
| Cycles with a **12/4/4/12** bounce budget (transmission ≥12, or a prism renders black facets) | `configure_render` |
| **AgX** view transform, gated off for colour-answer families | `apply_view_transform` |
| HDRI image-based lighting, 25 maps, per-variant assignment and strength calibration | `setup_world_hdri` |
| A **physically sized sun** (0.526° angular diameter, so penumbrae are real) | `add_sun` |
| Scanned **PBR** materials, 34 sets, UV repeat derived from world span so grain is life-size | `mat_pbr` / `surface_material` |
| A **lens/sensor chain**: chromatic aberration, barrel distortion, fog-glow bloom, vignette | `build_camera_response` |
| **Perspective** camera with a long lens — ortho is a diagram projection and out of distribution | `setup_camera_and_lights` |
| Curvature-driven **edge wear**, fine scratches, per-instance hue/roughness jitter | `apply_surface_wear` |
| Infinigen organics for hedges and maize; answer-safe **set dressing** with a proven clearance test | `scatter_dressing` |
| Foliage **translucency** via a mixed Translucent BSDF | `apply_foliage_translucency` |

Answer preservation is by construction throughout: paths, reflections, refraction rays and
topple angles are reconstructed analytically from the stored latent state, never estimated
from pixels.

## 2. What the last round measured

Four arms were built and judged. Three of the four results were negative, and they are
worth stating plainly because they constrain what to try next.

| Arm | Result |
|---|---|
| `--wear` | Marginal; where measurable it went the **wrong way** |
| 2AFC realism probe, arm-vs-arm | **Position-dominated** — the judge picked image A in 53/60. `ab=0.0, ba=1.0` balances to 0.500, which reads as "no difference" but is "no measurement" |
| Infinigen organics | **Split** — corn improved, hedge regressed |
| Set dressing | Answer-safe and confirmed so by unit test; visually **marginal** |
| Foliage translucency | Physically correct, **nullified by the rig** (see below) |
| `--motion-blur` | **Withdrawn.** Verified on final frames, where nothing changed; frame 0 changed by 1.98% with two dominoes already toppled. The final frame is what gets SCORED, the first frame is what the model is GIVEN |

The pattern across those rows: every intervention operated on **materials**, and the thing
actually limiting the renders was **light**.

## 3. The finding that reorganises the list

Three separate disappointments have one cause.

`add_sun` places the sun at **54° elevation, 135° azimuth**. The key and fill area lights
sit at `(-4.5, -3.0, 9.0)` and `(4.5, 2.5, 7.0)` — both above, both on the camera's side.
There is no light anywhere behind the subject. **Every light in this renderer is a front
light**, and a three-point rig missing its third light is the one lighting error that no
material work can compensate for.

Measured on the five-family renders, 90th-percentile HSV saturation:

| carrier | kind | sat p90 |
|---|---|---|
| watercolour paper | reflective | 121 |
| tie-dye fabric | reflective | 140 |
| stained glass | **transmissive** | **52** |
| lighting gels | **transmissive** | **63** |

Less than half. A stained-glass roundel front-lit is a dark disc; the same roundel with a
lamp behind it is the saturated colour the evaluator is looking for. The same explanation
covers foliage translucency reading null — correct physics with no light on the far side
has nothing to transmit — and it predicts that O-18 (refraction) is affected too, since
both O-17 and O-18 are transmissive families.

## 4. What the literature says is missing

Two independent sources converge on the same short list, and our renderer has one of the
top items at **zero**.

- **Rounded edges.** "Razor-sharp edges look artificial no matter how good the textures
  are"; rounded edges "introduce highlights that define planes, divide surfaces and add
  volume." Blender's manual prices the Bevel *shader* node at ~20% render time and notes it
  perturbs shading only. We have chunky `add_box(bevel=0.05)` chamfers — 6 px at our
  framing, which reads as a design choice — and nothing at the sub-pixel scale that
  produces a real edge highlight.
- **Shadow gradient.** Already handled: the sun is physically sized and the area lights are
  large discs.
- **Surface imperfection.** Already handled by `apply_surface_wear`, which varies roughness
  as well as albedo.
- **Consistency across cues.** "CGI looks fake when its parts disagree… one weak cue can be
  forgiven; several mismatches create the synthetic feeling." This is the argument for
  fixing lighting before adding more material detail.

## 5. What was built this round

Three passes, all shading- or lighting-side, none of which can move a silhouette.

### `--micro-bevel`
A `ShaderNodeBevel` chained *ahead of* whatever already drives each Principled BSDF's
Normal input, so a scanned material's normal map keeps working and the two compose. Default
radius 0.006 world units — about half a pixel at the standard framing, i.e. a highlight
rather than a visible chamfer. Chosen over a Bevel *modifier* specifically because it
**cannot move a silhouette**, so answer-bearing geometry keeps its exact pixel footprint.

### `--back-light`
Two fixtures, because "behind" means different things to a near-nadir camera:

- a **kicker** at 20° elevation on the far side of the subject, for every family — the
  missing third light;
- a **light table** for `O-17` and `O-18`: a thin emissive diffuser slipped under the
  transmissive elements, which is how such a sample is actually photographed.

The light table is placed from the **measured** underside of the transmissive geometry
(`transmissive_floor()` finds it by Transmission Weight, not by object name) and **refuses
to place itself** if the clearance is not there. O-17's roundels sit at z=0.05 with 0.03
thickness, so their underside is at 0.035 and a 10 mm panel fits with room to spare.

### Sensor grain
Added to the lens chain. A denoised path trace is not merely clean, it is cleaner than any
photograph can be — flat regions come out at literally zero variance. 3.5% amplitude,
centred on zero so it adds and removes light equally rather than lifting the blacks.

## 6. New domains

Three worlds, six variants, chosen to break a bias the owner named on 2026-08-30: ranking
families by evaluator transferability had silently selected for static scenes whose answer
is a drawn annotation, and eight families built that way had no motion at all.

| Family | Variant | World |
|---|---|---|
| O-24 | `lego_bricks` | LEGO |
| O-24 | `circuit_cards` | factory |
| O-39 | `lego_maze` | LEGO |
| O-39 | `aquarium_maze` | aquarium |
| O-17 | `lego_plates` | LEGO |
| O-15 | `lego_arena` | LEGO |

**Why LEGO earns its place** beyond being asked for: it is simultaneously highly saturated,
hard-edged and geometric — the register the *abstract* frames already sit in — while being
an unambiguously real, mass-produced, heavily photographed object. Every other natural
staging we have built moves away from the abstract look to buy realism. This one keeps the
look and buys realism anyway, which makes it a useful control against the hypothesis that
gains come from "looking more like a photograph" in general.

Implementation notes worth keeping:

- Proportions are the real part numbers (8 mm stud pitch, 4.8 mm stud diameter, 1.8 mm stud
  height), expressed as **ratios against pitch**. "Reads as LEGO" is carried almost entirely
  by stud pitch relative to brick size; get that ratio wrong and it reads as generic knobbly
  plastic however good the ABS shader is.
- O-24's studs go on the **top** face, not the side. A brick stood on its end carries studs
  sideways, but O-24's camera looks along −Y at the row's narrow faces, so side studs would
  be invisible at frame 0 — and frame 0 is what the model is given. A studded **baseplate**
  carries the domain cue instead, and is guaranteed in shot.
- `lego_maze` and `lego_arena` lay bricks in **running bond**, each course offset half a
  brick. A stack of aligned joints reads as a repeated texture rather than as assembled
  parts; the offset is the entire difference.
- `aquarium_maze`'s water slab thickness is an **answer-preservation parameter**, not a look
  parameter. Refraction through a flat slab displaces everything seen through it laterally.
  Computed at this framing for the worst incidence the frame corner reaches (~20°):

  | thickness | worst lateral shift |
  |---|---|
  | 0.12 | **1.35 px** |
  | 0.90 | 10.13 px |
  | 1.50 | 16.89 px |

  EvalKit's bar is 30 px, so a full-depth column would not fail outright — it would spend a
  third of the tolerance on a decoration. A thin surface slab above the tallest planting
  buys the same tint, specular and caustics for 1.35 px, and keeps objects out of the medium
  so nested-dielectric artifacts do not arise.

## 7. How the new passes are being judged

`scripts/themes/measure_render_upgrades.py`, on paired renders differing only in the flags:

- **Saturation** over coloured pixels, for the back-light. The prediction is specific and
  falsifiable: `stained_glass` should move off 52 toward its reflective siblings' 121–140.
- **Edge-band contrast** for the bevel — local contrast measured *only* in a narrow band
  around detected edges, because a bevel's whole visible effect is an edge highlight and
  global contrast would be swamped by the scene.

Both read `final_frame.png`, never a probe render: an earlier verification here passed on an
uncompressed probe and failed through h264, because chroma subsampling severs thin features
that survive in the source.

## 8. What is still not done

- **Realism is still asserted, not measured, at the whole-image level.** The 2AFC probe is
  position-dominated arm-vs-arm and needs either a stronger judge or a vs-reference design
  with real photographs.
- Matched natural GT videos; a natural-domain EvalKit detection layer and its validation
  battery; then the paired runs.
- The two gaps named before this round are still open: **no T3 predicted-null family** (add
  `O-8`) and **no recolour control arm**. Without both, a uniform shift cannot be told from
  a pipeline artifact.
- `book_row` uses `Paper001` (white paper), so it reads as blank slabs rather than books.
  Fixing it means adding varied spine colours to a family whose evaluators key on colour —
  an owner call, not a unilateral one.
