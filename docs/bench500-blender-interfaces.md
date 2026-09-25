# Bench500 Blender route — interfaces

Branch `bench500-blender` (from `rendering-route` @ a8bb2e8), worktree
`/Users/kuntalkokate/svcl-projects/vbvr-bench500-blender`. Written 2026-09-14.

**Goal.** Re-stage all 500 VBVR-Bench samples (100 families × 5) in natural domains, **5 domains
per sample = 2,500 videos**, rendered in Blender with the rendering-route realism stack. No
generative video model anywhere: Omni, Veo, VACE and Nano Banana are out. Answer preservation is
by construction: the scene is driven by the latent state recovered from the bench clip itself, and
every render is verified against that state. A selection pipeline then picks the best of the five
per sample, with a specialised reviewer agent making the final call.

**Isolation from the concurrent Omni 500×5 run.** That run owns `outputs/bench500/`,
`/outputs/think-gen-src-bench500`, `/outputs/natural-bench500` and Kubernetes jobs named
`natural-omni-500x5-*`. This route never writes to any of them. It reads the local bench mirror
`outputs/bench500/vbvr-bench` read-only and the PVC bench `/outputs/vbvr-bench` read-only.

| what | this route |
|---|---|
| local outputs | `outputs/bench500-blender/` |
| PVC root | `/outputs/bench500-blender/` |
| staged source | `/outputs/think-gen-src-blender500` (production), `/outputs/bench500-blender/src-snapshots/<tag>/` (probes) |
| job names | `b500-*` (≤ 63 chars) |
| Blender | ONE official tarball `/outputs/bench500-blender/tools/blender-4.3.2-linux-x64.tar.xz` (+ `.sha256`), staged once by `stage_blender.sh`, untarred to `/opt/blender` in every pod |
| assets | `/outputs/theme-real-v3-workspace/assets/theme-real-v3/{hdri,pbr,textures}` + `/outputs/bench500-blender/assets/` for anything new |

## 1. Pipeline

```
bench clip ──► extract_state.py ──► state.json + masks.npz ──► roundtrip check
                 (CPU job)                                      (re-rasterise == clip)
family card (configs/bench500/families/<F>.json, 5 domains)
        │
        ▼
compile_plans.py ──► plans/<F>/<S>/<d>.json  (binds card elements to this sample's layers)
        │
        ▼
blender_engine.py (GPU job) ──► renders/<F>/<S>/<d>/{video.mp4, render.json, idpass.npz, probe_*.png}
        │
        ▼
gate_render.py (same shard, CPU) ──► gates/<F>/<S>/<d>.json   (hard gates + quality metrics)
        │
        ▼
make_sheets.py ──► review/<F>/<S>/{sheet.jpg, candidates.json}
        │
        ▼
bench500-blender-reviewer agent ──► selection/<F>/<S>.json ──► selection/manifest.json
```

`<F>` family id (`G-12`), `<S>` sample id (`00000`), `<d>` domain index `0`–`4`. The domain index
is the **seed**: it selects the domain and seeds every random choice inside that render (HDRI pick,
material variant, dressing layout, camera micro-jitter) from `sha256(F|S|domain_key)`.

## 2. `state.json` — schema `bench500-state/v1`

Recovered from `ground_truth.mp4` alone, family-agnostic. Coordinates are **native abstract
pixels** (origin top-left, x right, y down).

```jsonc
{
  "schema": "bench500-state/v1",
  "family": "O-27", "sample": "00000", "split": "Out-of-Domain_50",
  "source": "/outputs/vbvr-bench/.../ground_truth.mp4", "source_sha256": "...",
  "width": 1024, "height": 1024, "fps": 16.0, "frames": 81,
  "background": {"rgb": [255, 255, 255], "kind": "uniform"},
  "palette": [{"id": 0, "rgb": [255, 255, 255], "frac": 0.81}, ...],
  "static_layers": [                       // pixels identical in every frame, split by colour + connectivity
    {"id": "s0", "rgb": [20, 20, 20], "shape_class": "grid",
     "polygons": [[[x, y], ...]], "holes": [[[x, y], ...]],
     "bbox": [x0, y0, x1, y1], "area": 12345, "thickness_px": 3.0,
     "segments": [[x1, y1, x2, y2], ...],  // line-like classes only
     "mask_key": "s0"}                     // key into masks.npz
  ],
  "tracks": [                              // everything that changes at any point
    {"id": "t0", "rgb": [220, 40, 40], "shape_class": "disc", "rigid": true,
     "birth": 0, "death": 80,
     "frames": [                           // one entry per frame the track is present
       {"f": 0, "cx": 311.2, "cy": 540.0, "angle": 0.0, "area": 2290, "bbox": [..],
        "rgb": [220, 40, 40], "polygon": [[x, y], ...]}
     ],
     "mask_key": "t0"}
  ],
  "events": [{"f": 42, "kind": "recolour|merge|split|appear|vanish", "tracks": ["t0", "t1"]}],
  "roundtrip": {"mean_iou": 0.97, "min_iou": 0.91, "worst_frame": 17, "pass": true}
}
```

`masks.npz`: for each `mask_key`, a `uint8` array `(frames, H, W)` bit-packed with `np.packbits`
along the last axis (static layers store one frame). Polygons are simplified (≤ 1 px) outer
contours with holes; masks are authoritative for decals and for gates.

`shape_class` vocabulary: `disc`, `ring`, `rect`, `square`, `triangle`, `polygon`, `line`,
`polyline`, `arrow`, `grid`, `text`, `dot`, `region`, `curve`.

**Static vs dynamic.** A pixel is static when its label is constant apart from short background
flicker, or when one colour holds it in at least half of its non-background frames (occlusion by
a mover). One exception keeps in-place colour changes dynamic: a static region that a single other
colour covers with IoU ≥ 0.9 inside a 2 px margin, and that colour is absent from a surrounding
ring (half the region size) in the frames just before and after the run, is a recolour, so it
becomes one track with a `recolour` event rather than a layer plus an `appear`/`vanish` track.
Frame-to-frame, a component that covers another colour's component (IoU ≥ 0.5) continues it as a
recolour only when no track of its own colour — last seen on the previous frame, not continued,
within the centroid gate — could have arrived there: G-45/00004's agent jumps 70 px onto the key
it collects, and the recolour link carried the key's track on as the agent (a green puck on the
key for 25 frames).

**Fades.** A palette colour on the RGB mixing line of two others (≤ 16 RGB) whose pixels hold it
for ≤ 3 frames on average is a dissolve step and folds into its nearer end — but only when ≥ 50 %
of its pixel onsets/offsets (frames ≥ 1) border one of those ends or another mixing-line colour
at the same pixel. A solid object that hops a cell per frame renews its pixels just as fast but
arrives from the ground: G-13/00000's orange agent (on the yellow–red line, mean run 2.6) scores
0.19 and is kept; its antialias intermediates score 0.87–1.00, O-47's sliding-tile blends
0.99–1.00. (Before this rule the agent was folded into yellow and painted as a yellow decal.)
Short-lived intermediates dropped from the palette must land on a line end, not on whatever
palette colour is nearest: a flat pixel within 16 RGB of the mixing line of two palette colours,
more than 22 RGB further from every palette colour than from that line, and whose nearest
colour's chroma is unrelated to its own (YUV chroma gap > max(20, half the nearest colour's
chroma)) takes the line's nearer end (`palette_lut`). G-223's rings fade in from pale grey to
near-black: the greys snapped to the green and pink segments (110 and 47 RGB away) and became
37 phantom answer-line tracks in 00003 (46 → 9 tracks; roundtrip mean 0.9858 → 0.9884); O-43's
removed green disc faded through a lavender phantom. Over samples 00000/00003 of all 100
families 30 of 200 states change, no roundtrip verdict flips.

Long runs alone do not make an element either. A slow linear dissolve holds one palette colour on
a pixel for many frames while the pixel's value keeps sliding along the line: G-223/00001's answer
ring fades from the ground to (0, 2, 0) over frames 11–49 at 6.5 luma per frame, and its discovered
mid grey (55, 58, 55) ran 14.7 frames, so it survived as 26 grey and black fragment tracks (00004:
37). The labelling pass therefore also records, per palette colour, the fraction of pixels that
keep the colour from one frame to the next yet move ≥ 4 luma (`drift`); a mixing-line colour with
`drift` ≥ 0.5 is a dissolve step whatever its run length (same provenance test). A solid colour,
moving or not, keeps its pixel values (codec noise and edges only). Folded colours are then
re-aimed at the nearest mixing line between two colours that stay (≤ 16 RGB), else they keep the
nearer end found before: a long fade folds every one of its greys, and greys naming each other as
nearer ends made the fold chains revisit and leave them unfolded (O-45/00004 greys 1 → 3, tracks
70 → 114, before the re-aim). G-223 00001 52 → 13 tracks (12 of them one-frame specks where the
ring crosses mid-grey), 00004 37 → 2; O-45/00003 136 → 36.

**Line colours** (`discover_line_colours`). Each greedy round accepts the unexplained colour
cluster that explains the most non-flat pixels, counting a pixel as explained when it lies in the
4:2:0 mixing box of the candidate and a flat neighbour. A near-black colour's box with the ground
spans every lighter grey, so G-13's black digits (6 k own pixels) "explained" the 1 px light-grey
lattice (196, 203, 196; 525 k pixels) as their antialias: the grid never entered the palette, no
grid layer was recovered, and its antialias pixels were labelled orange around every yellow cell
(the mixing box of orange and the ground). A cluster whose own pixels (within the palette radius)
outnumber the gain winner's by ≥ 8×, that lies > 80 RGB from it and that holds ≥ 0.5 % of the frame
in its best sampled frame is accepted first as a structure, and `prune_mixed_colours` never prunes
a structure although it sits on another line colour's mixing box (`LINE_OWN_DOMINANCE`,
`LINE_OWN_MIN_RGB`, `LINE_OWN_MIN_FRAME_FRAC`). G-13's grid holds 2.1 %; without the coverage term
the rule also fired on edge-mix clusters of G-136/G-138/G-140/G-147 (≤ 311 px, 0.03 %), and a
codec-lightened dark 1 px line (42 RGB from its core) still collapses into one colour. All five G-13 states now carry the lattice (grid/polyline static
layers bound to `e_grid_lines`) and the orange agent on all 50 frames; the rule also recovers
O-15/00004's 450 px grey arena border and G-273/00002's two grey container outlines. Over all 500
samples (local decode) the drift, re-aim and structure rules change 75 states (plus O-24's
plugin), no roundtrip verdict flips, worst mean IoU −0.008 (G-9, its lighter outline green folded
into the outline colour).

**Round trip.** Re-rasterise background + static layers + each track's per-frame polygon (in
paint order) and compare with the decoded clip per frame: colour-class IoU over non-background
pixels. `pass` requires `min_iou ≥ 0.85` and `mean_iou ≥ 0.93`. A sample that fails is not
silently rendered: it is listed, and its family card must declare a plugin that fixes recovery.

