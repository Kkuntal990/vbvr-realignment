# real-v2 pilot — review sheet

**Scope.** The ten stagings of `docs/real-v2/SPEC.md` section 5: five families × sample `00000`
× two domains, from the cards in `configs/bench500/pilot/<F>.json` (schema `bench500-card/v2`).
One block per staging says what the reviewer looks at and what would settle the question that
staging was built to answer (the "what the owner learns" column of SPEC section 5). The reviewer
agent works from four inputs per staging: `video.mp4`, `gates/<F>/00000/<d>.json`,
`plans/<F>/00000/<d>.json` and the compile report. Nothing here is a taste call about the
answer: answer preservation is by construction from `state.json`, and the sheet only asks the
reviewer to confirm the construction happened (the bound layers are the recovered ones) and to
judge the *look* and the *physical honesty* of the world.

**Verdict per staging:** `ACCEPT` / `REJECT` / `OWNER-CALL`, each item below marked pass or fail
with the frame index it was seen on. An `OWNER-CALL` names the section 6 question it feeds.

## 0. Checks every staging shares

1. **Compile report.** The plan is `ready`, or its refusal is one of section 4.2's
   (`blocked_contrast`, `blocked_dynamics`, `blocked_scale`, `blocked_heading`,
   `blocked_occlusion`, `blocked_carrier`, `blocked_footprint`) with its predicted numbers
   written out. Read `scale.metres_per_px`, `scale.frame_m`, `scale.anchor_element`,
   `surface_class` and `surface_fallback`. A refusal is a *result*, not a bug, when the numbers
   say what the card's `notes` predicted.
2. **Answer preservation by construction.** Every answer-bearing element's binding names its
   `object`/`kit`, an `archetype` of `proc:<key>`, and a `pass_index`; no answer element is an
   anonymous decal fallback (`binding_report.answer_elements_without_layers` empty, no
   `fallback: true` on an answer layer). The gate JSON's `placement`, `presence`, `colour` and
   `visibility` records on those layers carry `expected` and `channel`; a pass further from
   `expected` than the noise column (placement 2.8 px, hue 4°, embodiment 0.05) is marked
   `unexpected_pass` and must be explained before it is trusted.
3. **Physically possible in the depicted world** (the section 6.3 question). Movers are moved by
   something the environment provides (a cue strike, an air film, a gantry, a fly bar, a plotter
   head, a line-marking robot); nothing teleports; a *placed-between-frames* solid (G-158's
   hoops, O-22's solved card) is stop-motion — say whether that counts.
4. **Identity lives outside the play area.** The play surface carries only the bound state
   layers: no seams, grout, planks, studs, air holes, logos or number spots inside it; the frame
   kit starts beyond the rim; the two signature props, wear and the surround are what name the
   place.
5. **Look.** Does the frame read as the named place at first glance, and does each procedural
   object read as the named thing (a billiard ball, a puck, an O-ring, a doughnut)? A "no" on a
   procedural class is the wave-2 trigger (SPEC section 1) and is recorded per object.
6. **Provenance.** No generative image anywhere; PBR sets are the CC0 index; `render.json.models`
   is empty (wave 0 binds no mesh).

## 1. O-15 — ball bounces N times (motion; the owner's billiards)

**What the owner learns:** whether an 8-ball clears green cloth (predicted ΔE00 ≈ 40, at the
bar) or the compiler must fall back to ivory; how a thin growing trail reads on C and on P.

### 1A `o15_billiards_green_cloth` — `billiards_table` / C / top_down

- **Compile report.** `surface_class: C` with `presentation.predicted_delta_l` /
  `predicted_de00` on `e_ball` (the L* 25 charcoal 8-ball against the L* 40 cloth predicts
  ΔL* ≈ 15, ΔE00 ≈ 40). If `surface_fallback: blocked_contrast` appears the cloth is the
  registry's ivory P (L* 90): that is the section 6.2 `OWNER-CALL` (ivory cloth, or lift the ball
  to L* 30 charcoal). `frame_m` ≈ 1.95 m (0.057 m over a ~15 px ball at 512 px); anchor `e_ball`.
