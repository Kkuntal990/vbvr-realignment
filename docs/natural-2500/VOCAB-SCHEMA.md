# natural-2500 — vocabulary schemas

The design pass draws from a **closed catalogue**. This is what bounds the build: 500 designs may
name only what the catalogue contains, so the renderer needs one builder per catalogue entry, not
one per design. Variety inside a class comes from parameters (proportions, material stack, feature
toggles, wear level), not from new code.

## `vocab/environments.json` — schema `natural2500-env/v1`

```jsonc
{"schema": "natural2500-env/v1",
 "environments": [
  {"key": "cafe_table_window",              // snake_case, unique
   "name": "cafe table by a window",
   "category": "food_drink",                 // one of the 12 design-spec categories
   "surface": {"what": "honed marble table top", "lightness_class": "P",
               "material": "pale honed marble, ring stains, fine scratches"},
   "backdrop": {"what": "bentwood chair back and panelled wall", "distance_m": 1.4,
                "material": "dark stained beech, painted tongue-and-groove"},
   "props": ["sliding-lid game box", "espresso cup and saucer", "sugar bowl",
             "folded newspaper", "brass table number"],
   "lighting": {"key": "large window, side", "hdri_hint": "interior_window_day",
                "time": "late morning", "practicals": ["shaded pendant lamp"]},
   "views": ["side", "oblique_low", "top_down"],   // which camera views this place supports
   "frame_m": [0.3, 1.2],                          // plausible frame widths in metres
   "notes": "Pale ground: use for dark objects and dark answer marks."}
 ]}
```

## `vocab/objects.json` — schema `natural2500-object/v1`

```jsonc
{"schema": "natural2500-object/v1",
 "objects": [
  {"key": "domino_tile_heritage",
   "name": "heritage bone-and-ebony domino tile",
   "shape_classes": ["rect", "square"],      // abstract classes this can stand in for
   "kind": "solid",                          // solid | flat_item | mark | light | fluid | container | vehicle | structure
   "size_m": {"w": 0.024, "d": 0.0075, "h": 0.048},
   "size_reference": "H5 competition domino 24 x 48 x 7.5 mm",
   "construction": ["two-layer bone face over wood back with a perimeter seam",
                    "drilled recessed pips", "centre groove", "brass centre pin",
                    "chamfered edges with handling wear"],
   "build": {"primitive": "box", "features": ["seam", "pip_wells", "groove", "pin", "chamfer"]},
   "materials": ["bone", "ebonised wood", "brass"],
   "colourable": true,                       // can carry the recovered hue
   "colour_region": "face",
   "environments": ["cafe_table_window", "pub_table", "game_cafe"],
   "views": ["side", "oblique_low", "top_down"],
   "notes": "Only plausible standing on a flat foot; thin relative to height."}
 ]}
```

## Rules

1. `shape_classes` uses the packet vocabulary: `disc square rect triangle polygon ring line point
   arrow grid region text container ball agent`.
2. Every object names at least three real `construction` bullets — the catalogue entry IS the
   builder's spec.
3. `build.primitive` is one of `box lathe sphere torus prism extrude sheet tube compound`, and
   `build.features` names the extra passes the builder must implement. Keep features to <= 6.
4. An object used for an answer element must be `colourable` unless the family's colour binding is
   `free`.
5. Environments must include at least 30 with `lightness_class: P` and at least 25 with `D`.
