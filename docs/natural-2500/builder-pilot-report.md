# natural-2500 — builder pilot report

**2026-09-17.** Twelve procedural objects, one per shape class, built against
[`BUILDER-BRIEF.md`](BUILDER-BRIEF.md) and the construction bullets in
`outputs/blender-natural-2500-20260917/allocation/object_work_order.md`, plus the helper port
they all stand on. Everything below was measured, not estimated.

| where | what |
|---|---|
| `scripts/bench500/rich_geometry.py` | the ported helper layer (new, 850 lines) |
| `scripts/bench500/real_object_shapes.py` | 12 catalogue entries + the pure-numpy generators |
| `scripts/bench500/real_objects.py` | 12 `RealObject` subclasses + registration |
| `configs/bench500/objects/*.json` | descriptors, now carrying `overhang_frac` |
| `tests/test_real_objects.py` | 21 new Blender-free test functions, 45 cases (86 total, all passing) |
| `scripts/bench500/smoke/real_objects_smoke.py` | 12 scenarios, 2 new footprint classes, declared-overhang check |
| `scripts/bench500/smoke/pilot_probe.py` | new: one object per 512 px image, three-quarter view |
| `outputs/blender-natural-2500-20260917/smoke-pilot/` | `objects.json` (52/52 ok) + `probes/*.png` |

## What the helper port cost

**About a day's work for one module, and it paid for itself inside the first three objects.**
`rich_geometry.py` carries fourteen helpers lifted from
`../vbvr-realignment/scripts/design_previews/`: `rounded_outline` / `rounded_prism`
(`v2_assets.py:75`), `recesses` (`:170`), `bevel` (`:68`), `surface` (`:99`), `wood` (`:121`),
`paper_sheet` (`:948`), `lathe` / `tube` / `text` (`render_designs.py:233`, `:203`, `:218`) and
`srgb` (`:57`), plus five that the port forced into existence: `revolve` (a closed `(r, n)`
section — A's `lathe` caps both ends on the axis and so cannot make a washer, a screw band or a
beaker wall), `flute`, `knurl`, `helix` and `uv_sphere`.

Three things cost more than copying:

1. **Everything that makes vertices had to become pure numpy.** A's helpers create Blender
   objects; bench500's `build_mesh` contract returns `(verts, faces, material_indices)` and its
   tests run outside Blender. `bpy` is now an optional import at the top of the module, so the
   whole geometry half is unit-tested by `pytest` and only materials, curves, modifiers and the
   boolean need Blender.
2. **`recesses` had to be rebuilt, not copied.** A's version uses `bpy.ops.object.join` and
   `modifier_apply`; `bpy.ops` is banned in the builders (a test asserts it) because it depends
   on a window context. It now joins the N cutters as *geometry*, does one EXACT difference,
   bakes through the depsgraph and deletes every temporary — the shape `real_objects.bake_holes`
   already had. It also had to learn to preserve the body's own material slots through the
   bake, or a two-layer domino came back as one material.
3. **Winding.** Four of the ported/derived generators came out inside-out (`uv_sphere`, the
   pencil's barrel, and both face loops of `concave_cap` — A's own cap faces are inverted
   relative to its fan, which its smooth-shaded separate objects hid). A four-line signed-volume
   check over every closed mesh found all of them in one pass; it is now a test.

Two smaller corrections were made on lift: colour goes through `eg.srgb_to_linear`, never
`rr.rgb`; and `text` and `tube` return curve **data**, not objects, so a builder hands them
straight to `RealObject.emit` and the part carries `spec.pass_index` like any other.

## The twelve

Smoke: **52/52 ok**, `problems: []`, `outside_px: 0`, `parts_parented: true`, one 8-connected
ID region each. Probes at 512 px, three-quarter, AgX Medium High Contrast.

| object | class | verdict | bullets I can point at | bullets I cannot |
|---|---|---|---|---|
| `poker_chip` | disc | **good** | milled rim, edge-spot inlays, label recess, face dish | rim wear (material only) |
| `scrabble_tile` | square | **good** | routed face, engraved ink-filled letter, rounded edge, end grain | — (the subscript value is ~6 px) |
| `domino_tile_heritage` | rect | **good** | two-layer bone/ebony, perimeter seam, drilled pips with dark wells, centre groove, brass spinner, chamfers, crowned face | — |
| `give_way_sign` | triangle | **partial** | hemmed rolled edge, faded red band, prismatic face | channel bracket + 2 bolts (M12 at true scale ≈ 2 px, and the bracket is underneath) |
| `hex_nut` | polygon | **good** | chamfered corners, real bore, cut thread with visible pitch | spanner dents (0.22 mm, sub-pixel) |
| `jar_band` | ring | **good** | rolled top edge, knurled grip band, rolled thread inside | rust spotting (material only) |
| `pencil` | line | **partial** | six flats, sharpened cone, exposed graphite, glue line, worn edge | the hot-foil imprint is there but ~10 px tall |
| `steel_washer` | dot | **partial** | die roll on one face, sharp burr lip at the bore | the chromate rainbow (no iridescence in the shader) |
| `chessboard` | grid | **good** | inlaid 8×8 field, routed well, border, printed file/rank legend | centre-square wear (material only) |
| `house_number` | text/digit | **good** | cast numeral, draft taper, shadow gap on two rear studs | weathering streaks (material only) |
| `ball_bearing` | ball | **good** | lapped surface, hammer flat | the oil meniscus is built but the ball's own silhouette hides it above ~20° elevation |
| `beaker` | container | **good** | formed spout, thickened rim, graduation ticks + "250 mL", enamel block | the etch panel reads only as a roughness change on a white body |