- **Ball.** Satin (roughness 0.35) black sphere, no number spot, no clear-coat highlight; its
  centroid sits on the recovered track (placement ≤ max(6 px, 1.5 % diag)); its *shadow* is not
  what the visibility gate read as the ball (the D16 body test excludes `shadow_poly`). At each
  rebound the ball touches the cushion nose, not the wooden rail.
- **Cushions (`cushion_rail`).** Stand on the recovered rect at its exact footprint — no gap and
  no overlap between the abstract wall line and the cushion face; pockets at the corners and
  long-side midpoints, sight diamonds on the long rails, the cue along the bottom rail, the
  chalk cube and smudges near the head rail (answer hues are black/orange/red, so the blue
  chalk cube is *not* dropped).
- **Trail (`chalk_trail`).** Orange chalk grows behind the ball and never ahead of it; the stroke
  is grown to ≥ max(3 px, 0.5 % of the long side); carrier waived (ΔL* ≈ 30) so no rim; this is
  the v1 thin-mark path — read the `visibility` record (`v1_mark_risk: true`) and note whether
  the ~55 % per-mark clearing held here.
- **Stop dot (`chalk_dot`).** Present only from its birth frame, on the ball's top by paint
  order, never on the cloth beside it.
- **Arrow (`chalk_arrow`).** Frame 0 only; gone on frame 1; not merged into the trail although it
  shares the hue.
- **Failure signatures.** Cloth weave visible at pixel scale (the 1.2 m tile must be
  sub-resolution); the ball reading as a grey disc rather than a sphere; the trail vanishing
  under the ball's shadow; a rail casting a shadow onto the play area at the rebound.

### 1B `o15_air_hockey_white` — `air_hockey_table` / P / top_down

- **Compile report.** `surface_class: P`; `frame_m` ≈ 2.2 m from the 63.5 mm small-table puck
  the card declares (the descriptor's 76.2 mm ice puck over ~15 px would land at 2.6 m, outside
  `air_hockey_table` [0.8, 2.5]). The validator warns that `led_dot` declares D only: the LED's
  local ground is the black puck, so the contrast predictor, not the surface class, decides —
  record its predicted numbers.
- **Puck (`hockey_puck`).** Matte black low cylinder (L* 25 floor), footprint = the recovered
  disc, no printed logo; glides without a shadow that could be read as a second body.
- **Rails (`table_rail`).** On the recovered rect exactly; goal channels only in the short-end
  rails of the *frame kit*, never cut into the bound rail; the mallets, scoreboard box and LED
  strip live in the margins.
- **Trail (`marker_trail`).** Orange felt-tip under the puck; on P the rim carrier is waived
  only because ΔL* ≈ 25 clears the bar — confirm the plan says `carrier: none` and the
  `visibility` record still passes; compare its legibility with 1A's chalk on green: this pair is
  the "thin trail in both" comparison.
- **Stop marker (`led_dot`).** A red LED in the puck lighting at the final rebound (SPEC calls it
  an emissive device; PILOT pins the key under `light`) — it must ride the puck, not sit on the
  table, and be lit only from its birth frame. Its local ground is the black puck, not the white
  top.
- **Arrow (`chalk_arrow`).** Frame 0 only; the air film scatters it at launch — check it is
  simply absent from frame 1, not fading.
- **Failure signatures.** Air holes or a printed centre line inside the play area; the white top
  blowing out (technical gate luminance ≤ 0.92); the orange trail reading pale against white
  (if it does, that is the section 6.7 evidence for "thin marks on P are D-only").

## 2. G-3 — stable sort of two shapes × three sizes (overlap family X)

**What the owner learns:** flat-item stacking when pieces pass over each other; a P and a D
world for pastel pieces.

### 2A `g3_baking_tray_cookies` — `kitchen_counter` / P / top_down

