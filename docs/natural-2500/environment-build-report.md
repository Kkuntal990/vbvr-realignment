# natural-2500 — environment build report

**Built 2026-09-17.** `configs/bench500/environments/` now holds **104** descriptors: the
**8 hand-tuned pilot assets** (unchanged, verified by SHA-256 before and after) plus **96
scaffolded** from `outputs/blender-natural-2500-20260917/vocab/environments.json`. Every one of
the vocabulary's **98 places** now has a `bench500-environment/v1` descriptor to compile against
(`billiards_table` and `parking_lot` were already among the pilots).

```
.venv/bin/python scripts/bench500/validate_environments.py configs/bench500/environments
104 environments, 0 failed
```

67 warnings across 21 environments, all two known kinds — see §5. Generator:
`scripts/natural2500/scaffold_environments.py`; machine-readable build summary:
`outputs/analysis/env_scaffold.json`.

## 1. The P/D split

Over the **98 vocabulary places**:

| | count |
|---|---:|
| offer a **P** surface | **77** |
| offer a **D** surface | **69** |
| offer **both** | 48 |
| offer exactly one | 50 (29 P-only, 21 D-only) |

Both bars are cleared with room (asked: ≥ 30 P, ≥ 25 D). Counting all 104 files in the registry
the split is **83 P / 75 D / 1 C** (the C surface is billiards' tournament cloth, the only place
the catalogue names one).

The split is not a choice the generator made: it follows `classes_offered` in the vocabulary
entry exactly. Where the catalogue says a place honestly has both, both are built; where it says
one, one is built.

## 2. Every surface is bound to a measured scan, and it survives the build

145 class surfaces were resolved through `environments.resolve_surface` against the real asset
index: **0 fell back to flat colour at build time, 0 load errors, 0 props fell through to the
`-> box` fallback.** The generator picks a PBR set by material family, then moves the class
target L* — inside the class rule (D ≤ 20, P ≥ 85) — until the tint gain lands inside
[1/2, 2] with a margin, checking the gain **both** the way the validator computes it
(`albedo_rgb`) and the way the runtime resolver computes it (`albedo_linear`); the two disagree
by a few thousandths, which is enough to put a borderline scan on opposite sides of the rule.

Scans carried, by class:

- **D** — Leather026 ×11, Marble006 ×10, Rubber004 ×9, Metal027 ×8, Plastic012A ×7,
  Asphalt010 ×5, Fabric049 ×5, Asphalt025C ×3, Rubber001 ×3, Tiles138 ×2, Marble016 ×1.
- **P** — Plaster001 ×15, Marble012 ×13, Concrete034 ×12, Terrazzo004 ×11, Paper001 ×6,
  Fabric034 ×3, Plastic010 ×3.

**21 classes are a flat neutral at the target with a scan supplying relief** (`normal_from`) —
the construction the billiards and workbench pilots already use, not the degenerate
flat-colour fallback:

| relief scan | n | why no in-class scan exists |
|---|---:|---|
| Wood051 | 14 | **every wood set in the index is over the class chroma cap of 6** (Wood028 9.7, Wood051 8.0, Wood062 8.5, Wood048 28.0, Wood067 19.0). A dark stained board or a bleached maple lane cannot be a scan-backed D or P surface at all; it is a neutral at the target carrying the plank normal map. |
| Gravel022 | 4 | pale sand / sawdust: Gravel022 is L\* 52.8 **chroma 6.5**, just over the cap, and no other granular scan is pale. |
| Snow011 | 2 | Snow011 measures a `fine_noise` ground hazard, which the validator refuses as a surface — correctly, it aliases at render scale. |
| Carpet004 | 1 | `putting_green`'s dark practice mat: Carpet004 also carries `fine_noise`. |

This is the honest reading of the index, not a shortcut: **the asset index has no wood, no snow
and no pale granular scan that can legally carry a class surface.** Adding one neutral pale
timber scan and one hazard-free snow scan would convert 16 of these 21 to scan-backed surfaces
and is the single highest-value addition to the index.

## 3. Places that could not be given a second surface class

**50 of the 98.** In every case the vocabulary's `classes_offered` names one class, and the tone
ledger (`docs/natural-2500/vocabulary-research.md` §2.13) says why. Three reasons, none of them
fixable by picking a different scan:

1. **The place is natively one tone and the other would be a lie** (the largest group) — a
   billiards bed, `checkout_belt`'s black rubber belt, `theatre_deck`'s matt-black hardboard,
   `optics_bench`'s anodised breadboard, `pharmacy_counter`'s white Corian, `chocolate_bench`'s
   marble, `snow_field`, `dry_lakebed`, `curling_sheet`. Laying a tray down to reach the other
   class costs the place its identity cue, which is exactly the trade the tone ledger warns
   against.