Every "cannot" above is one of three things, and none of them is a missing feature: a real
millimetre that is genuinely sub-pixel at delivery size (bolts, spanner dents), a surface
property with no geometry (wear, rust, chromate), or an occlusion that is physically correct.
They are listed so the next wave can decide which to promote to geometry.

## What the smoke test caught

1. **A sealed bore that no unit test could have seen.** `hex_nut` rendered as a black lens and
   its ID mask read a *solid* pentagon (881 px where the annulus should be 584). Cause:
   `tube_stack` caps its ends by pairing outer point `j` with inner point `j`, a resampled
   polygon starts at a vertex and `circle_ring` starts at azimuth 0, so the top-face quads were
   180° out of phase and spanned the hole. Fixed with `circle_like(ring, radius)` and a
   regression test that ray-checks the axis. **The pixel count was the only signal** — the mesh
   was watertight, its volume was positive and every vertex was inside the footprint.
2. **A pre-existing harness defect**: the smoke asserted
   `bsdf.inputs["Roughness"].default_value == 0.35`. A node socket is single precision, so 0.35
   round-trips as 0.3499999940395355 and the assertion could never pass. The smoke had never
   run to completion on this machine (`smoke-pilot/` held an `idpass/` directory and no
   `objects.json`). Now compared with a tolerance.
3. **Two features that were silently doing nothing.** The jar band's knurl pressed vertices that
   did not exist — a four-level wall has no rings inside the grip band — and the domino's brass
   spinner was measured "proud" of the groove floor it sits on rather than of the face, so it
   ended up 0.8 mm *below* the face and invisible. Both were only visible in a probe render.
4. **Nothing left its footprint.** All twelve pass at a 2 px allowance; the beaker's spout is
   the single declared overhang.

### Declared overhang (BRIEF invariant 1, revised 2026-09-17)

The beaker's formed spout stands 5 mm outside a ⌀70 barrel over a ~52° arc. Measured
geometrically at full resolution it is **0.036 of the top-down projection**, and that is what
`configs/bench500/objects/beaker.json` declares. The smoke now records
`declared_overhang_frac` and `measured_overhang_frac` per object and fails only when the
measured value **exceeds** the declaration — an undeclared overhang still fails, a declared one
does not. At the smoke's grid scale the spout falls inside the existing 2 px solids allowance
(`outside_px: 0`), so **no change to the allowance was needed**; a gate that wants to police
overhang properly should read `measured_overhang_frac` against the descriptor rather than a
pixel count, because the pixel count is scale-dependent and the fraction is not.

## Three things the ~170-object wave should do differently

1. **Put the generator in `real_object_shapes.py` and keep the builder a wiring layer.** Every
   object here whose geometry lives in the pure-numpy module is covered by a real test —
   containment, resting on zero, slot count, real millimetres — and every object whose geometry
   lived in `real_objects.py` (the domino body, initially) was untestable until it was moved.
   The wave should make that the rule, not a preference: `build_mesh` resolves the footprint and
   calls one pure function; `build_parts` does curves, text and booleans. Budget ~120 lines of
   generator and ~50 of builder per object.
2. **Render a probe before declaring an object done, and check the feature *sizes* first.**
   Four of the twelve had a feature that was correct in millimetres and invisible in pixels
   (0.35 mm chip mill, 0.5 mm knurl, 0.8 mm domino groove, 0.18 mm burr). A useful pre-flight is
   one line: a feature smaller than `2 × object_px / object_mm` will not survive delivery size.
   Decide per feature whether to deepen it to the top of its real range, promote it to a
   material, or drop the bullet — but decide before rendering 170 objects, not after.
3. **Make phase and winding machine-checked, not eyeballed.** The two defects that cost the most
   time were both invisible to every check that existed: a 180° index phase error between two
   vertex rings, and four inside-out face loops. Both are one-line assertions
   (`signed_volume > 0` for any closed mesh; `atan2` of outer ring `j` equals that of inner ring
   `j` before capping). Fold them into `ring_stack` / `tube_stack` / `revolve` themselves so the
   wave cannot reintroduce them, rather than into per-object tests that each author must
   remember to write.

## Reproduce

```bash
uv run pytest tests/test_real_objects.py -v
blender -b --python-exit-code 1 -P scripts/bench500/smoke/real_objects_smoke.py -- \
    --out outputs/blender-natural-2500-20260917/smoke-pilot
blender -b --python-exit-code 1 -P scripts/bench500/smoke/pilot_probe.py -- \
    --out outputs/blender-natural-2500-20260917/smoke-pilot/probes --size 512 --spp 56
uv run python scripts/bench500/validate_objects.py configs/bench500/objects
```

Blender 4.3.2 (`/Applications/Blender.app/Contents/MacOS/Blender` locally).