- **Compile report.** The plan must be `needs_plugin` → compiled on the `rigid_pieces` state
  (six rigid templates, no vanish/appear at the covers); every piece binds `cookie_kit` with
  `bindings[].kind: flat_item`; `size_m.variability: continuous` is honoured (three sizes per
  shape, 2.2× spread) — a `blocked_scale` here means the kit's size range is wrong, not the card.
  `anchor_element: e_disc_blue` (three instances — the card assumes the largest, 188 px, at
  0.09 m → `frame_m` ≈ 0.49 m in kitchen_counter [0.4, 2.0]; the median instance would give
  0.73 m — the report must say which instance set the scale). `e_outline_dark` is deliberately
  unbound (the plugin merges the stroke; no kit has a polyline member): it must not surface as
  a decal fallback, and if the plugin state still carries a stroke layer it is listed in
  `unbound`, absorbed by its piece. Pastel icing on quartz (L* 88): light blue (108,180,252) L* ≈ 71 and light orange
  (252,180,108) L* ≈ 78 fail ΔL* 20 and rely on ΔE00 ≥ 40 — if `surface_fallback:
  blocked_contrast` moves the domain to the registry's D (honed black granite), that *is* the
  "P world for pastel pieces" answer: record the predicted ΔE00 per piece.
- **Pieces.** Round cookie / square cracker / triangle chip, one thickness, icing in the
  recovered hue, dough edge dark (the abstract outline). Corners and tips stay crisp (type is read
  from the silhouette in 00003-class samples); no bevel rounds a square toward a disc.
- **Stacking.** Frames 19–77: where paths cross the later-painted piece rides *over* the earlier
  one by a card thickness (`in_pocket` paint-order stacking); the small blue disc disappears
  entirely under the large one around frame 48 exactly as the state says; no piece pops, welds
  or shows a side wall that pushes its silhouette off its footprint.
- **Motion.** Straight lines, constant speed, a dead stop at frame 78 — no easing; frames 0–18
  and 78–95 are a static hold.
- **Identity.** The baking-tray frame-kit variant (tray rim beyond the play area), chopping
  board, knife block, mug and crumbs in the margins; nothing on the tray but the biscuits.
- **Failure signatures.** A visible tray seam or perforation inside the play area; icing sheen
  reading as a highlight larger than the descriptor's `highlight_fraction`; the mint/blue hues
  drifting > 18° (the hue gate) under a warm HDRI (`warm_ok` must be false here).

### 2B `g3_craft_mat_foam` — `craft_table` / D / top_down

- **Compile report.** `surface_class: D` (mat L* 14); every piece `foam_cutout_kit`, continuous
  sizes, `anchor_element: e_disc_blue` at 0.10 m (frame ≈ 0.55 m on the largest disc,
  ≈ 0.8 m on the median one — the report says which). No contrast fallback expected: every
  pastel is > L* 55 against L* 14.
- **Pieces.** 5 mm EVA foam cut-outs, matte, pastel native; the dark backing is the abstract
  outline (visible only as the cut edge); corners crisp.
- **Stacking / motion / holds.** Same three checks as 2A; foam over foam must read as one sheet
  over another, not as two sheets fused into one colour.
- **Identity.** Cutting-mat grid *omitted* (no grid layer binds it); the plotter head parked in
  the top margin is the visible mover; paint pots are dropped (colour family), tape roll and
  craft knife in the margins.
- **Failure signatures.** Mat grid lines inside the play area; specular sheen on the foam;
  the mid-move blobs in the ID pass not matching six passes (the plugin's per-frame paint order
  is what the engine must stack by).

## 3. O-22 — blocks world, side view

**What the owner learns:** the side-view backdrop rule (identity from the floor slab and the
margins only); a gantry / fly-bar story for hands-free moves; whether printed letters read
(section 6.8).

### 3A `o22_workbench_wood_blocks` — `workbench` / P / side

