# natural-2500 — builder brief (how to add a rich procedural object)

You are implementing procedural objects for the natural-2500 campaign. The catalogue entry you are
given is the spec: its `construction` bullets are the features you must actually build. An object
that is a tinted primitive with the right silhouette is a **failed** implementation — that is what
the previous route shipped and the owner rejected it as "flat diagrams executed in real materials".

## Where everything lives

| thing | file |
|---|---|
| shape catalogue (`ObjectSpec`, pure numpy, unit-testable outside Blender) | `scripts/bench500/real_object_shapes.py` — `CATALOGUE` at `:164` |
| builders (`RealObject` subclasses, `bpy`) | `scripts/bench500/real_objects.py` — registry at `:1367` |
| base class and helpers | `scripts/bench500/real_objects_base.py` — `RealObject` at `:257` |
| v1 archetype protocol, mesh helper, `Part` | `scripts/bench500/archetypes.py` — `Archetype` at `:992`, `make_mesh` at `:292` |
| numpy geometry generators | `archetypes.py` (`cylinder_geometry:489`, `sphere_geometry:504`, `torus_geometry:531`, `tube_geometry:551`, `extrude_footprint:463`, `extrude_rings:383`) and `engine_geometry.py` (`lathe_geometry:479`, `turned_profile:412`) |
| descriptor JSON, one per object | `configs/bench500/objects/<key>.json`, schema `bench500-object/v1` (see `docs/real-v2/SPEC.md` section 2.1) |
| smoke test that renders every object and checks it | `scripts/bench500/smoke/real_objects_smoke.py` |

## The contract

```python
class MyThing(RealObject):
    key = "my_thing"            # must exist in shapes.CATALOGUE
    centred = True              # solids; flat items / marks keep the v1 per-vertex path
    material_slots = 3          # how many materials materials() returns

    def build_mesh(self, ctx, fp, spec, depth, params):
        """Geometry about the origin, resting on n = 0, inside the footprint.

        Returns (verts: np.ndarray (N,3), faces: list[list[int]], material_indices: list[int]|None).
        """

    def build_parts(self, ctx, fp, spec, depth, n0, taper, relative, primary):
        """Separate objects (studs, handles, pins, labels). Emit with self.emit(...) so each
        carries spec.pass_index and is parented to the primary with an identity parent inverse."""
```

Register by adding the class to the dict comprehension at `real_objects.py:1367`; the module-level
assert ties the class list to `shapes.CATALOGUE`, so catalogue entry and class must land together.

**Real millimetres.** `self.mm(fp, params, 1.7)` converts a real 1.7 mm feature into world units
for this binding's footprint. Use it for every construction detail — that is what makes an 8 mm
LEGO stud pitch actually 8 mm. Never hardcode a fraction of the footprint for a feature that has a
real size.

## Non-negotiable invariants (the gates read these, not your taste)

1. Geometry stays **inside the footprint** for anything the answer depends on. A handle, spout or
   moulding that genuinely belongs to the object is now **allowed**: declare it as `overhang_frac`
   in the descriptor and the gate measures embodiment against the declared value instead of failing
   it for silhouette. This is the constraint the owner's rule changed — a mug without its handle is
   less recognisable, and recognisability outranks the gate. What is still forbidden is an
   *undeclared* overhang: the descriptor and the mesh must agree.
2. The object **rests on `n = 0`**; `depth()` gives the height along the surface normal.
3. Every extra object is returned from `build_parts` via `self.emit(...)`, so it carries
   `spec.pass_index`. A part without the pass index is invisible to the ID pass and the object
   reads as partly missing.
4. **One 8-connected ID region.** Detached parts (a floating label, a separate lid) break it.
5. The colourable region must stay a clear majority of the visible surface when the binding is
   `keep_hue`: the recovered hue is the answer and the gate measures it off rendered pixels.

## What "rich" means here — the twelve measured causes of the flat look

These are not opinions. They were measured by diffing the 16 approved previews (A,
`../vbvr-realignment/scripts/design_previews/`) against the rejected route (B,
`scripts/bench500/`). Full evidence in `docs/natural-2500/builder-inventory.md`. Fix them in your
objects.

1. **Rounded-rectangle extrusion, not a bevelled box.** Port A's `rounded()`
   (`v2_assets.py:75`): a 36-point rounded outline extruded along the thin axis, corner radius
   independent of thickness, then a fine bevel. B's rect path is `extrude_rings(rect.ring())` — a
   sharp box with a bevel modifier bolted on, and it reads as CAD.
2. **Always pair BEVEL with WEIGHTED_NORMAL.** A does (`render_designs.py:154`, `v2_assets.py:71`).
   B has **zero** weighted-normal modifiers in the whole stack, so its bevels shade as faceted rings.
3. **Cut real recesses with booleans.** Port A's `recesses()` (`v2_assets.py:170`): join N sphere
   cutters into one mesh, one EXACT boolean difference, apply, delete the cutter, then add a concave
   cap inside each well. B has exactly one boolean in 40k lines (`real_objects.py:453`). Pip wells,
   dimples, finger holes, button dishes, vents, seams all want this.