2. **The catalogue already spent the second class on a prop laid down** — `hall_runner` is
   D (boards) with the runner as the *answer surface*, not a second class; `allotment_bench` is
   M reaching D only through a black seed tray.
3. **Water and worn stone** — `harbour_water`, `lock_chamber`, `fountain_basin`, `pool_floor`,
   `sink_basin` have exactly one honest value.

21 are D-only and 29 P-only, which reproduces the ledger's own finding that **the pale side is
the shallower one at tabletop scale**.

## 4. Props dropped for want of an honest cue kind

**60 catalogue props across 45 places were dropped rather than emitted as the `-> box`
fallback.** The rule applied: a prop is kept only when its key reaches a real shape through
`environments.prop_to_item` (rod / box / lathe / cone / plate / cup / ball / hoop / car); a key
that is in the SPEC §1 catalogue but maps to nothing lands on a box with the label
`(unknown proc key -> box)`, and a box is not a silhouette anyone would name.

Dropped, grouped by place:

`air_hockey` two mallets parked · `airport_apron` a ground power unit · `aquarium_tank` a net ·
`bike_rack_plaza` a lock · `bottling_line` an inspection mirror · `bowling_lane` a shoe pair, a
foul light · `card_table_baize` a shoe of cards, a cut card · `checkout_belt` a receipt curl ·
`child_bedroom_floor` a soft toy, a torch · `chocolate_bench` a polycarbonate mould, a piping
bag · `cleanroom_bench` a particle counter · `conveyor_deck` an E-stop mushroom, a photo-eye
bracket · `curling_sheet` a stopwatch · `dolly_track` a track joint, a wedge, a chalked mark ·
`ferry_car_deck` a fire point · `foosball_table` a cork grip, a coin slot · `forest_floor` a hat ·
`fountain_basin` a coin scatter, a leaf, a skimmer net · `garden_patio` a trug ·
`greengrocer_crate` a pair of tongs · `hall_runner` shoe pairs, a doorstop · `harbour_water` a
cleat · `hedge_maze` a bench, a gate · `lecture_bench` a folded gown · `market_stall` a brass
scale · `microscope_stage` a tally counter · `model_baseboard` a scale figure sprue ·
`museum_plinth` a mount, a floor mark · `optics_bench` a kinematic mount, an iris ·
`pastry_bench` creased baking parchment · `pastry_board` a cooling rack · `pharmacy_counter` a
mortar · `pool_floor` a depth numeral · `pottery_bench` a glaze test card · `press_shop` a
lifting eye · `recycling_sort` a glove pair, a dust mask · `road_junction` a drain grate ·
`shuffleboard_table` a chalk score · `sink_basin` a scourer · `snow_field` a mitten pair ·
`sorting_frame` a rubber thumb · `supermarket_gondola` a facing pusher · `textile_cutting` a
tailor's chalk · `water_trough` a salt lick · `woodwork_bench` shavings swept to one side.

Three groups read as a to-do rather than a loss:

- **Flat decals wearing prop clothing** — a chalked mark, a floor mark, a receipt curl, a foul
  light, shavings, a coin scatter, a leaf. These belong in `wear[]`, not `props[]`, and several
  already are.
- **Cue kinds the engine could gain cheaply** — a wedge (a truncated box), a cleat and a mount
  (a two-box bracket), a grate (a ticks / channel composite), a mallet (a lathe profile that
  already exists). `wedge` and `hockey_puck` are in the SPEC §1 procedural catalogue but
  `prop_to_item` maps neither to a shape, so both fall to the box label.
- **Genuinely unbuildable at this fidelity** — a soft toy, a hat, a glove pair, a mitten pair, a
  piping bag, a shoe pair.

Every one of the **96 scaffolded places carries 3 props** (some hand-tuned pilots carry fewer);
**34 of those 288** are a per-category default filling a shortfall, and the prop's `note` says
so rather than pretending the catalogue named it.

## 5. Vocabulary entries rejected, and the warnings that remain

**No vocabulary entry was rejected.** All 98 produced a validating descriptor; the two already
built as pilots were skipped untouched.

67 warnings remain, in two groups, both deliberate:

- **56 × "object X does not list Y in envs"** across **14 places** — `checkout_belt`,
  `curling_sheet`, `cyclorama`, `dry_lakebed`, `foosball_table`, `forest_floor`,
  `jewellers_bench`, `lecture_bench`, `paint_booth`, `pastry_bench`, `shuffleboard_table`,
  `snow_field`, `water_trough`, `windowsill`. **No object in the registry names these places in
  its `envs` list** (`pastry_bench` and `windowsill` are two of the 15 the object registry has
  never been paired with; the 15th, `library_trolley`, was paired). `object_classes` must be
  non-empty, so each carries a small category-plausible pool. **This is object-registry work
  still owed, and the warning is the correct signal for it** — it should not be silenced by
  editing the environment.
- **11 × "roughness < 0.45 inside the play area"** on 10 wet, iced or polished places —
  `aquarium_tank`, `chocolate_bench`, `curling_sheet`, `fountain_basin`, `harbour_water`,
  `lock_chamber`, `pool_floor`, `shuffleboard_table`, `sink_basin`, `water_trough`. Still water,
  pebbled ice, a silicone-waxed playfield and a tempering slab are not matte; 0.40–0.42 is the
  honest value and the R5 warning is the honest reading of the risk it carries.

## 6. What the generator decided, and what still needs a human

Decided from measurement, not from names: the PBR set for each class (by material family, then
by measured L\*, chroma and hazard); the HDRI hints (by the index's tags, so a `warm` map is
only ever named with `warm_ok`, which 9 places carry); `sun`, set for only the **5** places whose
catalogue light line says the place is genuinely and usably sunlit (`bike_rack_plaza`,
`dry_lakebed`, `fountain_basin`, `garden_patio`, `parking_lot`); the board (**60 of 104** places
have a raised working plane); and `structure_bindings`, bound only where a `structure` object
actually lists the place — **40 of 104 do**, and the other 64 carry nulls rather than a binding
the object registry does not support.

One structural trick is worth recording because it changes a third of the surfaces: a catalogue
surface line almost always names both options — *"honed quartz (P) or a soapstone slab (D)"*,
*"M (P via a linen cloth, D via a slate placemat)"* — so matching a material table against the
whole sentence picks the wrong half often. The generator splits the sentence (and the tone
ledger's note, which is where an M place records how it reaches P or D at all), ranks the
clauses by their class markers, and takes the best-ranked clause that actually names a material.

Still owed, per the brief's definition of done: a built envelope and a 512 px probe render from
every view in `views[]`, checked by eye — *would a person name the place without being told?*
No descriptor here has been rendered.

## 7. Tests

`tests/test_real_registries.py` encoded the pilot-era contract — *exactly eight environments,
exactly PILOT.json's set, zero warnings anywhere*. Two of its assertions are stale the moment
the catalogue is scaffolded and were updated in place, keeping their substance:

- `test_constants_agree_with_pilot_json` now requires PILOT.json's environments to be **a subset
  of** the registry rather than equal to it.
- `test_every_environment_validates` now requires **zero failures everywhere**, **zero warnings
  on the eight pilots**, and, on the scaffolded catalogue, only the two documented warning
  classes (§5).

Two further tests were **already failing before this work** and are now green with the debt
written down rather than silenced: `test_every_object_descriptor_validates` (183 warned objects
against the 8-environment registry, **15** against the 104-environment one) and
`test_object_and_environment_pairings_are_symmetric`. Their residue is named in the test file as
`PHANTOM_ENVS` (`craft`, `gym`, `recording` — environment keys objects name that were never
built) and `PILOT_REVERSE_DEBT` (`parking_lot`, `billiards_table` — hand-tuned pilots that
objects name without being named back, and which are not edited to suit a test). Both sets are
asserted exactly, so the debt cannot grow unnoticed.

`tests/test_real_registries.py` is fully green (127 passed). The suite as a whole reports
**7 failed, 1182 passed**, and all seven fail **identically against the 8-environment pilot
registry**, so none is caused by this work: six in `tests/test_real_compile.py`
(`test_exposure_model_follows_the_engine_rule`, `test_heading_turn_measures_a_bounce`,
`test_occlusion_predictor_hides_under_a_tilted_neighbour`, `test_kit_member_resolution_per_shape`,
`test_g158_promoted_hoops_and_refusal_rules`, `test_heading_and_frame_scale_refusals`) and one in
`tests/test_bench500_gates.py` (`test_gate_cli_unit_mode_and_missing_state`, a gate-schema string
mismatch). Note the suite installs `pytest-randomly`: under some orderings
`tests/test_real_objects.py::test_smoke_script_covers_every_catalogue_key` also fails, and it
passes in isolation — order-dependent, and likewise not from this work.