- **Compile report.** `camera.mode: side`, `surround.board: false`; the backdrop is the play
  surface the gates sample (plain painted wall in class, L* 86, chroma 8). Anchor `e_block`
  (`wood_block`, 0.04 m fixed over the 37 px short side of 00000's 56×37 px blocks);
  `frame_m` ≈ 0.52 m (workbench [0.4, 2.0]). The blocks are rectangles the extractor labels
  `rect`/`polygon` (the letter is a notch in the fill), so the card widens
  `footprint.side.class`; the box is still built from the recovered polygon. The contrast case
  to watch is the **yellow block** (228,204,12), L* ≈ 82 against the L* 86 backdrop: ΔL* 4, so it
  passes only on ΔE00 — if the compiler downgrades to the registry's D rubber mat, record
  `surface_fallback` and the predicted ΔE00.
- **Blocks (`wood_block`).** Painted rectangular blocks (56×37 px) in the five hues, matte,
  bevel small enough that the silhouette holds (silhouette gate at the exact 0.75 bar);
  `e_target_block` blocks identical and static; each moving block is keyframed on its
  lift-carry-drop track with no hand, hook or gripper in frame (the gantry rail lives in the
  top margin).
- **Letters (`printed_card` on the block face).** The state's own glyph mask as dark matte ink
  on a small white label whose plate carrier shares the letter's `pass_index`, riding the block
  on every frame (the card declares `dynamics.translate` because the descriptor's default is a
  card lying still); legible at native size, ~12 px (section 6.8: if these read poorly, the
  near-black/near-white glyph families need a per-family call). Check the plan's binding kind
  and that the letter resolves to one mask.
- **Platform (`bench_lip`), divider (`rod`), headers and counter (`label_card`).** On the
  recovered lines exactly. Per the registry a `label_card` is a plaque in the element's colour
  (dark grey) with the header printed on it in a free colour — a look item to note, not a gate
  item; the counter's print changes at the recovered frames without a cut.
- **Solved text (`printed_card`).** Green on white, appears fully formed at its birth frame (a
  card placed between frames — the section 6.3 stop-motion question in its mildest form).
- **Failure signatures.** A pegboard, shelf or shadow line inside the play area of the backdrop;
  the floor slab reading as a second horizon; blocks casting shadows onto the backdrop that the
  D16 body test mistakes for the body.

### 3B `o22_stage_road_cases` — `theatre_stage` / D / side

- **Compile report.** D; backdrop a plain black cyc; anchor `e_block` (`stage_crate`, 0.6 m over
  the 37 px short side) giving `frame_m` ≈ 7.8 m (theatre_stage [3.0, 14.0]). Every text element
  — letters, headers, counter, solved — is `led_sign` (`kind: light`), because `label_card` and
  `printed_card` stop at 2 m frames and are not hosted by the stage; the letter panel rides the
  case with `dynamics.translate` declared, as `led_dot` rides the puck in 1B.
- **Road cases (`stage_crate`).** Rectangular cases (56×37 px) with coloured laminate panels in
  the five hues (all saturated on L* 8 — no contrast risk); the lit letter panel (`led_sign`)
  rides each case; flown on the recovered tracks by the fly bar in the top margin — no visible
  cable is required, but nothing may enter the play area.
- **LED signs (`led_sign`).** The set labels are static; the move counter (dim blue-grey)
  updates at the recovered frames; the green solved sign (up to ~5 m wide, an LED banner)
  lights fully formed at its birth frame — emissive ink on D is the section 4.3 rule-2 path;
  compare its legibility with 3A's printed card (light vs print).
- **Platform (`deck_edge`), divider (`rod`, widened to a truss section at stage scale).** On
  the recovered lines; spike-tape marks, wagon track, stage weight and cable run only in the
  margins.
- **Failure signatures.** The black deck and black cyc merging into one plane with no floor
  edge (the floor slab must read); a graded warm HDRI shifting the yellow/orange pair (`warm_ok`
  false for a colour answer); LED bloom closing the gap between a sign and a case.

## 4. G-206 — identify the only pentagon

**What the owner learns:** side count preserved by construction under two very different scales
(0.85 m vs 6.4 m frames); a growing ring as light vs as paint.

### 4A `g206_craft_mat_foam_polygons` — `craft_table` / D / top_down (SPEC section 2.4)

- **Compile report.** D (the pastel distractors, e.g. (228,228,204) L* 90, forbid P — a P
  attempt would be `blocked_contrast`); anchor `e_pentagon` with `size_m.nominal` 0.10 over
  00000's ~195 px pentagon → `frame_m` ≈ 0.53 m (SPEC section 5's 0.85 m assumed a ~120 px
  pentagon); `led_ring` bound as `kind: light`.