4. **Real text as FONT curves with extrude** (`render_designs.py:218`). B has zero FONT objects;
   its glyphs are binary mask decals on a quad, so nothing has a printed face, a legend or a logo.
   Key legends, batch codes, brand marks, price cards and lane numbers are geometry.
5. **Layered construction, not one primitive.** A's D1 domino is wood back + cream face +
   layer-seam tube + boolean pip wells + concave inlays + engraved divider + brass pin. B's nearest
   object is one bevelled box. Median B object: 1-2 parts. A's v2 objects: 12-48 primitive calls.
6. **Per-material grain with a bump, not one value-noise node.** B's entire procedural-surface
   budget is +-5% *value* variation that never touches the normal (`archetypes.py:713`). Port A's
   three: `surface()` noise->ramp->**bump** (`v2_assets.py:99`), anisotropic `wood()` with a
   non-uniform coordinate multiply (`:121`), and `mat(noise=...)` micro-relief
   (`render_designs.py:77`).
7. **Scanned PBR with box projection and a real normal map** — A's `pbr()`
   (`render_designs.py:90`), BOX projection, `projection_blend 0.12`, normal strength 0.35,
   per-call tiling. Trap: a missing `*Color*` file silently returns the flat fallback.
8. **Wear and micro-bevel belong on the answer object too.** B suppresses both on answer surfaces
   (`blender_engine.py:2067-2074`), which makes the gate-critical objects the flattest things in
   frame. Put restrained wear on the hero.
9. **Thickness, hardware and cut-aways read at delivery size.** From the preview brief: "the first
   visible differences must survive at the delivered size; microscopic scratches cannot substitute
   for silhouette, moulding or hardware."
10. **Break the symmetry between instances**: per-instance seed on grain angle, wear placement and
    a <2% dimension jitter; one odd item in a row.
11. **Real proportions from a real reference.** The catalogue entry carries `size_m` and its source.
    The previous phone prop was 2.6x too thick because nobody looked one up.
12. **A base that is honestly flat when the object must stand**, honestly crowned when it must lie
    over, and a wall where a hollow thing is hollow.

### Helpers to port rather than reinvent

| helper | anchor in A | what it gives |
|---|---|---|
| `rounded` | `v2_assets.py:75` | rounded-rect extrusion, the single most reused v2 primitive |
| `recesses` | `v2_assets.py:170` | real boolean wells with concave caps |
| `bevel` | `v2_assets.py:68` | bevel + weighted normal in one call |
| `surface` / `wood` | `v2_assets.py:99` / `:121` | grain with bump; anisotropic wood grain |
| `lathe` | `render_designs.py:233` | revolve a `(z, r)` profile, 48 segments |
| `tube` | `render_designs.py:203` | POLY curve with bevel depth: cables, coils, bristles, seams |
| `paper` | `v2_assets.py:948` | 15x15 sheet with edge-weighted curl |
| `text` | `render_designs.py:218` | extruded FONT curve |
| `screw`, `lens`, `cup`, `tray`, `plant` | `v2_assets.py:146,480,903,925,971` | hardware and props |
| `rgba` | `render_designs.py:57` | correct sRGB->linear (B's `rr.rgb()` is wrong) |

## Materials

Use `real_objects_base.real_surface(...)` for the colourable slot so the `keep_hue` tint lands
correctly. Secondary slots are free to be any honest material. Three rules learnt the hard way:

- `rr.rgb()` divides by 255 **without linearising** (`environment_build.py:202` compensates at the
  call site). Use a proper sRGB→linear conversion in new code.
- The colour gate discards pixels whose second-largest channel is >= 250, so a mirror-bright clear
  coat over the *answer* surface can starve it of samples. Keep coat <= 0.1 and roughness >= 0.35
  on the colourable slot of an answer-bearing object; put your gloss on the secondary parts.
- Metallic is 0 on any colourable answer surface. Brass pins, foil and hardware are secondary.

## Definition of done, per object

1. `ObjectSpec` added to `shapes.CATALOGUE` with real `size_m` and `height_ratio`.
2. `RealObject` subclass implemented and registered.
3. `configs/bench500/objects/<key>.json` descriptor written; `python scripts/bench500/validate_objects.py configs/bench500/objects` passes.
4. Unit test in `tests/test_real_objects.py`: mesh builds, vertex count in range, everything inside
   the footprint, parts parented, material slot count matches.
5. The Blender smoke test renders it cleanly:
   `blender -b --python-exit-code 1 -P scripts/bench500/smoke/real_objects_smoke.py -- --out <dir>`
   with `problems: []`, `outside_px: 0`, `parts_parented: true`.
6. A 256 px probe render of the object alone, checked by eye against the catalogue's construction
   bullets: if you cannot point at each bullet in the image, it is not built.