**Family recovery plugins** (`recovery_plugins.py`, `PLUGINS` keyed by family id; state key
`plugin` = `{name, tracks, ...fit diagnostics}`). A plugin fits a family's objects with a
parametric model on the decoded frames, erases them (pixels of the model, grown 2 px, that are not
ground and not a listed overlay colour, take the medoid of what that pixel shows on frames no
object covers it, else the nearest such pixel on its row), and the generic recovery runs on the
erased frames. Its tracks come first in `tracks` (`t0`…, paint order before every generic track),
carry `plugin` and `size_px` (the object's own `[w, h]`), `rigid: true`, a model centroid
`cx`/`cy` (the whole object, not its visible part), and masks/polygons of the visible model pixels
(the object minus every later object, so masks never overlap). Generic static layers lying ≥ 75 %
where no frame shows the ground, and generic tracks ≥ 75 % inside that frame's erasure on every
frame, are crumbs of the erasure and dropped. The round trip compares with the original clip:
labels on each object's own ink pixels take its track colour. **`domino_chain` (O-24)**: a domino
is a tall blue fill in the first frame with a 2 px outline (left/right/top from the dark runs,
bottom = fill bottom + outline, since the ground line's first row reads dark); per frame, in
reverse paint order, its clockwise tip angle about the bottom-left outer corner (measured: the
bottom-right corner sinks below the ground) maximises outline-band-on-dark plus fill-on-body
agreement over pixels no later domino covers, searched from the previous angle (−1°…+40°, 1° then
0.25°; a window with ≤ 6 changed pixels keeps its pose); a domino is blue until the frame its fill
reads red or it tips > 1°, and becomes a stationary blue track plus a rigid red track linked by a
`recolour` event (the engine has no per-frame colour). The generic state of O-24/00001 held 156
tracks — fill, outline, number and chroma-bleed colours of every domino — bound by colour to the
"TOO FAR" bracket and the caption, rendered as red decals and black strokes and failing
placement, silhouette, colour and visibility on all five domains; with the plugin: 9 dominoes,
14 domino tracks, 67 tracks, roundtrip mean/min 0.9502/0.9465, every rest angle 73.0°, and on
all five O-24 samples 64–73 tracks, roundtrip 0.9468–0.955. d0 at 384 px: placement 12.3/13 px,
presence 1.00, silhouette 0.60, colour 8.7° (was FAIL on all four).

## 3. Family card — `configs/bench500/families/<F>.json`, schema `bench500-card/v1`

Written by the ideation workflow, one file per family so parallel work never conflicts.
`docs/bench500-natural-domains.md` is the human-readable twin, and
`configs/bench500/domain_registry.json` is the flat ledger of every domain ever used (this route,
the Omni route and all earlier routes) so future runs can refuse near-duplicates mechanically.

```jsonc
{
  "schema": "bench500-card/v1",
  "family": "O-27", "split": "Out-of-Domain_50", "generator": "O-27_..._data-generator",
  "task": "one sentence: what the solver must work out",
  "reasoning_type": "path planning | physics | counting | ...",
  "tier": "T1 | T2 | T3",
  "view": "top_down | side",             // side = abstract image plane is vertical, gravity is -y
  "elements": [
    {"id": "e_mover_red", "abstract": "red disc", "rgb_hint": [220, 40, 40],
     "shape_class": "disc", "role": "mover",
     "answer_bearing": true, "count": "1"}
  ],
  "roles_vocab": "mover | static | appearing | vanishing | recolouring | morphing | structure | annotation_info | annotation_answer | background | text_label",
  "dynamics": "what changes over time, in plain words",
  "recovery": {"generic_ok": true, "needs": [], "notes": ""},
  "domains": [                          // exactly 5, index = seed
    {"index": 0, "key": "o27_curling_sheet",
     "world": "curling rink", "world_category": "sports",
     "setting": "indoor ice rink, house rings painted under the ice",
     "camera": "top_down | side | oblique_low",   // oblique_low: ≤ 12° tilt off the plane normal
     "lighting": {"mood": "cool arena floodlight", "hdri_hint": "indoor_industrial", "time": "night"},
     "ground": {"description": "pebbled rink ice", "material_hint": "ice|snow|...", "keep_colour": false},
     "element_map": [
       {"element": "e_mover_red", "archetype": "stone_puck", "description": "red-handled curling stone",
        "material_hint": "polished granite with red plastic handle", "colour_rule": "keep_hue",
        "height_rule": "low | medium | tall | flat", "notes": ""}
     ],
     "structure_map": "what static dark structure becomes",
     "dressing": ["brooms leaning on the side boards", "scoreboard glow outside the play area"],
     "affordance": "why the abstract dynamics can physically happen in this world",
     "answer_preservation": "why the outcome in this world equals the abstract answer",
     "distinct_from": "how it differs from the family's other four and from used domains"}
  ],
  "plugin": {"needed": false, "reason": ""},
  "risks": ["..."]
}
```

### Archetype vocabulary (what `blender_engine.py` can build)

Each archetype takes its footprint from the bound layer's polygon/mask, so size, position and
shape follow the recovered state. `custom:<words>` is allowed in a card but forces
`plugin.needed = true`.

| archetype | footprint rule | notes |
|---|---|---|
| `extruded_slab` | exact polygon, extruded | generic safe fallback for any shape |
| `ball` | disc → sphere of that radius | billiard/marble/fruit via material |
| `stone_puck` | disc → low cylinder with fillet | curling stone, hockey puck, coaster |
| `coin_token` | disc → thin cylinder | coins, counters, bottle caps, buttons |
| `peg` | disc → tall cylinder | pegs, pins, bollards, candles |
| `block` | rect/square → bevelled box | wooden block, brick, crate, book |
| `tile` | any polygon → thin bevelled slab | floor tile, card, paper, mat |
| `prism` | triangle/polygon → extruded wedge | chocolate wedge, roof piece |
| `ring_hoop` | ring → torus segment | hoop, washer, rope loop |
| `rope_line` | line/polyline/curve → swept circle | rope, cable, string, hose |
| `rod_rail` | line/polyline → swept square | rail, rod, plank edge, fence rail |
| `wall_strip` | line/grid/structure mask → extruded wall | hedge, shelving, partition, maze wall |
| `groove` | line/structure mask → recessed channel | tile grout, carved track |
| `decal_paint` | exact mask as painted layer on the ground | paint, chalk, tape, printed ink |
| `decal_print` | exact mask on a card/paper/screen plane | text, digits, symbols that must stay legible |
| `emissive_light` | disc/rect → lamp with glow | LED, traffic light, bulb, indicator |
| `liquid_fill` | region → liquid volume in a container | vessels, levels, pouring |
| `glass_block` | polygon → transmissive slab | prism, lens, water tank |
| `beam` | line → emissive volumetric ray | laser, light beam |
| `foliage` | structure mask → Infinigen hedge/maize | outdoor mazes |

`colour_rule`: `keep_exact` (the hue and value are the answer — O-17-class; AgX is disabled),
`keep_hue` (default for answer-bearing elements; material tinted to the abstract hue),
`free` (decorative only). `height_rule` maps to a world height relative to the footprint.

`rgb_hint` may be one triple, a list of triples (an element whose colour varies across samples),
or `null` (binds on shape + role alone, and loses any layer a hinted element also matches).
`shape_class` may list alternatives (`"ring|polyline"`); `circle`, `rectangle`, `star`, `digit`,
`maze` … are read as their vocabulary synonyms.

**Validation — `scripts/bench500/validate_cards.py CARDS_OR_DIRS [--strict] [--json] [--report P]`**
(exit 1 on any failure, 2 when no card is found). Failures: JSON / `schema` / `family` = file
stem; `split`, `generator`, `task` present; `view` ∈ {top_down, side}; `plugin.needed` boolean;
elements non-empty with unique ids, `role` in the roles vocab, valid `rgb_hint`, boolean
`answer_bearing`; exactly 5 domains with indexes exactly {0..4}; keys unique within the card and
across every card checked, prefixed `<family lowercased, no dash>_` (`o27_`) with a `[a-z0-9_]`
body; `camera` ∈ {top_down, side, oblique_low} and compatible with `view` (top_down view:
top_down | oblique_low; side view: side | oblique_low); `world_category` present and distinct
within the card (case/punctuation-insensitive); `ground` an object; every `element_map.element`
resolves and is mapped at most once per domain; `archetype` in the vocabulary, or `custom:<words>`
with `plugin.needed = true`; `colour_rule` ∈ {keep_exact, keep_hue, free} and never `free` on an
answer-bearing element; `height_rule` ∈ {low, medium, tall, flat} when given. Warnings (failures
under `--strict`): shape_class outside the state vocabulary, an answer-bearing element unmapped
in a domain (it compiles to a decal), `keep_exact` on a non-answer-bearing element, lighting
without `hdri_hint`/`mood`, ground without `material_hint`/`description`. `compile_plans.py` runs
the same checks and refuses a card with failures.

## 4. `plans/<F>/<S>/<d>.json` — schema `bench500-plan/v1`

Produced by `compile_plans.py` (CPU, stdlib only, no Blender) from state + card + asset index.
Every state layer is bound to exactly one card element (by colour distance ≤ 40 in RGB and matching
shape class / role); unbound layers fall back to `decal_paint` in their own colour and are listed in
`unbound`. Every layer — bound or not — has exactly one entry in `bindings`.

```jsonc
{
  "schema": "bench500-plan/v1", "family": "O-27", "sample": "00000",
  "domain_index": 0, "domain_key": "o27_curling_sheet", "seed": 123456789,
  "status": "ready | needs_plugin",       // blocked_roundtrip / blocked_state_colour: no plans, see below
  "state": "/outputs/bench500-blender/state/O-27/00000/state.json",
  "output": {"width": 1024, "height": 1024, "fps": 16.0, "frames": 81},
  "view": "top_down",
  "camera": {"mode": "top_down | side | oblique_low", "tilt_deg": 0.0, "azimuth_deg": 0.0, "focal_mm": 105.0,
             "coverage": 0.82},
  "world": {"hdri": "<file under hdri root>|null", "hdri_strength": 0.883,
            "hdri_match": {"score": 9.0, "candidates": ["..."], "wanted": ["indoor", "sports"]},
            "sun": {"enabled": true, "elevation_deg": 41.96, "azimuth_deg": 53.85, "energy": 3.2,
                    "direction": [x, y, z]} /* or {"enabled": false, "reason": "..."} */,
            "back_light": false},
  "ground": {"pbr": "<set under pbr root>|null", "base_rgb": [..], "tint_linear": [r, g, b]|null,
             "expected_rgb": [..], "roughness": 0.14, "tile_world": 3.0, "uv_scale": 3.333,
             "keep_colour": false, "clash": false, "tries": 1,
             "finish": "glass|water|null", "class_matched": true, "value_target_l": 12.0|null,
             "look": {"class": "Asphalt025C|flat:glass", "l": 11.7, "hue": 25.0|null},
             "duplicate_of": null /* earlier domain index whose ground looks the same */, "note": "..."},
  "surround": {"board": true, "pbr": "Terrazzo004|null", "base_rgb": [..], "tint_linear": null,
               "expected_rgb": [..], "roughness": 0.3, "tile_world": 2.0, "uv_scale": 5.0,
               "note": "lab_science: ..."} /* or {"board": false, "note": "..."} */,
  "world_cue": {"enabled": true, "kind": "pool_coping", "reason": "card words ['pool']", "board": true,
                "items": [{"type": "edge_strip|slab|stripe_marks|plate|cup|rock|box|rod",
                           "sides|side|corner": "...", "width": 0.42, "height": 0.1, "pbr": "Marble016|null",
                           "base_rgb": [..], "roughness": 0.3, "tile_world": 2.6, "note": "..."}],
                "rule": "..."} /* or {"enabled": false, "kind": ..., "reason": "..."} */,
  "bindings": [{"layer": "t0", "kind": "track|static", "element": "e_mover_red|null",
                "role": "mover|null", "answer_bearing": true, "shape_class": "disc",
                "archetype": "stone_puck", "description": "...",
                "pbr": "...|null", "base_rgb": [220, 40, 40], "tint_linear": [..]|null,
                "expected_rgb": [..], "colour_rule": "keep_hue", "roughness": 0.3,
                "tile_world": 2.0, "uv_scale": 5.0, "height_rule": "low", "height_world": 0.12,
                "footprint_world": 1.17, "pass_index": 1, "build": true, "absorbed_by": null,
                "fallback": false,
                "match": {"colour_distance": 2.8, "shape": "exact|family|fragment|wildcard",
                          "role": "exact|soft", "score": 2.8},
                "contrast_adjusted": {"from_rgb": [..], "to_rgb": [..], "ground_rgb": [..],
                                      "delta_l": 28.0} /* structure layers only, when re-valued */,
                "presentation": null /* or, for a thin answer mark: */
                  /* {"mark": true, "stroke_px": 1.74, "min_stroke_px": 5.12, "grow_px": 2,
                      "ink": "plain|emissive", "emission_strength": 1.5,
                      "halo": {"rgb": [236, 232, 220], "px": 2}|null, "merge_absorbed": ["t1", ..],
                      "ground_rgb": [..], "delta_l": 17.5, "reason": "..."}
                     a thin answer line solid: {"mark": false, "stroke_px", "min_stroke_px", "grow_px"}
                     a solid on a clashing ground: {"mark": false, "outline": {"rgb", "px"}, ...} */,
                "note": "..."}],
  "dressing": {"enabled": true, "clearance": 0.22, "count": 120, "prompts": ["..."], "seed": 159301152},
  "unbound": ["s2", "t2"],               // layer ids
  "unbound_detail": [{"layer": "s2", "kind": "static", "rgb": [..], "shape_class": "polyline",
                      "reason": "...", "absorbed_by": "t0" /* only when absorbed */}],
  "render": {"engine": "cycles", "samples": 16, "adaptive_threshold": 0.02, "denoise": true,
             "denoise_prefilter": "FAST",
             "bounces": {"max": 4, "diffuse": 2, "glossy": 2, "transmission": 2, "transparent": 8, "volume": 0},
             "caustics": false, "light_tree": false,
             "view_transform": "AgX|Standard|Khronos PBR Neutral"},
  "domain": {"world": "...", "world_category": "...", "setting": "...", "structure_map": "..."},
  "binding_report": {"layers": 94, "bound": 57, "unbound": 37, "coverage": 0.606, "absorbed": 36,
                     "painted_fallback": 1, "solid_fallback": ["t9"], "coverage_with_absorbed": 0.989,
                     "fragments_bound": 55,
                     "tracks": 53, "tracks_bound": 17, "answer_bearing_layers": 57,
                     "elements_bound": [..], "elements_without_layers": [..],
                     "answer_elements_without_layers": [..], "answer_colour_check": {..},
                     "pass_index_overflow": [], "warnings": ["..."]},
  "provenance": {"compiler": "compile_plans/2", "card_sha256": "...", "state_sha256": "...",
                 "asset_index_sha256": "..."}
}
```

`pass_index` is unique per built layer (1–250), answer-bearing tracks first, then answer-bearing
statics, then the rest, each in state order; it drives the object-index pass used by the gates.
Layers past 250 and absorbed layers get `pass_index: null` (listed in `pass_index_overflow`).

**Engine contract for bindings.** Build every binding with `build: true` from its layer's
polygon/mask; skip `build: false`. `base_rgb` is the sRGB colour the surface should read as.
With a `pbr` set, pass `tint_linear` as a per-channel **linear multiplier over the colour map**
(`mat_pbr(..., tint=[255 * t for t in tint_linear])` — `rgb()` divides by 255 without
linearising; factors > 1 are intended and Blender 4.3.2 accepts them); `expected_rgb` is the
predicted mean result. `pbr: null` means a flat Principled surface in `base_rgb` at `roughness`.
`tile_world` is the life-size tile width in world units — use `repeats = span / tile_world` for
the actual surface span; `uv_scale` is that count across `WORLD_SIDE`. `sun.azimuth_deg` is in
`render_real_variants_blender.add_sun`'s convention (argument − 90° = world azimuth of the sun),
aligned with the chosen HDRI's measured key light. `back_light` is true only when a transmissive
archetype (`glass_block`, `liquid_fill`) is bound. `render.view_transform` is `Standard` iff a
bound answer-bearing binding is `keep_exact`; otherwise `Khronos PBR Neutral` iff a built
answer-bearing `keep_hue` binding is a saturated colour (HSV S ≥ 0.75, V ≥ 0.45 — AgX bleached
G-13's (253,254,0) tiles to S 0.46–0.62 and rotates saturated blue/green 14–22°, PBR Neutral keeps
S 0.82–1.00 and 0°), else `AgX`.

**Render budget.** `samples` 16 with OpenImageDenoise (prefilter `FAST`) and a 0.02 adaptive
threshold; the bounce budget is `{max 4, diffuse 2, glossy 2, transmission 2, transparent 8,
volume 0}` with caustics off, or `{12, 3, 4, 12, 12, 2}` with caustics on when a `glass_block`,
`liquid_fill` or `beam` is built; the light tree is on only with ≥ 4 `emissive_light` bindings.
Every key is optional for the engine (absent = the rendering-route defaults).

**Framing.** `camera.coverage` (0.82) is the fraction of each frame side the play area spans at
tilt 0; the margin shows the domain's surroundings. `surround.board` is false for side views and
for open-ground worlds (`garden_farm`, `nature_outdoor`, `construction_site`, `urban_street`,
or a category without surround words) — the ground continues into the margin. Otherwise the
category's words (`lab_science` → "plastic terrazzo laboratory bench", `warehouse_logistics` →
"concrete floor", …) pick an untinted, hazard-free scan that is not the ground set and sits
≥ 12 CIE L* from the ground (seeded among ties), else a neutral flat colour 25 L* darker
(lighter on a dark ground).

**Binding rules.** Score = colour distance (min over the layer's colours through recolour events and
the element's hint list; ≤ 40, or 40.5 for a `null` hint) + shape penalty (exact 0; family 8 —
{disc, dot, ring}, {rect, square}, {square, dot}, {triangle, polygon, arrow}, {line, polyline,
curve, arrow}, {grid, line, polyline}, {ring, curve, polyline}; fragment 12; wildcard 16 when
either side is `region`/`polygon`) + role penalty (exact 0, soft 12). Roles: a track takes
mover/appearing/vanishing/recolouring/morphing; a static layer takes static/structure/background;
annotation_info/annotation_answer/text_label take either; soft: a static element on a stationary
track (centroid within max(3 px, 1 % diagonal)), and a mover/recolouring/morphing element on a
static layer (idle in this sample). Lowest score wins; card order breaks ties. A **fragment**
(area ≤ max(48 px, 0.02 % of W·H)) binds whatever its shape class, and a fragment track that
wanders ≤ 3 % of the diagonal counts as stationary — measured on the real O-27/00000 state, the
two dashed rings arrive as 41 fragments labelled line/text/triangle/dot/polygon/rect.
The colour distance is RGB, except that two saturated colours (both HSV S ≥ 0.6, V ≥ 0.45) use
min(RGB, 20 + 2 × hue gap in degrees + 40 × |ΔV|) (`presentation.colour_bind_distance`): the
generator's (251, 1, 1) ring against G-219's card hint (220, 40, 40) is RGB 63.3 but 24.8 here, so
the ring binds `e_mark_ring` instead of becoming an anonymous decal; red against orange (26°) stays
> 70.
**Absorption:** an unbound track — or a track bound only weakly (through the fragment rule, or a
≤ 1.5 px-thick fragment through the region/polygon wildcard) — inside a strongly bound track's box
(grown by max(2 px, 10 % of its short side)) on ≥ 90 % of its frames is part of that object — a
highlight or rim the abstract renderer drew on a ball, or the two dozen chroma-bleed slivers
G-13's agent drags across the grid — and gets `build: false`, `absorbed_by`, `answer_bearing:
false` (a weakly bound one is moved to `unbound`, reason "fragment bound to …; absorbed by …").
A stationary parent absorbs only children on its antialiasing blend (within 30 RGB of the
parent→background segment) — except that a stationary parent bound to an answer-bearing
ring/line/polyline/curve/arrow element also absorbs strokes at most 2.5 px thick that live only on
its frames, whatever their colour (G-219/00003: the ring's arcs over the yellow square arrive as
27 tracks in (74, 76, 70) and (252, 252, 113), which were painted as grey decals); for such a blend child of a stationary parent or of a bound
answer-bearing ring/line mark, containment is measured against the parent's all-frame box, so
a fade stage that lives before the mark does is its stage (G-217/00001's pink ring, frames
21–42, under the red ring that exists from frame 34 and grows as arcs, was built as a second
hoop). A moving child at most 1.5 px thick that no single parent carries
is absorbed when it lies inside *some* strongly bound track's grown box on ≥ 90 % of its frames,
a moving one on ≥ 50 % (the parent holding it most often is `absorbed_by`; on a frame where no
single box holds it, the joint box of the ≥ 2 parents its box touches counts — G-174's rim tracks
link arcs of two passing circles; the child's area must fit a stroke, ≤ 1.5 × its median box
perimeter — G-25's 20053 px piece records a 1 px thickness): G-3's 1 px disc rims
pass from one disc track to the next as the discs' identities fragment (t30: 31 + 36 of 74
frames) and were built as separate decals under the tokens, 32–44 px off in the ID pass.
**Edge slivers:** a static layer or stationary track, unbound or
weakly bound, at most 1.5 px thick, whose box lies inside the grown box of a strongly bound
static layer or stationary track (shape disc/dot/rect/square/triangle/polygon, area ≤ 5 % of
W·H — the area cap is waived for a child within 12 RGB of the parent's colour and at most 1 % of
its area, a speck of the parent itself: G-222/00002's 41 px of orange at the tangent point until
the mark covers it became a slab hidden inside the 17.5 %-of-frame disc; the smallest wins) is
that object's border and is absorbed the same way (G-13's yellow ring
round its red cell, 1 px, read 31–39° in every pilot domain). **Solid fallback:** a remaining
unbound track that moves, is not a fragment, and has shape disc/dot → `stone_puck`, ring →
`ring_hoop`, rect/square → `block`, triangle/polygon/region/arrow → `extruded_slab` is built as
that solid in its own colour (`pbr: null`, `keep_hue`, roughness 0.45, the archetype's default
height; `fallback: true`, listed in `binding_report.solid_fallback`) and can itself absorb
children. Remaining unbound layers are painted decals in their own colour; unbound **tracks** are
`answer_bearing: true` (unknown moving things are gated), unbound statics are not.

**Materials.** Hint words map to material tags (`asset_tags.py`; "granite" → stone, "polymer" →
plastic, "nitrile" → rubber). Among sets whose tags match, the first material word weighs most;
ties go to the smallest penalty and then a seeded pick. `keep_hue`/`keep_exact` tint toward the
bound layer's measured colour with a hue-exact multiply, scaled down only to keep the map's 99th-
percentile texel ≤ 0.95 reflectance and no channel above ×4; a set needing scale < 0.5 (any rule
with a tint), or for `keep_exact` scale < 0.97, value spread > 20 or chroma spread > 3, is
refused, as are dark/patterned/motif maps (a dark map may carry a colour with V ≤ 0.4). An
answer-bearing `keep_hue`/`keep_exact` surface is a **plain tinted material**: sets whose
asset-index `ground_hazards` include `stripes` or `fine_noise` (CorrugatedSteel005, Planks012,
Snow011, Carpet004, Terrazzo015, Tiles074, Tiles101) are skipped in the seeded order *after* the
shuffle — a seed whose pick was already plain keeps it, so only plans that carried a patterned
answer surface change (`PLAIN_SURFACE_EXCLUDED_HAZARDS`, note `skipped patterned …`); when every
set the hint names is patterned the surface is a flat colour. O-27/00001 d0/d4 painted the pink ball
in CorrugatedSteel005's corrugation stripes; 65 of 2,480 production plans (24 families) carried
such a binding, the same 65 that change when all 500 states are recompiled. Penalty
= value lost + RGB distance to target + tint amplification + texture contrast + |roughness −
finish word| ("polished", "matte", …). If sets match the hint but none can carry the colour, or
the hint names an unscanned material (glass, liquid, sugar, soap, LED, ink, …), the surface is a
flat colour; with no material word at all, the closest non-metal albedo wins. Layers with the same
archetype, rule and description share one set; only the tint follows each layer. `free` with a
colour word tints toward it; `free` without one leans neutral and toward tone words ("pale",
"dark"). Non-PBR archetypes (`decal_*`, `emissive_light`, `beam`, `glass_block`, `liquid_fill`,
`foliage`) get `pbr: null`. An archetype whose footprint rule cannot take the layer's shape (e.g.
`ball` on a line fragment) is downgraded to `extruded_slab` with a summary warning.

**Dark solids and canyons.** A `keep_hue` answer on a PBR archetype whose colour is achromatic
(S < 0.15) and darker than CIE L* 25 is resolved toward the same colour at L* 25 (the gate reads
only its chroma; G-45's (0,0,0) maze walls, 57 % of the frame, sank it to luma 0.02). A
`wall_strip`/`foliage`/`rod_rail` layer covering > 20 % of W·H is capped at 0.35 × footprint high
(canyons shade every corridor floor).

**Structure contrast.** After the ground is resolved, a built static structure binding (element
role structure/static/background, a structure archetype — groove, wall_strip, rod_rail,
rope_line, foliage — or a line shape) whose colour is `free` or achromatic-and-not-answer-bearing
and whose displayed colour (a groove's floor at 0.7×) is within 18 CIE L* of the ground's
expected colour is re-valued to 28 L* darker (lighter on a dark ground) in linear light, hue kept:
a tinted scan scales its tint within the peak-reflectance and ×4 bounds, else becomes flat. The
binding records `contrast_adjusted`; a summary warning lists the layers.

**Ground.** Resolved from `material_hint` + `description` (hint first), excluding patterned maps,
printed motifs (chroma spread ≥ 12: Tiles101, Fabric054) and unrequested dark maps, and — while
any other set survives — sets with asset-index `ground_hazards` (render-scale stripes, fine noise,
dead-flat, mirror metal; §4.1); demoting red-hazard sets when an answer layer is red; and skipping
tints with a channel gain > 2 (a ground is seen whole, and ×4 turned Metal007's faint colour noise
into blotches). The card's words have authority, in this order (measured on G-219/00003
production: "black glass counter", "charcoal laminate", "black tatami" and "rain-darkened tarmac"
walked 59–71 candidates past every match to the same white Paper001):

1. **Class.** A finish word before any scanned-material word — glass/acrylic/perspex/resin/epoxy/
   mirror → `finish: glass`, water/pond/lake/sea/puddle → `finish: water` — makes a flat ground
   with that finish (`pbr: null`, roughness 0.06; engine §5). Otherwise only scans whose tags match
   the hint are candidates while any exists (`class_matched: true`); a class whose only scans are
   ground hazards ("laminate" → the flat plastics) keeps the card's lightness on the six closest
   usable scans (`class_matched: false`).
2. **Lightness.** The most extreme value word sets `value_target_l` (CIE L*: black 12, charcoal 24,
   dark 26, darkened 30, grey 55, light 80, pale 85, white 92, …); a scan is scaled uniformly to it
   (its own hue kept; "darkened to near black" is black), or tinted hue-exact when a colour word is
   chromatic. Then the same set at ×0.5, ×2, ×0.25, ×4 luminance (within the tint bounds).
3. **Answer clash.** Clash colours are the built, answer-bearing, non-fragment layers that are not
   thin marks (20 grey ring fragments vetoed every dark ground before). Two colours clash unless
   value contrast ≥ 0.25, or both chromatic (S ≥ 0.15) with hue ≥ 25° apart, or exactly one
   chromatic with saturation difference ≥ 0.25. Mark colours are a soft clash, avoided when a
   variant allows (`soft_clash`): a chromatic ink by the rule above (its presentation lights it on
   a dark ground), an achromatic ink (S < 0.15: black marker, grey ink) also whenever its L* is
   within 30 of the ground's — it cannot be lit, and a 2 px halo is sub-cell at viewing scale and
   averages the stroke toward the ground. G-240/00001 d4's black borders on Fabric034 planned at
   (68, 68, 70) (V contrast 0.27, no clash) rendered on (33, 33, 35) and read 0.00 at viewing scale
   with the halo, with a 4 px halo and with none; the rule moves that domain to Carpet013. Over the
   500 production states it changes the ground of 114 plans (30 families).
4. **Diversity.** A variant whose look (`presentation.look_signature`: set or finish, L*, hue when
   S ≥ 0.15) repeats an earlier domain of the same sample — same class within 15 L* and 30° of hue,
   or two different scans/flats within 6 L* — is skipped while another option remains.

The first option free of clash, repeat and mark clash wins; otherwise the best-ranked (class, then
no solid clash, then no repeat, then no mark clash, then separation) is kept with `clash` and
`duplicate_of` recorded — never an unrelated material. A kept clash outlines the clashing solid
answer objects (`presentation.outline`). `keep_colour: true` grounds are tinted to the abstract
background and never swapped, only flagged. The surround avoids the earlier domains' surround sets
while any other qualifies (G-219/00003 d0 and d2 both stood on Marble012).

**Answer marks (`presentation`).** A built, answer-bearing `decal_paint`/`decal_print` binding whose
state shape or element shape is ring/line/polyline/curve/arrow (or an `annotation_answer` stroke
≤ 6 px) is a mark — unless its state layer is a filled body (`presentation.filled_body`, state
`Layer.body`): median bbox fill ≥ 0.5 and median area / long box side > max(24 px, 3 % of the
frame's long side). A non-rigid track takes its class and thickness from one representative frame,
and G-3/00001's 124 px green square (fill 0.75, 93 px) came out `polyline` at 2.82 px, was grown,
haloed and gated as a thin mark (d4 0.00 on a legible square). Over the 3,484 production mark
layers the rule flags 67 (17 families: filled blobs, 31–40 px bars, squares); rings (π·w/D),
outlines (4·w/a) and polylines stay marks. Its stroke is grown symmetrically to ≥ max(3 px, 0.5 % of the long side)
(`grow_px` ≤ 4 a side; 5.12 px at 1024), its absorbed strokes are painted with it
(`merge_absorbed`), and its ink is `emissive` (strength 1.5) when the element-map hint names a light
(LED, neon, glow, lit, lighting, laser, lamp, projected, …) or when it is chromatic, within 30 L* of
the ground and the ground is dark (L* < 45) or darker than the ink; it gets a `halo` (light
(236, 232, 220) on a ground below L* 50, else dark (30, 29, 28); max(2 px, 0.2 % of the long side))
when its L* is within 30 of the ground's (20 for a lit ink). An answer-bearing
`rod_rail`/`rope_line`/`wall_strip`/`groove` line (not grid: widening a maze closes its corridors)
thinner than the same minimum gets `{"mark": false, "grow_px", ...}` (G-223/00001's 1 px answer rod
never won an ID-pass pixel).

**World cue.** `world_cue.kind` comes from the card's own nouns (world, setting, structure_map,
dressing, ground text): pool/lido/fountain/canal/harbour/pond → `pool_coping`; tatami/dojo →
`tatami_border`; road/street/tarmac/asphalt/kerb/crossing/parking/runway → `road_kerb`;
counter/kitchen/plate/bakery/restaurant/chef → `counter_plate`; bedside/clinic/ward/hospital →
`bedside_cup`; laboratory/beaker/microscope → `bench_beaker`; desk/classroom/office → `desk_pencil`;
garden/lawn → `garden_edging`; warehouse/pallet/forklift → `pallet_tape`; workshop/factory →
`workshop_rail`; court/gym/arena/pitch/rink → `court_lines`; else by category (`construction_site`
→ `barrier_tape`, `transport_vehicle` → `hangar_hazard`, `nature_outdoor` → `rocks_log`,
`domestic_indoor`/`hospitality_venue` → `table_cup`, `retail_market` → `market_crate`, `toys_games`
→ `toy_blocks`, `arts_crafts` → `craft_mat`, `museum_heritage` → `museum_plinth`,
`electronics_tech` → `electronics_tray`). Items (`presentation.CUE_ITEMS`) resolve their material
words to an untinted scan that is neither the ground's nor the surround's set, else a flat colour;
a chromatic cue colour within 20° of a chromatic answer hue is desaturated to 25 %. Side views and
frames without a margin (`coverage` 1) get `enabled: false`.

**World and geometry.** HDRI score = Σ weights of wanted lighting tags and raw words present in
the map's tags (hint 3, time 2, mood 1, world/setting 0.5), minus opposing tags (indoor/outdoor,
night/day|sunny, overcast/sunny, warm/cool, dim/bright, hard/soft light), +20 when `hdri_hint`
names the map's stem; seeded pick among maps within 0.5 of the best. `hdri_strength` is the
index's `strength_suggested`. Sun only for an `outdoor` map without overcast/night tags whose key
light holds ≥ 30 % of its energy. `oblique_low` draws tilt ∈ [6°, 12°] and azimuth ∈ [−15°, 15°]
from the seed. Heights: `height_world = factor × footprint_world` with factor flat 0.02, low 0.3,
medium 0.8, tall 1.6 (archetype default when absent), clamped to [0.004, 3.0]; `ball` = footprint
diameter, decals 0, `coin_token` ≤ 0.15, `tile` ≤ 0.1, `groove` ≤ 0.05 of the footprint. The
footprint is the layer's short bbox side (median over frames for a track; `min(size_px)` for a
plugin track, whose axis-aligned box widens as it tips — O-24's red phases compiled 2.2× deeper
than their blue ones), or `clamp(8 × thickness_px, 12 px, 8 % of max(W, H))` for
line/polyline/curve/grid.
Dressing `count` ∈ [80, 160] and `seed` come from the seed. Every random pick uses a sub-stream
`sha256("<seed>|<purpose>")`, and plans carry no timestamps: identical inputs give byte-identical
files.

**Status.** `needs_plugin` when the card says `plugin.needed` (plans are written; a generic engine
should refuse them). A state with `roundtrip.pass == false` and no plugin is **blocked**: no
`<d>.json` is written, `plans/<F>/<S>/blocked.json` records why, and the compiler exits 3
(`--allow-blocked` overrides). Exit 2 means invalid inputs (card failures, state of another family).

**Answer colour check** (`answer_colour_check`, every plan's `binding_report.answer_colour_check =
{checked, mismatches: [{element, hints, nearest_deg, family, named, blocking}], blocking, prompt,
max_hue_deg}`). A state that recovers an answer-bearing object in the wrong colour renders it wrong
while every gate compares against that same state: G-13's production states (extracted by
`state-20260915a`, before the fade-provenance rule) held the orange agent as yellow and all 25
renders showed a yellow puck that vanished on the yellow waypoints, colour gate 1.6°. For each card
element with `answer_bearing: true`, `role: mover` and chromatic hints (HSV S ≥ 0.25, V ≥ 0.2) the
check passes when some non-fragment track has a chromatic colour within 15° of hue of a hint. A miss
is listed in `reasons` and **blocks** the sample (`status: blocked_state_colour`, `blocked.json`, exit
3) only when the element has exactly one chromatic hint and the sample's prompt names that hint's
hue family (red < 15° ≤ orange < 45° ≤ yellow < 70° ≤ green < 165° ≤ cyan < 195° ≤ blue < 255° ≤
purple < 290° ≤ pink < 345° ≤ red; words `cyan/teal/turquoise`, `purple/violet`, `pink/magenta`);
per-sample hint lists and unnamed colours only warn, since card hints are often written from one
sample. The prompt is `--prompt`, else `prompt.txt` beside `state.source`. Measured over the 500
production states: 5 blocks, all G-13 (24.2°, orange vs yellow); every other prompt-named
single-hint mover lies within 6° of a track; the same 500 re-extracted by the current code: 0 blocks. `binding_report.answer_elements_without_layers` lists
answer-bearing elements that bind no layer (also a warning; never blocking): 55 families have one in
≥ 1 production sample, e.g. O-27's target rings, whose hints sit 56–83 RGB from the recovered rings.

```
compile_plans.py --state STATE.json --card CARD.json --out plans/<F>/<S> \
    [--state-ref PVC_PATH] [--prompt prompt.txt] [--asset-index configs/bench500/asset_index.json] [--allow-blocked]
compile_plans.py --cards-dir configs/bench500/families --state-root STATE_ROOT \
    --plans-root PLANS_ROOT [--families F,..] [--samples S,..] \
    [--state-ref-root /outputs/bench500-blender/state] [--report P]   # writes compile_report.json
```

### 4.1 Asset index — `configs/bench500/asset_index.json`, schema `bench500-asset-index/v1`

Built by `scripts/bench500/asset_index.py --assets-root ROOT [--out P]` (deterministic: sorted,
rounded, no timestamps; ~6 s for 25 HDRIs + 65 sets). Paths inside are relative to the root's
`hdri/` and `pbr/`, so the same index serves the local copy and the PVC copy of theme-real-v3.

**Library (65 sets, all CC0 1.0).** The 34 theme-real-v3 sets are ambientCG scans (asset ids
verified against the ambientCG API 2026-09-15). 31 were added 2026-09-15 for the grounds the cards
name and the old library could not dress, above all dark ones (card survey over 500 domains:
72 "dark", 40 "charcoal", 35 "black", 25 "wet"; the old library had no asphalt, marble, terrazzo,
stone or tile below HSV value 0.35): ambientCG 1K-JPG `Asphalt010`/`025C` (rain-wet)/`033`,
`Tatami001`/`003`, `Wicker012B`, `Marble006`/`016`, `Terrazzo003`/`015`, `Rubber001`,
`Carpet004`/`012`, `Fabric029`/`049`, `Rock035`, `Tiles138`/`140`, `Cork002`, `Plaster001`,
`Wood028`/`051`, `Ground033`/`048`, `Metal027`, `Leather026`, `Concrete048`, `Plastic006`/`012A`;
Poly Haven 1k `slate_floor` → `SlateFloor`, `rubber_tiles` → `RubberTiles` (maps renamed to the
`<Set>_1K-JPG_<Map>.jpg` convention). Only Color/Roughness/NormalGL/AmbientOcclusion/Displacement
JPGs are kept. Glass and water have no scan: `asset_tags.procedural_material_classes` names them
(`glass`, `glassy`, `perspex`, `mirror` → glass; `water`, `pool`, `pond`, `puddle`, `liquid` →
water) for a procedural surface, and they are deliberately not material tags. No scan exists for
black volcanic sand, grey speckled sheet vinyl or charcoal laminate (`Plastic006`/`012A` are
black but `flat`).

**Provenance.** Each set folder carries `SOURCE.json` (`source`, `asset_id`, `url`, `licence`,
`licence_url`, resolution, download/verification date, the source's own tags, `maps_kept`); the
index copies `source`, `licence` and `url` into each `pbr[]` entry (`source: "theme-real-v3"`,
`licence`/`url` null for a folder without a sidecar).

**Tag words added 2026-09-15** (`asset_tags.MATERIAL_SYNONYMS`): tarmacadam/macadam →
asphalt; tatami → tatami (parent woven); wicker/rattan/sisal/jute/seagrass/raffia/thatch(ed) →
woven; cork/corkboard → cork; plaster/plastered/plasterwork/stucco → plaster; travertine/onyx →
marble; linoleum/lino → plastic. Bare "straw" is not mapped — the cards use it as a colour
("straw-coloured turf") as often as a material. Tile widths: tatami 1.8, woven 1.2, cork 1.2,
plaster 2.2.

- `hdri[]`: `name`, `stem`, `bytes`, `sha256`, `width`, `height`, `mean_luminance`,
  `horizontal_irradiance` (cosine-weighted upper hemisphere), `upper_luminance`,
  `lower_luminance`, `mean_rgb_linear`, `cct_k` (McCamy), `key_fraction` (energy share of the
  brightest 1 % of the sphere), `key_direction` / `key_elevation_deg` / `key_azimuth_deg`
  (Blender world axes), `strength_suggested` = clip(0.578 · E^−0.456, 0.25, 3.5) — a log-space
  fit to 8 render-calibrated strengths in `HDRI_STRENGTH_FOR_VARIANT` (log RMS 0.18) — and
  `tags` (name words and their lighting tags, plus measured warm/neutral/cool, dim/bright,
  hard_light/soft_light, day/sunny for outdoor maps).
- `pbr[]`: `name`, `maps` (color/roughness/normal/ao/displacement file names), `albedo_rgb`
  (linear mean re-encoded to sRGB), `albedo_linear`, `albedo_linear_p99`, `hue_deg`,
  `saturation`, `value`, `sat_p90`, `mean_saturation`, `mean_value`, `value_spread`,
  `chroma_spread` (mean CIELAB a*b* distance from the mean chroma), `dark_fraction`,
  `red_fraction`, `roughness_mean`, `tile_world`, `hazards` (the verdicts of
  `scripts/themes/audit_material_hazards.py`: red, dark, patterned, decorative), `tint_hazards`
  (dark, patterned, motif = chroma spread ≥ 8), `tintable`, `tags`, and render-scale texture
  statistics measured with the map repeated once per `tile_world` at 10/1024 world units per pixel:
  `fine_contrast` / `relief_fine` (std, 0–255, of what a σ = 2 px Gaussian removes from the colour
  luminance / the normal map's x,y), `anisotropy` / `relief_anisotropy` (structure-tensor
  coherence, 0 isotropic – 1 stripes), and `ground_hazards`: `stripes` (anisotropy ≥ 0.8 with fine
  ≥ 10 on either map — CorrugatedSteel005's corrugation is in its normal map, 21.0 / 1.00;
  Planks012 14.5 / 0.95), `fine_noise` (colour fine ≥ 18: Snow011, Tiles074, Tiles101), `flat`
  (non-metal, value spread < 4 and relief fine < 1: Plastic010), `mirror` (metal, roughness < 0.35:
  Metal007, Metal046A), and provenance `source` / `licence` / `url` (from `SOURCE.json`).
- `textures`: listed with `selectable: false` — they are image-model-generated photographs.

## 5. `blender_engine.py` CLI and outputs

```
blender -b --python-exit-code 1 --python scripts/bench500/blender_engine.py -- \
  --plan PLAN.json --out RENDER_DIR --assets-root ASSETS \
  [--probe] [--samples 32] [--device optix|cuda|cpu] [--overwrite] \
  [--state STATE.json] [--threads N] [--only-frames 0,5] [--downscale N] [--preview-size PX]   # debug
```

- **Refusal.** Only a `bench500-plan/v1` plan with `status: "ready"` is rendered. Anything else —
  `needs_plugin`, `blocked`, a missing/unknown status, another schema (e.g. a `blocked.json`) —
  writes `render.json` with `status: "refused"` and `refusal: {plan_schema, plan_status, reason}`
  (plus `stale_outputs`, the names of any older `video.mp4`/`idpass.npz`/`probe_*` left in the
  directory), renders nothing and exits 0; `run_shard.py` records it as `engine_incomplete` with
  `render_status: refused`. The rule is `engine_geometry.plan_refusal`.
- **Resume.** An existing `complete` (or `probe`) render is reused only when its `plan_sha256`
  equals the current plan's; a changed plan always re-renders.
- World plane: abstract pixel `(u, v)` ↦ world `(x, y) = ((u − W/2)·k, (H/2 − v)·k)` with
  `k = WORLD_SIDE / max(W, H)`, `WORLD_SIDE = 10.0` (edge coordinates; state index coordinates add
  0.5). `top_down` puts the plane at `z = 0` and the camera above looking down; `side` puts it at
  `y = 0`, vertical, with the camera in front (−y), gravity along −z, a floor slab whose top is the
  plane's bottom edge and a backdrop just behind the deepest solid.
- Camera: long-lens perspective (`camera.focal_mm`, default 105 on a 36 mm sensor). At tilt 0 the
  plane spans `camera.coverage` of each frame side, centred (`d = focal_px · k / coverage`); at
  coverage 1 (plans without the key) it fills the native frame exactly (each state pixel centre
  lands on the same render pixel). Nothing downstream assumes that identity: gates project the
  state through `render.json.camera`.
  `tilt_deg` tilts off the plane normal — toward image-bottom for `top_down`, raising the camera
  for `side` — and `azimuth_deg` rotates that tilt direction counter-clockwise about the normal;
  a tilted camera is distance-fitted so every plane corner is inside the frame inset by the same
  margin (fit, never crop).
  `render.json.camera` carries `K`, OpenCV `R`/`t`, `P_world_to_pixel`, `blender_matrix_world`,
  `state_uv_to_pixel_homography`, `tilt_deg`, `azimuth_deg`, `coverage` and a Blender
  cross-check (px).
- Board and surround (`top_down`, coverage < 1, `surround.board`): the play area is the top of a
  0.12-thick bevelled board of the ground material, 2.5 % of the side larger on each side,
  standing on a 60-unit surround plane in the `surround` material; otherwise one ground plane.
- Layers stack along the plane normal in paint order: each rests on top of every earlier layer
  its all-frame union overlaps, or whose mask rings it — its bbox grown by 3 px has ≥ 90 % of
  its frame pixels on the earlier layer (`engine_geometry.in_pocket`: the abstract overwrites the
  pixels it paints over, so G-8/00003's red star is a star-shaped hole in the target block's
  mask and rested on the ground under the 0.36-high block, absent from the ID pass on all 60
  frames; a mover in a maze corridor or a stroke beside an object is not in a pocket). Only a
  filled body holds a pocket (`POCKET_PARENT_SHAPES`: disc, dot, rect, square, triangle, polygon,
  region) — a grid, line or ring rings its cells (G-15's start tile) without being under them.
- Static layers are built once. Rigid tracks become one object animated by transform (location
  keyframes ray-compensated at the centroid height, rotation about the normal, `hide_render` for
  presence). Non-rigid tracks are rebuilt per frame; their box-projected UVs are in world units
  and are carried by `engine_geometry.texture_anchor_px` — per axis the bbox edge that moved
  least — so a shape deforming in place (a level rising) keeps a fixed texture and a shape that
  travels carries it; image-masked archetypes (`decal_*`, `groove`) use crop-stable image UVs.
- Materials follow section 4's engine contract: a binding carrying a `tint_linear` key (every
  compiled plan) gets `mat_pbr(tint = 255·tint_linear)` verbatim; plans without the key (the
  synthetic fixture) fall back to the engine's hue re-tint for `keep_hue`. Mesh UVs are world
  units and the material repeats once per `tile_world` (binding, else the asset index), so scans
  are life-size; the ground uses `ground.tile_world`, else `WORLD_SIDE / uv_scale`, with the same
  tint rule. `keep_exact` bindings use an emission-dominant material and switch the view
  transform to Standard (AgX off), disabling wear and the camera-response chain. Answer-bearing
  `keep_hue` surfaces skip `rr` surface wear (edge lightening, ±0.3 roughness drift) and cap the
  Principled specular level at 0.25: seen top-down through a long lens a plastic tile mirrors the
  HDRI zenith as a white sheen (G-13 d3 tiles S 0.63 → 0.82–0.95). `render.view_transform`
  `Khronos PBR Neutral` is applied with look None.
- Printed and thin marks: `decal_print` ink is matte (roughness 0.8, specular 0.2; at 0.35 a
  (7,5,4) glyph displayed (38,35,28)); glyph strokes ≤ 4 state px and line-class `decal_paint` /
  `groove` strokes ≤ 2 px are laid one pixel wider on each side (4-neighbour growth, centroid
  unchanged, a fixed crop grows with them) so they keep their weight on screen.
- Presentation (plan binding `presentation`, §4): a mark's per-frame mask is its own mask OR'ed with
  its `merge_absorbed` layers' masks at that frame, grown by `grow_px` (octagonal kernel,
  `engine_geometry.grow_mask`, centroid unchanged); the grown stroke width replaces the state
  thickness, and the union that stacks it includes the merged arcs, so a ring crossing a tile rests
  on the tile (G-219/00003's ring was hidden under the square it circles). Emissive ink adds an
  emission of the ink colour (`mark_glow`, strength `emission_strength`), divided after auto
  exposure by 2^stops (floor 0.15): d1's night boost of +2.5 stops had turned the red LED ring
  pink-white. A halo is a second level in the same mask image (ink 1.0, halo 0.5 → matte paint in
  the halo colour), laid only on pixels no other layer ever covers, so it takes nothing from
  another layer in the ID pass; it is part of the mark's own pass. A line solid with `grow_px`
  (no `mark`) is widened the same way. An `outline` on a solid is a decal of its silhouette grown
  by `px`, on the ground plane under every layer (static in place; a rigid mover carries it as a
  child; non-rigid and side-view solids are noted, not outlined); `render.json.marks` and
  `render.json.outlines` record what was applied.
- Finish grounds (`ground.finish`, no `pbr`): `glass` — the base colour under a clear coat (IOR
  1.52, coat roughness 0.06); `water` — IOR 1.33, roughness 0.06, a noise ripple bump of 0.03. Both
  skip `rr` wear; `render.json.surfaces.ground.finish` records it.
- World cue (`world_cue`, top-down with a margin only): each item becomes primitives from
  `engine_geometry.cue_primitives` — `edge_strip`/`slab` bevelled boxes along the given sides just
  outside the board (or the play area + 0.3 world units without a board), `stripe_marks` 4 mm paint
  (line, 0.6/0.4 dashes, 0.3 hazard blocks alternating with near-black, 0.16 tiles), `plate`
  (cylinder + torus rim), `cup` (cylinder), `rock` (flattened sphere), `box` and `rod` (bevelled
  boxes) placed in the side margin 62 % of the way along it — in the item's scan (untinted) or flat
  colour, with no pass index. A primitive whose projected bounding box reaches the projected play
  area, taken at the floor and at the top of the tallest layer, is dropped
  (`engine_geometry.cue_intrudes`; `render.json.world_cue.dropped_intruding`).
- Mask images: a non-rigid image-masked layer gets a new mask image per frame and the old one is
  retired (shrunk to 1×1, kept alive until the scene resets), never freed mid-render — Cycles'
  persistent-data image cache is keyed by datablock pointer and a freed pointer is reused, which
  showed another layer's mask on isolated frames (pilot G-3: decals 100–320 px off).
- Archetypes read as objects: `stone_puck`, `coin_token` and `peg` are lathe solids
  (`engine_geometry.turned_profile`: filleted rim + machined top recess / chamfer + raised rim
  around a recessed face / chamfered foot + domed head) whose widest band is exactly the footprint
  radius; boxes and slabs are bevelled; a non-`keep_exact` solid whose effective linear albedo is
  below 0.03 gets a 0.25 clear coat so a black body shows its form. The disc archetypes (`ball`,
  `stone_puck`, `coin_token`, `peg`) accept a footprint whose circularity is ≥ 0.8
  (`engine_geometry.disc_circularity`): filled area over the area of the centred disc at the 95th
  percentile of the outline radius (sampled along the body outline), ignoring outer specks below 2 %
  of the body and filling interior holes up to 15 % of it (an annulus keeps its hole, 0.55; a square
  reads 0.67). The plain max-radius ratio refused O-27/00001's traced shaded spheres at 0.77/0.78 (a
  97 px highlight hole, 1 px antialias specks, a 3 px spur); both balls fell back to 1.1-unit-tall
  `extruded_slab` cylinders in every domain, and under d2's 42° sun each cast a black capsule
  shadow across the target rings. They now read 0.87–0.91 on every frame and build as spheres.
- Plain-surface guard: a plan compiled before the plain-surface rule (§4 Materials) whose
  answer-bearing `keep_hue`/`keep_exact` binding names a `stripes`/`fine_noise` set is built as a flat
  colour (`base_rgb`) and listed in `binding_issues` (`engine_geometry.unplain_surface`).
- Reuses the rendering-route realism stack from `scripts/themes/render_real_variants_blender.py`
  (Cycles bounce budget, HDRI + white balance, sun unless `world.sun.enabled` is false, back light
  when `world.back_light`, PBR, curvature wear, micro-bevel, foliage translucency, lens/sensor
  chain without geometric distortion, AgX gated off for `keep_exact`) plus answer-safe set
  dressing (`top_down` only, outside the all-frame union of every layer dilated by clearance +
  prop; the procedural pebble fallback is tinted to 0.78 × the ground's `expected_rgb`). With a
  framing margin the dressing also covers what the camera sees beyond the play area:
  `count × (1/coverage² − 1)` more props (×1.8 size) on the surround, never on the board rim,
  kept only where they project inside the frame (pebbles there take the surround's colour).
- Lighting and exposure: on `top_down` the HDRI white balance is re-derived from the upper
  hemisphere, cosine-weighted (what lights the play area; circus_arena's sky was amber after the
  whole-sphere gains, G-18 d2 tiles 21–26°), gains capped at a max/min ratio of 4 by raising them to a power (never by clipping the low gains: the 2.5 clip left lythwood_lounge, which needs 3.57, a red residual (1.33, 0.94, 0.93) that turned pastel greens 31–59° yellow) and recorded with
  `white_balance_rule`. Before the frames, a 64 px / 16 spp probe of frame 0 through the same
  compositor measures the mean Rec.709 display luma; below 0.16 the view exposure is raised by
  log2(0.30 / mean), at most 2.5 stops (`realism.auto_exposure`; pilot G-45 d1 rendered at 0.023).
  The camera-response vignette blur is a fixed 21.5 % of the frame (was 220 px absolute, so
  previews were darker than production).
- Render budget: the plan's `render` keys (§4) are applied over the rendering-route defaults and
  recorded in `render.json.cycles`; the shading-level micro-bevel (4 rays per shade point) is kept
  off flat surfaces (ground, board, surround, backdrop), image-masked decals, dressing, and solids
  that already carry a geometric bevel; `rr` wear's Scale ≥ 100 scratch noise is capped at 2
  octaves (its finer octaves are sub-pixel). Measured 2026-09-15 on G-13/00000 (PVC state), local
  Blender 4.3.2, `--preview-size 384 --device cpu --threads 4`, frames 0/25/49: pilot code + its
  32-spp plan 3.75 s/frame (d0) and 3.79 (d3); this code + its 16-spp plan 1.15 and 1.18
  (3.2×; build 0.77 → 1.14 s for the exposure probe). A grain-free single-frame comparison of the
  old budget (32 spp, 12/4/4/12, caustics, light tree, ACCURATE prefilter) against the new one on
  the same plan reads SSIM 0.978, mean |Δ| 1.3/255.
- Per-frame overhead (measured 2026-09-15). Production frames were 10.3 s at 512 px and 14.0 s
  at 1024 px (medians, 212 CPU renders) against only 2.2 / 5.9 s of path tracing: Blender prints
  and flushes one status line per render phase (~86 per frame: sync, 30 "Updating" steps,
  samples, 45 compositor operations) and production sent them to `engine.log` on the CephFS
  PVC at 0.083 s per line (median; 0.03–0.19), ~7 s of every frame at any resolution. Each
  `bpy.ops.render.render` (frames and the exposure probe) now runs with fd 1 redirected to a
  file in the system temp directory (`BlenderStdoutCapture`; `B500_BLENDER_STDOUT=passthrough`
  restores the old stream); the captured lines are parsed into
  `render.json.timings.frame_phases_mean` (`apply_frame_s`, `blender_render_s`,
  `blender_sync_s`, `blender_path_trace_s` incl. denoise, `blender_composite_s`,
  `blender_save_s`, `index_read_s`, `idpass_stats_s`, `lines`) and the tail is echoed to stderr
  if a render raises. Also: ID-pass statistics compare each pass only inside its block-aligned
  bounding box (1024 px, 60 passes: 0.131 → 0.032 s; 200 passes: 0.39 → 0.03 s); mask tracing
  and moments work on the mask's bounding box; a non-rigid layer whose frame entry, mask,
  merged children and presentation hash to the signature its mesh was built from is not
  rebuilt (`timings.nonrigid_rebuilds_skipped`; G-3/00000 skips 37 % of rebuilds). Local
  Blender 4.3.2, `--device cpu --threads 4`, interleaved, two runs each, medians: with a
  simulated slow log (0.05 s per line) O-27/00000 d0 at 64 px went 4.85 → 0.08 s/frame (the
  local fixed cost, unchanged with a fast log); G-3/00000 d0 (60 non-rigid layers) 0.51 →
  0.20 s/frame at 128 px (`apply_frame` 0.37 → 0.07 s) and build 10.1 → 6.1 s; O-27 and O-75
  at native 512 px, 16 spp: 2.04 → 2.04 and 3.04 → 2.99 s/frame (path tracing dominates
  locally). Outputs are identical: with the sensor grain muted (it is unseeded, so two runs of
  the same code differ by it, SSIM 0.29), probe frames are byte-identical and every
  `idpass.npz` array equal (centroid max Δ 0) on O-27, O-75 and G-3. Expected in production:
  a ~7.6 s fixed cost falls to ~0.5 s (the one remaining log line per frame plus real sync,
  compositing and I/O), i.e. ~2.7 s/frame at 512 px and ~6.5 s at 1024 px — to be confirmed on
  the next production render's `frame_phases_mean`.
- Outputs in `RENDER_DIR`:
  - `video.mp4` — H.264, yuv420p, native W×H, native fps, **exactly** native frame count; checked
    with ffprobe after encoding (`render.json.video.verified`, a mismatch fails the render).
  - `probe_first.png`, `probe_mid.png`, `probe_last.png` (with `--probe` only these are rendered).
  - `idpass.npz` (`bench500-idpass/v1`) — per rendered frame and `pass_index`: `count`,
    `centroid` `[x, y]` (index convention), inclusive `bbox`, and `mask_q`, the block-majority
    quarter-resolution mask packed with `np.packbits(axis=-1)`; plus `frames`, `pass_index`,
    `layer`, `mask_q_shape`, `downsample`, `width`, `height`.
  - `render.json` (`bench500-render/v1`) — `status` (`running | probe | complete | partial |
    preview | failed | refused`), plan and state sha256, camera, world mapping, per-binding build
    record, `binding_issues`, `build_notes`, `low_contrast_layers` (built layers whose expected
    colour is within 30 RGB of the ground's — a diagnostic, e.g. a light grid on a light ground),
    surfaces, lights, dressing, realism, bounces, timings, Blender version, device, GPU name,
    threads, seed, `downscale`, `error`/`traceback` on failure.
- Debug flags: `--only-frames` renders a subset (`partial`); `--downscale N` renders W/N × H/N
  with identical framing and upsamples the ID pass back to native size (`preview`, never accepted
  as `complete`); `--preview-size PX` does the same with the longer side at PX (any size,
  nearest-neighbour ID-pass upsampling). Local smoke: `make_engine_fixture.py build --size 192 --frames 12` writes five
  `ready` plans binding all 20 archetypes (both views, a tilted + azimuth camera, a compiled
  tint); `make_engine_fixture.py check --render DIR` compares the ID pass with the state
  (tolerance 2 px).

## 6. `gates/<F>/<S>/<d>.json` — schema `bench500-gate/v1`

Hard gates (any FAIL ⇒ candidate rejected):

| gate | rule |
|---|---|
| `format` | decodes; W, H, fps, frame count equal native |
| `technical` | no NaN/black/white frames; mean luminance in [0.08, 0.92] |
| `placement` | per bound answer-bearing layer, per frame present in the state: ID-pass centroid within `max(6 px, 1.5 % of frame diagonal)` of the state centroid; on a frame where the layer shows < 50 % of its expected area, or misses the bar, the error is the smaller of that and the distance to the centroid of the part of its state mask no other layer covers (G-21: a bar sweeping over the shapes; G-240: a static border revealed stroke by stroke from under a shrinking track, 50–99 % shown and 35–60 px from the full centroid) — at most 2 % of frames may miss while < 50 % shows; a frame where the visible part is below 24 px projected and the ID pass below 12 px is a speck — a few pixels carry no centroid (O-27's 23 px scatter of 1 px dots, one pixel in the ID pass, 12.7 px from the scatter's centroid) — and its error is instead the ID centroid's distance outside the layer's projected state box grown by 2 px (`speck_frames_boxed`); on a fully shown stroke at least 8× longer than wide and at most 8 px wide on screen the error is the smaller of the centroid error and the largest edge difference between the ID box and the projected state box — pixel-centre coverage of a sloped 2.3 px line alternates between 2 and 3 rows along it, and G-189's full-width rail read 33.7 px off on every frame with its box within 1.5 px (`stroke_frames_boxed`); a frame whose projected state footprint has momentarily collapsed below 24 px **and** below half the layer's own median footprint is not read at all (`unmeasurable_frames`) — that is the birth frame of every growing mark, where the abstract holds a handful of pixels whose centroid is a coin toss while the render shows the object at the size it was built (G-221/00000's outline is a 16 px seed at f44, 207 px off, against a 2.2 px median over its other 40 frames; G-212/00000's t1 reads 52.8 px at f22 off a 13 px seed against 1.3 px), while a layer that is tiny THROUGHOUT keeps its frames and the speck rule places it (O-27's scatter); on a partial frame the error may also be that same box distance (`partial_frames_boxed`) — the render need not hide the same part the abstract does, a 3D prop occludes by depth and the abstract by paint order, so G-140/00000's marker shows 87–660 px of an expected 3,619 and reads 125–133 px off the full-mask centroid on 20 frames with its ID centroid INSIDE the projected box (distance 0.0) on every one |
| `presence` | ID-pass presence agrees with state presence on ≥ 98 % of frames; excused: frames where the layer is occluded in the state (≥ 90 % covered) or covered in the ID pass by a built layer of indistinguishable abstract colour (ΔE00 < 10), on every frame; frames where **any** other built pass covers ≥ 90 % of the projected footprint (`excused_render_occluded_frames`), when at most 25 % of the frames the layer exists on disagree — a solid prop hides what is under it whatever colour the abstract painted it, and G-136's dots are covered by the red answer RING that circles them (a 2.8 px abstract outline the engine lays down at its presented width) on exactly the frames production called absent, identically in all five worlds; past the cap the object is buried, not occluded, and presence fails; frames below 12 px projected area, or thinner than 1 px on screen (state box short side, inclusive, × the projection scale — O-75's draining column ends as a 33 × 1 px sliver, 0.82 px tall), when at most 25 % of frames still disagree, or on every frame when the layer is below 12 px or thinner than 1 px (box short side, not the stroke thickness — a thin ring that the engine widens must still show) on every frame it exists |
| `silhouette` | IoU(ID mask, state mask) ≥ 0.50 (`extruded_slab`, `tile`, decals ≥ 0.75); frames where < 50 % of the footprint shows because it is occluded (state, or same-colour cover of the hidden part) are skipped. The state mask is projected the way the engine renders it — **warped at full resolution, then block-downsampled** (`warp_state_quarter`), never downsampled first and warped with a quarter-conjugated homography, which quantises the shape before it is placed and loses a whole cell wherever an edge falls mid-cell. Measured on G-160/00004, a black numeral decal the engine paints straight from the state mask: the old order read 0.657–0.941 against the ID pass and **byte-identical across four different worlds** — the signature of an instrument artifact, not a render property — where this order reads 1.0000 in every one. `presence`'s occlusion tests project the same way. |
| `colour` | `keep_hue`: hue distance ≤ 18° on the object's diffuse-colour pixels (S ≥ min(0.20, max(0.04, 0.4 × the target's S)) — a pastel renders below 0.20 with its hue intact, G-240's (238,178,226) at S 0.147, 0.9° off —, V ≥ min(0.12, half the target's own V) but never below 0.03 — a fixed floor discards the whole object when the abstract colour is darker than it, and G-174's (21,4,30) mark, chroma 16.4 so not the achromatic path, sits at V 0.118: no rendered pixel could qualify and the layer FAILed "no diffuse-colour pixels" by construction, in 10 of the 16 records carrying that note —, second-largest channel < 250 — a bright pixel keeps its hue until two channels clip, G-206's red rings read V 0.99 at hue 0.0; `beam`/`emissive_light`: S ≥ 0.06, no clip test — a glow's colour lives in bright pale pixels), read only on frames where the abstract shows at least half of the layer **and** where the layer's own ID pass holds at least half of its projected footprint — under that, what is left is a rim of quarter cells whose dilated ID region straddles the occluder and the sample carries the occluder's colour, which is why G-136/00001's white dots read chroma p90 20.9–33.6 against a 3.7–16.6 median (the frames the red answer ring covers them); a mark with `emissive` ink uses the glow filter (checked when the ID pass holds < 90 % of its projected area: G-240's borders under the shape-coloured track that hides them read that track's colour) and never on cells another pass holds (`covered_frames_skipped`; all frames covered ⇒ `SKIP`); achromatic targets: chroma ≤ 20, read on the darker half of the pixels for a dark target (V ≤ 0.35) and the lighter half for a light one (V ≥ 0.75) — a thin ink's colour lives in its darkest pixels; a stroke thinner than 6 px on screen (presented width) is read after removing the chroma its neighbours bleed into it (`bleed_compensated`: per pixel, the YUV chroma component along the mean chroma of the ring 2–5 px outside the stroke within a 9 px window, up to all of it, is removed, luma kept; the record carries `bleed_compensated`, `stroke_px`, `raw_value`) — 4:2:0 video carries chroma at 2 px, so O-39/00001's 3 px flag pole (27,29,26) over the red goal disc read chroma 23–26 in d1/d2 (local 384 px d1 render: raw 26.1 → 6.1; its lossless core reads 8–12); a brown ink on grey (22) or a purple one on red (31) still fails, a tint pointing the neighbour's way (brown on red, 18) is the limitation; `keep_exact`: ΔE00 ≤ 8; `SKIP` for strokes thinner than 2 px after projection, at the presented width when `presentation` grew the stroke (a 1 px rim has no pixel of its own colour) |
| `visibility` | answer-bearing object's local contrast vs a 12 px ring ≥ 0.06 (Weber, luminance) or ΔE00 ≥ 10, on ≥ 95 % of measured frames; a **thin answer mark** (plan `presentation.mark`, or any answer-bearing `decal_paint`/`decal_print` whose shape is ring/line/polyline/curve/arrow) must also read at viewing scale on ≥ 95 % of its frames, **or on as large a share of them as the bench item's own clip does** when that is less (`mark_view.required_fraction`) (`mark_view`, `gate_render.mark_visibility`) — a layer that is a filled body (`presentation.filled_body` on the state's boxes and areas) is never a thin mark, whatever its class or plan presentation says, and takes the ring test (G-3/00001's 124 px square, recovered as a 2.82 px polyline, read 0.94/0.94/0.00 on d0/d2/d4; a local 384 px render of d4 re-gated 0.06 → 1.00): frame and projected state mask area-downsampled to 256 px on the long side, chroma carried at half that resolution (as 4:2:0 video carries it); a cell the mark covers (≥ 0.2, or half the peak coverage) is distinct when the 20th percentile, over the nearest cells 2–6 cells away in 8 directions outside the mark's support (grown stroke, halo, merged arcs, its ID region) and outside every other built pass whose abstract colour is the mark's own (ΔE00 < 10, as the ring test excludes them — G-240/00001's shape-coloured rim tracks lie on the shape they border: on a local render of d3, t0 0.00 → PASS and t1 0.00 → 0.75), of the lightness difference is ≥ 8 L* or of ΔE00 is ≥ 25; a frame reads when ≥ 50 % of its cells are distinct; the differences are **not** divided by the cell's mark coverage (`median_coverage`, reported) — both bars were calibrated on diluted measurements, and giving the dilution back without re-deriving them passed the `faint_mark` control on a 1024 px real render. **The reference is the floor instead.** The same test runs on `state.source` with the identity homography over the same frames (`reference_fraction`, `reference_frames`); both arms take the same downsample, so a thin stroke's dilution is common to them and cancels. The render must reach min(0.95, `reference_fraction`): G-140/00000's t2 triangle rim reads 0.01 in the abstract, so its render is not held to a bar it was never a twin of (`SKIP`, or the ring test if that measured anything), while G-136/00000's answer rings read 0.88–0.96 there and their renders still have to. Offline, `B500_ABSTRACT_ROOT` re-roots the recorded source path; with no readable source the absolute 0.95 bar stands. Only frames where ≥ 50 % of the projected mark lies on its own ID region count (a displaced mark is `placement`'s defect). Calibrated on G-219/00003's lossless production frame 119 at 1024 px: d1's 1.4 px red ring on the dark pool 0.25 of cells distinct (median ΔL 3.1, ΔE00 17.8) against 0.87–0.93 for d0/d2/d3/d4's legible rings; the ring test had passed d1 at Weber 0.55 by averaging the bright square with the dark ground; after presentation all five read 1.00. A dashed mark is measured on its dashes: gaps are neither mark cells nor, within one cell of a dash, neighbours (a synthetic 3 px dashed ring on a dark ground reads 1.00, the same ring at the ground's lightness 0.00; O-27/00001's dashed rings, once bound, read 1.00 on d0 and d1). A layer none of whose measured frames isolates 6 of its own pixels is `SKIP` (sub-resolution; placement and presence gate it) — production had FAILed four such slivers with value None — except a thin answer mark, which FAILs |
| `stability` | static background luminance change between consecutive frames p95 ≤ 0.02 (no flicker): 16 px blocks outside the moving objects grown by max(16 px, 4 % diagonal); when no such block survives (small or crowded frames), 4 px cells outside the moving objects grown by one cell (`mode: fine_4px_fallback`, needs ≥ 2 % static cells); `SKIP` when neither exists |

Soft metrics (rank only): `flatness` (fraction of 16 px blocks with Laplacian variance < ε — the
diagram look), ground texture energy, saturation p90, dressing count, render seconds.

Record (`gate_render.py`): `verdict` `PASS | FAIL | not_rendered`, `failed` (hard gates that
failed), `hard.<gate> = {status PASS|FAIL|SKIP, value, threshold, op, per_layer: [..same per layer..],
worst_layer, failed_layers, ...detail}`, `soft`, `gated_layers`, `gated_rule`, `excluded_layers`,
`notes`, `summary` (the one-line caption string). Per-layer detail added in `2026-09-16.1`:
`presence.excused_render_occluded_frames`, `placement.unmeasurable_frames` and
`placement.partial_frames_boxed`, and `visibility.mark_view.{median_de00, median_coverage,
reference_fraction, reference_frames, required_fraction}` — `median_de00` was computed and never
recorded before, which left the chroma leg of the mark test invisible in the evidence.
Each defect is attributed to one gate: frames
`technical` flags are excluded from the content gates, content gates read only frames where the
object is present in both state and ID pass, `silhouette` aligns centroids first, `stability`
excludes moving objects.

**Which layers are gated.** A binding is never gated when `build: false`, `absorbed_by` is set,
`pass_index` is null (overflow) or its layer is not in the state. Of the rest, `answer_bearing`
comes from the plan binding, else the card element (`gated_rule: answer_bearing`). Only bindings
whose flag is absent from both fall back — `keep_hue`/`keep_exact` ones
(`colour_rule_fallback`), else all of them (`all_bound_fallback`); a binding marked
`answer_bearing: false` (an unbound static decal) is never gated by a fallback, and a plan marking
every binding false gates nothing (`no_answer_bearing` ⇒ `placement`, `presence`, `silhouette`, `visibility` FAIL: nothing vouches for the answer).
Compiled plans always carry the flag, so the fallbacks only serve hand-written fixtures.
`excluded_layers = {absorbed, not_built, no_pass_index, not_in_state, not_answer_bearing}` lists
layer ids; an answer-bearing binding without an ID pass is named in `notes`.

**`not_rendered`.** No gate runs and the file is still written (exit 0) when: the plan is missing
but `plans/<F>/<S>/blocked.json` exists (`source: blocked`); the generic engine refuses the plan
(`engine_geometry.plan_refusal`: `needs_plugin`, a missing or unknown `status`, another schema) and
`render.json` does not record a complete render by a plugin engine (`render.json.plugin`) —
leftover `video.mp4` from a generic render is not gated (`source: plan`); or `render.json.status`
is `refused|not_rendered|needs_plugin|blocked|blocked_roundtrip|skipped` (`source: render`). The
record carries `not_rendered: {source, reason, plan_status, render_status}`, `failed: []`, every
hard gate `SKIP` with the reason as note, every soft metric null and `summary: "NOT_RENDERED
<reason>"`. A missing plan without `blocked.json`, or a missing state, is an input error (exit 2,
no file).