- **Pieces (`foam_cutout_kit`).** Every piece is the recovered polygon extruded 5 mm — count the
  sides on the pentagon and on each distractor against the state polygons; no bevel or foam
  softness rounds a heptagon toward a disc; the union `polygon|triangle|square|disc` resolved
  to the member of each layer's class (check `bindings[].object` per layer). **The extractor
  labels 00000's pentagon `disc`** (thick fill, high circularity): confirm the member it resolved
  to was built from the recovered polygon, not a lathe disc — a disc-for-pentagon destroys the
  answer and must fail the silhouette gate at 0.75.
- **Ring (`led_ring`).** Red emissive ring projected from the plotter head; grows from a point
  at the pentagon's centre to just enclose it and then holds; while small it overlays the
  pentagon fill and is *not* absorbed into it; hue within 18° of red, no bloom past the stroke.
- **Failure signatures.** Mat grid inside the play area; the ring stepping instead of growing
  smoothly; the emissive ring's glow lifting the mat's L* around it enough to fail the pastel
  pieces' visibility.

### 4B `g206_sign_yard_blanks` — `parking_lot` / D / top_down

- **Compile report.** D asphalt (L* 14); anchor `e_pentagon` (`sign_blank_kit`, the 0.9 m
  36-inch blank — 0.75 m lands the frame at 3.9 m, under parking_lot's 4 m floor) → `frame_m`
  ≈ 4.7 m, 9× staging A on the same footprint; `paint_ring` bound as `kind: mark` with
  `carrier: none` (red L* 50 on L* 14 predicts ΔL* 36) and `v1_mark_risk: true`. The card
  declares `dynamics.scale` (a ring drawn outward grows) and a 2.5 cm marker line; if the
  compiler refuses either, that is the drawn-vs-scaled ambiguity of section 4.3 to settle, not a
  staging fault.
- **Sign blanks.** Pentagon = school-crossing, triangle = yield, square/diamond = warning, disc =
  round blank, hexagon/heptagon = polygon blank, laid face-up, matte solid hue; side counts
  match the state polygons exactly; blank thickness one value for all.
- **Ring (`paint_ring`).** Painted progressively by a line-marking robot — the robot itself must
  stay out of the play area (a paint line appearing with nothing drawing it is the honest
  "accept as drawn" case of the family-assignment table); compare with 4A: this pair is the
  light-vs-paint comparison; read both `visibility` records side by side.
- **Identity.** Kerb strips, bay ticks, wheel stops, bollards, one parked car per side margin
  ≥ 1.0 out (procedural `toy_car` until the wave-1 meshes — section 6.5 asks whether that is
  acceptable for a first review), grass verge, oil stains in the margin only; sun ≥ 50° with the
  car down-sun.
- **Failure signatures.** Bay lines inside the play area (no grid layer binds them, so none may
  appear); a car shadow reaching the play area; the red paint desaturating under the sun (hue
  gate); asphalt scan tiles repeating visibly at 0.44 units.

## 5. G-158 — ring every hollow point (Group D, T3 negative control)

**What the owner learns:** the min-over-marks wall on a family with up to eight answer rings,
with every ring a *body* instead of a decal; a T3 control the theming should not help.

### 5A `g158_workbench_pucks_rings` — `workbench` / P / top_down

- **Compile report.** P birch (L* 86); anchor `e_solid_point` (`hockey_puck`, 0.0762 m over the
  64 px points) → `frame_m` ≈ 0.61 m; the O-ring's outer diameter is fixed to the puck's (every
  point shares one diameter); `hoop` (74 px = 0.088 m) bound as a solid (`kind: solid`,
  promoted under section 4.3 rule 1), so *no* `v1_mark_risk` on the answer rings — every one is
  gated as a body.
- **Pucks / O-rings.** Black pucks on the recovered disc footprints; black O-rings on the
  recovered ring footprints with the bench visible through the centre — the cord follows the
  ~2 px outline and is never thickened; the two must be told apart by the hole alone (same
  colour, same diameter), exactly as the abstract.
- **Hoops.** A red silicone ring appears fully formed around one O-ring every 15 frames, bottom
  hollow point first, and stays; the ~2 px gap between hoop and O-ring survives; no hoop ever
  circles a puck; final frame shows every O-ring ringed. Placed between frames = stop-motion:
  the section 6.3 `OWNER-CALL` in its clearest form.
- **Gates.** Four bodies of red on birch: read the min over the four hoops' `placement`,
  `silhouette` (0.75) and `colour` (≤ 18°) — the "min-over-marks wall" is whether the worst
  hoop passes, not the mean.
- **Failure signatures.** A hoop's shadow closing the gap to the O-ring; an O-ring's cord
  reading as a filled disc at viewing scale (then hollow binds as solid and the answer is
  destroyed); bench grain or a rule tick inside the play area.

### 5B `g158_baking_tray_donuts` — `kitchen_counter` / P / top_down

- **Compile report.** P quartz (L* 88); anchor `e_hollow_point` (`donut`, 0.095 m over the 64 px
  points) → `frame_m` ≈ 0.76 m; `e_solid_point` on `cookie_kit` (disc member) fixed at the same
  0.095 m; hoops as solids. **Expected tension:** the abstract wall is ~1.8 px of a 64 px point
  (fill 0.11), far thinner than any doughnut — the torus must follow the stroke, so a
  `blocked_footprint` or a silhouette miss on `e_hollow_point` is the honest result, not a card
  defect; record it.
- **Cookies / doughnuts.** Black-glazed round cookies on the disc footprints (L* 25 floor); dark
  glazed rings on the ring footprints with the tray visible through the hole; if the doughnut
  reads as a thin glazed ring rather than a doughnut, say so — that is the procedural-look
  question for this class.
- **Hoops.** Red silicone cake rings, same placement/gap/order checks as 5A.
- **Identity.** The baking-tray frame-kit variant; chopping board, knife block, mug, crumbs in
  the margins; no crumbs on the tray.
- **Failure signatures.** Glaze sheen giving the black cookies a highlight that the achromatic
  colour gate reads as chroma; the red cake ring's hue drifting warm under a kitchen HDRI; the
  tray rim entering the play area.

## 6. Owner decisions the pilot feeds (SPEC section 6)

| section 6 item | staging(s) that produce the evidence | what settles it |
|---|---|---|
| 6.2 green cloth vs the 8-ball | 1A | the compile report's predicted ΔE00 on `e_ball` and whether `surface_fallback` fired |
| 6.3 stop-motion as a legal world | 5A, 5B (placed hoops), 3A (placed solved card) | the reviewer's "physically possible" verdict on a solid appearing between frames |
| 6.5 cars only as dressing | 4B | whether a procedural `toy_car` in the margin is acceptable for the first review |
| 6.7 thin growing marks on P | 1B (marker trail), and 1A / 4B for contrast on C and D | the four `visibility` records on `chalk_trail`, `marker_trail`, `led_ring`, `paint_ring` |
| 6.8 near-black glyphs on coloured bodies | 3A, 3B | legibility of the printed / stencilled letters at native size |
| 6.1 placement defect (G-136-class offset) | every staging | `expected 0, measured N` placement rows across all ten — a constant offset is the plan-geometry defect, not a staging fault |

## 7. Verdict record (one per staging)

```jsonc
{"key": "o15_billiards_green_cloth", "verdict": "ACCEPT | REJECT | OWNER-CALL",
 "compile": {"status": "ready", "surface_fallback": null, "frame_m": 1.95},
 "by_construction": true,               // every answer element bound to a proc: object with a pass_index
 "physically_possible": true,           // section 0.3; false names the impossible event and its frame
 "identity_outside_play_area": true,    // section 0.4
 "look": {"place": 4, "objects": {"billiard_ball": 5, "chalk_trail": 3}},   // 1-5; < 3 on a class = wave-2 trigger
 "gates_failed": [],                    // gate names, with the layer and frame
 "unexpected_passes": [],
 "owner_call": null,                    // "6.2: ..." when the verdict is OWNER-CALL
 "notes": ""}
```
