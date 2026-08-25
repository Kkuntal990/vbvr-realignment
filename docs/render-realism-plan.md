# Making the render route photoreal — a generic method

*2026-08-21. Written after the neural route was measured and closed
(`experiments.md`, Phase 1a NO-GO). Supersedes the "appearance must be neural" line in
`docs/vipe-quality-survey.md`: appearance can be rendered, but not by the pipeline we have.*

## The diagnosis, from our own code and frames

Our renders do not read as CG because of lighting or sample count. They read as CG because
**the objects are parametric primitives wearing textures**, under **a camera that cannot
exist**, with **no imperfection anywhere**. Read straight out of
`render_real_variants_blender.py`:

| What it is | What it should be |
|---|---|
| A maize plant is a **cone** (`cone_template`), tassel a second cone | A stalk with leaves, husk, tassel |
| A hedge is **a bevelled box** plus scattered **cube plates** (`leaf_template`) | Branching foliage with depth |
| Every wall run is `add_box`, every ball `add_sphere`, every post `add_cylinder` | Real meshes |
| Camera is **orthographic** (`camera.data.type = "ORTHO"`) | No photograph is orthographic |
| One Principled BSDF per material, uniform across every instance | Spatially varying, worn, per-instance different |
| No lens or sensor signature at all | Vignette, aberration, bloom, grain |

The corn-maze comparison makes this concrete and it is not a lighting difference: ours is
rows of dark spheres and cones on a plane; the photoreal version has stalks with leaves.
**No renderer setting fixes a cone that is pretending to be a plant.**

## What is generic and what is per-family

The five families share almost no props — G-12 is vehicles and yards, O-15 is table
sports, O-17 is backlit translucency, O-18 is glass and beams, O-39 is walls of
vegetation, containers or shelving. So an asset library is *not* the generic answer; it is
the expensive per-family tail. The generic answer is a **realism stack applied to every
scene regardless of what is in it**, plus a per-family slot→asset mapping on top.

---

## Tier 0 — the camera. One flag, applies to all five families.

**Orthographic projection is a universal CG tell**, and it is identical in every one of our
1000 clips. A real overhead shot is a *perspective nadir* view: parallax grows toward the
frame edge, verticals splay, and that is most of what makes the hand-edited corn maze read
as a drone photograph.

This is already supported: `--camera perspective --camera-tilt 0` puts the camera straight
down with a 62 mm lens (`setup_camera_and_lights`, the `PERSP` branch). Crucially,
`project_world_to_pixel` uses `world_to_camera_view` against the **live** camera, so every
key point stays exactly recoverable and the manifest already records
`camera_matrix_world`. Nothing about answer preservation depends on the projection.

Two consequences to handle: `backfill_keypoints.py` assumes ortho and correctly refuses
otherwise (returns `not-ortho`), and the abstract metadata's pixel coordinates no longer
map by a fixed scale — which is exactly why the key-point projection exists.

**Cost: one flag. Expected effect: the largest of any single change.**

## Tier 1 — imperfection. Generic code, every material, every family.

1. **Edge wear and scratches on every material.** Infinigen ships this as a reusable node
   group (`infinigen/assets/materials/wear_tear/edge_wear.py`, **BSD-3**, pure Blender
   nodes). Its entry point takes an *existing* BSDF and wraps it:
   `shader_edge_tear_free_node_group(nw, original_bsdf, original_displacement, ...)`. That
   is a post-layer over `mat_principled` / `mat_pbr` / `mat_texture` — one helper applied
   in a loop over `bpy.data.materials`, exactly like `attach_material_aovs()` already does.
   Curvature-driven wear is what makes a bevelled box read as a manufactured object.
2. **Per-instance variation.** Every instance of a template is currently identical. Drive
   hue, roughness and scale from `Object Info → Random` so no two stalks, balls, crates or
   books match. Kills the cloned-array look for free.
3. **A camera-response stack in the compositor**: vignette, chromatic aberration, bloom on
   highlights, film grain, faint barrel distortion. One node group, applied to every
   family. **Note:** `setup_aov_compositor()` calls `tree.nodes.clear()`, so this must be
   built into that function rather than bolted on beside it, or one will delete the other.
4. **Sun plus HDRI, not HDRI alone.** An HDRI-only sky gives soft ambient light and no
   crisp contact shadow. Add an explicit sun with a real angular diameter (~0.53°) for
   outdoor variants; keep HDRI for ambience.

**Cost: a few days of code, no new assets, applies to all 50 variants at once.**

## Tier 2 — real geometry. The expensive part, and the per-family tail.

Replace `add_box` / `add_cylinder` / `add_sphere` calls with a **semantic slot → asset**
indirection: each variant declares slots (wall unit, agent, marker, ground) and a
placement function instantiates a real mesh scaled to the exact footprint the maze or grid
dictates. The footprint stays computed from the latent state, so the answer is unaffected.

Sources, by licence:

| Source | Licence | Covers |
|---|---|---|
| **Infinigen** | BSD-3 | Organics with real geometry — `MaizeMonocotFactory`, wheat, reeds, grasses, tussock, leaves, trees, rocks, small plants. Directly covers O-39's corn/hedge and G-12's allotment/seed-tray |
| **PolyHaven / ambientCG** | CC0 | Props, HDRIs, scanned PBR — already in our asset tree |
| Modelled by us | ours | The industrial and optical props nothing free covers well |

Infinigen is worth taking seriously beyond the plants: it is **pure Blender/Cycles**, it
uses *real geometry rather than bump maps* by design, and it emits the same ground-truth
passes we need anyway.

## Tier 3 — physics that is currently missing

- **Translucency.** Leaves, gels and liquids are lit *through*. O-17 is entirely about
  light through material and currently uses opaque or simply transmissive shaders.
- **Volumetric atmosphere** outdoors — already used in O-18, absent elsewhere.
- **Higher spp only where it pays** (O-18 caustics). 32 spp is the measured knee elsewhere.

---

## Measure it, do not assert it

We now have something we never had: **a photoreal reference of one of our own scenes** —
the hand-edited corn maze, verified at 98% cell agreement. That makes realism testable
instead of arguable:

1. **2AFC VLM test.** Show Qwen3-VL our render and the reference and ask which is a
   photograph. Run it per variant. A render that fools it half the time has arrived.
2. **The answer must still survive.** `verify_variant_renders.py` for colour/angle
   invariants and `gate_trajectory.py` (with `--colour-fallback`) for trajectories. Every
   realism change is re-gated; a prettier clip that lost its answer is a regression.

## Order of work

1. Tier 0 + Tier 1 together on **one family, one variant** (O-39 corn maze — we have the
   reference). These are cheap and VIPE's ablation is explicit that half-measures buy
   nothing, so ship them as a block.
2. Run the 2AFC test against the reference. That number decides whether Tier 2 is worth
   its cost.
3. Only then Tier 2, starting with Infinigen organics where our need and its coverage
   overlap exactly.
