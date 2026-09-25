# natural-2500 — environment brief (how to build a place, not a backdrop)

An environment is the half of the image that is not the task. In the rejected route it was a tinted
ground plane under an HDRI, and that is most of why the renders read as diagrams. This brief says
what a place must contain. Evidence and anchors: `docs/natural-2500/builder-inventory.md`.

## The five things a place needs

1. **A room envelope, built.** A continuous working surface, a back wall at a real distance,
   skirting or a bench edge, and — this is the trick that sells it — **one or two window or frame
   boxes whose only job is to cast setting-specific shadows** (`v2_assets.py:1063-1065`). The
   rejected route lit from an HDRI with nothing built, so the ground floated and light had nothing
   to bounce off.
2. **A split world shader.** The HDRI must light and reflect while the camera sees a flat,
   controlled backdrop — `LightPath.Is Camera Ray -> MixShader` (`render_v2.py:196-205`). Without
   it you either get a photographed room behind a workshop bench, or you lose the reflections that
   make metal and glaze read.
3. **Two coloured keys, not one white one.** A warm side-window key and a cool bounce fill
   (`render_v2.py:206-207`). For polished or wet surfaces, move the softboxes so their reflections
   fall **outside** the action strip (`:208-213`) — measured, not guessed.
4. **Named props, placed by hand, in a band clear of the action.** Not scattered pebbles tinted to
   0.78x the ground (`blender_engine.py:1880-1905`). A prop is a lathed cup with a torus handle and
   a saucer; a creased paper sheet with printed text; a two-part screwdriver; a 100-point coiled
   cable; a 12-cavity chocolate mould. Put them in a fixed band beyond the action
   (`v2_assets.py:1067-1303` does this at `y ~ +2`) and state the band in the descriptor.
5. **A surface with grain and relief.** Scanned PBR with box projection and a normal map, or a
   procedural grain that drives a **bump**, never a flat colour. Note the rule that kills most
   grounds today: a scan whose tint gain to reach the class L* falls outside `[1/2, 2]` is replaced
   by flat colour (`environments.py:713-720`). Pick a scan whose native lightness is near the class
   target instead of forcing a distant one.

## Descriptor

Write `configs/bench500/environments/<key>.json`, schema `bench500-environment/v1`. The fields and
what they drive are tabulated in `docs/natural-2500/builder-inventory.md` section 4; the ones that
decide whether a place looks real:

- `surface{D,P,C}` — each class names a PBR set, a `value_target_l` (D <= 20, P >= 85, chroma <= 6),
  a roughness, `tile_m` and `normal_from`. Offer both D and P wherever the place honestly has both.
- `backdrop` — for side views the backdrop **is** the surface the gates sample, so it is not
  decoration.
- `frame_kit[]` — built relief at the play edge (rails, kerbs, lips, cushions). This is what makes
  the play area belong to the place.
- `structure_bindings{}` — the only route by which environment identity enters the play area.
- `props[]` — signature silhouettes. Each must be recognisable at delivery size.
- `wear[]` — thin decals outside the play area, within +-5 L* of what they lie on.
- `lighting{}` — HDRI hints, key colour temperature 4500-6000 K, indoor key elevation >= 60 deg,
  outdoor sun >= 50 deg. Warm HDRIs are barred unless `warm_ok` and the family has no colour answer.
- `scale{m_per_unit_nominal, frame_m}` — the frame widths this place can honestly be seen at.
- `views[]` and `coverage{view}` — which cameras it supports.

## Rules that are enforced in code

- Props are desaturated away from the answer hue and capped at saturation 0.25; a chromatic prop
  without a `drop_rule` is a validation failure (`environments.py:1275-1277`, `:383-389`).
- Every cue starts beyond `CUE_GAP` from the play edge, and any primitive whose projected hull
  overlaps the play hull at either `n = 0` or the tallest layer's top is dropped at build time
  (`engine_geometry.py:1880-1905`).
- Tall props under a sun are moved down-sun so their shadows leave the play area.
- `validate_environments.py` must pass: `python scripts/bench500/validate_environments.py configs/bench500/environments`.

## Definition of done, per environment

1. Descriptor written and validating.
2. Built envelope: surface, backdrop, edge relief, and at least one shadow-casting frame element.
3. At least three named props with real construction, placed in a stated clear band.
4. Both a D and a P surface offered unless the place genuinely has only one.
5. A 512 px probe render from every view in `views[]`, checked by eye: would a person name the
   place without being told?