**Controls** (`gate_controls.py`). `--synthetic DIR` builds a consistent synthetic unit and
`--root R --unit F/S/d --out DIR` corrupts any real render; each copy is gated and tabulated.
Expected: `clean` fails nothing; `displaced` (target moved 5 % of the width, video and ID pass) →
`placement`; `missing` (target inpainted out of 10 % of its frames, ID pass too) → `presence`;
`recoloured` (+40° hue on the target's pixels) → `colour`; `frame_count` (last frame dropped) →
`format`; `black_frame` (middle frame black) → `technical`; `flicker` (odd frames ×0.90) →
`stability`; `invisible` (everything but the answer-bearing objects painted the target's own
colour) → `visibility`; `faint_mark` (every pixel of the plan's thin answer mark takes the inpainted
ground's lightness and keeps its hue at 30 % of its chroma — production G-219/00003 d1 — ID pass
unchanged) → `visibility`, skipped (uninformative, ok) on a plan without a mark. The `faint_mark`
target is that mark; for the others the target is the answer-bearing `keep_hue` binding with a chromatic
colour (HSV S ≥ 0.25, V ≥ 0.2) and the largest mean ID-pass area — a hue shift on a near-black
groove is unmeasurable and made the control uninformative on the first real render. A row is
uninformative (not wrong) when its gate already fails on the clean copy; a `not_rendered` clean
copy aborts the matrix. Measured 2026-09-15 on real Blender 4.3.2 renders of the engine fixture
(192 px, 12 frames, 4 spp CPU): all 8 rows as expected on plans 1–4 (side, tilted top-down, top-down,
tilted side); plan 0's clean copy fails `colour` (green `block` on tinted Wood062 reads 30° off),
so its `recoloured` row is uninformative and the other seven hold. Re-measured 2026-09-16 for
gate version `2026-09-16.1`: all nine rows hold on the synthetic unit, with and without a mark
and in both views (`faint_mark` → `visibility` only). On a real 1024 px production render
(`--root … --unit G-219/00003/0`) the intended gate fires on every row, and `displaced` also
trips `colour`+`visibility` while `recoloured` also trips `visibility` — a crude pixel
corruption on a real render moves the object onto a different ground or changes its local
contrast. Both are unchanged from gate version `2026-09-15.3`, so they bound the corruption,
not the gate. The synthetic unit takes
`SyntheticSpec(mark=True)` (CLI: `--synthetic DIR --mark [--view side]`) for a 5 px salmon-red answer ring painted on the ground (static layer
`s1`, pass 4): clean fails nothing, `displaced` fails `placement` only, `faint_mark` and
`invisible` fail `visibility` only (top-down and tilted); the pre-change gate passed the
`faint_mark` copy (ring Weber 0.021 but ΔE00 26.2 ≥ 10).

## 7. Selection — `selection/<F>/<S>.json`

1. Deterministic: drop candidates with any hard-gate FAIL or verdict `not_rendered`. 0 survivors
   ⇒ `status: "none"` and the sample is queued for a re-render with fixes (`rerender.failed_gates`
   per rendered domain, `rerender.not_rendered` per unrendered one) — unless **every** domain is
   `not_rendered`, which is `status: "not_rendered"` (nothing to fix by re-rendering; needs a
   plugin or an unblocked state); 1 survivor ⇒ it is selected with `reviewer: "not needed"`;
   ≥ 2 ⇒ `status: "review"`. Fewer than 5 gate files ⇒ `incomplete`.
2. `make_sheets.py` builds `review/<F>/<S>/sheet.jpg` — abstract row `[A]` + one row `[d]` per
   candidate, the same 8 evenly spaced frame indices each (cells labelled `f<i>`; clips with
   aspect ≥ 1.6 wrap to two lines of 4), each row captioned with domain key, world, soft metrics
   and the gate `summary` (`!` after a failing gate; `REJECTED` rows red, `NOT RENDERED` rows amber
   with empty cells) — plus `endpoints.jpg` (first/last frames, larger) and `candidates.json`
   (schema `bench500-candidates/v1`: `prompt`, `native`, `abstract.{video,frame_indices}`, `card`,
   `family_task`, `family_dynamics`, `candidates[]` with `index, domain_key, world, camera, video,
   verdict, failed, not_rendered, summary, hard.<gate>.{status,value,threshold,worst_layer}, soft,
   margin, frame_indices, eligible`, and `eligible`, `not_rendered`, `pre_ranking`,
   `missing_domains`, `review_file`).
3. The **`bench500-blender-reviewer`** agent (definition in `.claude/agents/`) reads the sheet,
   prompt and gate reports and returns the best index, an acceptable set, a ranking and one
   sentence per candidate. It judges, in order: same problem and same answer; same dynamics;
   physically possible in the depicted world; legibility of every answer-bearing element;
   realism only as a tie-break.
4. `selection/manifest.json` collects all 500 decisions with the chosen video path.

## 8. Kubernetes

- **State + plans** — `k8s/bench500/job-b500-state.yaml`: CPU Indexed Job, `pytorch/pytorch:2.4.0`
  image + `pip install opencv-python-headless==4.10.0.84`, 20 shards, 4 CPU / 8 Gi. Runs
  `run_shard.py --stage state` (below). `B500_STATE_ONLY=1` (`launch_job.py --env
  B500_STATE_ONLY=1`) strips `card` from the shard's units and runs them with `--units-file`, so
  only `extract_state.py` runs (every unit `state_only_no_card`) and no plan is compiled from a
  card still being written; `B500_SRC` may point at a `src-snapshots/<tag>` while production is
  busy.
- **Probe workers** — `k8s/bench500/job-b500-probe.yaml`: GPU workers poll
  `/outputs/bench500-blender/probe-queue/`, claim a request by atomic rename, render `--probe`,
  write `probe-results/<id>/`, and exit 0 after 30 idle minutes (`--idle-exit-min`; the idle clock
  restarts after each request), which ends the work-queue Job. Requests name a source snapshot so
  concurrent agents never race on staged code. Work-queue Job (no `completions`), `parallelism`
  = worker count, 8 CPU / 24 Gi / 1 GPU.
- **Production** — `k8s/bench500/job-b500-render.yaml`: GPU Indexed Job (defaults 60 completions /
  40 parallel), generic `nvidia.com/gpu` pinned by required node affinity to the render-card
  allow-list `nvidia.com/gpu.product In [NVIDIA-GeForce-RTX-4090, NVIDIA-L40S, NVIDIA-L40,
  NVIDIA-RTX-5000-Ada-Generation, NVIDIA-GeForce-RTX-3090, NVIDIA-RTX-A6000, NVIDIA-A40,
  NVIDIA-RTX-A5000, NVIDIA-A10, NVIDIA-L4]` (label values as the cluster spells them, 2026-09-15;
  `check_manifests.RENDER_GPU_PRODUCTS`) — never GTX 10-series / TITAN / 2080 Ti / Quadro Turing /
  T4 / V100, MIG slices, RTX PRO 6000 Blackwell (unvalidated with 4.3.2) or the A100/H100 quota
  lanes — plus the known-bad hosts excluded, **no tolerations, no priorityClassName**, 12 CPU /
  32 Gi / 1 GPU requests = limits, `/dev/shm` memory emptyDir, `set -euo pipefail`,
  `backoffLimitPerIndex: 2`, `ttlSecondsAfterFinished: 172800`. Blender: the pod untars the single
  PVC tarball `$B500_BLENDER_TAR` to `/opt/blender` (`tar -xJf … --strip-components=1`; exit 2 if
  it is missing) — never a copy of the unpacked `/outputs/tools/blender-*` dir (5.6k small files,
  394 s on CephFS), never a per-pod download. The pod prints `B500_TIMING container_start_unix`,
  `apt_s`, `pip_s`, `blender_untar_s`. Units are assigned to shards by estimated cost
  (frames × W × H) **greedily, largest first to the least-loaded shard** (LPT — was "round-robin";
  on the real 2,500 units LPT gives max/mean shard cost 1.0008 at 60 shards); a shard skips units
  that are complete (section 8.2: verified video AND parseable gate), so a retry resumes. Each unit
  renders and gates in the same pod; the sample's sheet is built by whichever pod gates the last of
  its five domains.
- **GPU smoke** — `k8s/bench500/job-b500-gpu-smoke.yaml`: the render pod template with one
  completion; benchmarks Cycles OptiX/CUDA on the factory cube and round-trips the probe lane on an
  isolated queue root (`/outputs/bench500-blender/smoke/probe-lane`) with a stub engine. Same
  affinity and tarball install as production.

### 8.1 Tools (`scripts/bench500/`)

| tool | where it runs | what it does |
|---|---|---|
| `stage_src.sh [--tag T \| --dest P] [--force] [--dry-run]` | workstation | tars git-tracked files + new files under `scripts configs docs k8s src tests` (never `outputs .venv assets-local __pycache__`), extracts through `kubectl exec -i think-gen-mon` into `<dest>.staging-<pid>`, verifies the file count, swaps in, writes `STAGED.json` (git sha, dirty count, archive sha256). Destinations are allow-listed: `/outputs/think-gen-src-blender500` (production; refused while a `b500-render/state/probe` job is active unless `--force`) or `/outputs/bench500-blender/src-snapshots/<tag>` (immutable unless `--force`). CephFS makes this ~3 min for ~500 files. |
| `stage_blender.sh [--version 4.3.2] [--pod think-gen-mon] [--force]` | workstation | once per Blender version: inside the helper pod (python3, no curl), fetches `blender-<V>.sha256` and streams `blender-<V>-linux-x64.tar.xz` from download.blender.org into `/outputs/bench500-blender/tools/.<name>.partial`, verifies the published sha256, renames into place and writes `<name>.sha256`. A verified tarball is left alone without `--force`. 2026-09-15: 368.9 MB in 45 s, sha256 `4da1c956…5592e6`. |
| `make_units.py [--render-shards 60] [--state-shards 20] [--push]` | workstation | enumerates the local bench mirror (geometry from `packets/<F>/packet.json`, decoding only when a packet is missing), validates cards (schema, family, domain indices 0–4, unique keys), writes `units.json` + `shards/{render,state}-<k>.json`; `--push` swaps them into `/outputs/bench500-blender/units/`. Families with a missing or invalid card get state units but no render units and are listed in `missing_cards` / `invalid_cards`. |
| `run_shard.py` | render/state pods | see 8.2 |
| `probe_worker.py` / `probe_client.py` | probe pods / workstation | see 8.3 |
| `check_manifests.py FILES` | workstation | policy check, exit 1 on: namespace ≠ `svcl-self-improve`, name > 63 chars or (Indexed) `<name>-<last index>` > 63, name without `b500-`, any `tolerations`, `priorityClassName` on anything but a pinned H100 (`opportunistic`), `nvidia.com/a100` without the SXM4 pin, a `sh/bash -c` script without errexit + pipefail, any reference to `/outputs/natural-bench500`, `/outputs/think-gen-src-bench500` or `natural-omni-500x5`; `quota-lane`: a `b500-` pod requesting `nvidia.com/a100`/`h100`; `gpu-product`: a generic `nvidia.com/gpu` pod without a `nvidia.com/gpu.product In` pin, or admitting a product outside `RENDER_GPU_PRODUCTS` (intersection of nodeSelector and every `In` expression); `bad-host`: a generic GPU pod not excluding the known-bad host; `blender-install`: any string naming `/outputs/tools/blender-*`, a non-comment `download.blender.org` fetch, `BLENDER=/outputs/…`, or a container that runs Blender (`--blender`, `blender_engine.py`, `BLENDER=`) without `B500_BLENDER_TAR` under `/outputs/bench500-blender/tools/` and a `tar -x` line of it. Warns on requests ≠ limits, a Job without TTL. |
| `launch_job.py MANIFEST [--completions N] [--parallelism N] [--name] [--env K=V] [--apply]` | workstation | renders parameters into a manifest (keeps `B500_NUM_SHARDS` = `completions`, clamps parallelism), runs the policy check and `kubectl apply --dry-run=client`, then applies only with `--apply`. |

`units.json` — schema `bench500-units/v1`:

```jsonc
{"schema": "bench500-units/v1", "pvc_root": "/outputs/bench500-blender", "pvc_bench": "/outputs/vbvr-bench",
 "families": 100, "samples": 500, "families_with_card": [..], "missing_cards": [..], "invalid_cards": {"F": "reason"},
 "state":  {"num_shards": 20, "units_total": 500, "cost_total": .., "shard_costs": [..], "shard_units": [..], "max_over_mean": 1.001,
            "units": [{"id": "O-27/00000", "stage": "state", "family", "sample", "split", "generator", "width", "height", "fps", "frames",
                       "cost", "clip", "prompt", "state_dir", "state", "masks", "plans_dir", "card": "configs/bench500/families/O-27.json", "shard": 7}]},
 "render": {"num_shards": 60, ..., "units": [{"id": "O-27/00000/3", "stage": "render", ...same sample fields...,
            "domain_index": 3, "domain_key": "..", "plan", "render_dir", "render_json", "video", "gate", "shard": 41}]}}
```

All unit paths are cluster paths; `card` is relative to the staged source root.

### 8.2 `run_shard.py` — CLI, resume, logs

```
python run_shard.py --stage render|state (--units-json U --shard-index K | --units-file F)
  [--src SRC] [--root /outputs/bench500-blender] [--bench /outputs/vbvr-bench] [--log-dir <root>/logs]
  [--blender B] [--assets-root A]
  [--device optix] [--threads N] [--samples N] [--probe] [--overwrite] [--no-sheets]
  [--require-gpu] [--max-fail-frac 0.5] [--commands-json J] [--engine-arg X]... [--dry-run]
  [--plan-status ready]... [--scratch DIR (default $B500_SCRATCH)]
```

`--shard-index` defaults to `$JOB_COMPLETION_INDEX`; `$B500_NUM_SHARDS` must equal the stage's
`num_shards` in `units.json` (exit 2 otherwise). Sibling scripts are invoked through argv templates
(overridable with `--commands-json {step: [argv...]}` without a code change):

| step | default argv (placeholders are unit fields plus `python blender src root bench assets device`) |
|---|---|
| extract | `{python} {src}/scripts/bench500/extract_state.py --clip {clip} --family {family} --sample {sample} --split {split} --out {state_dir}` → writes `state.json` + `masks.npz` into `--out` |
| compile | `{python} {src}/scripts/bench500/compile_plans.py --state {state} --card {card} --out {plans_dir}` → writes `<d>.json` for all five domains |
| engine | `{blender} [-t N] -b --python-exit-code 1 --python {src}/scripts/bench500/blender_engine.py -- --plan {plan} --out {render_dir} --assets-root {assets} --device {device} [--probe] [--samples N] [--overwrite]` (section 5) |
| gate | `{python} {src}/scripts/bench500/gate_render.py --plan {plan} --state {state} --render {render_dir} --out {gate}` |
| sheets | `{python} {src}/scripts/bench500/make_sheets.py --root {root} --family {family} --sample {sample} --bench {bench}` (`--bench`, default `/outputs/vbvr-bench`; run once all five `gates/<F>/<S>/<d>.json` exist; skipped if the script is not staged) |

Render unit (production): **complete** means `render.json.status == "complete"` AND `video.mp4`
probes (`ffprobe -count_packets`, one packet per x264 frame; a truncated or moov-less file reads
short or unreadable) at the unit's `width`, `height` and `frames` AND the gate file parses as JSON.
Complete ⇒ `skipped`. A verified render whose gate is missing or corrupt is re-gated without
re-rendering (`engine: "reused"`). Otherwise the plan is read: no plan but `blocked.json` next to it
⇒ `blocked`; plan `status` not in `--plan-status` (default `ready`; `needs_plugin` plans are not
renderable by the generic engine) ⇒ `not_renderable` with `plan_status`; neither is a failure or
an attempt. A renderable unit has its stale gate deleted and its output directory emptied
(`clean_partial`: everything except `probe/`, refused outside `--root`; the count is logged as
`cleaned_entries`, and a failed verification as `resume`), then the engine runs (timeout
`max(1800 s, 45 s × frames)`, process group killed on timeout), `render.json.status` must be
`complete` and the video must verify (else `engine_incomplete`, `render_status:
"video_unverified"`), then it is gated (a gate that does not parse is `gate_error`). With
`--scratch` (the render Job sets `B500_SCRATCH=/tmp/b500-scratch`) the engine's `--out` is
`<scratch>/<F>__<S>__<d>` on node-local disk — writing each 1024 px PNG + 32-bit index EXR straight
to CephFS cost 6–21 s per frame in the 2026-09-15 proof — and after verification the finished files
are copied into `render_dir` (stale files removed, `probe/` kept, each file via a `.partial` rename,
`render.json` last so an interrupted copy never reads complete), the PVC copy is re-verified (else
`publish_failed`), and the scratch dir is deleted; the gate reads `render_dir`. While the engine runs
on a GPU, `nvidia-smi` memory is sampled every 10 s into `gpu_mem: {peak_mib, last_mib, total_mib,
series}`. The render
stage exits 2 at start when `ffprobe` is not on PATH. `--probe` renders into
`<render_dir>/probe/` (accepts status `complete|probe|probe_complete`) and never gates. State unit:
extract unless `state.json` exists, then compile unless all five plans exist; a family without a
staged card is `state_only_no_card`, not a failure. Subprocess output streams to
`<log-dir>/units/<unit id>/{engine,gate,sheets,extract,compile}.log` (`.../probe/` under
`--probe`), never into the engine's output directory.

`logs/<shard>.jsonl` (shard = `render-007`, `state-013`, or the units file stem) appends, across
retries, one `{"event": "start", host, node, gpus, src, units}` line, one line per unit
`{unit, outcome, engine: {rc, seconds, timed_out, stderr_tail, log} | "reused", gate: {...},
gate_verdict: "PASS" | "FAIL[colour,...]", device, gpu_name, device_warning?, total_seconds, cost,
frames}` and one `{"event": "end", counts, attempted, failed, fail_frac, seconds}` line. Outcomes:
`complete`, `skipped`, `state_only_no_card`, `not_renderable`, `blocked` (not failures;
`skipped`, `not_renderable` and `blocked` are not counted as attempted either) and `missing_plan`, `invalid_plan`, `publish_failed`, `missing_script`,
`engine_failed`, `engine_timeout`, `engine_incomplete`, `gate_error`, `extract_failed`,
`compile_failed`, `error` (failures). A unit failure never aborts the shard. Exit codes: 0; 2
configuration error; 3 when more than `--max-fail-frac` of attempted units failed (what a broken
node looks like — the index is retried elsewhere); 4 no GPU under `--require-gpu`. A gate `FAIL`
verdict is a result, not a failure.

### 8.3 Probe queue protocol (`probe_worker.py`, `probe_client.py`)

Under `/outputs/bench500-blender/`: `probe-queue/<id>.json` (written as a dotfile then renamed;
workers ignore dotfiles), `probe-claimed/<worker>/<id>.json` (claimed by `os.rename`; `.heartbeat`
touched every 60 s), `probe-results/<id>/` (`request.json`, `plan.json` = the effective plan,
`engine.log`, whatever the engine writes — `probe_*.png`, `render.json` — and `done.json`, written
last and atomically). The engine owns `probe-results/<id>/` while it runs (`--out` is that
directory and the worker always passes `--overwrite`), so the worker keeps the effective plan at
`probe-claimed/<worker>/<id>.plan` and the log in local scratch, and copies both in after the
engine exits. Request, schema `bench500-probe-request/v1`:

```jsonc
{"schema": "bench500-probe-request/v1", "id": "O-27-00000-d0-20260914T201500-ab12cd",  // [A-Za-z0-9._-], <= 120
 "submitted": "..", "plan": "/outputs/.../0.json" | null, "plan_inline": {..plan..} | null,   // exactly one
 "state": "/outputs/.../state.json" | null,       // overrides plan.state when given
 "snapshot": "/outputs/bench500-blender/src-snapshots/<tag>",  // or /outputs/think-gen-src-blender500; must hold blender_engine.py
 "probe": true, "samples": 16 | null, "device": "optix" | null, "timeout_s": 1800 | null, "extra_args": [], "attempts": 0}
```

`done.json`, schema `bench500-probe-done/v1`: `{id, worker, node, gpu, started, finished, seconds,
status: ok|failed|timeout|invalid|abandoned, rc, cmd, snapshot, plan, render_status, outputs,
stderr_tail, error?}`. The worker validates the request (schema, id = file stem, snapshot under an
allowed root, plan/state exist) before starting Blender, always passes `--overwrite`, kills the
engine's process group at `timeout_s`, and returns claims of workers whose heartbeat is older than
15 min to the queue (a restarted container returns its own), abandoning a request after 3 worker
deaths. Client: `probe_client.py run --plan P [--state S] --snapshot-tag T [--samples N]
[--timeout 1800]` = submit + wait + fetch into `outputs/bench500-blender/probe-results/<id>/`
(exit 0 only on `status: ok`, 124 on timeout); `submit`, `wait`, `fetch`, `status` separately.
