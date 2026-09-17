# Setting library - group READ: reading, occlusion and state

**60 settings, `READ-01` .. `READ-60`, for the mechanic classes `chart-reading`, `clock-and-dial-reading`, `occlusion-reveal`, `count-and-compare` and `state-change-sequence`.** Machine-readable twin: `settings-read.json` - both are emitted from one source in a single run, so the two agree field for field. The JSON is the copy a planner or a validator should read; edit both together if either is changed.

These are staging concepts, not variant specs. A family planner picks one, then writes the spec fields the runner actually reads (`scene`, `ground`, `camera`, each element's `abstract`/`real`, `motion`, `bans`) out of the clauses below. Nothing here is measured: it is a design bank built against the gates in `gates-rulebook.md`, the construction bar in `design-character-standard.md`, the nouns in `real-object-vocabulary.md` and the traps in `answer-preservation-traps.md`.

## The problem this group had to solve

Four of the five classes here read a **quantity or a symbol**: a chart backed by printed numbers (G-29), a floorplan named by its furniture (G-43), an hour hand on a dial (O-53), a countdown to zero (O-52), a slider with a counting readout (O-54), a row edited to meet a count (O-61). The contract bans text and digits, and the measured legibility probe says a photographed clock face is not reliably readable anyway (T26). So **every setting below carries its quantity physically** - a liquid column, a stack height, a sector angle, a bead run, a pointer against coloured sectors, a flag up or down - and each entry records that choice in `text_strategy`. No setting stages its task on a screen, a monitor face, a projection or a printed value, which is also what keeps this group clear of the prior campaign's `symbolic_or_nonphysical_operation_on_a_display` habit (28 of its 100 families).

The second constraint is the occlusion class: an occluder must be **fully opaque and matte**, wider and taller than what it hides, in a scene with no mirror (T22). Eleven settings supply a real mechanism that travels - a roller shutter, a blackout blind, a ferry ramp, a racking panel, a hoist cage, a bakery trolley - rather than a sheet that appears from nowhere.

## How to read an entry

| field | what it is for |
|---|---|
| `activity` | the real human activity that explains why this arrangement exists; it belongs in `scene` |
| `surface` / `surround` / `lighting` | clauses 6 and 7 of the design standard; they belong in `ground` and `scene` |
| `object_class` / `construction_features` / `materials` / `use_marks` | clauses 1-4; they belong in each element's `real` |
| `props` | 3-6 context-band objects, each with a reason and a placement **outside the task envelope** |
| `colour_carriers` | how each of the seven tracked hues is carried naturally here; a null means this setting cannot do that hue honestly |
| `text_strategy` | how the family's number or symbol becomes physical |
| `mark_carrier` | the physical identity of the answer stroke, for `mark`-kind families |
| `fit_conditions` | when NOT to use it |
| `answer_risks` | the traps that apply, by number |

## Diversity ledger

| axis | value |
|---|---|
| settings | 60 |
| distinct surface nouns | 60 of 60 |
| outdoor settings | 28 |
| food / domestic settings | 17 |
| sports / game / play settings | 23 |
| transport / street / vehicle settings | 11 |
| retail / industrial / warehouse settings | 16 |
| settings refining an S01-S30 or vocabulary entry | 13 (READ-07, READ-16, READ-20, READ-26, READ-28, READ-33, READ-35, READ-36, READ-46, READ-48, READ-50, READ-54, READ-57) |
| settings whose active object is wood-based | 5, each with a named finish (the material cap is 30 in 300) |
| settings carrying all seven hues honestly | 42 - READ-01, READ-03, READ-04, READ-05, READ-06, READ-08, READ-09, READ-10, READ-11, READ-12, READ-13, READ-15, READ-17, READ-21, READ-22, READ-25, READ-26, READ-27, READ-28, READ-29, READ-31, READ-32, READ-34, READ-35, READ-36, READ-38, READ-39, READ-40, READ-41, READ-42, READ-43, READ-44, READ-45, READ-47, READ-48, READ-52, READ-53, READ-54, READ-56, READ-58, READ-59, READ-60 |
| cameras | from a low three-quarter angle 9; from directly above 11; from the side at eye level 40 |

Hue support across the 60 (a setting counts when it can carry that hue **honestly**):

| red | orange | yellow | green | cyan | blue | magenta |
|---|---|---|---|---|---|---|
| 60 | 59 | 60 | 58 | 42 | 56 | 50 |

Cyan and magenta are the scarce pair, exactly as the vocabulary predicts: they survive only where the objects are **dyed or moulded manufactured goods** (plastics, lacquer, powder coat, confectionery colour, textile dye, pigment). Every setting whose objects are grown, quarried or trade-standard - produce, beer, fruit, road furniture, period instruments - records a null for one or both, and a family carrying a cyan tracked element must be sent to one of the manufactured-goods settings instead.

## Class coverage

| class | settings |
|---|---|
| `chart-reading` | 16 - READ-01, READ-02, READ-03, READ-04, READ-05, READ-06, READ-07, READ-08, READ-09, READ-10, READ-11, READ-12, READ-13, READ-39, READ-43, READ-51 |
| `clock-and-dial-reading` | 17 - READ-07, READ-14, READ-15, READ-16, READ-17, READ-18, READ-19, READ-20, READ-21, READ-22, READ-23, READ-24, READ-25, READ-49, READ-50, READ-51, READ-60 |
| `count-and-compare` | 40 - READ-01, READ-02, READ-03, READ-04, READ-05, READ-06, READ-08, READ-09, READ-11, READ-13, READ-23, READ-27, READ-28, READ-30, READ-31, READ-32, READ-33, READ-34, READ-36, READ-37, READ-38, READ-39, READ-40, READ-41, READ-42, READ-43, READ-44, READ-45, READ-46, READ-47, READ-48, READ-52, READ-53, READ-54, READ-55, READ-56, READ-57, READ-58, READ-59, READ-60 |
| `occlusion-reveal` | 14 - READ-05, READ-10, READ-12, READ-26, READ-27, READ-28, READ-29, READ-30, READ-31, READ-32, READ-33, READ-34, READ-35, READ-36 |
| `state-change-sequence` | 30 - READ-14, READ-15, READ-17, READ-19, READ-20, READ-22, READ-24, READ-25, READ-37, READ-38, READ-40, READ-41, READ-42, READ-44, READ-45, READ-46, READ-47, READ-48, READ-49, READ-50, READ-51, READ-52, READ-53, READ-54, READ-55, READ-56, READ-57, READ-58, READ-59, READ-60 |

## Index

| id | name | classes | camera | surface | archetype |
|---|---|---|---|---|---|
| `READ-01` | Field weather-station gauge line | chart-reading, count-and-compare | from the side at eye level | paddock rail | outdoor / agriculture |
| `READ-02` | Cheesemonger's cut wheel | chart-reading, count-and-compare | from directly above | slate plinth | retail / food |
| `READ-03` | Card-room chip stacks | chart-reading, count-and-compare | from a low three-quarter angle | card table baize | game / play |
| `READ-04` | Apiary super stacks | chart-reading, count-and-compare | from the side at eye level | hive stands on mown grass | outdoor / agriculture |
| `READ-05` | Bouldering wall hold column | chart-reading, count-and-compare, occlusion-reveal | from the side at eye level | resin-sprayed plywood wall | sports |
| `READ-06` | Archery field butt | chart-reading, count-and-compare | from the side at eye level | straw boss face | sports / outdoor |
| `READ-07` | Brewery sight-glass gantry | chart-reading, clock-and-dial-reading | from the side at eye level | racking gantry | industrial |
| `READ-08` | Hotel linen-room stack shelf | chart-reading, count-and-compare | from the side at eye level | wire shelving deck | domestic / hotel service |
| `READ-09` | Gelato counter wells | chart-reading, count-and-compare | from a low three-quarter angle | chilled well rim | food / retail |
| `READ-10` | Open-top doll's house | chart-reading, occlusion-reveal | from directly above | playroom wool rug | domestic / play |
| `READ-11` | Boarding cattery pen block | chart-reading, count-and-compare | from directly above | sealed resin floor | animal care |
| `READ-12` | Theatre designer's model box | chart-reading, occlusion-reveal | from directly above | greyboard model base | theatre |
| `READ-13` | Market crate stacks under an awning | chart-reading, count-and-compare | from the side at eye level | cobbled market setts | outdoor / retail |
| `READ-14` | Engine-room telegraph | clock-and-dial-reading, state-change-sequence | from the side at eye level | riveted deck plate | marine / transport |
| `READ-15` | Dive-centre cylinder gauge | clock-and-dial-reading, state-change-sequence | from the side at eye level | ribbed rubber fill-bay floor | sports |
| `READ-16` | Branch-line platform clock | clock-and-dial-reading | from a low three-quarter angle | brick platform wall | transport / outdoor |
| `READ-17` | Range-top mechanical timer | clock-and-dial-reading, state-change-sequence | from a low three-quarter angle | enamelled range top | food / domestic |
| `READ-18` | Barn-ridge wind vane | clock-and-dial-reading | from a low three-quarter angle | clay-tiled ridge | outdoor / agriculture |
| `READ-19` | Vintage tractor dash fascia | clock-and-dial-reading, state-change-sequence | from a low three-quarter angle | pressed-steel dash fascia | vehicle / outdoor |
| `READ-20` | Kiln pyrometer head | clock-and-dial-reading, state-change-sequence | from the side at eye level | firebrick kiln jacket | craft |
| `READ-21` | Yacht binnacle card | clock-and-dial-reading | from a low three-quarter angle | teak cockpit coaming | marine / outdoor |
| `READ-22` | Fairground fortune wheel | clock-and-dial-reading, state-change-sequence | from the side at eye level | painted wheel face | game / play / outdoor |
| `READ-23` | Farm-shop scale dial | clock-and-dial-reading, count-and-compare | from the side at eye level | enamelled scale column and pan | retail / food |
| `READ-24` | Waterworks manifold gauges | clock-and-dial-reading, state-change-sequence | from the side at eye level | painted cast-iron pipework | industrial / outdoor |
| `READ-25` | Music-room metronome | clock-and-dial-reading, state-change-sequence | from the side at eye level | piano top ledge | domestic / music |
| `READ-26` | Paint-store aisle shutter | occlusion-reveal | from the side at eye level | sealed concrete stock aisle | retail / industrial |
| `READ-27` | Beach-hut shutter | occlusion-reveal, count-and-compare | from the side at eye level | sun-bleached decking | outdoor / seaside |
| `READ-28` | Nursery blackout blind | occlusion-reveal, count-and-compare | from the side at eye level | galvanised staging | outdoor / horticulture |
| `READ-29` | Ferry deck ramp | occlusion-reveal | from the side at eye level | non-slip steel car deck | transport / outdoor |
| `READ-30` | Chiller night blind | occlusion-reveal, count-and-compare | from the side at eye level | chilled display deck | food / retail |
| `READ-31` | Seafront puppet booth drop | occlusion-reveal, count-and-compare | from the side at eye level | painted playboard sill | play / outdoor |
| `READ-32` | Canteen serving hatch | occlusion-reveal, count-and-compare | from the side at eye level | stainless serve-over counter | food / institutional |
| `READ-33` | Snooker table cover | occlusion-reveal, count-and-compare | from directly above | worsted billiard cloth | sports / play |
| `READ-34` | Bakery rack pass | occlusion-reveal, count-and-compare | from the side at eye level | slatted cooling shelf | food |
| `READ-35` | Site hoist platform | occlusion-reveal | from the side at eye level | scaffold boarded lift | outdoor / construction |
| `READ-36` | Museum store rolling panel | occlusion-reveal, count-and-compare | from the side at eye level | sealed archive floor | museum |
| `READ-37` | Flower-market bucket row | count-and-compare, state-change-sequence | from a low three-quarter angle | wet auction floor | outdoor / retail |
| `READ-38` | Boathouse kayak rack | count-and-compare, state-change-sequence | from the side at eye level | timber launch slip | sports / outdoor |
| `READ-39` | Quayside container stack | count-and-compare, chart-reading | from the side at eye level | quayside asphalt | transport / industrial / outdoor |
| `READ-40` | Cinema foyer sweet bins | count-and-compare, state-change-sequence | from the side at eye level | acrylic bin shelf | food / retail |
| `READ-41` | Back-garden peg line | count-and-compare, state-change-sequence | from the side at eye level | twisted washing line | domestic / outdoor |
| `READ-42` | Recycling hand-sort belt | count-and-compare, state-change-sequence | from directly above | rubber conveyor belt | industrial |
| `READ-43` | Yarn shop pigeonholes | count-and-compare, chart-reading | from the side at eye level | pigeonhole shelving | retail / craft |
| `READ-44` | School-gate cycle stand | count-and-compare, state-change-sequence | from the side at eye level | tarmac cycle apron | transport / outdoor |
| `READ-45` | Nursery bead tray | count-and-compare, state-change-sequence | from directly above | wool carpet square | play / education |
| `READ-46` | Orchard grading rollers | count-and-compare, state-change-sequence | from directly above | rubber-sleeved roller bed | food / agriculture |
| `READ-47` | Ski-hire drying rack | count-and-compare, state-change-sequence | from the side at eye level | perforated drying rail | sports |
| `READ-48` | Patisserie shell tray | count-and-compare, state-change-sequence | from directly above | parchment-lined sheet pan | food |
| `READ-49` | Rural level crossing | state-change-sequence, clock-and-dial-reading | from the side at eye level | tarmac crossing deck | transport / outdoor |
| `READ-50` | Canal lock paddle gear | state-change-sequence, clock-and-dial-reading | from a low three-quarter angle | gritstone lock coping | outdoor / marine |
| `READ-51` | Grain silo float gauge | state-change-sequence, clock-and-dial-reading, chart-reading | from the side at eye level | corrugated silo flank | agriculture / industrial / outdoor |
| `READ-52` | Ski-lift boarding gate | state-change-sequence, count-and-compare | from the side at eye level | packed piste snow | sports / outdoor |
| `READ-53` | Village fete bunting line | state-change-sequence, count-and-compare | from the side at eye level | hemp bunting line | play / outdoor |
| `READ-54` | Lobby mailbox bank | state-change-sequence, count-and-compare | from the side at eye level | mailbox fascia | domestic |
| `READ-55` | Galley spice batten | state-change-sequence, count-and-compare | from the side at eye level | oiled oak batten | food / domestic |
| `READ-56` | Bottling line reject gate | state-change-sequence, count-and-compare | from directly above | stainless slat chain | industrial |
| `READ-57` | Lane-closure cone taper | state-change-sequence, count-and-compare | from the side at eye level | asphalt carriageway | street / transport / outdoor |
| `READ-58` | Dojo entrance step | state-change-sequence, count-and-compare | from directly above | polished concrete step | sports / domestic |
| `READ-59` | Gondola station line | state-change-sequence, count-and-compare | from the side at eye level | galvanised station rail | transport / outdoor |
| `READ-60` | Petanque piste bead scorer | state-change-sequence, count-and-compare, clock-and-dial-reading | from the side at eye level | chestnut fence rail | sports / play / outdoor |

---

## The settings

### READ-01 - Field weather-station gauge line

`field_rain_gauge_fence_line` * `chart-reading`, `count-and-compare` * **camera:** from the side at eye level * *outdoor / agriculture*

**Activity.** A grower walks the fence line at the end of the week to compare what each plot's gauge caught before deciding which irrigation valve to open.

**Surface.** A creosoted softwood paddock rail, half-round in section, weathered silver-grey on the sun side and still brown in the lee; light sits on it as a long dull sheen with no highlight, and the wire staples have bled thin rust runs down the grain.

**Surround.** An open market-garden plot: hooped polytunnel skins forty metres behind, a hedge line of hawthorn on the left, mown grass paths between beds, and a low sky. No building, no bench, nothing indoor in frame.

**Lighting.** Flat high overcast from directly overhead, the light every field instrument is read in; it puts no specular on the acrylic tubes, so each liquid column reads as a solid block of its own colour rather than as a highlight.

**Active object.** Standing acrylic rain gauges of the wedge-and-tube pattern, roughly 300 mm tall on a 32 mm bore, each clamped upright on its own rail bracket at the same height, with a coloured liquid column standing at a different level in each.

**Construction features.**
- a moulded funnel mouth with a knife-edge rim and an internal splash lip
- a raised measuring-tube boss cast into the front face, with moulded tick relief and no printed numerals
- a hinged galvanised bracket with a wing-nut clamp round the tube waist
- a domed sediment sump at the foot of the tube where the bore steps down
- a snap-fit drain plug on the sump with a moulded finger tab

**Material response.** Cast acrylic with a faint blue edge tint and internal mould-flow lines; the liquid column is dyed and slightly translucent so it glows at the meniscus; the galvanised bracket is spangled matte and kills reflection.

**Use marks.**
- a chalky limescale ring at the highest level the gauge is normally filled to, only on the inside of the tube
- green algal film in the funnel throat where rainwater sits longest
- the wing-nut's knurl has polished two bright arcs on the bracket where it has been loosened each season

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a coil of black irrigation lay-flat hose hooked on the far fence post | the valves these readings feed | context band, right of the gauge line, below the tube tops |
| a galvanised watering can stood on the grass | hand-watering the beds the gauges do not cover | context band, foreground left, clear of every tube |
| two bamboo canes leaning against the hedge | staking the bed behind | background beyond the rail, never crossing a tube |
| a wooden dibber pushed into the bed soil | the pricking-out job in progress | low foreground, below the rail line |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a gauge charged with red hydrometer fluid, the standard anti-freeze dye |
| orange | an orange-dyed column, the horticultural marker-dye colour |
| yellow | a yellow-dyed column matching the plot's sulphur-spray tag |
| green | a green-dyed column keyed to the produce bed colour code |
| cyan | a copper-sulphate blue-green column, a real fungicide stock solution |
| blue | a methylene-blue tracer column used for leak testing |
| magenta | a phenolphthalein-pink column standing at the alkaline end of a soil test |

**Text strategy.** Magnitude is carried by liquid column height against moulded tick relief; the tubes carry no printed figures, so a chart family's numbers become physical heights.

**Answer-mark carrier.** A loop of red baler twine slipped round the chosen tube, or a band of red self-amalgamating tape at its waist.

**Fit conditions.** Not for any family needing a top-down camera (the columns only read side-on), nor for one whose answer depends on reading a printed value rather than comparing heights. Unsuitable where two gauges must differ by less than about one tube diameter, which will not read at delivered resolution.

**Answer risks.**
- T26 - the abstract chart is backed by printed numbers; here the number IS the height, so the family only transfers if the ranking is recoverable from height alone
- T24 - a second red object (twine, a tag, a valve handle) would steal the mark hue; keep every prop neutral or hue-separated
- T20 - an eye-level lens foreshortens the far end of the rail; keep the gauge line parallel to the sensor or heights re-rank
- T30 - clear acrylic alone is untrackable; the tracked identity must be the dyed column, never the empty tube

### READ-02 - Cheesemonger's cut wheel

`cheesemonger_cut_wheel_sectors` * `chart-reading`, `count-and-compare` * **camera:** from directly above * *retail / food*

**Activity.** A monger breaks a whole truckle into customer wedges and lays them back in the ring to check which cut is the heaviest before wrapping.

**Surface.** A honed grey Welsh slate plinth, 40 mm thick with a fettled arris, chalk-matte so it takes no reflection at all; cheese oil has darkened a faint patch at the centre where wheels are always broken.

**Surround.** A small cheese room behind the shop: whitewashed brick, a curtain of muslin cloths on a rail, stacked ash-board shelves of maturing truckles going soft-focus two metres back, a strip of stainless sink at the frame edge.

**Lighting.** One tall north window to the left, soft and neutral; it grazes the cut faces so the paste, the rind and the wax band each answer differently and the wedge boundaries read as real edges rather than drawn lines.

**Active object.** Wedges of a 4 kg truckle laid back into a complete circle about 300 mm across, each wedge a different sector angle, each a different-coloured waxed or leaf-wrapped variety, cut faces upward.

**Construction features.**
- a dipped wax band that stops in a clean scalloped line 8 mm short of the cut face
- the cloth-bound rind's weave printed into the surface under the wax
- a wire-cut face carrying fine parallel drag lines from the cheese wire
- a slightly domed paste that has relaxed outward past the rind at the wide end
- the truckle's hooped bandage seam crossing one wedge back

**Material response.** Waxed rind with a low satin sheen that bends round the curve; the paste is dry-matte and faintly crumbly at the arris; leaf wrap on one wedge is translucent where it is thin.

**Use marks.**
- wire-cut drag lines only on the cut faces, never on the rind
- a thumb-smeared wax gloss on the outer curve where each wedge is lifted
- a shallow crumb scatter in the slate's centre hollow where the wheel was broken

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a two-handled cheese wire hung on a nail | the tool that made the cuts | context band, top-left corner, outside the ring |
| a roll of waxed paper stood on end | wrapping the wedges next | context band, right, clear of every sector |
| a brass-pan balance with a blank dish | weighing the cut portions | context band, upper right, not overlapping the circle |
| a folded blue cloth | wiping the wire between cuts | context band, lower left, outside the plinth |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-wax-dipped truckle wedge, the classic waxed-cheese colour |
| orange | an annatto-dyed paste, orange by tradition rather than by choice |
| yellow | a deep yellow summer-milk paste |
| green | a sage-derbyshire green-veined paste or a green wax band |
| cyan | **gap** - not naturally available here; a cyan sector would have to be a dyed wax and would read as a fake |
| blue | a blue-veined paste, the one genuinely blue food in the case |
| magenta | a beetroot-dyed wax band, sold as a novelty and honest as such |

**Text strategy.** Sector size is the whole quantity; wax bands and paste colour name the varieties, so no label, ticket or price card appears anywhere.

**Answer-mark carrier.** A cocktail flag or a folded strip of red waxed paper laid along the chosen sector's cut edge.

**Fit conditions.** Only for pie-sector families where sector angle is the readable quantity. Not for bar or scatter layouts, and not where the number of sectors exceeds about seven - past that the wedges are too narrow to distinguish at delivered size.

**Answer risks.**
- T29 - do not let the answer sector be the only one with a distinctive rind; every wedge must be as carefully made
- T26 - no price tickets, variety cards or shelf edge labels anywhere in frame
- T24 - one wax colour must not be repeated between two wedges, or the count and the binding both break
- T20 - a top-down lens is required; any tilt turns equal sectors into unequal ones

### READ-03 - Card-room chip stacks

`card_room_chip_stack_columns` * `chart-reading`, `count-and-compare` * **camera:** from a low three-quarter angle * *game / play*

**Activity.** A dealer squares up the night's colour stacks along the rail before the cash-out, so the tallest column can be counted down first.

**Surface.** Napped burgundy card-table felt over a padded bed, with a rolled leather armrest at the near edge; the nap runs one way and reads as a soft band across the cloth, and light dies in it completely.

**Surround.** A small back-room card table under a low shaded pendant: bentwood chairs pushed back, a shuttered window with the blind half down, a coat rail against the far wall, and the room falling off into shadow two metres behind.

**Lighting.** One broad pendant shade directly overhead, neutral white and low enough to be soft; it rakes the stack sides so every individual chip edge separates instead of blurring into a solid column.

**Active object.** Columns of 39 mm clay-composite casino chips, 3.3 mm thick, squared into stacks of different heights along the rail, one hue per stack, every chip blank-faced.

**Construction features.**
- a milled edge-spot inlay in a contrasting colour repeating round the rim
- a dished face with a raised stacking rim that makes each column self-locating
- a fine mould-tooth on the face that scatters light rather than glinting
- a chamfered arris that reads as a bright hairline down the stack side
- a slightly proud bottom chip where the column has settled into the nap

**Material response.** Clay composite with a chalk-matte tooth; the inlay is a denser plastic that takes a faint sheen; the felt under it is total diffuse, so the chips carry all the colour in frame.

**Use marks.**
- one worn arris on the top chip of the most-handled stack
- a faint polished band on the edge spots at thumb height
- a shallow depression in the nap under each column's footprint

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a shoe of cards, closed | the game the chips came from | context band, far rail, well behind the stacks |
| a brass dealer button lying flat | marks the dealing position | context band, left of the stacks, on the cloth |
| a rack tray of empty chip channels | where the counted stacks will go | context band, right, outside the stack line |
| a folded cloth over the rail | wiping the cloth between hands | near rail, below the stacks, outside the envelope |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | the five-denomination chip, red by house convention |
| orange | a tournament orange chip |
| yellow | a tournament yellow chip |
| green | the twenty-five chip, green by convention |
| cyan | a tournament light-blue chip - the one place a casino palette carries cyan |
| blue | a deep blue chip |
| magenta | the purple-magenta five-hundred chip |

**Text strategy.** Denomination numerals are the obvious text risk and are removed outright: the chips are specified blank-faced, and quantity is column height alone.

**Answer-mark carrier.** A red plastic cut-card or a red lammer disc set leaning against the chosen column's base.

**Fit conditions.** Good for bar-height comparison and for counting a set. Not for a family where the items must be individually separated on the surface, and not where more than about six columns are needed - the rail runs out and the far stacks foreshorten.

**Answer risks.**
- T20 - a three-quarter lens foreshortens the far stacks; keep the rail broadside or a shorter near stack will out-measure a taller far one
- T24 - two stacks of the same hue merge into one identity for the tracker; one hue per column, never repeated
- T26 - blank chips only; denominations, house names and rack labels are all text
- T29 - the answer column must not also be the only one squared up or the only one lit

### READ-04 - Apiary super stacks

`apiary_hive_super_stacks` * `chart-reading`, `count-and-compare` * **camera:** from the side at eye level * *outdoor / agriculture*

**Activity.** A beekeeper walks the row before the summer extraction to see which colony has been supered highest and should be taken off first.

**Surface.** Tarred timber hive stands, two rails each, set 150 mm above mown meadow grass; the grass is cut short in a strip along the row and shaggy beyond it, and the rails carry a dull creosote sheen with mud splashed up the legs.

**Surround.** A hedge-bounded apiary field: a stock fence with a wire gate, an elder hedge behind the row, a distant tree line, and long grass with cow parsley either side of the mown strip.

**Lighting.** Late-morning sun through thin cloud, from the left and slightly behind camera - the light a beekeeper works in; it separates each box's lip from the one below with a thin hard shadow, which is what makes the stack heights countable.

**Active object.** National-pattern hive stacks, each a floor, brood box and a different number of 150 mm supers, painted one colour per colony, roofs left off and stood aside so each column's height is honest.

**Construction features.**
- finger-jointed corners with the end grain of every finger showing through the paint
- a moulded hand-hold recess cut into each box's long side
- a rebated top lip where one box sits into the next, reading as a dark line at each joint
- a sloped galvanised floor entrance block with a reduced slot
- a metal frame runner just visible along the top edge of the uppermost box

**Material response.** Exterior microporous paint over softwood, satin where it is new and chalked flat where it has weathered; galvanised roof sheet is spangled matte; propolis at the joints is glassy and dark.

**Use marks.**
- propolis gumming darkened along the rebate lips only, where boxes are prised apart
- hive-tool scars concentrated at one corner of each box, where the lever always goes
- green algal bloom on the north-facing flank of the bottom box

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a smoker stood on the grass, lid open | the inspection in progress | context band, foreground right, below the box line |
| a stack of spare frames leaning on the stand end | ready for the next super | context band, far left, outside the stack line |
| a galvanised feeder bucket upturned on the grass | autumn feeding kit not yet put away | context band, foreground left |
| a wire gate in the stock fence | the way into the apiary | background, beyond the row |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted colony box, a standard apiary identification colour |
| orange | an orange-painted colony, used to tell sister colonies apart |
| yellow | a yellow-painted colony, the commonest apiary paint |
| green | a green-painted colony blending with the hedge |
| cyan | a pale turquoise colony, a real and common microporous shade |
| blue | a mid-blue colony box |
| magenta | an unusual but genuine pink-painted colony from a bought-in nucleus |

**Text strategy.** Nothing is written on a hive: colony identity is paint colour and stack height, which is exactly the substitution a chart family needs.

**Answer-mark carrier.** A red hive strap buckled round the chosen stack, or a red drawing-pin flag pushed into its top lip.

**Fit conditions.** Only where the quantity is a count of stacked units - it quantises, so a family needing continuous heights will re-rank. Not for a top-down camera. Not where the boxes must be separated laterally by less than their own width.

**Answer risks.**
- T32 - a hive box is a 460 mm object; do not stage it beside a hand tool sized as if it were a toy
- T20 - keep the row broadside; a receding row makes the far stacks read shorter than they are
- T24 - no second object of any colony's paint colour anywhere, including a painted gate or bucket
- T29 - the answer colony must not be the only one with bees flying or the only one in sun

### READ-05 - Bouldering wall hold column

`bouldering_wall_hold_scatter` * `chart-reading`, `count-and-compare`, `occlusion-reveal` * **camera:** from the side at eye level * *sports*

**Activity.** A route setter stands back from a fresh problem to check the highest hold of each colour before signing the line off.

**Surface.** An 18 mm plywood wall panel sprayed with a sand-loaded resin coat, mid-grey and deliberately gritty; the light does not highlight it at all, it just reveals the grit as a fine even stipple, with T-nut dimples on a 200 mm grid.

**Surround.** A bouldering room: thick vinyl-skinned crash matting running to the wall foot, a slab wall at an angle on the left, a brush rack by the door, and a mezzanine rail in the upper background.

**Lighting.** High bay lighting, neutral and diffuse, plus a spill of daylight from a clerestory to the right; it gives every hold a soft top-lit shadow that separates it from the grey panel without throwing a second blob.

**Active object.** Polyurethane climbing holds bolted to the panel at different heights, 60 to 180 mm across, one saturated colour per set, each hold a different shape within its set.

**Construction features.**
- a countersunk bolt pocket moulded into the centre of each hold
- an incut lip with a rolled edge that shows as a bright crescent
- a screw-on setting hole at one edge to stop the hold spinning
- a flat machined back that seats hard against the panel with a visible shadow line
- a moulded texture patch on the grip face, coarser than the surrounding shell

**Material response.** Pigmented polyurethane with an eggshell finish and a slight translucency at thin edges; chalk sits in the texture as a pale bloom; the resin wall is wholly matte.

**Use marks.**
- chalk build-up only in the incut where fingers pull
- a bright rub mark on the lower lip of the most-used hold where shoe rubber has polished it
- a fine scuff ring round the bolt pocket where the hold has been tightened

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a bristle brush in a wall clip | cleaning chalk off holds | context band, far left, off the problem line |
| a bucket of spare bolts on the matting | the setting job in progress | context band, floor level, below every hold |
| a ratchet spanner laid on the mat | the tool that fitted them | context band, floor, clear of the wall |
| a roll of setting tape on the mat edge | marking the start holds | context band, floor right |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red hold set, the standard grade colour |
| orange | an orange hold set |
| yellow | a yellow hold set |
| green | a green hold set |
| cyan | a turquoise hold set - PU pigment covers cyan properly |
| blue | a blue hold set |
| magenta | a magenta hold set, common in modern ranges |

**Text strategy.** Grade tags and set labels are the only text a real wall carries; both are omitted and the sets are distinguished by colour and shape alone.

**Answer-mark carrier.** A short strip of red setting tape stuck on the panel beside the chosen hold, in the shape the abstract mark demands.

**Fit conditions.** Good for scatter-style reading where height above the floor is the quantity, and for an occluder sweeping down a wall. Not for anything needing objects to rest on a horizontal surface, and not where two holds of the same set would have to sit within a hold's width of each other.

**Answer risks.**
- T24 - setting tape, brushes and bolt buckets must not repeat a hold-set hue
- T28 - a red tape mark needs a hold set that is not red, or the mark and the answer share a hue
- T22 - keep the wall dead matte; a glossy hold throws a highlight that reads as a second small object
- T20 - shoot the panel square on, or holds high on the wall foreshorten downward and re-rank

### READ-06 - Archery field butt

`archery_field_butt_arrow_scatter` * `chart-reading`, `count-and-compare` * **camera:** from the side at eye level * *sports / outdoor*

**Activity.** An archer walks up to the butt to read the end before drawing the arrows, checking which shaft has landed highest on the boss.

**Surface.** A coiled straw boss 1.2 m across on a timber tripod, the coils spiralling outward and showing every stem end; it is matte to the point of dusty, and the raking light picks the coil ridges out as a fine concentric corduroy.

**Surround.** A mown shooting field: a rope-and-post shooting line thirty metres back, a hedge and a stubble field beyond the butt, a windsock on a pole at the field edge, and open sky.

**Lighting.** Low afternoon sun from the left, neutral and slightly warm at the top of frame; it throws each arrow's shadow across the straw as a thin line, which is what makes the shaft heights obvious.

**Active object.** Aluminium-carbon target arrows standing out of the boss at different heights, 8 mm shafts with 100 mm vanes, each shaft a different fletch colour, spaced so no two overlap.

**Construction features.**
- three vanes set with a slight helical twist, one cock vane offset
- a moulded nock with a throat slot and a snap ridge
- a screw-in point visible where the shaft enters the straw
- a wrap seam where the fletch wrap butts the shaft
- a crest band of two fine rings round the shaft near the nock

**Material response.** Anodised aluminium shaft with a satin sheen that runs the length of the tube; the vanes are a soft matte plastic that holds colour flatly; the straw is dry and absorbs all light.

**Use marks.**
- a scuffed vane leading edge on the arrow that has passed through the boss face most often
- a bruised ring in the straw around the most-hit area, not around the answer arrow specifically
- an anodising rub at the shaft's mid-point where it rides the rest

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a quiver hooked over the tripod leg | the arrows that have not been shot | context band, low left, well below the boss face |
| a bracer and finger tab hung on the post | kit taken off to pull arrows | context band, right, off the boss |
| a wooden arrow-puller wedged in the tripod | for stuck shafts | context band, foreground low |
| a rope-and-post shooting line | the range's own structure | background, behind camera line, not crossing the boss |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | red vanes, the commonest fletching colour |
| orange | high-visibility orange vanes |
| yellow | yellow vanes for shade shooting |
| green | green vanes |
| cyan | a turquoise vane - fletching plastic is dyed, so cyan is genuinely available here |
| blue | blue vanes |
| magenta | pink-magenta vanes, a stock fletching colour |

**Text strategy.** Target faces carry printed ring numbers; this boss is specified as a blank straw face with no printed target, so height on the boss is the only quantity.

**Answer-mark carrier.** A red rubber arrow-puller ring slipped over the chosen shaft at the boss face.

**Fit conditions.** Only where a scatter of points at different heights is the reading. Arrow shafts are thin: not suitable if the tracked identity has to be the shaft rather than the vane cluster. Not for a top-down camera.

**Answer risks.**
- T30 - a bare aluminium shaft has no saturated hue; the tracked identity must be the vane cluster, which must be large enough to blob
- T24 - no repeated fletch colour between arrows, and no red prop if the mark is red
- T20 - shoot the boss face square; a tilted boss re-orders apparent heights
- T29 - do not group all the near-miss arrows away from the answer arrow

### READ-07 - Brewery sight-glass gantry

`brewery_fermenter_sight_glass_gantry` * `chart-reading`, `clock-and-dial-reading` * **camera:** from the side at eye level * *industrial*

> **Refines:** S29 (dye-laboratory wet bench) - re-specified away from lab glassware to production vessels with an activity and a real crew

**Activity.** A brewer walks the gantry before racking to compare what is left in each fermenter and decide which tank goes to cask first.

**Surface.** A galvanised open-mesh gantry walkway with a kicking plate, running at chest height along the tank faces; the mesh reads as a regular dark lattice under foot and the handrail carries a polished band where hands run.

**Surround.** A working brewhouse: stainless conical fermenters standing shoulder to shoulder, a hose station with coiled food-grade hose on the left, a stack of blue plastic kegs at the back wall, drainage channel in the floor, painted brick to the ceiling.

**Lighting.** Cool white high-bay strips overhead plus a shaft of daylight from a roll-shutter door at the right; the tank flanks read as long soft vertical highlights, while the sight glasses stay unblown so each liquid column keeps its colour.

**Active object.** Vertical sight glasses mounted down the face of each conical fermenter, 25 mm bore and about a metre long, each carrying a liquid column at a different height, one beer colour per tank.

**Construction features.**
- a tri-clamp ferrule and a hinged clamp collar at each end of the glass
- a guard rail of two stainless rods standing proud of the tube
- a butterfly sample valve at the glass foot with a lever handle
- a welded mounting boss where the glass tees into the tank wall
- a moulded gasket lip just visible inside the clamp joint

**Material response.** Borosilicate tube with a bright meniscus line; brushed 304 stainless around it, anisotropic and streaky rather than mirror-like; the beer column is transmissive and glows where backlight reaches it.

**Use marks.**
- a dried krausen ring on the inside of one glass at the level the tank was filled to
- a polished patch on the clamp collar wing where it is opened every brew
- a chalk-white water-scale bloom on the tank foot directly under the sample valve

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a coiled food-grade hose on its station hook | racking kit between tanks | context band, far left, below the glasses |
| a stack of plastic kegs | where the beer goes next | background, behind the tank line |
| a hand-held refractometer in a belt pouch on the rail | gravity checks during fermentation | context band, on the rail, outside the glass line |
| a bucket of sanitiser with a brush | the cleaning round | context band, floor level |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-amber rye beer column |
| orange | an orange-amber column |
| yellow | a pale golden column |
| green | **gap** - not honest in beer; a green column would have to be a cleaning chemical and should be avoided if the tanks are the subject |
| cyan | **gap** - not available in a beer column - use a dyed caustic-recovery tank only if it is not a tracked element |
| blue | only as a dyed sanitiser column in a service line, never as beer |
| magenta | a fruit-beer column (raspberry or hibiscus) which is genuinely magenta |

**Text strategy.** Tank numbers and batch cards are the text risk; the tanks are specified unlabelled, and level is read off the glass alone.

**Answer-mark carrier.** A red silicone hose tag banded round the chosen sight glass at column height.

**Fit conditions.** Strong for continuous-height comparison and for a needle-gauge reading on the same rig. Weak on colour range - beer covers red through yellow well and nothing else honestly - so not for a family that needs a cyan or green tracked element.

**Answer risks.**
- T30 - a pale beer column can fall under the saturation floor; specify deep-coloured beers for tracked tanks
- T25 - do not use warm sodium or amber lighting here, it will push every column toward red
- T24 - the blue kegs are a large blue mass; keep them out of the tube band or drop them if a tracked element is blue
- T20 - a receding tank row foreshortens; shoot broadside

### READ-08 - Hotel linen-room stack shelf

`hotel_linen_room_towel_stacks` * `chart-reading`, `count-and-compare` * **camera:** from the side at eye level * *domestic / hotel service*

**Activity.** A housekeeper restocks the floor cupboard and squares the piles so the shortest stack, the one that needs pulling from the laundry, is obvious at a glance.

**Surface.** A powder-coated white wire shelving deck, the wires running front to back with a raised front lip; the coating is satin and shows a thin highlight along each wire, and the piles sit slightly compressed into the grid.

**Surround.** A narrow linen cupboard on a hotel corridor: painted breeze-block walls, a fire door propped with a wedge, a housekeeping trolley half in frame at the left, a vinyl floor with a scuffed skirting.

**Lighting.** A single ceiling batten just outside the cupboard door plus corridor daylight from the right; the light is soft enough that each folded edge separates, which is what makes the stacks countable.

**Active object.** Folded hotel towels squared into piles of different heights along one shelf, each pile a different dyed colour, folded to the same 300 by 200 mm footprint.

**Construction features.**
- a woven dobby border band two-thirds of the way along each towel, showing at every fold
- a bound hem with a doubled stitch line at the fold face
- a selvedge edge that reads straighter than the cut ends
- loop pile that opens slightly at the fold radius, giving each towel edge its own soft curve
- a hanging tape sewn into one corner, tucked inside the fold

**Material response.** Terry cotton, wholly diffuse and slightly fluffy at the fold, so a stack reads as a series of soft steps rather than a solid block; the wire shelf is the only shiny thing in frame.

**Use marks.**
- a flattened, glazed patch on the top towel of the most-used pile where the trolley rides against it
- a faint bleach halo on one lower towel's hem only
- a shelf-wire impression pressed into the bottom towel of each pile

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a housekeeping trolley with its bag half open | the round in progress | context band, far left, below the shelf line |
| a stack of folded pillow protectors on the shelf above | the rest of the linen stock | background shelf, above the stack tops |
| a spray bottle of fabric freshener | the housekeeping kit | context band, right end of the shelf, outside the piles |
| a wedge under the propped fire door | keeping the cupboard open | background, floor |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red pool-towel pile |
| orange | an orange spa-towel pile |
| yellow | a yellow pool-side pile |
| green | a green treatment-room pile |
| cyan | a turquoise pool towel - dyed cotton covers cyan properly |
| blue | a navy-blue or mid-blue pile |
| magenta | a magenta spa pile |

**Text strategy.** Laundry tags and shelf labels are removed; quantity is pile height and the colour code is the identity.

**Answer-mark carrier.** A red webbing laundry strap laid across the chosen pile.

**Fit conditions.** Quantised in units of one towel, so it suits count-style charts rather than continuous heights. Not for a top-down camera, and not where piles must be spaced less than their own width apart.

**Answer risks.**
- T24 - the trolley bag and the spray bottle must not repeat a pile colour
- T32 - keep the shelf run short enough that the far piles are not foreshortened out of rank
- T30 - pale pastel towels can fall under the saturation floor; specify saturated dyes for tracked piles
- T29 - do not let the answer pile be the only one squared or the only one lit

### READ-09 - Gelato counter wells

`gelato_counter_pan_levels` * `chart-reading`, `count-and-compare` * **camera:** from a low three-quarter angle * *food / retail*

**Activity.** The gelataio checks the display before the afternoon rush to see which pan has run down furthest and needs churning next.

**Surface.** A brushed stainless chilled well rim, the pans dropped into it flush; the brush grain runs along the counter and light travels it as an anisotropic streak, with a faint frost bloom where the cold meets the room.

**Surround.** A small gelateria: a glass sneeze-guard arc in the near foreground out of focus, a marble-fronted service counter, a stack of waffle cones in a holder at the end, a tiled back wall and a doorway to the churn room.

**Lighting.** Cool display lighting inside the cabinet plus warm window light from the shop front behind camera; the cabinet light is white so the gelato colours read true, and the frost on the rim tells you the case is cold.

**Active object.** Round stainless gelato pans, 200 mm across and 165 mm deep, set in a row, each scooped down to a different level, one flavour colour per pan, the scoop faces carved into clean concave sweeps.

**Construction features.**
- a rolled pan rim with a rebate that sits on the well shoulder
- a formed handle tab pressed into the pan wall
- a spade-carved terraced face where the scoop has cut back in steps
- a frost collar where the pan wall meets the well cold air
- a stainless divider bar between adjacent pans

**Material response.** Dense gelato with a satin, slightly wet surface that takes a soft broad highlight; the stainless is brushed and streaky; frost is chalk-matte and kills reflection at the rim.

**Use marks.**
- spade drag lines only on the carved face, never on the untouched edge of the pan
- a smear of the neighbouring flavour on one divider bar
- a melted gloss ring at the pan wall where the warm air reaches first

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a jug of spades in warm water | the serving tool between scoops | context band, right of the pan row, above the rim |
| a stack of paper cups | service | context band, left end, outside the wells |
| a cone holder with plain cones | the other half of service | context band, far end of the counter |
| a folded blue cloth on the rim | wiping the dividers | context band, near corner, outside every pan |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a strawberry or amarena pan |
| orange | a mango or blood-orange sorbet pan |
| yellow | a lemon sorbet pan |
| green | a pistachio pan |
| cyan | a blue-spirulina or butterfly-pea sorbet - the one honest cyan in food |
| blue | a blue-curacao style sorbet, common in seaside cases |
| magenta | a raspberry or beetroot sorbet pan |

**Text strategy.** Flavour cards are the text risk; the pans are specified without name cards and the colour itself identifies the flavour.

**Answer-mark carrier.** A red plastic flavour-marker spike pushed into the chosen pan's untouched edge.

**Fit conditions.** Good where the quantity is a depth or a remaining amount. Not for top-down - the levels vanish. Unsuitable where two levels differ by less than about a spade's depth.

**Answer risks.**
- T22 - the glass sneeze-guard will reflect the pans; keep it out of frame or specify it open
- T25 - warm shopfront light must not reach the pans, or every flavour hue shifts
- T24 - two pans of near-identical colour (strawberry and raspberry) break the binding; separate the hues
- T29 - the emptiest pan must not also be the only one with a spade left in it

### READ-10 - Open-top doll's house

`dolls_house_open_roof_rooms` * `chart-reading`, `occlusion-reveal` * **camera:** from directly above * *domestic / play*

**Activity.** A child has the roof off the doll's house mid-game, with the rooms furnished and the furniture in the middle of being rearranged.

**Surface.** A short-pile wool rug in oatmeal with a woven border, laid over floorboards; the pile takes light as a soft even nap with a slight direction, and the house's feet have pressed four dents into it.

**Surround.** A child's bedroom floor: the foot of a painted bedframe at one edge, a low bookcase with the spines turned in, a toy box with its lid up, a radiator and a curtain hem at the frame edge.

**Lighting.** Soft window daylight from one side, neutral and slightly cool; it reaches into every room without lighting one brighter than the others, which matters because every room must be equally readable.

**Active object.** A three-bay, two-storey wooden doll's house with the roof lifted off, four to nine rooms visible in plan, each furnished with the miniature furniture that names it - a range and sink in one, a bath and basin in another, a bed in a third.

**Construction features.**
- grooved and papered internal partitions with a visible skirting bead in every room
- a printed floor paper laid to the boards, different per room, butted at the thresholds
- a staircase with separate treads and a turned newel
- brass pin hinges on the front-opening facade, folded back
- a chimney breast built proud of one gable wall

**Material response.** Painted MDF carcase with a chalk-matte finish; miniature furniture in stained beech and moulded resin with a satin varnish; textile rugs and bedding that read as real cloth at this scale.

**Use marks.**
- a worn paint edge on the front-opening facade at the latch, where it is always opened
- a scuffed stair nosing on the top two treads
- a glue bloom at one partition joint where a wall has been re-fixed

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| the lifted roof section leaning against the bookcase | it has to be somewhere while play is on | context band, beyond the house footprint |
| a shoebox of spare miniature furniture | the pieces not yet placed | context band, rug edge, outside the house |
| a woven basket of soft toys | the rest of the play | context band, corner of frame |
| an open picture book face-down | the game before this one | context band, rug, clear of the walls |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted kitchen range or a red rug in one room |
| orange | an orange sofa in the sitting room |
| yellow | yellow wall paper in the nursery |
| green | a green bath suite, a real period colour |
| cyan | a turquoise painted dresser - miniature paint covers cyan |
| blue | a blue bedroom carpet |
| magenta | a magenta bedspread |

**Text strategy.** Room identity is carried entirely by furniture (range, sink, bath, bed), never by a label, which is exactly what the floorplan family requires.

**Answer-mark carrier.** A loop of green embroidery thread laid on the rug around the chosen room's walls, or a green pipe-cleaner bent to a rectangle.

**Fit conditions.** For top-down room-identification only. Not for any family with a moving actor - nothing here can move on its own without a hand in frame. Not where more than nine rooms are needed.

**Answer risks.**
- T29 - the target room must not be the only furnished one, or the only one lit; every room gets its full furniture set
- T26 - no book titles, no toy packaging, no name plaques in frame
- T24 - if the answer box is green, no green furniture may sit outside the target room
- T22 - nothing overhead: under a top-down camera an overhead prop is geometrically impossible

### READ-11 - Boarding cattery pen block

`cattery_pen_block_plan` * `chart-reading`, `count-and-compare` * **camera:** from directly above * *animal care*

**Activity.** The morning round: each pen has been made up with its own bedding, bowls and tray, and the keeper checks the block from the walkway above before letting the cats out to the runs.

**Surface.** A poured resin floor in warm grey with a sealed satin finish and a coved skirt up each partition; it shows a shallow fall to a drain channel, and the light reads on it as one broad soft sheen with mop swirls just visible.

**Surround.** A purpose-built cattery: blockwork partitions 1.2 m high dividing the block into pens, a service walkway along one side, an insulated roof with clear panels, a hose reel and a laundry bin at the far end.

**Lighting.** Daylight through the roof panels, even and neutral, with no lamp inside the pens; it reaches every pen equally so no pen is brighter than another, which is what keeps the reading honest.

**Active object.** A block of four to nine identical pens seen in plan, each fitted out with the furniture that names its use - a sleeping pen with a raised bed and blanket, a feeding pen with two bowls on a mat, a wet pen with a litter tray and scoop rack.

**Construction features.**
- coved partition skirts with a radiused junction to the floor
- a service hatch cut through each partition with a sliding shutter
- a raised moulded bed platform with drainage slots in its base
- a stainless bowl ring set into a wall bracket at each feeding station
- a scratch post bolted through the partition with visible fixing plates

**Material response.** Sealed resin and painted blockwork, both matte; the moulded beds are satin polypropylene; blankets and mats are the only soft, light-absorbing things in the plan.

**Use marks.**
- claw scoring concentrated on one face of each scratch post, not on the partitions
- a worn sheen on the floor in the doorway strip of each pen
- a water splash halo on the wall behind one bowl ring only

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a hose reel on the walkway wall | the daily wash-down | context band, outside the pen block |
| a wheeled laundry bin | bedding changes | context band, end of the walkway |
| a stack of clean fleece blankets | the round in progress | context band, on the walkway, not inside a pen |
| a scoop and a bag of litter | the tray service | context band, walkway floor |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red feeding mat |
| orange | an orange moulded bed platform |
| yellow | a yellow scoop and tray set |
| green | a green litter tray, a standard product colour |
| cyan | a turquoise fleece blanket |
| blue | a blue bowl pair, the commonest kennel-ware colour |
| magenta | a magenta bed cushion |

**Text strategy.** Pen cards and name plates are the text risk and are omitted; the pen's job is legible from its furniture alone.

**Answer-mark carrier.** A green webbing strap laid on the floor around the chosen pen's doorway, or a green tape rectangle on the walkway edge.

**Fit conditions.** Top-down room-identification only; no animals in frame, since a live actor breaks every gate. Not where the pens must differ in size, because they are built identical.

**Answer risks.**
- T29 - every pen must be fully made up; a half-empty pen names itself
- T24 - the mark colour must not repeat any tray or bowl colour
- T22 - a wet resin floor will mirror the partitions; specify it dry
- T26 - no pen cards, feeding charts or door labels anywhere

### READ-12 - Theatre designer's model box

`theatre_model_box_room_plan` * `chart-reading`, `occlusion-reveal` * **camera:** from directly above * *theatre*

**Activity.** The designer has the model box open on the production table with the set walls in place, so the director can look down into the rooms and agree the furniture plan before the build starts.

**Surface.** A 5 mm greyboard base, cut square and edged with black tape, its surface a dead flat card grey that takes light without any sheen; scalpel score lines from earlier layouts run faintly across one corner.

**Surround.** A production room in a theatre: a rail of hanging costume bags along one wall, a stack of flight cases, a paint-spattered ladder, and a doorway to the workshop with sawdust light coming through. Nothing office-like in frame.

**Lighting.** A single broad softbox rigged high and slightly to one side - the model-photography light a designer actually uses; it gives each miniature wall a soft shadow so the room divisions read clearly in plan.

**Active object.** A 1:25 scale model box with the roof and one wall removed: three to six rooms in plan, each with its scaled furniture in place - a table and chairs, a bed, a counter run - and cut-card walls standing on the base.

**Construction features.**
- cut-card walls with visible laminated edges and a bonded corner block
- scored and folded door reveals with a separate leaf pinned open
- a scale staircase built from stacked card treads
- balsa skirting and picture rail glued along the room faces
- a sightline string pinned from the notional stalls across the plan

**Material response.** Greyboard and mountboard, all chalk-matte; the scaled furniture is basswood with a satin stain; the sightline string is the only linear element and is deliberately kept to the base edge.

**Use marks.**
- blade-nicked edges on the base where walls have been repositioned
- a glue bloom at two wall feet where they were re-sited
- graphite smudge only along the base's outer margin, from setting out

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a scalpel with its blade capped | the model-making in progress | context band, right of the base, outside the walls |
| a tin of scale furniture parts | pieces not yet placed | context band, upper left, off the base |
| a roll of black edge tape | finishing the base | context band, lower right |
| a swatch ring of fabric samples | the soft-furnishing choices | context band, bottom edge, clear of the rooms |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted scale sofa |
| orange | an orange scale rug |
| yellow | a yellow painted wall flat in one room |
| green | a green scale bedspread |
| cyan | a turquoise painted dresser in the kitchen room |
| blue | a blue scale carpet |
| magenta | a magenta scale armchair |

**Text strategy.** Plan annotations and scale rules are text and are excluded; the rooms are identified by their scale furniture only.

**Answer-mark carrier.** A green cotton thread pinned into a rectangle on the base around the chosen room.

**Fit conditions.** Top-down plan reading only. Not for a moving family. Watch scale: a 1:25 model beside a full-size scalpel is honest, but nothing full-size may sit inside the base.

**Answer risks.**
- T32 - the model is miniature and the props are full size; keep every full-size object off the base so the two scales never touch
- T29 - all rooms must be equally furnished and equally lit
- T26 - no drawing annotation, no scale bar, no title block in frame
- T24 - the sightline string must not be the mark colour

### READ-13 - Market crate stacks under an awning

`street_market_crate_stack_heights` * `chart-reading`, `count-and-compare` * **camera:** from the side at eye level * *outdoor / retail*

**Activity.** Setting up the pitch at dawn: the trader stacks the empties by colour along the stall front and can see at a glance which line has most left to bring off the van.

**Surface.** Granite setts, wet from the wash-down, laid in fans with wide mortar joints; the wet stone reads as a dark mottled field with a low broad sheen rather than a mirror, and puddles sit in the joint lines only.

**Surround.** A street market before opening: a scaffold-and-canvas awning overhead, neighbouring stalls with their fronts still down, a parked van with the rear doors open at the far end, a lamp post and bollards along the kerb.

**Lighting.** Early overcast daylight, blue-neutral and directionless, with the awning cutting a soft horizontal shadow across the top of frame; the stack sides stay open and each crate lip separates.

**Active object.** Vented produce crates, 600 by 400 mm and 180 mm deep, stacked into columns of different heights, one moulded colour per column, all empty and nested square.

**Construction features.**
- an interlocking corner post that nests into the crate below
- a slotted ventilation lattice down every wall
- a moulded hand-hole with a rolled lip at each end
- a stacking rib along the top edge that leaves a shadow line between crates
- a drop-bar hinge on the short side of the bale-arm crates

**Material response.** Injection-moulded HDPE with a satin tooth that scatters light; the mortar and stone are matte; the crate colour is uniform through the material, so scuffs do not change hue.

**Use marks.**
- polished shine only on the hand-hole lips
- a scuffed corner post on the bottom crate of each column where it drags on the setts
- soil staining trapped in the lattice slots at one end

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a sack truck leaning on the stall leg | moving the stacks | context band, left, outside the columns |
| a coil of blue bungee cords hooked on the awning frame | strapping the load | context band, above and behind the stacks |
| a folded tarpaulin on the setts | covering the pitch overnight | context band, foreground right |
| the open van doors at the end of the row | where the crates came from | background, beyond the column line |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red crate, a standard produce-crate colour |
| orange | an orange citrus crate |
| yellow | a yellow crate |
| green | a green crate, the commonest of all |
| cyan | a turquoise fish crate - genuine in coastal markets |
| blue | a blue crate |
| magenta | a magenta crate, used by some growers as a batch marker |

**Text strategy.** Grower branding is moulded into real crates; these are specified as unbranded, so height and colour are the only information.

**Answer-mark carrier.** A red bungee cord hooked round the chosen column, or a red cable-tie band at its waist.

**Fit conditions.** Quantised by crate; good for count-style charts, poor for fine continuous heights. Not top-down. Not where two columns must be within one crate height of each other.

**Answer risks.**
- T24 - the blue bungee coil is a large blue mass; move it out or drop it if a column is blue
- T22 - wet setts can mirror the stacks; keep them damp-matte, never standing water under the columns
- T20 - shoot the column line broadside, not down the row
- T26 - no grower branding, no price boards, no chalk slates

### READ-14 - Engine-room telegraph

`ship_engine_room_telegraph_dial` * `clock-and-dial-reading`, `state-change-sequence` * **camera:** from the side at eye level * *marine / transport*

**Activity.** Standing by for manoeuvres: the engineer watches the telegraph repeater for the order from the bridge and matches the handle to it.

**Surface.** A riveted steel deck plate with a raised chequer pattern, painted deck-grey and worn back to bright metal along the walking line; the chequer catches a hard little highlight on each raised lozenge and nothing else reflects.

**Surround.** An engine control flat aboard a working vessel: lagged pipe runs overhead, a pair of large valve wheels on the bulkhead behind, a grating walkway, a portlight with daylight coming through, painted rivets everywhere.

**Lighting.** Daylight from the portlight on the right plus a bulkhead lamp in the deckhead; the light is neutral and strong enough to keep the enamel dial white and the pointer's colour true, with no glare on the glass.

**Active object.** A pedestal engine-room telegraph about 1.2 m tall, with a circular enamel dial roughly 350 mm across carrying coloured order sectors and a single long pointer, and a brass operating handle on the side.

**Construction features.**
- a cast brass bezel with a knurled locking ring holding the glass
- coloured enamel order sectors divided by raised fillets, each sector a different colour with no lettering
- a counterweighted pointer with a boat-tail and a turned hub
- a ball-ended operating handle on a splined boss with a detent click
- a cast pedestal with a moulded foot flange bolted through the deck

**Material response.** Vitreous enamel dial, hard and glossy but curved so it does not blow out; polished brass with a warm anisotropic sheen at the bezel; the pointer is painted matte so it holds one colour cleanly.

**Use marks.**
- the brass handle polished mirror-bright only where the palm grips it, tarnished elsewhere
- a worn enamel arc where the pointer tip has grazed the dial at one end of travel
- paint chipped off the pedestal foot on the side nearest the walkway

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a pair of valve wheels on the bulkhead | the machinery the orders control | background, behind the pedestal |
| a bell push and a hanging cord | the other bridge signal | context band, left of the dial, not overlapping it |
| an oil can on a shelf bracket | watchkeeping kit | context band, right, below the dial |
| a cotton waste rag over the handrail | wiping down | context band, foreground |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | the astern order sector in red enamel and a red pointer |
| orange | an orange sector, used for a stand-by order |
| yellow | a yellow sector |
| green | the ahead order sector in green enamel |
| cyan | **gap** - not standard on a telegraph; a cyan element here would be invented |
| blue | a blue sector for finished-with-engines on some makers' dials |
| magenta | **gap** - not available; telegraph enamels do not run to magenta |

**Text strategy.** A real telegraph dial is covered in words; this one is specified with coloured order sectors and no lettering at all, so the answer is pointer angle against sector, never a read word.

**Answer-mark carrier.** Not a mark family - the answer is the pointer's final angle. If a mark is required, a red grease-pencil tick on the bezel.

**Fit conditions.** For single-pointer angle reading and for discrete state changes with hard detents. Not for a continuously counting readout, and not where the dial must show twelve equal divisions - a telegraph has unequal sectors.

**Answer risks.**
- T26 - no order lettering on the dial, and no engine-room notices in frame
- T22 - the dial glass will mirror the portlight; angle the pedestal so the reflection falls off the dial
- T25 - a warm bulkhead lamp will pull the enamel toward amber; specify neutral white
- T24 - the red sector and a red pointer are the same hue; if the pointer is the tracked element, make the sector behind it a different colour

### READ-15 - Dive-centre cylinder gauge

`dive_centre_fill_gauge_needle` * `clock-and-dial-reading`, `state-change-sequence` * **camera:** from the side at eye level * *sports*

**Activity.** Filling cylinders for the morning boat: the fill panel's needle climbs while the bottles sit in the rack, and the operator watches for the sector where the valve gets closed.

**Surface.** A ribbed rubber fill-bay floor in charcoal, with a drainage slot and a damp patch below the rack; it is wholly matte and takes no reflection, which is what makes the coloured cylinders the only saturated thing at floor level.

**Surround.** A dive centre's compressor room: a bank of scuba cylinders standing in a timber rack, coiled fill whips hanging from a wall bar, an open roller door onto a yard with a boat trailer beyond, breeze-block walls painted pale.

**Lighting.** Daylight flooding in through the open roller door from the left, neutral and bright, with a strip light overhead; the gauge glass stays unblown because nothing points straight at it.

**Active object.** A wall-mounted fill-panel pressure gauge, 100 mm dial with a chrome bezel, a single long needle and a coloured zone ring, plumbed into a manifold with a bleed valve and fill whips.

**Construction features.**
- a bayonet chrome bezel with a knurled grip and a blow-out back
- a printed sector ring in coloured bands with tick relief and no numerals
- a needle with a stepped taper and a red counterweight tail
- a brass manifold block with hexagon flats and a compression nut at each port
- a knurled bleed valve with a drilled cross-hole in the spindle

**Material response.** Chrome-plated bezel with a bright hard ring highlight; a chalk-matte dial face; anodised aluminium fill whips in saturated colours; the rubber floor is total diffuse.

**Use marks.**
- a chipped chrome edge at the bezel's bottom where the whips swing against it
- salt bloom on the manifold nuts only, from sea-water gear
- a worn grip patch on the bleed valve knurl

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a timber cylinder rack with bottles standing in it | the cylinders being filled | context band, below and left, outside the dial |
| coiled fill whips on a wall bar | connecting the bottles | context band, right of the gauge |
| a boat trailer visible through the roller door | where the fills are going | background, outside the room |
| a bucket of O-rings and spanners | servicing valves between fills | context band, floor level |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red anodised fill whip and the needle's red tail |
| orange | an orange cylinder boot |
| yellow | a yellow nitrox band on a cylinder |
| green | a green nitrox band, the standard gas-marking colour |
| cyan | a turquoise anodised regulator part - anodising covers cyan honestly |
| blue | a blue cylinder boot |
| magenta | a magenta anodised whip, sold as a shop colour |

**Text strategy.** Gauge numerals and gas-content labels are the text risk; the dial is specified with coloured zones and tick relief only, and cylinder bands are plain colour.

**Answer-mark carrier.** A strip of red PVC tape stuck on the bezel at the chosen sector.

**Fit conditions.** For a needle that sweeps a scale and for a threshold event. Not for a twelve-division clock face, and not for a family whose pointer must make more than one full turn - a pressure needle does not.

**Answer risks.**
- T22 - chrome bezel and gauge glass both reflect; angle the panel away from the door light
- T26 - no pressure numerals, no gas labels, no cylinder test stamps in frame
- T24 - the needle tail and a red fill whip share a hue; separate them or drop the whip
- T27 - the fill takes minutes in reality; the clip re-bases that duration and the brief must not state a real fill time

### READ-16 - Branch-line platform clock

`branch_line_platform_clock` * `clock-and-dial-reading` * **camera:** from a low three-quarter angle * *transport / outdoor*

> **Refines:** S30 (instrument repair desk) - the clock focal object taken out of the desk archetype and put in the place where a clock is actually read

**Activity.** Waiting for the next up train on a country halt, with the clock on its bracket above the bench and the hands doing the only moving in the scene.

**Surface.** A soot-darkened brick platform wall in English bond, with a moulded string course and a repointed patch; the brick is wholly matte, and the raking sun makes each mortar joint a fine shadow line.

**Surround.** A single-platform country station: a timber waiting shelter with a slatted bench, a running-in board frame with no board in it, hanging baskets on the canopy posts, a picket fence and fields beyond the line.

**Lighting.** Low sun from the right under a cloudy sky, with the canopy shading the top of the clock case; the hands and their shadows separate cleanly from the enamel, which is what makes the angle readable.

**Active object.** A cast-iron platform clock on a scrolled wall bracket, the case about 400 mm across, with a convex glass, an enamel dial carrying batons rather than numerals, and a single painted hour hand.

**Construction features.**
- a cast bezel with a hinged catch and a lead-sealed pivot
- baton hour markers riveted proud of the enamel, casting their own small shadows
- a scrolled cast bracket with a pierced quatrefoil and two through-bolts
- a counterweighted hand with a pierced tail and a turned centre boss
- a drip moulding cast into the case top to throw rain off the glass

**Material response.** Vitreous enamel, hard white and slightly convex so the highlight runs as a thin crescent at the rim; cast iron painted in a satin dark green; the hand is matte so its colour is unambiguous.

**Use marks.**
- rust weeping from the lower bracket bolt only, streaking down the brick
- a chipped enamel flake at the winding square where the key goes
- a faded paint band on the case top where the sun always hits

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a slatted platform bench | where passengers wait under the clock | context band, below the clock, outside the dial |
| hanging baskets on the canopy post | the station's garden competition | context band, left, beyond the case |
| a milk churn stood against the wall | the goods traffic the halt still handles | context band, foreground right |
| a fire bucket on a hook | station equipment | context band, far right, below dial height |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted hour hand, and a red fire bucket well outside the dial |
| orange | an orange hanging-basket flower mass, off the dial |
| yellow | a yellow hand, used on some enamel dials |
| green | the case's own green paint, kept off the dial itself |
| cyan | **gap** - not available on a period clock; a cyan element here would be invented |
| blue | a blue-painted hand, plausible on a repainted dial |
| magenta | **gap** - not available |

**Text strategy.** Numerals are the whole problem with a clock: this dial is specified with riveted batons and no figures, so the answer is the hand's angle, never a read number. The running-in board frame is deliberately empty.

**Answer-mark carrier.** Not a mark family. If required, a red chalk tick on the brick beside the case.

**Fit conditions.** For single-hand angle reading, including more than one full turn. Not where the minute hand matters (there is only one hand), and not for a top-down camera.

**Answer risks.**
- T26 - no station name, no timetable, no numerals on the dial; the empty board frame is deliberate
- T22 - convex glass mirrors the sky; angle the case so the reflection sits off the hand
- T30 - a black hand is untrackable; the hand must be a saturated painted colour
- T27 - a real clock's hands move imperceptibly, so the clip's sweep is a re-based duration and the brief must not claim real time

### READ-17 - Range-top mechanical timer

`kitchen_range_mechanical_timer` * `clock-and-dial-reading`, `state-change-sequence` * **camera:** from a low three-quarter angle * *food / domestic*

**Activity.** A batch of buns is in the oven and the wind-up timer on the range shelf is running down while the cook works at the other end of the kitchen.

**Surface.** A vitreous-enamelled range top in cream, with cast-iron hotplate covers and a chrome rail; the enamel takes a broad soft highlight and shows fine crazing near the hotplate, and flour dust has settled in the crazing.

**Surround.** A working domestic kitchen: a dresser with plates on edge behind, a rail of hanging utensils, a window over the sink at the left with a half-drawn blind, a tiled splashback and a tea towel over the rail.

**Lighting.** Window daylight from the left, soft and neutral, with the enamel bouncing a little of it back up under the shelf; the timer's dial face stays open and its pointer edge is crisp against it.

**Active object.** A wind-up mechanical kitchen timer, about 90 mm across, standing on the range shelf: a coloured moulded body, a rotating dial ring with tick relief, a fixed index mark and a bell dome inside.

**Construction features.**
- a knurled dial ring with a moulded finger grip round its circumference
- a moulded index arrow standing proud of the body at the top
- a bell dome with a slotted sound aperture in the back shell
- a stepped base ring with three moulded feet
- a mould parting line running round the body's equator

**Material response.** Moulded ABS with a satin tooth that holds its colour without glinting; a chrome-ringed face; the enamel range beneath is the only glossy surface and it is horizontal, so it reflects the ceiling, not the timer.

**Use marks.**
- a polished band on the knurl where the thumb winds it
- a flour smudge trapped in the base ring's step, not over the whole body
- a heat-yellowed patch on the shell side that faces the hotplate

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a cooling rack with buns on it | the bake the timer is for | context band, right of the timer, on the range top |
| a stoneware flour crock with its lid off | the baking in progress | context band, left, behind the timer |
| a pair of oven gloves over the rail | taking the tray out | context band, foreground rail |
| a jug of wooden spoons | the kitchen's own kit | context band, far left |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red tomato-bodied timer, the archetype |
| orange | an orange moulded body |
| yellow | a yellow body |
| green | a green body |
| cyan | a turquoise body - kitchen plastics cover cyan properly |
| blue | a blue body |
| magenta | a magenta body |

**Text strategy.** Minute numerals ring a real timer; this one is specified with tick relief and a coloured index only, so elapsed position is angular, not read.

**Answer-mark carrier.** Not a mark family. If required, a red silicone band round the dial ring at the index.

**Fit conditions.** For a single rotating index over a dial, including a wind-down. Small: at 960 by 640 it needs a close camera or it falls under the legibility bar. Not for a top-down view.

**Answer risks.**
- T32 - a 90 mm timer is a small object; it must occupy the same footprint as the abstract element, not a realistic tiny one
- T26 - no minute numerals, no packet labels, no recipe card in frame
- T25 - a warm kitchen lamp would shift the body hue; keep the light window-neutral
- T24 - a red timer plus red oven gloves is a repeated hue; pick one

### READ-18 - Barn-ridge wind vane

`barn_ridge_wind_vane_pointer` * `clock-and-dial-reading` * **camera:** from a low three-quarter angle * *outdoor / agriculture*

**Activity.** Checking the wind before opening the polytunnel vents: the vane on the barn ridge is the only instrument on the holding and it swings round as the gust comes through.

**Surface.** A clay pantile ridge, weathered orange-brown with lichen patches on the north face; the tiles are matte with a faint fired sheen at the roll, and the mortar bedding shows as a paler line beneath them.

**Surround.** A smallholding seen from the yard: the barn gable, a run of polytunnel hoops to the right, a hedge and a rising field behind, telegraph wires crossing the sky at the top of frame.

**Lighting.** Bright high overcast with the sun a soft disc behind cloud; the vane is lit from all sides so its pointer reads as a solid coloured shape against the sky rather than as a silhouette.

**Active object.** A wrought-iron weather vane on the ridge stack, about 700 mm across: four cardinal arms with moulded finials, a rotating pointer arm with a painted arrow head, and a ball-and-spike standard.

**Construction features.**
- four cardinal arms with turned ball finials and a collar at the boss
- a bearing cup and spindle at the centre with a visible grease nipple
- a cut-sheet arrow head riveted to the pointer arm, with a rolled edge
- a counterweight fin on the pointer's tail, larger than the head
- a base flange lag-bolted through a lead soaker into the ridge

**Material response.** Painted wrought iron, chalked back to a flat finish by the weather; the arrow head is repainted and holds its colour hard; there is no gloss anywhere, which is why it reads clean against a bright sky.

**Use marks.**
- rust weep from the bearing cup running down the standard only
- paint chalked off the prevailing-wind side of the counterweight fin
- lichen growing on the north cardinal arm and nowhere else

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| polytunnel hoops with the vents part-open | the job the wind reading serves | context band, right, well below the ridge |
| a leaning orchard ladder against the barn gable | the vane was serviced from it | context band, left, below the ridge line |
| a water butt at the barn corner | roof drainage | context band, ground level |
| telegraph wires crossing the sky | the holding's own services | background, above and behind the vane |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted arrow head, the traditional colour |
| orange | an orange arrow head, matching the pantiles' family |
| yellow | a yellow-painted pointer, used on some estate vanes |
| green | a green-painted pointer |
| cyan | **gap** - not traditional; a cyan pointer would be an invention |
| blue | a blue-painted pointer, plausible on a repaint |
| magenta | **gap** - not available |

**Text strategy.** Cardinal letters are the classic vane text and are omitted: the arms carry ball finials only, so the answer is pure angle.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** For a single rotating pointer against a fixed frame. The sky is the background, so nothing can sit behind the pointer - unusable for any family needing a ground plane or a second static object near the pointer.

**Answer risks.**
- T30 - against bright sky a dark vane silhouettes and loses saturation; the pointer must be a light saturated colour and the sky must be kept off pure white
- T26 - no cardinal letters on the arms
- T21 - a low three-quarter angle on a roof already foreshortens the swing; keep the ridge broadside so equal angles look equal
- T24 - no second red object in frame if the arrow is red

### READ-19 - Vintage tractor dash fascia

`vintage_tractor_dash_gauges` * `clock-and-dial-reading`, `state-change-sequence` * **camera:** from a low three-quarter angle * *vehicle / outdoor*

**Activity.** Warming the tractor up in the yard before the first pass of the day, watching the needle climb across the fascia while the engine settles.

**Surface.** A pressed-steel dash fascia in factory blue, with beaded edges and two pressed gauge apertures; the paint is chalked flat by decades of sun with a few chips down to primer, and the light reads as a broad soft band across the pressing.

**Surround.** A farmyard: a puddled concrete apron, a corrugated open-front shed with implements in it, a straw stack beyond the gate, a hedge and a grey sky. The tractor's bonnet and steering wheel rim frame the fascia.

**Lighting.** Overcast daylight from above and slightly behind camera, with a little bounce off the wet concrete; nothing hard hits the gauge glass, so the needles stay readable.

**Active object.** Two 60 mm instrument dials set in the fascia - a temperature gauge and a fuel gauge - each with a chrome bezel, a coloured sector band, a single needle, and a moulded index pip at the top.

**Construction features.**
- a rolled chrome bezel crimped over the glass with a visible seam
- a coloured sector band silk-screened round the dial edge with tick relief and no figures
- a lacquered needle with a swaged hub and a tapered blade
- a rubber grommet where the capillary tube passes through the fascia
- a toggle switch with a knurled collar and a rubber boot alongside the dials

**Material response.** Chalked enamel paint on steel; chrome bezels that pick up a single hard ring highlight; the needles are matte-lacquered so their colour holds; the steering-wheel rim is bakelite with a satin sheen.

**Use marks.**
- paint worn to bright metal only where the operator's knee rubs the fascia edge
- an oily thumbprint smear on the toggle boot
- a crazed patch of gauge glass on the sun-facing dial only

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| the bakelite steering wheel rim | it is part of the machine the gauges belong to | foreground frame edge, never across a dial |
| a coiled starting handle clipped to the bonnet side | starting kit | context band, left, below the fascia |
| a hessian sack on the seat | the yard job in progress | context band, behind the fascia |
| implements under the open shed | the farm's own equipment | background, beyond the yard |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red needle and the red end of the temperature sector |
| orange | an orange sector band |
| yellow | a yellow needle, used on fuel gauges |
| green | the green normal-running sector |
| cyan | **gap** - not available on a period instrument |
| blue | the fascia's own factory blue, kept off the dial faces |
| magenta | **gap** - not available |

**Text strategy.** Instrument lettering and maker's badges are omitted; sector colour and needle angle carry everything.

**Answer-mark carrier.** Not a mark family. If required, a red grease-pencil tick on the fascia beside a bezel.

**Fit conditions.** For a needle sweeping a partial arc and for a threshold with a coloured zone. Not for a full 360-degree rotation. Two dials sit close together, so a family needing one isolated instrument should mask the second.

**Answer risks.**
- T26 - no maker's badges, no gauge numerals, no registration plate in frame
- T22 - chrome bezels and crazed glass both throw highlights; keep the sky reflection off the dial faces
- T24 - the blue fascia is a large blue field; do not make a tracked element blue here
- T20 - a three-quarter angle turns a circular dial into an ellipse and biases angle reading; keep the fascia near-square to camera

### READ-20 - Kiln pyrometer head

`pottery_kiln_pyrometer_dial` * `clock-and-dial-reading`, `state-change-sequence` * **camera:** from the side at eye level * *craft*

> **Refines:** S30 (instrument repair desk) - the dial-reading focal object moved to the place where a dial is genuinely watched for hours

**Activity.** Sitting out a bisque firing: the potter checks the pyrometer head bolted to the kiln jacket as the needle creeps round toward the sector where the dampers get closed.

**Surface.** A firebrick kiln jacket, buff and porous, banded with steel straps and smoke-darkened around the spy hole; the brick drinks light entirely and the straps carry a thin dull sheen, so the dial is the brightest thing in frame.

**Surround.** A pottery's firing room: shelves of bisque ware in the background, a stack of kiln props and shelves against the wall, a floor gritty with grog, a roller shutter to the yard standing half open.

**Lighting.** Daylight through the half-open shutter from the right plus a caged work lamp overhead; neutral and directional, it rakes the brick texture and leaves the dial face evenly lit without a hotspot.

**Active object.** A panel-mount pyrometer head, 150 mm dial in a cast case bolted to a bracket on the kiln jacket, with a single needle, a coloured sector arc and a thermocouple lead entering through a gland.

**Construction features.**
- a cast case with cooling fins and four corner bolts through a mounting bracket
- a stepped dial face with a coloured firing-range arc raised above the ground plane
- a hairline needle with a lacquered blade and a screw-adjust zero stop
- a compression gland where the braided thermocouple lead enters the case
- a hinged glass bezel with a catch and a perished rubber seal

**Material response.** Cast aluminium with a chalky matte paint; a satin dial card; glass that is slightly dusty so it does not mirror; braided lead sheath with a dry woven texture.

**Use marks.**
- grog dust settled along the top edge of the case only
- a polished patch on the bezel catch where it is flicked open each firing
- heat-bronzed discolouration on the bracket where it touches the jacket

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a stack of kiln props and shelves | packing the next firing | context band, left, below the dial |
| a bucket of glaze with a stirring stick | the glazing bench next door | context band, floor, right |
| a row of bisque pots on a shelf | the work the firing is for | background, behind the kiln |
| a pair of heat gloves hooked on the strap | opening the dampers | context band, below the case, off the dial |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red needle and the red top end of the firing arc |
| orange | an orange arc band |
| yellow | a yellow arc band |
| green | a green soak-range arc |
| cyan | **gap** - not available on an instrument dial of this kind |
| blue | a blue-painted kiln strap, kept off the dial |
| magenta | **gap** - not available |

**Text strategy.** Temperature numerals are the text risk; the dial is specified as coloured arcs and tick relief only, so the answer is needle angle against arc.

**Answer-mark carrier.** Not a mark family. If required, a red grease-pencil arc on the glass.

**Fit conditions.** For a slow single-needle sweep and a coloured threshold. Not for a full-circle hand, and not where the instrument must be handled - it is bolted down.

**Answer risks.**
- T26 - no temperature figures, no cone charts, no firing schedule pinned up
- T25 - a warm caged lamp will push the dial card amber; keep it neutral
- T30 - a hairline needle is thin; the tracked identity must be a broad lacquered blade, not a wire
- T27 - a firing takes hours; the clip re-bases that and the brief must not state a real duration

### READ-21 - Yacht binnacle card

`yacht_binnacle_compass_card` * `clock-and-dial-reading` * **camera:** from a low three-quarter angle * *marine / outdoor*

**Activity.** Coming onto a new heading out of the river mouth: the helm watches the compass card swing round in its bowl until the lubber line sits on the bearing wanted.

**Surface.** A teak cockpit coaming, oiled and silvered at the exposed edge, the seams paid with black caulking; the grain reads as a fine directional streak and the caulk lines are matte black, so nothing on the surface competes with the card.

**Surround.** The cockpit of a small sailing yacht under way: a coil of sheet on the winch drum, the cabin bulkhead with a closed washboard, a guard wire and the sea beyond, the boom and a slice of sail across the top of frame.

**Lighting.** Bright hazy daylight from behind and to the left, with the sail throwing a soft shadow across the coaming; the card sits in open shade so the dome does not blow out and each point of the rose stays separate.

**Active object.** A bulkhead-mounted binnacle compass with a 100 mm card floating in a domed bowl, the rose printed in coloured points with no letters, a red lubber line moulded into the bowl, and a brass hood over it.

**Construction features.**
- a domed acrylic bowl with a moulded magnifying lens over the card edge
- a gimbal ring inside the bowl, visible as a dark band when the boat heels
- a moulded lubber line standing proud on the inner bowl wall
- a hinged brass hood with a knurled thumb screw
- a compensator screw pair set into the base casting with slotted heads

**Material response.** Acrylic dome with a soft broad highlight that rolls with the boat; a matte printed card that holds its colours flat; brass gone to a dull uneven patina, not polished.

**Use marks.**
- salt haze dried in a ring round the dome's lower third where spray lands
- a polished arc on the hood thumb screw from being opened at night
- teak silvered only on the coaming's outboard edge, where the sun and sea reach

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a coil of sheet on the winch drum | the sail being trimmed on this heading | context band, right, below the bowl |
| a pair of binoculars in a bulkhead pocket | pilotage | context band, left, behind the binnacle |
| a folded chart in a clear wallet, face down | the passage being steered | context band, coaming seat, blank side up |
| a winch handle in its holster | trimming kit | context band, far right |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | the north point of the rose and the moulded lubber line, both red by convention |
| orange | an orange sheet coil on the winch, off the card |
| yellow | a yellow-printed intercardinal point |
| green | the starboard-side colour, carried by a green sheet or a green cover off the card |
| cyan | a turquoise printed rose segment - compass cards are printed, so cyan is available |
| blue | a blue-printed rose ground |
| magenta | a magenta variation ring printed on the card |

**Text strategy.** Compass cards are covered in degree figures and cardinal letters; this card is specified with coloured points and tick relief only, so heading is angle.

**Answer-mark carrier.** Not a mark family. If required, a red tape tick on the bowl rim at the lubber line.

**Fit conditions.** For a rotating card read against a fixed index, which inverts the usual clock geometry - the pointer is still and the dial turns. Not where the pointer itself must move. Sea and sky are in frame, so reflection control matters.

**Answer risks.**
- T22 - sea surface and the acrylic dome both reflect; keep the sea out of the dome's reflected cone and specify hazy light
- T21 - a boat under way moves the whole frame; the brief must state a fixed camera and a steady platform or every position-based answer drifts
- T26 - no degree figures, no cardinal letters, no chart detail readable
- T24 - the red north point and the red lubber line are the same hue and sit close; keep only one as a tracked element

### READ-22 - Fairground fortune wheel

`fairground_fortune_wheel_flapper` * `clock-and-dial-reading`, `state-change-sequence` * **camera:** from the side at eye level * *game / play / outdoor*

**Activity.** Running the wheel at a travelling fair: the showman spins it and the leather flapper ticks down the pegs until it settles in one coloured sector.

**Surface.** A painted plywood wheel face, 1.2 m across, sign-written in flat coach enamel with fine lining between the sectors; the enamel is satin and takes one soft broad highlight across the top third, with hairline crazing over the joints.

**Surround.** A fairground at dusk before the lights come on: the wheel's booth framework, a striped canvas valance, a hoopla stall beyond with a queue rail, grass trodden to mud, and a generator trailer at the back.

**Lighting.** Late daylight from the left with a warm bulb string not yet switched on; the wheel face is lit evenly across the sectors so no sector is brighter than another, which is what keeps the reading fair.

**Active object.** A pegged fortune wheel on a cast bearing: a painted sector face divided into eight to twelve coloured wedges, brass pegs at every division, and a sprung leather flapper on a bracket at the top acting as the pointer.

**Construction features.**
- turned brass pegs set at every sector boundary, each with a shouldered collar
- a sprung leather flapper on a pivoted bracket with a tension spring and a worn tip
- a lined and gilded sector division painted freehand, wobbling slightly at the rim
- a cast centre boss with a pinned hub and a grease cup
- a scalloped rim moulding fixed with dome-headed pins

**Material response.** Coach enamel over plywood, satin and slightly uneven; brass pegs polished at the tips and dull at the roots; the leather flapper is dry and matte.

**Use marks.**
- brass pegs worn bright only on the face the flapper strikes
- the flapper tip curled and frayed at its very end
- enamel chipped along the rim moulding where the wheel is knocked in transport

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a striped canvas valance over the booth | the stall's own fabric | background, above the wheel |
| a queue rail with rope | the punters' line | context band, foreground, below the wheel face |
| a stack of unclaimed prizes in a crate | the stall's prizes | context band, left, outside the wheel |
| a generator trailer with its hatch open | the fair's power | background, far right |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red painted sector |
| orange | an orange sector |
| yellow | a yellow sector |
| green | a green sector |
| cyan | a turquoise sector - fairground enamel palettes use it |
| blue | a blue sector |
| magenta | a magenta sector |

**Text strategy.** Real wheels carry prize numbers; this one is specified as painted colour sectors with lining and no figures, so the result is sector identity, not a read number.

**Answer-mark carrier.** A red ribbon tied to the peg at the chosen sector boundary.

**Fit conditions.** The best colour range of any dial in this library, and the only one that naturally supports a full rotation. Not for a slow creep - a fortune wheel decelerates. Not for a top-down camera.

**Answer risks.**
- T22 - satin enamel can throw a broad highlight across two sectors; keep the key light off-axis
- T25 - the bulb string must stay off, or warm light recolours every sector
- T29 - the winning sector must not be the only freshly painted one
- T27 - a spin lasts seconds and the abstract may not; the brief must not state a real spin time

### READ-23 - Farm-shop scale dial

`farm_shop_weighing_scale_dial` * `clock-and-dial-reading`, `count-and-compare` * **camera:** from the side at eye level * *retail / food*

**Activity.** Weighing out loose produce at a farm shop: as each handful goes into the pan the needle sweeps round the dial toward the sector the trader wants.

**Surface.** An enamelled cast scale column and pan, cream with a green lined edge, standing on a scrubbed elm serving plank; the enamel takes a long soft highlight down the column and the elm is dry and open-grained beneath it.

**Surround.** A farm shop counter run: wicker trugs of vegetables along the front, a chalkboard frame turned face to the wall, a stack of paper bags on a spike, a beam ceiling with hanging baskets of garlic, and a door to the yard.

**Lighting.** Daylight from the shop door on the right plus a skylight above the counter; neutral and soft, it keeps the enamel dial bright without blowing it, and the pan's contents stay colour-true.

**Active object.** A cast-iron beam scale with a 250 mm enamel dial, a single sweeping needle, a coloured sector ring, and a shallow enamel pan on a yoke above the mechanism.

**Construction features.**
- a cast column with a moulded acanthus foot and a bolted base plate
- an enamel dial with raised tick relief and coloured sector bands, no numerals
- a swaged needle with a counterweighted tail and a screw zero adjuster below the dial
- a yoke and knife-edge pivot visible under the pan lip
- a pan with a rolled rim and three suspension lugs

**Material response.** Vitreous enamel, hard and slightly convex; cast iron in a chalked green paint; the pan interior is glossy white and will take a reflection, so it is kept angled away from the light.

**Use marks.**
- enamel chipped to black iron only on the pan's rolled rim where it is knocked down
- a polished arc round the zero adjuster from re-zeroing
- a green paint wear band on the column at hand height

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| wicker trugs of loose produce | the goods being weighed | context band, left and right of the scale, below the dial |
| a spike of paper bags | bagging the weighed produce | context band, right, off the dial |
| a hanging plait of garlic | the shop's own stock | background, above the counter |
| a wooden scoop resting in a trug | moving loose produce | context band, in the trug, outside the pan |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red sector band and red produce in the trugs, kept off the dial |
| orange | an orange sector or orange produce |
| yellow | a yellow sector band |
| green | the shop's green lining and green produce |
| cyan | **gap** - not available on an enamel scale dial; a cyan element would be an invention |
| blue | a blue sector band, used on some makers' dials |
| magenta | beetroot in a trug carries magenta, but not the dial |

**Text strategy.** Weight figures ring a real scale dial; this dial is specified with coloured sectors and tick relief only, and the chalkboard is turned to the wall.

**Answer-mark carrier.** A red grease-pencil tick on the dial glass at the chosen sector.

**Fit conditions.** For a needle that sweeps as a quantity accumulates - the one dial in this library whose motion has a physical cause on screen. Not for a full rotation. Not top-down.

**Answer risks.**
- T26 - no weight figures, no price chalkboard, no bag printing
- T22 - the glossy pan interior can mirror produce and add a blob; angle it or specify a matte-lined pan
- T24 - red produce plus a red sector repeats a hue; choose one side to carry red
- T19 - the pan load grows during the clip; if the family forbids new objects appearing, stage the pan already loaded and move only the needle

### READ-24 - Waterworks manifold gauges

`waterworks_manifold_pressure_dials` * `clock-and-dial-reading`, `state-change-sequence` * **camera:** from the side at eye level * *industrial / outdoor*

**Activity.** Bringing a district main back into service after a repair: the fitter opens the valve slowly and watches the manifold gauges come up in step.

**Surface.** Painted cast-iron pipework, sky-blue gloss gone chalky, with bolted flanges and a rust weep at one gland; the paint takes a broad soft sheen along the pipe barrel and nothing on it is sharp enough to read as a line.

**Surround.** A valve compound beside a service reservoir: a chain-link fence with a locked gate, mown bank grass, a concrete chamber lid with a lifting eye, a parked works van beyond the fence, open sky.

**Lighting.** Plain overcast daylight, neutral and shadowless; it keeps both gauge faces evenly lit and the sky does not sit in the glass, which is the whole reason a fitter reads gauges on a dull day.

**Active object.** A pair of 150 mm bourdon pressure gauges on a flanged manifold, each with a chrome bezel, a coloured zone ring, a single needle and a red maximum-pointer, mounted a hand's width apart.

**Construction features.**
- a bourdon case with a blow-out back plug and a cast siphon loop beneath it
- a coloured zone ring silk-screened round the dial with tick relief and no figures
- a lacquered needle plus a second red maximum-pointer on the same spindle
- a hexagon gauge nut and a bonded sealing washer at the manifold port
- an isolating cock with a lever handle and a lock hasp between the two gauges

**Material response.** Chrome bezels with a single hard ring highlight; dial cards chalk-matte; cast iron chalked flat; a brass siphon loop that has gone brown rather than bright.

**Use marks.**
- rust weeping from one gland nut only, running down the pipe
- a bright wear patch on the isolating lever where the key fits
- grass seed and dust caught in the siphon loop's underside

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a valve key leaning against the pipework | the fitting job in progress | context band, left, below the gauges |
| a concrete chamber lid with its lifting eye | the buried valve below | context band, ground level |
| a works van beyond the fence | who is on site | background, outside the compound |
| a coil of blue barrier tape on the grass | the closed main | context band, foreground, off the pipe run |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | the red maximum-pointer and the red top zone |
| orange | an orange caution zone |
| yellow | a yellow zone band |
| green | the green working zone |
| cyan | **gap** - not available on a pressure dial; the pipework's sky-blue is the nearest and it is scenery |
| blue | the pipework blue and blue barrier tape, both kept off the dials |
| magenta | **gap** - not available |

**Text strategy.** Pressure figures and asset numbers are the text risk; the dials carry coloured zones only and the pipework is specified unnumbered.

**Answer-mark carrier.** A red PVC tape tick on the bezel at the chosen zone.

**Fit conditions.** The natural home for a two-instrument comparison and for a threshold state change. Not for a full-circle hand. Not for anything needing a horizontal work surface.

**Answer risks.**
- T24 - two identical gauges side by side are two objects of the same colour; the tracked identity must be the needles, which differ in angle, not in hue
- T26 - no pressure figures, no asset plates, no hazard notices
- T22 - chrome bezels catch the sky; overcast is specified for exactly this reason
- T25 - no sodium compound lighting; it would wash the zone colours

### READ-25 - Music-room metronome

`music_room_metronome_scale` * `clock-and-dial-reading`, `state-change-sequence` * **camera:** from the side at eye level * *domestic / music*

**Activity.** A practice session: the pyramid metronome stands on the piano top with its bob set on the scale, ticking while the pupil works through a passage.

**Surface.** The felt-lined top ledge of an upright piano, mahogany with a hand-rubbed satin polish and a strip of green baize laid along it; the polish gives a low broad reflection of the room, and the baize kills it dead where the metronome stands.

**Surround.** A front-room music corner: sheet music stood open on the desk with its pages turned inward, a stool with a worn seat, a standard lamp with a fabric shade, patterned wallpaper and a picture rail behind.

**Lighting.** Window light from the right through a net curtain, soft and cool, with the lamp off; it grazes the pendulum so the bob's edge separates from the scale plate behind it.

**Active object.** A pyramid mechanical metronome about 220 mm tall with its front door removed: a tapered case, a steel pendulum rod, a sliding coloured bob, a printed scale plate and a winding key boss on the side.

**Construction features.**
- a tapered case with mitred corner joints and a moulded plinth
- a rebated front door aperture with a door-catch pip, the door taken off and stood aside
- a stamped scale plate riveted to the back panel with tick relief and no figures
- a sliding bob with a moulded thumb ridge running on a flatted rod
- a winding key boss with a squared arbor and a small escutcheon plate

**Material response.** Polished hardwood case with a satin sheen; a matte-lacquered bob that holds one colour flatly; a lightly brushed steel rod that is deliberately kept thin and untracked.

**Use marks.**
- polish worn through to bare wood on the case's right shoulder where it is carried
- a bright wear line on the rod only where the bob slides
- a dent in the plinth's front-left corner from being knocked off the ledge once

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| an open music book on the desk with the printed side turned away | the piece being practised | context band, behind the metronome, text side hidden |
| a piano stool with a worn seat | the practice in progress | context band, foreground, below the ledge |
| the removed metronome door stood against the case | it has to be somewhere while the scale is read | context band, right of the case |
| a wooden pencil tin on the ledge | marking the music | context band, far left, off the scale |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-lacquered bob |
| orange | an orange bob |
| yellow | a yellow bob |
| green | a green bob against the green baize - avoid, the two merge |
| cyan | a turquoise bob, a genuine modern product colour |
| blue | a blue bob |
| magenta | a magenta bob |

**Text strategy.** Tempo figures and Italian tempo words cover a real scale plate; this one is specified as tick relief only, so the answer is the bob's position on the scale.

**Answer-mark carrier.** A band of red tape on the rod at the chosen scale position.

**Fit conditions.** A sliding index on a linear scale rather than a rotating pointer - use it for slider and threshold families, not for a clock face. Small object: needs a close camera at delivered resolution.

**Answer risks.**
- T30 - the steel rod is unsaturated and thin; the tracked element must be the bob
- T22 - the polished piano top mirrors the case; the baize strip exists to break that and must be specified
- T26 - tempo markings, sheet music text and the maker's transfer are all text and are excluded
- T24 - a green bob on green baize is a hue collision; pick another bob colour

### READ-26 - Paint-store aisle shutter

`paint_store_aisle_roller_shutter` * `occlusion-reveal` * **camera:** from the side at eye level * *retail / industrial*

> **Refines:** S15 (warehouse picking aisle) - kept the aisle, replaced the picking task with a closing-down sweep that gives an occluder a reason to move

**Activity.** Closing the trade counter for the night: the shutter over the mixing aisle comes down across the shelf of tinted tins, which stay exactly as they were left.

**Surface.** A power-floated concrete stock-aisle floor, warm grey, polished into two shining traffic lanes by trolley wheels and dusty between them; it reads as a matte field with two soft sheen bands, and old paint drips have dried into small hard discs.

**Surround.** The back of a trade paint store: steel shelving racks left and right, a mixing machine with its lid down at the aisle end, a pallet truck parked against a rack leg, high roof lights and a fire door with a push bar.

**Lighting.** Cool white high-bay fittings straight overhead, neutral and even; every tin on the shelf gets the same light, which is what makes it obvious that nothing has changed when the shutter clears.

**Active object.** A galvanised lath roller shutter, 2.4 m wide, running down in its side guides in front of a shelf of one-litre tinted paint tins standing in a row, each with a different tinted lid disc.

**Construction features.**
- interlocking curved laths with a rolled bottom rail and a rubber weather seal
- side guide channels with a felt wiper strip and visible fixing bolts
- an end-plate bearing and barrel with the coil visible above the lintel
- a lift handle and a floor-shoot lock bolt on the bottom rail
- a manual chain hoist hanging beside the guide, retained on a cleat

**Material response.** Galvanised steel with a spangled matte finish that is deliberately not reflective; the tin lids are gloss-tinted and carry a hard rim highlight; the concrete is matte throughout.

**Use marks.**
- paint fingerprints concentrated on the shutter's lift handle only
- a bright rub line down each side guide where the laths run
- tinted paint spots dried on the shelf edge directly under each tin, matching nothing else

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a mixing machine with its lid down | the aisle's purpose | context band, aisle end, outside the shelf line |
| a pallet truck parked against a rack leg | restocking | context band, floor, left |
| a tub of stirring sticks | counter service | context band, right, off the tin row |
| a hanging chain hoist on its cleat | operating the shutter | context band, beside the guide |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red tinted lid disc |
| orange | an orange tinted lid |
| yellow | a yellow tinted lid |
| green | a green tinted lid |
| cyan | a turquoise tinted lid - a paint tinting system covers the full gamut by design |
| blue | a blue tinted lid |
| magenta | a magenta tinted lid |

**Text strategy.** Tins are covered in branding; these are specified as plain unprinted trade tins with a tinted lid disc, which is also what makes each one's colour identity unambiguous.

**Answer-mark carrier.** Not a mark family - the answer is that everything reappears unchanged.

**Fit conditions.** The occluder sweeps vertically and exits the bottom of frame, matching the abstract's downward wipe exactly. Not for a horizontal sweep, and not where the occluder must be narrower than the row.

**Answer risks.**
- T22 - a galvanised shutter can go semi-specular and mirror the tins; specify a matte camera-facing face and no gaps between laths
- T24 - two tins with the same tinted lid would break the identity binding; one hue per tin
- T32 - the shutter must be wider and taller than the union of what it hides, or the occlusion is partial
- T29 - do not leave the answer tin with its lid off or turned differently

### READ-27 - Beach-hut shutter

`beach_hut_shutter_bucket_row` * `occlusion-reveal`, `count-and-compare` * **camera:** from the side at eye level * *outdoor / seaside*

**Activity.** Shutting the hut at the end of the afternoon: the drop-down front shutter comes down over the row of buckets lined up on the step.

**Surface.** Sun-bleached decking boards in front of the hut, grey-silvered with open grain and sand in the joints; the boards are wholly matte, the sand grains sparkle only at grazing light, and each bucket has pressed a faint clean ring.

**Surround.** A promenade row of beach huts: neighbouring huts in different painted colours receding to the right, a railing and shingle beyond, a windbreak furled against the next hut, and a flat sea horizon high in frame.

**Lighting.** Late afternoon sun from the left, warm but low enough to stay off the bucket faces, with a big soft sky fill; the shutter's edge throws one clean moving shadow line and nothing else.

**Active object.** A hinged plywood drop-shutter, painted, swinging down across the hut front, with a row of moulded sand buckets standing on the step behind it, each a different colour, each the same size.

**Construction features.**
- ledged and braced plywood with the brace diagonal visible on the inside face
- strap hinges with dome-headed bolts along the head
- a turn-button catch and a drilled prop-stick hole in the frame
- a beaded drip rail along the shutter's bottom edge
- the hut's own corner boards and a moulded threshold step under the buckets

**Material response.** Marine ply in a chalked exterior paint, matte and slightly chalky to the touch; the buckets are moulded polypropylene with a satin tooth; the decking is dry and grey.

**Use marks.**
- paint chalked off the shutter's bottom rail only, where it takes the spray
- sand jammed in the turn-button's recess
- a bright rub arc on the frame where the prop stick has always sat

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a furled windbreak against the next hut | the day on the beach | context band, right, outside the bucket row |
| a pair of flip-flops on the decking | someone has just come up from the beach | context band, foreground, below the step |
| a coiled hose tap by the hut corner | rinsing sand off | context band, far left |
| a rolled towel over the railing | drying after a swim | background, on the rail |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red moulded bucket |
| orange | an orange bucket |
| yellow | a yellow bucket |
| green | a green bucket |
| cyan | a turquoise bucket - beach plastics are dyed and cover cyan easily |
| blue | a blue bucket |
| magenta | a magenta bucket |

**Text strategy.** Hut numbers are the classic text here and are omitted; the huts are identified by paint colour alone.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** A hinged shutter swings rather than translating, so this fits a sweep only where the abstract's occluder motion is a downward arc or a short vertical drop. Not for a long straight travel.

**Answer risks.**
- T22 - wet decking or a wet bucket will mirror; specify everything dry and the sea far enough back to be featureless
- T24 - no two buckets the same colour, and the neighbouring huts' paint must not repeat a bucket hue
- T25 - late sun is warm; either raise the sun or specify neutral high cloud, or every bucket hue shifts toward red
- T29 - the buckets must be equally spaced and equally filled; one tipped bucket names itself

### READ-28 - Nursery blackout blind

`nursery_blackout_blind_seed_trays` * `occlusion-reveal`, `count-and-compare` * **camera:** from the side at eye level * *outdoor / horticulture*

> **Refines:** S16 (greenhouse propagation bench) - kept the propagation activity, replaced the pick-and-place task with the blackout blind that gives a real occluder a real reason to travel

**Activity.** Setting the photoperiod in a commercial propagation house: the blackout blind runs down the glass in front of the staging so the trays go dark on schedule.

**Surface.** Galvanised Dutch staging, a flat expanded-metal deck on tubular legs, dusted with dry compost; the mesh reads as a fine regular lattice, the galvanising is spangled and non-reflective, and the tray feet sit into the mesh.

**Surround.** A commercial glasshouse: bay after bay of glazing bars going back into haze, a heating pipe run at deck height, a hose reel on a post, an irrigation boom rail overhead, and gravel walkways between benches.

**Lighting.** Bright diffuse daylight through the glass roof, cool and shadowless; with no hard shadow anywhere, the blind's own edge is the only moving dark line in frame, which is exactly what an occlusion task needs.

**Active object.** A woven blackout blind on a motorised roller running down the glazing, and behind it a row of moulded seed trays on the staging, each tray a different colour, each holding the same plug pattern.

**Construction features.**
- a woven aluminised blind cloth with a welded seam every panel and a weighted bottom bar
- a roller tube on end bearings with a drive spline visible at one end
- guide wires either side of the cloth with turnbuckle tensioners
- moulded seed trays with a corner drainage notch and a ribbed base
- a plug pattern of uniform cells with a chamfered lip on each cell

**Material response.** Blind cloth that is deliberately opaque and matte on the camera side, aluminised on the glass side; polypropylene trays with a satin tooth; wet compost is dark and totally diffuse.

**Use marks.**
- algal green staining only on the staging mesh under the irrigation line
- a compost tide-line inside each tray's rim, not over its whole surface
- a bright wear band on the bottom bar's ends where it runs in the guide wires

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a hose reel on a post | hand-watering between booms | context band, left, below staging height |
| a stack of empty trays | the next batch of sowing | context band, right end of the staging, outside the row |
| a heating pipe run under the deck | the house's own services | background, below the staging |
| a dibber board leaning on a leg | the pricking-out job | context band, floor level |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red moulded tray |
| orange | an orange tray |
| yellow | a yellow tray |
| green | a green tray - avoid if the plugs are green, the two merge |
| cyan | a turquoise tray, a real horticultural product colour |
| blue | a blue tray |
| magenta | a magenta tray |

**Text strategy.** Variety labels stuck in trays are the obvious text and are removed; trays are identified by moulded colour.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** A true vertical sweep with a straight edge, matching the abstract's downward wipe. Not where the occluder must be rigid - the cloth flexes slightly. Not for a top-down camera.

**Answer risks.**
- T22 - the glazing behind will reflect the trays; specify the blind's camera-facing side matte and the glass angled or hazed
- T24 - green plugs plus a green tray is a hue collision; keep tracked trays off green
- T23 - the irrigation boom must not pass through the tray row during the sweep
- T32 - the blind must be wider than the whole tray row, not just the middle of it

### READ-29 - Ferry deck ramp

`ferry_deck_ramp_scooter_row` * `occlusion-reveal` * **camera:** from the side at eye level * *transport / outdoor*

**Activity.** Securing the car deck before sailing: the mezzanine ramp is lowered in front of the row of lashed scooters, blanking them off from the loading lane.

**Surface.** A non-slip steel car deck, painted grey-green and gritted, with yellow lane lines worn through in the wheel tracks and lashing eyes flush in the plating; it is matte, and the grit reads as a fine even tooth.

**Surround.** The car deck of a small ro-ro ferry: painted frames and stiffeners on the side shell, a lashing locker with its door open, the stern door hydraulics at the far end, deckhead pipe runs and caged lights.

**Lighting.** Caged deckhead lights, cool and even, plus a wedge of daylight from the stern door at the far end; the light is flat enough that the scooters keep their colour and the ramp's shadow is the only moving dark shape.

**Active object.** A hydraulically lowered mezzanine deck panel, a full-width steel leaf coming down across the lane, with a row of small scooters lashed upright behind it, each a different tank colour.

**Construction features.**
- a stiffened steel leaf with welded T-bar ribs on the visible face
- two hydraulic rams with chromed rods and clevis pins at the hinge line
- a bolted hinge knuckle at the deck head with grease nipples
- a rubber buffer strip along the leaf's leading edge
- lashing eyes let into the deck with the scooters' webbing straps through them

**Material response.** Painted steel, chalked flat by salt; the chromed ram rods are the only bright thing and they are kept at the hinge end; the scooters' tank panels are gloss and take a small hard highlight each.

**Use marks.**
- paint scuffed to primer only along the leaf's leading edge where it meets the deck
- rust staining below each lashing eye and nowhere else
- a polished strip on the ram rods where they retract

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a lashing locker with straps hanging | securing the vehicles | context band, left, outside the scooter row |
| a wheeled chock stack | deck kit | context band, foreground, below the row |
| stern door hydraulics | the ship's own gear | background, far end of the deck |
| a coiled fire hose in a reel box | deck safety equipment | context band, right, on the side shell |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red scooter tank |
| orange | an orange scooter |
| yellow | a yellow scooter, and the deck's own lane lines - keep one or the other |
| green | a green scooter |
| cyan | a turquoise scooter - scooter paint ranges genuinely include it |
| blue | a blue scooter |
| magenta | a magenta scooter |

**Text strategy.** Registration plates, deck signage and ship's notices are all text; plates are specified blank and the signage is out of frame.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** A full-width rigid leaf that travels down - the closest thing in this library to the abstract's rigid rectangular occluder. Not where the occluder must be smaller than the row or must exit the frame entirely; a ramp stops at deck level.

**Answer risks.**
- T22 - gloss tank panels mirror the deckhead lights; keep the lights broad and off-axis so no highlight reads as a second object
- T24 - the deck's yellow lane lines are a large yellow area; do not make a tracked scooter yellow
- T32 - the ramp must be wider than the union of the scooters, including their mirrors
- T26 - blank number plates, no ship's name, no deck notices

### READ-30 - Chiller night blind

`butchers_chiller_night_blind` * `occlusion-reveal`, `count-and-compare` * **camera:** from the side at eye level * *food / retail*

**Activity.** Closing the shop: the night blind is pulled down over the open chiller, across the trays of peppers left dressed for the morning.

**Surface.** A chilled stainless display deck, brushed and beaded with condensation at the back edge, with a shallow ice bed in the well; the brush grain runs the length of the case and the ice is chalk-matte, so the produce carries all the colour.

**Surround.** A small greengrocer-butcher: white metro tiles behind, a hanging rail with empty S-hooks, a set of scales at the counter end, a curtain of cold-store strip doors at the back, and a shuttered shop window at the far edge.

**Lighting.** Neutral white case lighting from the canopy above plus falling daylight from the street; the case light is specified white rather than the usual pink so the produce hues read true.

**Active object.** An insulated aluminium night blind coming down from the case canopy, and a row of shallow trays behind it, each holding peppers of one colour, arranged so no two peppers overlap.

**Construction features.**
- an aluminium-faced insulating blind with a foam core, showing a bonded seam at the bottom bar
- a spring roller in a canopy housing with an end cap and an adjuster slot
- side guide rails with a felt wiper
- moulded trays with a rolled lip and a ribbed drainage base
- a canopy light channel with an opal diffuser strip

**Material response.** Matte-faced aluminium blind that reflects nothing; brushed stainless that streaks rather than mirrors; peppers with a hard waxy gloss that must be softened by broad light.

**Use marks.**
- a bright wear strip on the blind's bottom bar handle where it is pulled each night
- water staining on the deck only along the ice bed's front edge
- a scuffed felt wiper in one guide rail

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a set of counter scales | weighing the produce | context band, right, outside the tray row |
| an empty hanging rail with S-hooks | the butchery side of the shop | background, above the case |
| a stack of empty trays | the morning's re-dress | context band, left end, off the row |
| strip-door curtain to the cold store | where the stock lives | background, far end |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | red peppers |
| orange | orange peppers |
| yellow | yellow peppers |
| green | green peppers |
| cyan | **gap** - not available in produce; a cyan tray could carry it but no vegetable will |
| blue | **gap** - not available in produce - the trays would have to carry it |
| magenta | a magenta radicchio or a purple pepper, honest but darker than the others |

**Text strategy.** Price tickets and origin cards are the text risk and are all removed; the case is dressed by colour only.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** Good vertical sweep, good countable set. Its colour range is the limit: produce covers red through green honestly and nothing else, so it is wrong for a family with a cyan or blue tracked element.

**Answer risks.**
- T22 - a wet stainless deck mirrors the produce and doubles the count; specify the deck dry and the ice matte
- T25 - the usual pink deli lighting would destroy every hue; neutral white is specified for that reason
- T24 - peppers must not overlap or the count is unrecoverable, and no second tray may repeat a colour
- T30 - a dark purple pepper can fall below the value floor; use it only as scenery

### READ-31 - Seafront puppet booth drop

`puppet_booth_drop_curtain` * `occlusion-reveal`, `count-and-compare` * **camera:** from the side at eye level * *play / outdoor*

**Activity.** Between shows at a seaside puppet booth: the painted drop comes down across the playboard where the puppets are stood up in order for the next act.

**Surface.** The booth's painted playboard, a softwood sill 120 mm deep, sign-written in flat enamel with a lined border; the paint is satin and chipped to bare wood at the front arris, and the puppets' feet sit into shallow worn hollows.

**Surround.** A promenade pitch: the striped canvas booth frame either side, a chalked pitch line on the paving, deckchairs in a row facing the booth, railings and the shingle beyond, gulls on a lamp standard.

**Lighting.** Bright seaside overcast from above with a soft bounce off the pale paving; every puppet gets the same light and the booth's interior stays dark, so the drop reads as a clean moving edge.

**Active object.** A painted canvas drop on a spring roller inside the proscenium, coming down across the playboard, with a row of glove puppets stood upright on the sill behind it, each in a different costume colour.

**Construction features.**
- a lined and sign-written canvas drop with a sewn bottom-bar pocket and a weighted batten
- a proscenium arch with a moulded architrave and a mitred corner joint
- a spring roller on iron brackets, visible in the arch head
- puppets with modelled papier-mache heads, separate moulded hands and a gathered neck seam
- a costume with a bound hem and a drawn-thread cuff on each puppet

**Material response.** Painted canvas that is entirely opaque and matte; enamel-painted timber with a satin sheen; puppet costumes are cotton and wholly diffuse, so they hold their dyed colours flatly.

**Use marks.**
- paint worn to bare timber along the playboard's front arris only, where puppets are dragged on
- a frayed batten pocket at the drop's bottom corner where it is grabbed
- salt bloom on the booth's seaward upright and nowhere else

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a row of deckchairs facing the booth | the audience for the next show | foreground, below the playboard, outside the puppet row |
| a wicker prop basket at the booth's foot | puppets not in this act | context band, left, on the paving |
| a chalked pitch line on the paving | the pitch the showman is licensed for | context band, ground, well below the sill |
| a swazzle tin on the sill's far end | the showman's own kit | context band, far right, outside the row |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red costume, the traditional one |
| orange | an orange costume |
| yellow | a yellow costume |
| green | a green costume |
| cyan | a turquoise costume - dyed cotton covers cyan |
| blue | a blue costume |
| magenta | a magenta costume |

**Text strategy.** Booth sign-writing is the text risk; the proscenium is specified with lining and ornament only, no words, and the drop carries a painted pattern rather than a legend.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** A soft occluder: the canvas ripples slightly as it falls, so it is wrong where the occluder must be rigid. Right where the abstract's occluder comes down and stops inside frame rather than exiting.

**Answer risks.**
- T22 - canvas must be specified opaque and unbacklit; a sunlit canvas goes translucent and the puppets show through
- T17 - the drop deforms as it travels; the brief must say the puppets never move or deform
- T24 - no two costumes in the same colour, and the booth stripes must not repeat a costume hue
- T29 - each puppet must be equally finished; a single fancier puppet names itself

### READ-32 - Canteen serving hatch

`school_canteen_hatch_shutter` * `occlusion-reveal`, `count-and-compare` * **camera:** from the side at eye level * *food / institutional*

**Activity.** Service is over and the hatch shutter comes down across the counter, where the fruit bowls are left out for the afternoon break.

**Surface.** A stainless serve-over counter with a rolled front edge, wiped to a dull streak; the brush grain runs along the counter, one broad soft highlight travels its length, and a faint water trail dries near the drain lip.

**Surround.** A school dining hall: stacked polypropylene chairs on tables behind, a folded table-tennis-sized wall table hinged up, high clerestory windows, a noticeboard frame with nothing pinned to it, a floor of speckled vinyl.

**Lighting.** Daylight from the clerestory plus a neutral strip inside the servery; the hall behind falls away half a stop darker, which frames the counter and keeps the bowls the brightest thing in frame.

**Active object.** A powder-coated roller shutter closing the hatch, and behind it a row of shallow moulded fruit bowls on the counter, each bowl a different colour, each with the same number of pieces in it.

**Construction features.**
- flat-profile shutter laths with a punched hand-slot in the bottom rail
- side guides with a nylon runner strip and countersunk fixings
- a barrel housing above the lintel with a removable inspection cover
- moulded bowls with a stacking rib and a rolled lip
- a counter drain lip with a removable grille at one end

**Material response.** Powder-coated steel, dead matte by specification (the coating is what makes the shutter safe to use as an occluder); satin polypropylene bowls; brushed stainless that streaks rather than mirrors.

**Use marks.**
- powder coat rubbed through to primer only at the hand-slot
- a dull grey scuff arc on the counter where trays slide across
- a stacking scar on one bowl's rib where it has been jammed into the stack

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a stack of trays on a trolley | the service just finished | context band, left end, outside the bowl row |
| a wall-mounted hand-gel dispenser | food-service kit | context band, right, above counter height |
| stacked chairs on tables in the hall | the hall being cleared | background, beyond the counter |
| an empty noticeboard frame | the hall's own fittings, deliberately blank | background wall |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red moulded bowl, or apples in it |
| orange | an orange bowl, or oranges |
| yellow | a yellow bowl, or bananas |
| green | a green bowl, or green apples |
| cyan | a turquoise bowl - catering plastics cover cyan |
| blue | a blue bowl, the standard catering colour |
| magenta | a magenta bowl |

**Text strategy.** Menu boards, allergen cards and notices are all text and are excluded; the noticeboard frame is deliberately empty.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** A rigid full-width vertical sweep with a hard edge. Not where the occluder must exit the bottom of frame - a hatch shutter lands on the counter.

**Answer risks.**
- T24 - bowl colour and fruit colour can collide; make one of the two neutral so each identity is single-hued
- T22 - a wet stainless counter mirrors the bowls; specify it dry
- T32 - the shutter spans the hatch, so the bowl row must fit inside the hatch width
- T29 - equal counts per bowl unless counting is the task; never one conspicuously fuller bowl

### READ-33 - Snooker table cover

`snooker_table_dust_cover_draw` * `occlusion-reveal`, `count-and-compare` * **camera:** from directly above * *sports / play*

> **Refines:** S02 (neighbourhood billiards room) - kept the room, replaced the bounce task with the covering-up sweep, which is the one thing that genuinely moves in a billiard hall

**Activity.** Closing the hall for the night: the dust cover is drawn across the table over the colours, which have been spotted ready for the morning.

**Surface.** Championship-green worsted billiard cloth, napped one way so a soft band runs across the bed; it is wholly diffuse with no highlight at all, and the spots are hand-marked as small dark discs.

**Surround.** A billiard hall: a low shaded light canopy just out of frame, a scoreboard with its beads on the far wall, a cue rack with a row of cues, bentwood chairs along the wall, and a pressed-tin ceiling.

**Lighting.** The canopy's own broad shaded lamps, neutral white and diffuse - a table light is designed to give an even bed with no hotspot, which is exactly what a top-down occlusion clip needs.

**Active object.** A fitted cotton-duck dust cover drawn across the bed, and beneath it the spotted colour balls standing in their marked positions, 52.5 mm phenolic spheres with nothing printed on them.

**Construction features.**
- a bound hem with a drawstring channel and a brass eyelet at each corner of the cover
- a sewn centre seam running the cover's length, visible as a low ridge
- the table's own pocket jaws and a rubber cushion nose at the frame edge
- cue-tip chalk spots hand-marked into the cloth
- a phenolic sphere with a polishing swirl and a single chalk kiss mark

**Material response.** Cotton duck, opaque and matte, with a slight drape ripple at the leading edge; worsted cloth that swallows light; phenolic balls with a soft gloss that needs the broad canopy light to avoid a hotspot.

**Use marks.**
- a bruised nap patch at the baulk end where the pack is always racked
- chalk dust caught in the cushion nose only
- a frayed drawstring eyelet at the cover's near-left corner

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a cue rack with cues | the hall's own equipment | background wall, outside the bed |
| a triangle rack hung on the frame end | racking up | context band, table end, off the cloth |
| a chalk cube on the cushion rail | play | context band, rail, not on the bed |
| a bead scoreboard on the far wall | scoring without digits | background, well outside the bed |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | the red ball |
| orange | **gap** - not in a snooker set; a training ball would be needed |
| yellow | the yellow ball |
| green | the green ball - but the cloth is green, so it must not be a tracked element here |
| cyan | **gap** - not available in a snooker set |
| blue | the blue ball |
| magenta | the pink ball |

**Text strategy.** Snooker balls are the rare sphere with nothing printed on them, which is why they are used here; the scoreboard is a bead scorer, not a numbered one.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** The cover is drawn horizontally, so this fits a lateral wipe, not a downward one. The green cloth owns green, so no tracked element may be green. Top-down only.

**Answer risks.**
- T24 - green ball on green cloth is a hue collision and the gate cannot separate them
- T22 - gloss spheres under a hard lamp throw white hotspots that eat the hue blob; broad canopy light is specified for that reason
- T17 - the cover is soft and ripples; the brief must state that no ball moves as it passes
- T26 - no numbered balls, no scoreboard digits, no house rules on the wall

### READ-34 - Bakery rack pass

`bakery_cooling_rack_trolley_pass` * `occlusion-reveal`, `count-and-compare` * **camera:** from the side at eye level * *food*

**Activity.** Wheeling a full rack through to the shop: the tall trolley crosses in front of the cooling shelf where the morning's tin loaves are lined up.

**Surface.** A slatted timber cooling shelf, beech, scrubbed pale with flour worked into the grain; the slats read as a regular run of soft-edged bars and the loaves sit across them, each in its own faint flour shadow.

**Surround.** A bakery back room: a deck oven with its doors closed at the far end, a dough divider, a stack of tins on the floor, a hose coil by a floor gully, a plastic strip-door to the shop at the right.

**Lighting.** Cool white ceiling fittings plus warmth spilling from the oven front; the shelf sits in the neutral part of the room so the loaf crusts and the tin colours stay true.

**Active object.** A stainless bakery rack trolley, 1.8 m tall and loaded with empty trays, crossing the frame in front of a shelf of tin loaves baked in differently enamelled tins.

**Construction features.**
- an angle-section frame with welded tray runners at every level
- four swivel castors with brake levers on the front pair
- a push handle bar welded across one end at chest height
- enamelled baking tins with a rolled rim and a stamped corner radius
- loaves with a docked top, a split spring along one edge and a visible tin line

**Material response.** Stainless that is brushed rather than polished, so the trolley reads as a solid opaque block, not a mirror; vitreous-enamelled tins with a hard gloss rim; crust that is matte and floury.

**Use marks.**
- flour caked in the trolley's bottom runner only
- enamel chipped to black at the tin rims where they are knocked out
- a polished band on the push bar at hand width

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a stack of empty tins on the floor | the next bake | context band, below the shelf |
| a dough scraper hooked on the shelf end | the bench work | context band, right, off the loaf row |
| a hose coil at the floor gully | the wash-down | context band, floor, left |
| a strip-door curtain to the shop | where the rack is going | background, right edge |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-enamelled tin |
| orange | an orange-enamelled tin |
| yellow | a yellow tin |
| green | a green tin |
| cyan | a turquoise enamelled tin - vitreous enamel covers cyan |
| blue | a blue tin, the classic bakeware colour |
| magenta | a magenta tin, a modern bakeware colour |

**Text strategy.** Bakery tins and trays often carry stamped names; these are specified plain, and no order tickets are pinned anywhere.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** The occluder travels horizontally and exits frame, which suits a lateral wipe; it is also the only occluder in this library that is a three-dimensional object rather than a sheet, so it briefly shows its own depth. Not for a vertical sweep.

**Answer risks.**
- T22 - a polished trolley would mirror the loaves; brushed stainless is specified to prevent it
- T24 - no two tins of the same enamel colour in the row
- T21 - the trolley moves, the camera must not; state a locked-off camera
- T32 - the trolley must be taller and wider than the union of the loaf row

### READ-35 - Site hoist platform

`construction_hoist_platform_rise` * `occlusion-reveal` * **camera:** from the side at eye level * *outdoor / construction*

> **Refines:** S10 (renovation materials staging) - kept the site, replaced the stacking task with the hoist, which supplies a genuine vertically travelling occluder

**Activity.** Moving materials up the scaffold: the hoist cage rises past the boarded lift where the drums of coloured masonry paint are stood ready.

**Surface.** A scaffold lift boarded in softwood, the boards banded with steel end plates and spattered with dried render; the boards are grey and matte, the spatter reads as hard pale flecks, and a fine gap of daylight shows between them.

**Surround.** A scaffolded terrace elevation: standards, ledgers and braces in a regular frame, debris netting on the outside face, a brick wall being repointed behind, a skip and a mixer in the street below, a grey sky.

**Lighting.** Flat overcast from above with a little bounce off the pale render; the netting diffuses everything further, so nothing on the lift has a hard shadow and the cage's own edge is the only moving darkness.

**Active object.** A goods hoist platform - a steel mesh-sided cage with a solid sheeted back panel - rising in its mast past a row of 10-litre masonry-paint drums standing on the lift boards, each drum a different colour.

**Construction features.**
- a mast with a rack strip and a trailing guide roller assembly
- a sheeted back panel riveted to the cage frame, solid rather than mesh, facing the boards
- a hinged drop gate with a latch bar and a toe board
- moulded drums with a stacking ring, a ribbed body and a moulded lever-lid
- a wire handle with a rolled grip on every drum

**Material response.** Painted steel cage, chalked flat; sheet back panel matte by specification; polypropylene drums with a satin tooth; lids gloss-tinted to match their contents.

**Use marks.**
- paint worn to bare metal along the cage's drop-gate latch only
- render spatter on the boards heaviest at the wall side, not under the drums
- a dented drum rim on the one nearest the gate, from being knocked in transit

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a mortar tub and a bucket on the next lift | the repointing in progress | context band, above, outside the drum row |
| a coil of rope on a ledger | hauling small kit | context band, left, off the boards |
| a skip in the street below | the site's waste | background, ground level |
| debris netting on the outside face | the site's own guarding | background, behind the lift |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-lidded drum |
| orange | an orange-lidded drum |
| yellow | a yellow drum |
| green | a green drum |
| cyan | a turquoise drum - trade paint tinting covers cyan |
| blue | a blue drum |
| magenta | a magenta drum |

**Text strategy.** Paint drums are covered in labels; these are specified as plain drums with tinted lids, and no site signage is in frame.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** The only occluder here that travels upward. Use it where the abstract's occluder rises or where the sweep direction can be mirrored. The cage's mesh sides are see-through, so the brief must specify the sheeted face toward camera.

**Answer risks.**
- T22 - a mesh side is not an occluder; the solid sheeted panel must face the drums, and the netting must not read as a screen over the row
- T24 - one lid colour per drum, and the mortar tub must not repeat one
- T32 - the cage must be taller than the drums, not just as tall
- T23 - scaffold ledgers must not cross the drum row during the pass

### READ-36 - Museum store rolling panel

`museum_store_rolling_panel_pass` * `occlusion-reveal`, `count-and-compare` * **camera:** from the side at eye level * *museum*

> **Refines:** S18 (museum storage aisle) - kept the opacity discipline and the no-reflection rule, and gave the occluder an actual mechanism (a racking panel on its track) plus a stated activity

**Activity.** An audit in the paintings store: a racking panel is wound out along its floor track, passing across the shelf of pigment jars set out for the conservator.

**Surface.** A sealed archive floor in pale grey epoxy with a matte topcoat and an inlaid brass track; it takes light as an even low sheen, and the track reads as two thin bright lines running out of frame.

**Surround.** A collections store: mesh racking panels standing in their bays, an environmental monitor on the wall, a stack of acid-free boxes on a low trolley, a closed roller door and a fire-suppression pipe run overhead.

**Lighting.** Low-UV neutral store lighting, even and soft, with no daylight at all; conservation lighting is deliberately flat, which suits an occlusion task because nothing casts a second shadow.

**Active object.** A full-height sliding racking panel faced on one side with solid painted board, running out on its floor track, passing in front of a shelf of ground-pigment jars, one saturated pigment per jar.

**Construction features.**
- a welded panel frame with a solid sheeted face and a mesh reverse
- a bottom carriage with two grooved wheels running the brass track
- a top guide roller in a channel fixed to the racking head
- a hand wheel and chain drive at the panel end
- glass jars with a ground-glass stopper, a moulded base ring and a shoulder step

**Material response.** Painted board, dead matte, specified so it cannot reflect; epoxy floor with a low sheen; the jars are clear glass and the tracked identity is the pigment inside, which is chalk-matte powder and holds its hue beautifully.

**Use marks.**
- a bright polished strip on each brass track rail where the wheels run
- a pigment dust ring on the shelf under one jar only
- a worn grip on the hand wheel's rim at one spoke

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a low trolley of acid-free boxes | the audit in progress | context band, left, below the shelf |
| an environmental monitor on the wall | store conditions | background, above the shelf |
| a pair of nitrile gloves laid on the trolley | handling the collection | context band, trolley top |
| a soft brush in a jar of its own | the conservator's kit | context band, far right, outside the jar row |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | vermilion or red ochre pigment |
| orange | realgar-orange or orange ochre pigment |
| yellow | lead-tin yellow or yellow ochre |
| green | verdigris or green earth |
| cyan | Egyptian blue or turquoise-toned copper pigment - a genuinely cyan powder |
| blue | ultramarine, the reference blue |
| magenta | a madder-lake pigment, honestly magenta |

**Text strategy.** Pigment jars are always labelled; these are specified unlabelled, and the store's own accession labels are out of frame.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** A rigid full-height lateral sweep, the closest match in this library to a rigid rectangular occluder crossing a row. Not for a vertical drop. Pigment powder is matte and reads well, but the jars are small - keep the camera close.

**Answer risks.**
- T22 - the panel's mesh reverse must never face camera; specify the sheeted face, and keep the floor matte so it does not reflect the jars
- T24 - one pigment per hue, no repeats, and no coloured box lids on the trolley
- T30 - a pale pigment can fall below the saturation floor; specify full-strength pigments for tracked jars
- T32 - the panel must be taller than the shelf, not just taller than the jars

### READ-37 - Flower-market bucket row

`flower_market_bucket_row_count` * `count-and-compare`, `state-change-sequence` * **camera:** from a low three-quarter angle * *outdoor / retail*

**Activity.** The end of the wholesale morning: unsold buckets stand in a line on the auction floor and the ones being taken away are wheeled off, leaving the rest as they stood.

**Surface.** A wet concrete auction floor, washed down and still running to a channel drain; it is dark and matte where wet, paler where drying, and stem trimmings have collected along the channel edge rather than under the buckets.

**Surround.** A wholesale flower market under a steel-framed roof: trolley lanes marked out in paint, a run of roller doors half open to the loading yard, empty Danish trolleys stacked at the back, a clock bracket high on a pillar.

**Lighting.** Cold early daylight through the roller doors plus neutral high-bay fittings; flower markets are deliberately lit white so colour is judged honestly, which is exactly the condition the hue gate wants.

**Active object.** Black moulded flower buckets standing in a row, each holding a single variety in one saturated colour, stems cut to the same length so each bucket reads as one solid block of colour.

**Construction features.**
- a moulded bucket with a tapered body, a stacking rib and two moulded handles
- a rolled rim with a pouring lip
- a ribbed base with drainage nibs that lift it off the wet floor
- stems bunched and tied with a rubber band below the rim
- cut stem ends showing clean secateur faces at the water line

**Material response.** Matte black polypropylene, deliberately neutral so the flowers carry every hue; petals are wholly diffuse and hold saturated colour better than almost any manufactured surface.

**Use marks.**
- a green water tide-mark on the inside of each bucket's rim
- a scuffed stacking rib on the buckets nearest the trolley lane
- petal fall collected in the floor channel, not under the buckets

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a stack of empty Danish trolleys | moving the buckets out | background, behind the row |
| a coil of hose at the wash-down point | the floor wash | context band, left, off the row |
| a bin of stem trimmings | conditioning the stems | context band, right, outside the row |
| painted trolley lanes on the floor | the market's own traffic system | background, floor, not crossing the row |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | red tulips or roses |
| orange | orange gerberas |
| yellow | yellow chrysanthemums |
| green | green chrysanthemums or bells of Ireland |
| cyan | **gap** - not honest in cut flowers; a dyed bunch would be a visible fake - use a turquoise bucket instead and say so |
| blue | delphinium or dyed-blue statice, the market's real blue |
| magenta | magenta gerberas, the most saturated flower colour of all |

**Text strategy.** Grower sleeves and price cards are the text risk; the bunches are specified unsleeved, which also makes their colour read cleanly.

**Answer-mark carrier.** A red ribbon tied round the chosen bucket's handle.

**Fit conditions.** Excellent for counting and comparing saturated groups, and buckets being wheeled away gives removal a physical cover story. Cyan is the weak point. Not for a top-down camera - the blooms read from the side.

**Answer risks.**
- T22 - a wet floor mirrors the buckets and doubles the count; specify it damp-matte, no standing water
- T24 - two buckets of the same variety and colour break both the count and the binding
- T19 - flowers do not vanish; removal must be staged as a bucket leaving frame on a trolley, not as a fade
- T25 - keep the high-bay fittings neutral; a warm fitting would shift every petal hue

### READ-38 - Boathouse kayak rack

`boathouse_kayak_rack_count` * `count-and-compare`, `state-change-sequence` * **camera:** from the side at eye level * *sports / outdoor*

**Activity.** Before a session at a lake centre: the boats are racked by colour and the ones going out are lifted off and carried down the slip, leaving the rack as it was otherwise.

**Surface.** A timber launch slip, tarred sleepers with a cross-batten every metre and weed at the waterline; the timber is dark and grainy, the battens throw regular hard shadows, and the slip is dry above the tide mark where the rack stands.

**Surround.** A lakeside boathouse: a corrugated gable with its doors open behind the rack, a pontoon and a mooring buoy out on the water, a paddle rack on the wall, reeds and a wooded far shore.

**Lighting.** Bright high cloud with the sun a soft disc, light coming from behind camera; every hull gets the same light along its length, so the colours read as flat blocks rather than as glossy streaks.

**Active object.** Rotomoulded sit-on-top kayaks, 2.8 m long, racked on their sides in a timber A-frame, one boat per bay, each hull a different colour.

**Construction features.**
- a rotomoulded hull with a moulded keel strip and a hard chine line
- recessed carry handles with a moulded webbing lug at bow and stern
- a moulded seat well with drainage scuppers through the hull
- a deck bungee with moulded eyelets running to the tank well
- a timber A-frame rack with bolted cross-arms and carpeted bearing pads

**Material response.** Rotomoulded polyethylene with a satin, slightly powdery finish that holds colour without hotspotting - the single best large saturated object in this library; carpeted pads are matte; tarred timber absorbs light.

**Use marks.**
- keel-strip abrasion only along the hull's centreline where it grounds on the slip
- UV chalking on the topsides of the boats racked on the sunny end
- a compressed carpet pad on the rack arm that takes the heaviest hull

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a paddle rack on the boathouse wall | the kit that goes with the boats | context band, behind the rack, above hull height |
| a stack of buoyancy aids on a bench | the session about to start | context band, left, outside the rack |
| a trolley with pneumatic wheels | moving boats down the slip | context band, foreground right |
| a mooring buoy on the water | the lake's own furniture | background, on the water |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red hull |
| orange | an orange hull, the commonest safety colour |
| yellow | a yellow hull |
| green | a green hull |
| cyan | a turquoise hull - rotomoulded pigment covers cyan well |
| blue | a blue hull |
| magenta | a magenta hull, a real range colour |

**Text strategy.** Hull registration numbers and centre names are the text risk; the boats are specified unmarked.

**Answer-mark carrier.** A red webbing strap buckled across the chosen bay.

**Fit conditions.** Large, well separated, strongly saturated objects - the easiest counting set here. Removal is physical (a boat carried out of frame). Not for a top-down camera, and not where the objects must be small or dense.

**Answer risks.**
- T22 - the lake behind will reflect; keep the water ruffled and far enough back that it carries no recognisable reflection
- T24 - two hulls of the same colour destroy the identity binding; one colour per bay
- T32 - a 2.8 m kayak sets the scale anchor; every prop must be sized against it
- T29 - the boats going out must not be the only clean or the only fully rigged ones

### READ-39 - Quayside container stack

`quayside_container_stack_count` * `count-and-compare`, `chart-reading` * **camera:** from the side at eye level * *transport / industrial / outdoor*

**Activity.** A tally at a small feeder terminal: the boxes are stacked by consignee colour along the quay and one stack is being worked, so the rest stand untouched.

**Surface.** Quayside asphalt, patched and rutted, with painted stack-lane lines worn to ghosts and a fringe of grass at the bollard bases; the asphalt is matte and slightly oily, reading as a dark even field under the boxes.

**Surround.** A small port: a gantry crane leg and a straddle carrier at the far end, bollards and a fender line at the quay edge, a coaster alongside with its hatch covers open, a wire fence and warehouses behind.

**Lighting.** Bright overcast with a high soft source; large painted panels read as flat colour under this light instead of streaking, which is what makes a container stack countable at a distance.

**Active object.** Twenty-foot shipping containers stacked two and three high in separate columns, each column a single livery colour, corrugated sides square to camera.

**Construction features.**
- corrugated side panels with a fixed pitch and pressed end returns
- corner castings with oval apertures at every stack joint
- a cargo-door end with two locking bars, cam keepers and hinge lugs
- a forklift pocket pressed into the base rail on the long side
- twistlock plates visible in the gap between stacked boxes

**Material response.** Corten steel in a hard-wearing enamel that has chalked to a matte finish; the corrugation gives each panel a regular self-shadow that separates one box from the next.

**Use marks.**
- rust blooming at the corner castings and the door hinge lugs only
- a scraped band along one base rail where a forklift has run in
- salt staining low on the seaward face of the outermost stack

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a straddle carrier at the far end | the box being worked | background, beyond the stack line |
| quay bollards with a mooring line | the coaster alongside | context band, foreground, below the stacks |
| a stack of timber dunnage | securing the cargo | context band, right, off the stack line |
| a wire fence with a closed gate | the terminal boundary | background, behind the stacks |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red livery box |
| orange | an orange livery box |
| yellow | a yellow livery box |
| green | a green livery box |
| cyan | a turquoise livery - real container liveries do include it |
| blue | a blue livery, the commonest of all |
| magenta | a magenta livery, rare but genuine |

**Text strategy.** Containers are covered in owner codes and placards; these are specified as plain repainted boxes with no markings, which is also what makes each colour a clean identity.

**Answer-mark carrier.** A red lashing strap run round the chosen stack.

**Fit conditions.** Both a count and a stack-height comparison, at a scale nothing else in this library reaches. Not for a top-down camera, and not where objects must be handled or removed quickly - a box move needs machinery in frame.

**Answer risks.**
- T26 - no owner codes, no placards, no port signage
- T20 - a receding stack line foreshortens badly at this scale; shoot broadside
- T24 - one livery colour per column, and the straddle carrier must not repeat one
- T32 - a 6 m box is the scale anchor; no prop may contradict it

### READ-40 - Cinema foyer sweet bins

`cinema_foyer_pick_mix_bins` * `count-and-compare`, `state-change-sequence` * **camera:** from the side at eye level * *food / retail*

**Activity.** Restocking the pick-and-mix before the evening programme: the bins are topped up one colour at a time and the empties go back to the store room.

**Surface.** A stepped acrylic bin shelf on a terrazzo foyer floor, the shelf edges polished and the terrazzo reflecting the ceiling as a soft vertical smear; the shelf's own surface is kept matte-backed so only the sweets carry colour.

**Surround.** A cinema foyer before doors: a ticket desk with its shutter up and nobody at it, a rope-and-post queue line, a carpeted stair to the circle, a popcorn warmer glowing at the end of the counter, poster frames turned blank.

**Lighting.** Neutral foyer downlighting plus a cove wash on the far wall; the bins are lit from above so the sweets inside read as a solid colour mass rather than as a field of highlights.

**Active object.** Gravity dispense bins in a stepped bank, each filled with one colour of panned sweet - gumballs, jelly beans or foiled beans - with a moulded flap chute at the bottom of each.

**Construction features.**
- a moulded acrylic bin with a chamfered front face and a hinged fill lid
- a spring flap chute at the bin foot with a moulded lever tab
- a stepped shelf bank with a rolled front lip at each level
- a scoop hook moulded into the bin's side wall
- a sealed gasket line where the bin seats onto the shelf

**Material response.** Clear acrylic with a soft broad highlight; the tracked identity is the sweet mass inside, which is panned and semi-gloss and keeps its colour as a body rather than a surface.

**Use marks.**
- a sugar bloom on the inside of each chute flap only
- a scratched patch on the bin front where the scoop is dragged across
- a worn lever tab on the busiest bin

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a rope-and-post queue line | the evening's crowd control | context band, foreground, below the bins |
| a stack of paper bags in a holder | service | context band, right, off the bin bank |
| a popcorn warmer at the counter end | the rest of the concession | background, beyond the bins |
| a wheeled restock crate | the restocking job | context band, floor left |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | red panned beans |
| orange | orange gumballs |
| yellow | yellow jelly beans |
| green | green jelly beans |
| cyan | turquoise panned sweets - confectionery colour covers cyan easily |
| blue | blue gumballs |
| magenta | magenta jelly beans |

**Text strategy.** Price tickets, allergen cards and poster frames are all text; the frames are specified blank and the bins unlabelled.

**Answer-mark carrier.** A red flag tag clipped to the chosen bin's lever tab.

**Fit conditions.** The full seven-hue gamut in one setting, which is rare - use it when a family needs cyan and magenta together. Not for counting individual items (the sweets are far too small); it counts bins, not sweets.

**Answer risks.**
- T22 - acrylic bins and terrazzo both reflect; keep the light broad and the bins' backs matte
- T32 - an individual sweet is far below the legibility bar; the tracked unit must be the bin
- T24 - two bins of near-identical colour break the binding; separate the hues by more than a shade
- T26 - no price tickets, no poster art, no branded bags

### READ-41 - Back-garden peg line

`back_garden_washing_line_pegs` * `count-and-compare`, `state-change-sequence` * **camera:** from the side at eye level * *domestic / outdoor*

**Activity.** Bringing the washing in: the pegs are left clipped along the line in the order they came off, and the line is worked from one end.

**Surface.** A twisted polypropylene washing line strung between a wall hook and a post, sagging slightly, with a fine fuzz of weathered fibre along it; it reads as a thin bright catenary and nothing reflects off it.

**Surround.** A small back garden: a brick wall with a climbing rose along it, a mown strip of lawn, a water butt at the downpipe, a shed with its door ajar at the fence line, and neighbouring rooftops beyond.

**Lighting.** Bright breezy overcast; a washing line's own weather. The light is shadowless, so each peg reads as a solid coloured shape against the wall behind and nothing casts a second blob onto the brick.

**Active object.** Moulded plastic clothes pegs clipped along the line at intervals, each a different colour, all the same pattern, jaws upward.

**Construction features.**
- two moulded legs with a coiled steel spring seated in a moulded boss
- a ribbed grip pad on each thumb face
- serrated jaw teeth that grip the line
- a moulded hanging hook formed in one leg's back
- a mould parting line running down the leg's outer face

**Material response.** Moulded polypropylene with a satin tooth that scatters light; UV-chalked on the older pegs so they read a half-step paler; the steel spring is the only bright element and it is small.

**Use marks.**
- UV chalking heaviest on the pegs left out longest, on their sun-facing leg only
- a green algal line along the underside of the washing line, not the top
- a splayed jaw on one peg that has been over-opened

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a peg bag hanging on the line | where the pegs live | context band, far end of the line, outside the peg row |
| a wicker laundry basket on the lawn | the washing coming in | context band, ground, below the line |
| a water butt at the downpipe | the garden's own plumbing | context band, left, against the wall |
| a prop pole leaning on the shed | holding the line up when loaded | context band, right, off the line |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red peg |
| orange | an orange peg |
| yellow | a yellow peg |
| green | a green peg |
| cyan | a turquoise peg - household plastics cover cyan |
| blue | a blue peg |
| magenta | a magenta peg |

**Text strategy.** Nothing here carries writing at all, which is why it is a good host for a family that must lose a numeral.

**Answer-mark carrier.** A short length of red garden twine tied to the line beside the chosen peg.

**Fit conditions.** A true one-dimensional row with free spacing - the natural home for a wide-strip row edit (insert, delete, shift along). Pegs are small: the camera must be close or they fall under the legibility bar. Not for a top-down camera.

**Answer risks.**
- T32 - a 70 mm peg is below the legibility bar at a wide framing; keep the row tight in frame
- T24 - the peg bag and the basket must not repeat a peg colour
- T17 - the line sags and moves in wind; the brief must state a still line, or every peg position drifts
- T29 - even spacing unless the family's answer is about spacing

### READ-42 - Recycling hand-sort belt

`recycling_hand_sort_belt_count` * `count-and-compare`, `state-change-sequence` * **camera:** from directly above * *industrial*

**Activity.** A sorting shift at a materials recovery facility: mixed bottles ride the belt past the chute mouths and the wrong-coloured ones are dropped away, leaving the run the line is set for.

**Surface.** A black rubber conveyor belt, 900 mm wide, running over its slider bed with a fine fabric weave showing through the worn cover; it is wholly matte, with a dusty bloom in the centre track and cleaner edges.

**Surround.** A picking line inside a recovery hall: chute mouths opening down either side of the belt, a dust-extraction hood overhead, mesh guarding along the walkway, baled material stacked at the hall end, high-level daylight panels.

**Lighting.** Cool high-bay light plus daylight panels, deliberately bright and neutral because colour sorting is the whole job; no lamp is coloured and nothing throws a hard shadow onto the belt.

**Active object.** Moulded plastic bottles lying separated on the belt, each a saturated colour, all the same 500 ml form, spaced so no two touch.

**Construction features.**
- a moulded bottle with a shoulder step and five vertical grip flutes
- a threaded neck finish with a tamper-evident ring left on
- a petaloid base with five feet, reading as a five-lobed shadow
- a moulded screw cap with a knurled skirt
- an injection gate dot at the base centre

**Material response.** Pigmented PET with a hard gloss that must be tamed by broad overhead light; the belt is dead matte, so the bottles are the only saturated, only shiny things in frame.

**Use marks.**
- a crushed shoulder on one bottle only, from the bale breaker
- belt dust caught along the bottles' downstream edge, not all round them
- a scuffed cap knurl on the bottles that have been through the trommel

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| chute mouths either side of the belt | where sorted material goes | context band, belt edges, outside the bottle line |
| a dust-extraction hood | the hall's own plant | background, overhead, out of the top-down frame |
| a stack of finished bales | the output of the line | background, hall end |
| a bin of rejected film on the walkway | the other reject stream | context band, beside the belt |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-pigmented bottle |
| orange | an orange bottle |
| yellow | a yellow bottle |
| green | a green bottle, the commonest coloured PET |
| cyan | a turquoise bottle - PET masterbatch covers cyan |
| blue | a blue bottle |
| magenta | a magenta bottle |

**Text strategy.** Bottles are covered in labels; these are specified unlabelled blown bottles, which is genuine for a recovery line where labels have been washed off.

**Answer-mark carrier.** A red silicone band round the chosen bottle's neck.

**Fit conditions.** The one setting here where objects legitimately leave frame one at a time with a physical cause - use it for removal and count-constraint families. Top-down is essential; from the side the bottles overlap and the count fails.

**Answer risks.**
- T22 - gloss PET under a hard lamp throws a white hotspot through the middle of the hue blob; broad overhead light is specified for that reason
- T24 - no two bottles of the same colour if the count is the answer
- T21 - the belt moves; the camera must be locked off or every position-based answer drifts
- T29 - the rejected bottles must not be the only damaged ones

### READ-43 - Yarn shop pigeonholes

`yarn_shop_pigeonhole_skeins` * `count-and-compare`, `chart-reading` * **camera:** from the side at eye level * *retail / craft*

**Activity.** Stocktaking a wool shop: the skeins are put back by shade into the pigeonholes and the short columns are the ones to reorder.

**Surface.** A pigeonhole shelving unit in painted softwood, each cell 250 mm square with a chamfered front edge; the paint is chalk-matte and the cell mouths throw a soft internal shadow that separates each column from the next.

**Surround.** A small yarn shop: a counter with a wound-ball winder clamped to it at the frame edge, a basket of needles, a rail of knitted samples hanging on the end wall, a bay window with net behind, a rug on the floorboards.

**Lighting.** Window daylight from the left plus a warm shop fitting deliberately switched off; the skeins are lit cool and evenly so their dyed colours read true, which is the whole point of a yarn shop's lighting.

**Active object.** Hanked skeins of yarn laid in the pigeonholes, one dye lot per cell, each skein twisted into the standard hank with its ends tucked through.

**Construction features.**
- a twisted hank with the skein's own end drawn through the loop
- a visible ply twist that catches the light differently along and across the hank
- a paper band tucked under the twist, left blank
- the hank's fold where the skein was wound, reading as a double thickness
- a chamfered cell front and a rebated shelf back in the unit

**Material response.** Spun wool, wholly diffuse with a fibrous halo that softens every edge; it holds saturated dye better than almost any surface and never hotspots, which makes it unusually safe for the hue gate.

**Use marks.**
- a flattened hank at the bottom of the tallest column where it carries the weight
- paint worn to bare wood on two cell mouths at hand height only
- a fibre fuzz caught on one chamfered edge

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a ball winder clamped to the counter | winding skeins for customers | context band, frame edge, outside the shelving |
| a basket of needles and hooks | the shop's other stock | context band, below the pigeonholes |
| a rail of knitted samples | showing what the yarn does | background, end wall |
| a stool by the counter | customers try the yarn sitting down | context band, foreground right |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-dyed hank |
| orange | an orange hank |
| yellow | a yellow hank |
| green | a green hank |
| cyan | a turquoise hank - acid dyes cover cyan properly |
| blue | a blue hank |
| magenta | a magenta hank |

**Text strategy.** Ball bands are printed; these are specified as blank paper bands, so shade is the only identity.

**Answer-mark carrier.** A loop of red cotton tied round the chosen column's front skein.

**Fit conditions.** A grid of cells with countable contents - good for both counting and column-height comparison. Wool is soft, so it is wrong where a hard geometric silhouette is the predicate. Not for a top-down camera.

**Answer risks.**
- T16 - a soft hank has no crisp outline; never use this where the answer is a shape predicate
- T24 - two cells of near-identical shade break the binding; separate the hues clearly
- T25 - keep the warm shop fitting off, as specified, or every dye reads warmer
- T29 - the short column must not also be the only untidy one

### READ-44 - School-gate cycle stand

`school_gate_cycle_stand_count` * `count-and-compare`, `state-change-sequence` * **camera:** from the side at eye level * *transport / outdoor*

**Activity.** The end of the school day: bikes are parked in the stands by frame colour and one by one they are wheeled out through the gate.

**Surface.** A tarmac apron with a painted cycle-bay hatching worn thin, and galvanised Sheffield stands set into it; the tarmac is matte and grey, the paint ghosts are soft-edged, and the stands are spangled rather than shiny.

**Surround.** A school boundary: railings and an open pedestrian gate, a hedge and a playing field beyond, a bin and a bench by the path, a single-storey block with high windows behind.

**Lighting.** Bright overcast, shadowless; frames read as clean coloured tubes with no glare and the tarmac gives no bounce colour, so every frame's hue is honest.

**Active object.** Upright bicycles leaned into the stands, one frame colour each, all the same class of bike so the colour is the only difference.

**Construction features.**
- a welded diamond frame with visible brazed lugs at the head and seat tubes
- a chainset with a guard ring and a visible chain run
- cable runs clipped along the top tube with moulded ferrules
- a sprung saddle on a clamped post with a quick-release lever
- a mudguard with a stay pair bolted at the dropout

**Material response.** Powder-coated steel tubing with a satin finish that carries one soft highlight down each tube; black tyres and saddles keep the neutral mass in the scene so the frames carry all the colour.

**Use marks.**
- paint worn to primer only where the lock is habitually looped round the down tube
- a polished patch on each saddle nose
- mud spray fanned up the down tube's back face only

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a bin by the path | the school's own street furniture | context band, right, outside the stand run |
| a bench under the hedge | waiting at the gate | context band, left |
| a pair of helmets hooked on a stand end | riders coming back for them | context band, end of the run, off the bike line |
| an open pedestrian gate | the way the bikes leave | background, beyond the stands |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red frame |
| orange | an orange frame |
| yellow | a yellow frame |
| green | a green frame |
| cyan | a turquoise frame - powder coat covers cyan well |
| blue | a blue frame |
| magenta | a magenta frame |

**Text strategy.** Frame decals and school signage are the text risk; the frames are specified undecalled and the signage is out of frame.

**Answer-mark carrier.** A red strap looped round the chosen frame's top tube.

**Fit conditions.** A row of large, well-separated, single-hue objects that can leave frame with a physical cause. The bikes are visually busy, so it is wrong where a clean silhouette matters. Not for a top-down camera.

**Answer risks.**
- T24 - no two frames the same colour, and the helmets must not repeat one
- T30 - black tyres and saddles are untrackable; the tracked identity must be the frame tubing
- T16 - a bicycle's outline is not a clean shape; never use this for a shape predicate
- T29 - the bikes that leave must not be the only clean or the only unlocked ones

### READ-45 - Nursery bead tray

`nursery_bead_threading_tray` * `count-and-compare`, `state-change-sequence` * **camera:** from directly above * *play / education*

**Activity.** A threading activity set out on the carpet: the beads are grouped by colour on the tray and the finished groups are tipped into the bowl as each string is completed.

**Surface.** A carpet square in undyed wool loop pile, bound at the edges, laid on a wooden floor; the loop pile reads as a fine even nap that absorbs light, giving the beads a soft contact shadow and no reflection at all.

**Surround.** A nursery room corner: a low shelf unit with open trays, a basket of cloth books, a painted radiator cover with a cushion on it, a window with a blind half down, and the edge of a play mat beyond.

**Lighting.** Soft window daylight from one side with a white ceiling bounce; even and gentle, it keeps every bead lit the same so a count is never spoiled by one group sitting in shade.

**Active object.** Turned beech threading beads, 25 mm across, lacquered in single colours and grouped in small clusters on the carpet square, each bead drilled through and none overlapping.

**Construction features.**
- a turned sphere with a flatted pole where it sat in the lathe jig
- a drilled through-hole with a slightly chamfered mouth
- a lacquer build that pools very slightly at the hole mouth
- visible end grain reading darker at the two poles
- a waxed cotton lace with a stiffened aglet lying beside the groups

**Material response.** Beech under a coloured lacquer with a satin sheen - saturated but not glossy, which is exactly the finish the hue gate wants; the wool carpet is total diffuse.

**Use marks.**
- lacquer worn thin at the hole mouths where the lace passes, not over the whole bead
- a bitten tooth mark on one bead, the honest nursery wear
- a dulled patch on the beads at the bottom of the storage tray

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a wooden bowl for finished strings | where completed work goes | context band, corner of the carpet square, outside the bead groups |
| a basket of cloth books | the next activity | context band, beyond the square |
| a low shelf of open trays | where the activity is stored | background, behind the square |
| a spare lace coiled on the carpet | a second child's turn | context band, edge of the square, clear of the beads |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-lacquered bead group |
| orange | an orange group |
| yellow | a yellow group |
| green | a green group |
| cyan | a turquoise group - toy lacquer covers cyan |
| blue | a blue group |
| magenta | a magenta group |

**Text strategy.** Nothing in the scene carries writing; the books are cloth and face down.

**Answer-mark carrier.** A loop of red waxed lace laid around the chosen group.

**Fit conditions.** A clean top-down counting set on a neutral ground, with every hue available. Beads are 25 mm, so the framing must be tight. Not for anything needing motion with a physical cause - a bead cannot move itself.

**Answer risks.**
- T32 - at a wide framing a 25 mm bead is below the legibility bar; frame tight
- T24 - the spare lace must not be a tracked colour
- T22 - beads must not touch or overlap or the count is unrecoverable
- T19 - beads cannot vanish; removal has to be staged as a group leaving frame, not a fade

### READ-46 - Orchard grading rollers

`orchard_grading_roller_bed` * `count-and-compare`, `state-change-sequence` * **camera:** from directly above * *food / agriculture*

> **Refines:** S03 (orchard packing line) - kept the packing line, replaced the falling-and-collection task with grading, which is where counting and comparison actually happen

**Activity.** Grading the morning's picking: fruit rides the roller bed past the drop gates and the grades that are not wanted this hour fall away into their bins.

**Surface.** A roller bed of rubber-sleeved rollers on 60 mm centres, turning slowly; each sleeve is matte black with a fine moulded diamond, and the gaps between rollers read as regular dark bars that the fruit bridges.

**Surround.** A packhouse: drop-gate chutes down both sides with bins under them, a stack of ventilated crates at the end, an open shutter onto the orchard with trees visible beyond, a hose coil and a floor gully.

**Lighting.** Bright neutral packhouse lighting plus daylight through the open shutter; grading light is specified white because fruit colour is the grade, which is the same requirement the hue gate has.

**Active object.** Whole fruit riding the rollers in a single line, each piece a different variety colour, spaced so no two touch, stalks up.

**Construction features.**
- a calyx basin with dried sepals still attached
- a stalk in its stem cavity, cut clean at the picking break
- lenticel speckle scattered across the shoulder
- a russet patch at the stem end on some varieties
- a bloom that shows as a faint matte haze over the gloss

**Material response.** Fruit skin with a waxy semi-gloss softened by the natural bloom; the rubber rollers are dead matte; nothing in frame is metallic or reflective at fruit level.

**Use marks.**
- a bruise shadow on one fruit's shoulder only, where it has rolled against a gate
- bloom rubbed off in a band where each fruit has sat on a roller
- dust in the calyx basins, not over the whole skin

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| drop-gate chutes with bins under them | where each grade goes | context band, bed edges, outside the fruit line |
| a stack of ventilated crates | packing the accepted grade | background, bed end |
| a hose coil by the gully | the wash-down | context band, floor, outside the bed |
| the open shutter onto the orchard | where the fruit came from | background |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-skinned apple variety |
| orange | an orange, or an apricot |
| yellow | a yellow apple or a quince |
| green | a green apple |
| cyan | **gap** - not available in fruit at all - use a coloured crate as scenery and never as a tracked element |
| blue | **gap** - not available in whole fruit of this size; a plum reads as dark magenta, not blue |
| magenta | a plum or a red-fleshed pear, honestly magenta |

**Text strategy.** Grade labels and crate stencils are the text risk; both are excluded and the grade is carried by colour and size alone.

**Answer-mark carrier.** A red silicone grading band slipped over the chosen fruit.

**Fit conditions.** Removal has a real physical cause (a gate opens and the fruit drops away), which most count families lack. Its colour range is the limit: fruit cannot do cyan or blue, so it is wrong for a family needing those hues.

**Answer risks.**
- T15 - four of the seven hues are unavailable in fruit; check the sample's hue set before choosing this
- T22 - waxy fruit under a hard lamp gives a specular dot; keep the light broad
- T21 - the rollers turn and the fruit advances; the camera must be locked off
- T24 - two fruits of the same variety colour break the identity binding

### READ-47 - Ski-hire drying rack

`ski_hire_helmet_drying_rack` * `count-and-compare`, `state-change-sequence` * **camera:** from the side at eye level * *sports*

**Activity.** Turning the hire stock round between groups: helmets sit on the heated drying rack by size colour and go out one at a time as the next group is fitted.

**Surface.** A perforated steel drying rail on brackets, powder-coated grey, with warm air rising through the perforations; the coating is matte, the perforation grid reads as a fine even dot field, and nothing on the rail reflects.

**Surround.** A ski-hire shop's back room: racks of skis in their slots, a boot dryer wall with boots upended on it, a bench with a vice and a stone grinder at the far end, a fire door to the slope and snow light coming through.

**Lighting.** Cool fluorescent overhead plus flat snow light from the open door; the light is bright and blue-neutral, so the helmet shells read as flat blocks of colour without a glare band.

**Active object.** Hire helmets seated crown-down on the rail pegs, one shell colour per size, each with the same fit system and vent pattern.

**Construction features.**
- an in-moulded shell with a moulded vent array and sliding vent covers
- an adjuster dial at the nape with a knurled rim
- a webbing chinstrap with a moulded buckle and a slider keeper
- a removable ear pad with a press-stud ladder
- a goggle-clip bracket moulded into the shell's rear

**Material response.** Painted ABS shell with a satin finish - a hire helmet is deliberately not glossy, which is what makes it hold a flat hue; the drying rail and the wall behind are both neutral.

**Use marks.**
- paint scuffed to primer only on the crown, where helmets are stacked
- a compressed ear pad on the left side of the most-used helmet
- a frayed strap keeper on one helmet where the buckle is always opened

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a boot dryer wall with boots upended | the rest of the hire turnaround | background, behind the rail |
| racks of skis in slots | the shop's main stock | background, beyond the rail |
| a basket of goggles | fitted with the helmets | context band, right, outside the helmet row |
| a tuning bench with a vice | servicing the skis | context band, far end |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red shell |
| orange | an orange shell |
| yellow | a yellow shell |
| green | a green shell |
| cyan | a turquoise shell - hire ranges use it as a size code |
| blue | a blue shell |
| magenta | a magenta shell |

**Text strategy.** Size numbers stencilled on hire stock are the text risk; sizes are specified as colour codes instead, which is genuine practice.

**Answer-mark carrier.** A red hire tag banded round the chosen helmet's chinstrap.

**Fit conditions.** A clean single-hue row of medium-sized objects with a physical reason to leave frame. Not for a top-down camera (the shells stack visually), and not where a flat silhouette is needed.

**Answer risks.**
- T24 - goggle straps in the basket must not repeat a shell colour
- T22 - a glossy race helmet would hotspot; the satin hire finish is specified for that reason
- T25 - snow light is blue; balance it neutral or every shell reads cooler than its abstract hue
- T29 - the helmets going out must not be the only ones with goggles clipped on

### READ-48 - Patisserie shell tray

`patisserie_macaron_shell_tray` * `count-and-compare`, `state-change-sequence` * **camera:** from directly above * *food*

> **Refines:** S09 and S23 (confectioner's counter, pastry station) - kept the confectionery domain, but the task here is counting and set-editing rather than toppling, and the object is specified to a measured shell size

**Activity.** Pairing a bake: the shells are laid out in colour rows on the pan and the rejects are moved off to the seconds pan before filling starts.

**Surface.** A parchment-lined aluminium sheet pan, the paper creased along its folds and slightly oiled where shells have sat; the parchment is warm white and matte, and each shell throws a small soft contact shadow onto it.

**Surround.** A patisserie back kitchen: a marble-topped bench beyond the pan, a mixer with its bowl raised, a rack of cooling pans, a wall of stainless shelving with piping tips in jars, and a prep sink at the frame edge.

**Lighting.** Neutral bright kitchen lighting from above with a soft fill from a window behind; flat enough that no shell is lit differently from another, which is the condition a colour count needs.

**Active object.** French macaron shells, 35 to 40 mm across, laid in rows on the parchment, each row a different colour, every shell flat side down and none touching.

**Construction features.**
- a smooth domed top with a fine skin formed in the resting
- a ruffled foot round the base where the shell has risen
- a flat underside with a slight concavity
- a piping-tip point just visible at the crown on one or two shells
- an almond speckle showing faintly through the coloured skin

**Material response.** Meringue with a matte, slightly powdery skin - one of the best colour-holding surfaces available because it has no specular at all; parchment is matte; nothing metallic sits within the row.

**Use marks.**
- a cracked crown on one shell only, the honest bake reject
- a smear of colour on the parchment under one shell where it was moved
- a flattened foot on the shells at the tray's hot corner

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a seconds pan | where rejects go | context band, frame edge, outside the shell rows |
| a piping bag with a plain tip, folded down | the filling stage next | context band, top of frame, off the pan |
| a rack of cooling pans | the rest of the bake | background, beyond the pan |
| a bowl scraper laid on the bench | the mixing just done | context band, right, off the parchment |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red shell |
| orange | an orange shell |
| yellow | a yellow shell |
| green | a pistachio-green shell |
| cyan | a turquoise shell - patisserie colouring covers cyan and it is a common flavour code |
| blue | a blue shell |
| magenta | a raspberry-magenta shell |

**Text strategy.** Flavour cards and bakery tickets are excluded; colour is the flavour code, which is genuine patisserie practice.

**Answer-mark carrier.** A red piped gel line drawn on the parchment beside the chosen row.

**Fit conditions.** A top-down counting grid with the full hue gamut and a naturally matte surface - one of the safest settings here for colour work. Shells are 35 mm, so the framing must be tight. Not for anything needing motion.

**Answer risks.**
- T24 - two rows of close shades break the binding; separate the hues clearly
- T32 - at a wide framing the shells fall under the legibility bar
- T19 - a shell cannot vanish; a reject must be staged as moving to the seconds pan, which means a mover, not a fade
- T29 - the reject row must not be the only cracked one unless cracking is the predicate

### READ-49 - Rural level crossing

`rural_level_crossing_signals` * `state-change-sequence`, `clock-and-dial-reading` * **camera:** from the side at eye level * *transport / outdoor*

**Activity.** A train is signalled through a farm crossing: the road lights change and the barrier comes down, and the whole sequence runs itself with nobody in frame.

**Surface.** A tarmac crossing deck with rubber panels laid between the rails, edged with a painted stop line worn to a ghost; the rubber is matte and dusty, the rail heads are the only bright lines, and grass has crept into the deck joints.

**Surround.** A single-track rural crossing: post-and-wire fencing along the line, a gated farm track, telegraph poles receding, a hedge with an ash tree, and a low bank of cloud over open fields.

**Lighting.** Bright overcast, shadowless and neutral; road signal lenses are designed to read against exactly this sky, so the lit and unlit states are unambiguous without any lamp in the scene being warm.

**Active object.** A crossing signal post carrying two large road lights and a lowering half-barrier boom, with a bell dome on the post head and a yodalarm below it.

**Construction features.**
- a galvanised post with a bolted base flange and a cable entry gland
- two signal heads with deep moulded cowls and fluted lenses
- a counterweighted barrel mechanism in a painted housing at the post foot
- a boom with alternating reflective bands and a hanging skirt of chains
- a bell dome and a cable conduit strapped up the post

**Material response.** Powder-coated steel, chalked flat; the signal lenses are the only glossy surface and they are deeply cowled; the boom's reflective banding is retro-reflective rather than glossy so it does not flare.

**Use marks.**
- paint chipped to galvanising only on the boom's tip, where vehicles clip it
- rust staining below the cable gland
- a polished arc on the barrel housing's inspection cover latch

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a farm gate on the track | what the crossing serves | context band, right, beyond the boom's arc |
| telegraph poles along the line | the railway's own services | background, receding |
| a cattle trough in the field | the farm's use of the land | background, beyond the fence |
| a stack of spare sleepers on the verge | permanent-way work | context band, left, clear of the deck |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | the red road-signal aspect, mandated and untouchable |
| orange | the amber pre-warning aspect |
| yellow | the boom's yellow reflective band |
| green | **gap** - not on a road crossing signal; a green aspect would be an invention here |
| cyan | **gap** - not available |
| blue | **gap** - not available |
| magenta | **gap** - not available |

**Text strategy.** Crossing signs and warning plates are text and are excluded; the signal states are colour and the barrier is geometry.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** For a signal state change with a mechanical consequence. Its colour semantics are fixed by law - red and amber only - so it is wrong for a family that needs a green-to-red swap or arbitrary hues. Not for a top-down camera.

**Answer risks.**
- T15 - signal colour semantics are untouchable; never remap them to fit a sample's hue set
- T24 - two red aspects on one head are two blobs of one hue; bind on the head, not the hue
- T27 - a real crossing sequence takes tens of seconds; the clip re-bases it and the brief must not state a duration
- T26 - no crossing signs, no warning plates, no mileposts

### READ-50 - Canal lock paddle gear

`canal_lock_paddle_gear_indicator` * `state-change-sequence`, `clock-and-dial-reading` * **camera:** from a low three-quarter angle * *outdoor / marine*

> **Refines:** S14 (canal maintenance basin) - kept the waterway, but the subject is the lock's own indicator gear rather than a boat following a route

**Activity.** Working a boat up a lock: the ground paddle is wound open, its indicator rack climbs, and the gate lamp changes over once the levels match.

**Surface.** Lock-side masonry coping, gritstone blocks worn hollow along the walking line with iron rope-grooves cut into the edge; the stone is matte and damp-dark at the waterline, and the grooves throw fine hard shadows.

**Surround.** A flight of narrow locks: the balance beam swinging out over the coping, the chamber with its dripping walls, a lock cottage and a hedge beyond, a mooring bollard and a length of chain on the towpath.

**Lighting.** Soft overcast with a bright sky above the chamber; the coping and the gear are evenly lit, and the water in the chamber is kept broken by the paddle flow so it cannot mirror anything.

**Active object.** A cast-iron ground paddle gear on the coping: a gear box, a squared spindle for the windlass, a toothed rack rising through a guide, and a painted indicator plate on the rack head.

**Construction features.**
- a cast gear box with a bolted cover plate and a grease nipple
- a toothed rack running in a machined guide, each tooth crisply cast
- a squared spindle end with a pawl and a ratchet quadrant
- a painted indicator plate riveted to the rack head
- a safety catch on a chain, hooked over the quadrant

**Material response.** Cast iron under layered paint that has chalked and chipped to show earlier colours at the edges; the indicator plate is repainted and holds one clean saturated colour; wet stone is dark and matte.

**Use marks.**
- paint worn to bare metal on the spindle's square only, where the windlass fits
- rope grooves cut into the coping edge and nowhere else
- grease darkening the rack teeth at the bottom of travel

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a windlass hooked over the balance beam | the tool that winds the paddle | context band, left, off the rack |
| a mooring bollard with a coiled line | holding the boat in the chamber | context band, foreground right |
| a lock cottage beyond the hedge | the flight's own keeper | background |
| a length of chain on the towpath | lock-side gear | context band, ground, clear of the rack |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted indicator plate, the traditional colour |
| orange | an orange-painted safety catch |
| yellow | a yellow-painted balance beam end, a real navigation livery |
| green | a green gate lamp, if a lamp is used |
| cyan | **gap** - not available on canal gear |
| blue | a blue-painted windlass, a modern boater's colour, kept off the rack |
| magenta | **gap** - not available |

**Text strategy.** Lock names and paddle instructions are cast into real gear; this one is specified plain, and the indicator is a painted plate rather than a scale with figures.

**Answer-mark carrier.** Not a mark family. If required, a red tape band on the rack guide at the chosen height.

**Fit conditions.** A linear rising indicator with a threshold - the natural home for a slider-and-toggle family. Not for a rotating pointer, and not where the surrounding water must be still: a mirror-flat chamber would reflect the gear.

**Answer risks.**
- T22 - lock water reflects the gate and beam; specify the chamber broken by paddle flow
- T30 - unpainted cast iron is untrackable; the tracked element must be the painted indicator plate
- T27 - filling a lock takes minutes; the clip re-bases that and the brief must not quote a real time
- T24 - a red indicator plus a red-painted gate would repeat a hue; keep only one

### READ-51 - Grain silo float gauge

`grain_silo_float_level_gauge` * `state-change-sequence`, `clock-and-dial-reading`, `chart-reading` * **camera:** from the side at eye level * *agriculture / industrial / outdoor*

**Activity.** Filling a silo off the trailer: the float indicator climbs the painted scale on the silo flank and the high-level flag flips over when it reaches the fill line.

**Surface.** A galvanised corrugated silo flank, spangled and matte, with a painted vertical scale stripe down one corrugation and a weathered manufacturer's band of plain paint; light runs down each corrugation as a soft repeated highlight.

**Surround.** A farm yard: a tractor and grain trailer with the auger swung up, a concrete apron with spilt grain swept into a corner, a Dutch barn with round bales, hedgerow and sky behind.

**Lighting.** Bright hazy daylight from the side; the corrugations give the flank its own repeating shadow rhythm, and the float indicator's saturated colour separates cleanly against the grey zinc.

**Active object.** A cable-and-float level indicator on the silo flank: a weighted float marker running on a guided cable beside a painted scale stripe, with a pivoting high-level flag at the top of its travel.

**Construction features.**
- a cast float weight with a moulded pointer nose and a cable clamp
- a guide wire in eye brackets bolted through the corrugation with sealing washers
- a painted scale stripe with brush-cut division bands and no figures
- a pivoting flag on a sprung hinge at the fill line, with a stop pin
- a top pulley housing with a grease cap and a cable exit slot

**Material response.** Galvanised sheet with a spangled matte surface; the float and flag are painted in hard enamel that holds a single saturated hue; the cable is thin and deliberately untracked.

**Use marks.**
- a bright rub line on the guide wire only where the float runs
- grain dust caked on the flank's leeward corrugations
- paint chalked off the flag's weather face while its underside stays strong

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a grain trailer with its auger swung up | the fill in progress | context band, right, below the scale |
| round bales under the Dutch barn | the farm's other harvest | background |
| a broom and a spill pile of grain | yard housekeeping | context band, ground level |
| a moisture-meter case on the trailer drawbar | testing the load before it goes in | context band, right, off the flank |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted float marker, the traditional colour |
| orange | an orange high-level flag |
| yellow | a yellow scale division band |
| green | a green-painted flag, used on some makers' gear |
| cyan | **gap** - not available on farm gear; a cyan element here would be an invention |
| blue | a blue-painted float, plausible on a repaint |
| magenta | **gap** - not available |

**Text strategy.** Silo capacity figures and maker's names are the text risk; the scale is specified as painted division bands only.

**Answer-mark carrier.** Not a mark family. If required, a red tape band on the guide wire at the chosen division.

**Fit conditions.** A linear slider with a threshold flip - the closest natural analogue in this library to a slider-plus-toggle device. Not for a rotating dial, and not for a top-down camera.

**Answer risks.**
- T30 - galvanised zinc is unsaturated; the tracked identity must be the painted float and flag only
- T32 - a silo is a five-metre object; keep the trailer and broom scaled honestly against it
- T27 - a fill takes many minutes; the clip re-bases it and the brief must not state a real duration
- T24 - the float and the flag must not share a hue if both are tracked

### READ-52 - Ski-lift boarding gate

`ski_lift_boarding_gate_state` * `state-change-sequence`, `count-and-compare` * **camera:** from the side at eye level * *sports / outdoor*

**Activity.** Loading a chair: the gate bars hold the queue, the lamp changes over and the bars swing clear to let the next group through to the loading line.

**Surface.** Packed piste snow scored by ski tracks, with a ribbed rubber loading mat set into it at the gate mouth; the snow is bright and matte with a fine crystalline sparkle only at grazing light, and the mat is dead black.

**Surround.** A lift station: the bullwheel housing and drive gantry behind, chairs swinging round on the haul rope, a lift shack with a small window, piste markers and a safety net line running up the slope, conifers beyond.

**Lighting.** High-altitude daylight under thin cloud, very bright with a strong blue sky fill; the snow bounces light into everything, so the gate paint and the lamp both read clean without a hard shadow.

**Active object.** A row of powder-coated gate bars in a steel frame across the loading lane, each bar on a solenoid pivot, with a single lamp head on the frame and a turnstile counter arm at one end.

**Construction features.**
- a tubular gate bar with a moulded end cap and a pivot boss
- a solenoid housing with a cable gland at each pivot
- a lamp head with a deep cowl and a fluted lens
- a frame post with a bolted base plate on a snow-buried foundation
- a counter arm with a ratchet pawl and a rubber bumper

**Material response.** Powder-coated steel with a satin finish that holds its colour under bright snow light; the lens is the only glossy face and it is cowled; snow is diffuse and slightly blue.

**Use marks.**
- powder coat worn to primer only on the gate bars at ski-boot height
- an iced fringe on the frame's windward face
- a polished bumper on the counter arm where skis knock it

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| the lift shack with a small window | the operator's post | background, beyond the gate |
| a stack of spare piste markers | the patrol's kit | context band, left, off the lane |
| a safety net line up the slope | the piste's own furniture | background |
| a snow shovel stood in the bank | clearing the gate mouth | context band, right, clear of the bars |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red stop lamp aspect and red-coated gate bars |
| orange | an orange piste marker, off the gate |
| yellow | a yellow-coated gate frame |
| green | a green go lamp aspect, the standard pair with red |
| cyan | a turquoise-coated bar, genuine on modern lift furniture |
| blue | a blue piste marker |
| magenta | a magenta bar, used on some children's lifts |

**Text strategy.** Lift names and instruction boards are text and are excluded; the gate's state is lamp colour and bar geometry.

**Answer-mark carrier.** Not a mark family.

**Fit conditions.** A red-to-green state change with a mechanical consequence and a counting arm in the same frame. Bright snow is a hard exposure: it is wrong where a dark ground is needed. Not for a top-down camera.

**Answer risks.**
- T25 - snow bounce is blue and will cool every hue; specify a neutral balance or the tracked colours shift
- T15 - red and green here carry stop and go; do not remap them to a sample's arbitrary hue set
- T22 - snow is a huge bright reflector; keep the lamp lens cowled so it is not blown out
- T24 - piste markers must not repeat a gate-bar hue

### READ-53 - Village fete bunting line

`village_fete_bunting_line_edit` * `state-change-sequence`, `count-and-compare` * **camera:** from the side at eye level * *play / outdoor*

**Activity.** Rigging the field before a summer fete: the bunting is strung between the marquee and the hedge and flags are added or shifted along the line to close the gaps.

**Surface.** A hemp bunting line strung tight between two guy poles, with the flags' bindings whipped onto it at regular intervals; the rope is a pale matte cord and reads as a single clean line across the frame.

**Surround.** A village field: a cream marquee with its walls rolled up, trestle stalls being dressed, a tug-of-war rope coiled on the grass, a church tower over the hedge, and a high summer sky.

**Lighting.** Bright hazy sun from behind camera so the flags are front-lit and not translucent; a backlit flag would glow and change hue, and the brief specifies front light for exactly that reason.

**Active object.** Cotton bunting flags whipped onto the line at equal spacing, each a single dyed colour, all cut to the same pennant pattern with a bound top edge.

**Construction features.**
- a bound top edge folded over the line and whipped with thread
- a pinked lower edge cut with shears, showing the zigzag
- a mitred pennant point with a reinforcing stitch
- a double-turned side hem on each flag
- a whipping knot on the line between every pair of flags

**Material response.** Cotton drill, wholly diffuse, dyed through so both faces read the same hue; the line is matte hemp; nothing in the scene is glossy.

**Use marks.**
- a frayed pinked edge on the two end flags, which take the most wind
- a fade band on the flags stored folded, visible along the fold only
- a grass stain on the line's lower bight where it dragged before it was hauled up

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a marquee with its walls rolled up | the fete being set up | background, behind the line |
| trestle stalls being dressed | the rest of the setting up | context band, below the line |
| a coil of spare bunting in a crate | the flags not yet strung | context band, ground left |
| a guy pole with its stay rope | what holds the line up | context band, frame edge |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red flag |
| orange | an orange flag |
| yellow | a yellow flag |
| green | a green flag |
| cyan | a turquoise flag - dyed cotton covers cyan |
| blue | a blue flag |
| magenta | a magenta flag |

**Text strategy.** Fete signage and stall boards are text and are kept out of frame; the flags are plain dyed cloth.

**Answer-mark carrier.** A red ribbon tied to the line beside the chosen flag.

**Fit conditions.** A genuinely one-dimensional row with equal slots - the best host here for a wide-strip insert, delete or substitute with reflow. Cloth moves in wind, so the brief must state a still day. Not for a top-down camera.

**Answer risks.**
- T17 - flags deform and flutter; specify a still line, or every slot position drifts and the reflow becomes unreadable
- T22 - backlit cotton goes translucent and changes hue; front lighting is specified
- T24 - repeated flag colours are normal in real bunting but break the identity binding; one hue per slot
- T29 - the slot being edited must not be the only one with a fresh flag

### READ-54 - Lobby mailbox bank

`apartment_lobby_mailbox_flags` * `state-change-sequence`, `count-and-compare` * **camera:** from the side at eye level * *domestic*

> **Refines:** S24 (electronics assembly bench) - kept the idea of a fixed array of discrete indicators, and replaced the bench and its false-edge problem with a mailbox bank where each indicator is physically separate

**Activity.** After the morning delivery: each box's little flag stands up where post has been dropped, and the flags drop back one at a time as residents clear them.

**Surface.** A powder-coated aluminium mailbox fascia in a satin mid-grey, made of identical door modules with a 2 mm shadow gap between them; the coating takes one long soft sheen across the bank and the gaps read as a fine dark grid.

**Surround.** An apartment entrance lobby: a terrazzo floor, a glazed entrance door with the street beyond, a wall-mounted intercom handset, a doormat and a radiator with a shelf above it, a stair and lift doors further in.

**Lighting.** Daylight through the entrance glazing from the right plus a neutral ceiling fitting; flat, even and cool, so every flag on the bank is lit the same and none is favoured.

**Active object.** A bank of identical mailbox doors in a grid, each with a sprung indicator flag on its face that stands proud when up and lies flush when down, and a lock escutcheon below it.

**Construction features.**
- a door module with a folded return edge and a concealed piano hinge
- a sprung flag on a pivot boss with a moulded stop
- a lock escutcheon with a keyway cover and two rivets
- a letter slot with a brush strip visible inside
- a card holder frame on each door, left empty

**Material response.** Powder-coated aluminium, satin and non-reflective; the flags are moulded in a saturated colour right through, so a knock does not change their hue; the terrazzo floor is the only reflective surface and it is well below the bank.

**Use marks.**
- coating polished to a shine around the most-used lock escutcheon only
- a scuffed flag tip on the box nearest the door, which catches bags
- a bent card-holder lip on one module

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| an intercom handset on the wall | the lobby's own fittings | context band, left, off the bank |
| a doormat with grit on it | the entrance in use | context band, floor, below the bank |
| a radiator with a shelf and a plant saucer | the lobby's furniture | context band, right |
| a recycling box for junk mail | what happens to the post | context band, floor right, clear of the bank |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red flag, the archetype |
| orange | an orange flag |
| yellow | a yellow flag |
| green | a green flag |
| cyan | a turquoise flag - moulded fittings cover cyan |
| blue | a blue flag |
| magenta | a magenta flag |

**Text strategy.** Name cards and box numbers are the whole text risk on a mailbox bank; the card holders are specified empty and the boxes unnumbered.

**Answer-mark carrier.** A red tape tab stuck on the fascia beside the chosen box.

**Fit conditions.** A fixed grid of binary indicators with no motion but a state change - the natural home for a rule that selects which positions end in which state. Flags are small: frame tight. Not for a top-down camera.

**Answer risks.**
- T26 - empty card holders and unnumbered doors, or the family's positional rule becomes readable text
- T32 - a flag is a 40 mm object; at a wide framing it is under the legibility bar
- T24 - one flag colour throughout means many blobs of one hue; bind on position, never on hue alone
- T22 - the terrazzo floor doubles anything above it; keep the bank's reflection out of frame

### READ-55 - Galley spice batten

`galley_kitchen_spice_batten_row` * `state-change-sequence`, `count-and-compare` * **camera:** from the side at eye level * *food / domestic*

**Activity.** Cooking from the rack: jars come off the batten and go back, and the row is closed up so the next one is always within reach of the pan.

**Surface.** An oiled oak batten fixed to the wall with a fiddle rail along its front edge; the oil gives a satin sheen along the grain, cooking has darkened the batten under the two most-used jars, and the fiddle rail's top edge is worn pale.

**Surround.** A narrow galley kitchen: a tiled splashback with a hand-glazed crackle, a hanging rail of pans over the hob to the right, a window with a blind at the far end, a dish rack and a bowl of lemons on the worktop below.

**Lighting.** Window daylight down the length of the galley plus an undercabinet strip that is off; neutral and directional, it separates each jar from its neighbour and keeps the lid colours honest.

**Active object.** Screw-top spice jars standing in a row on the batten, all the same 100 ml form, each with a different coloured lid and a different coloured spice filling it.

**Construction features.**
- a moulded glass jar with a shoulder step and a pressed base star
- a threaded neck with a moulded lid skirt and a knurled grip band
- a shaker insert visible under the lid on two jars
- a moulded pour lip formed in the jar's rim
- a fiddle rail with a chamfered top edge holding the jar feet

**Material response.** Clear glass with a bright rim highlight; the tracked identity is the ground spice inside, which is chalk-matte powder and holds a very stable hue; the oak is satin and warm.

**Use marks.**
- a greasy fingerprint bloom on the two jars nearest the hob only
- spice dust settled in the batten's corner behind the row
- a worn knurl on the lid that is opened most

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a hanging rail of pans | the cooking in progress | context band, right, above worktop height |
| a bowl of lemons on the worktop | the dish being cooked | context band, below the batten |
| a wooden spoon in a crock | the kitchen's own kit | context band, left end |
| a dish rack with a plate in it | the washing up | context band, far end, outside the row |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | paprika or chilli powder |
| orange | turmeric-adjacent or sweet paprika |
| yellow | ground turmeric, the most saturated yellow powder there is |
| green | dried herbs, honestly green but darker than the others |
| cyan | **gap** - not available in a spice; a turquoise lid can carry it and the brief must say so |
| blue | **gap** - not available in a spice; a blue lid only |
| magenta | a beetroot or hibiscus powder, genuinely magenta |

**Text strategy.** Spice labels are the obvious text; the jars are specified unlabelled, with the contents' own colour as the identity.

**Answer-mark carrier.** A red silicone band round the chosen jar's neck.

**Fit conditions.** A tight one-dimensional row with free positions - good for delete-and-close-up families at close framing. Its hue range is limited by what spices actually are; lids can extend it, but then two things in one jar carry colour. Not for a top-down camera.

**Answer risks.**
- T24 - lid colour and contents colour are two identities in one object; make one of them neutral
- T22 - glass jars refract and can double a neighbour's colour through the body; keep the jars spaced and the light frontal
- T30 - dark herb green can fall under the value floor; check it against the abstract hue
- T32 - a 100 ml jar is small; frame tight or the row is unreadable

### READ-56 - Bottling line reject gate

`bottling_line_reject_gate_row` * `state-change-sequence`, `count-and-compare` * **camera:** from directly above * *industrial*

**Activity.** Running a bottling line: bottles ride the slat chain in single file, the reject gate pushes one off into its lane, and the rest close up and carry on.

**Surface.** A stainless slat-chain conveyor, 120 mm wide, with the slat joints reading as a regular fine ladder and a wet sheen of lubricant along the running line; it is brushed, not mirrored, and the bottles sit squarely on it.

**Surround.** A small bottling hall: a rotary filler behind, guide rails and a star wheel at the infeed, a labeller standing idle, stacked crates and a pallet at the discharge, painted floor lanes and a drain channel.

**Lighting.** Bright neutral high-bay light directly overhead; a bottling hall is lit hard and white so fill levels can be seen, and that same flat top light is what keeps every bottle's colour separable from the chain.

**Active object.** Moulded bottles running in single file, all the same form, each filled with a different coloured liquid, upright and evenly pitched along the chain.

**Construction features.**
- a moulded bottle with a shoulder step and a heel radius
- a threaded finish with a tamper band and a crown-seated cap
- a punt formed in the base with a moulded gate dot
- vertical grip flutes moulded into the body
- a guide rail either side of the chain with rollered stand-offs

**Material response.** Clear moulded glass or PET with a bright rim highlight; the tracked identity is the coloured liquid, which is transmissive and glows under top light; the chain is brushed and matte.

**Use marks.**
- a lubricant film on the chain's running line only, not across the whole slat
- a scuffed guide rail on the inside face where bottles rub
- a drip mark down one bottle's shoulder from the filler

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a star wheel at the infeed | how bottles enter the line | context band, upstream, outside the frame's bottle row |
| an idle labeller | the next station | background, beside the line |
| stacked crates at the discharge | packing the run | background, downstream |
| a reject lane with a small collection bin | where the rejected bottle goes | context band, beside the chain, outside the row |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red cordial or a red-filled bottle |
| orange | an orange squash |
| yellow | a lemon cordial |
| green | a lime cordial |
| cyan | a blue-curacao style syrup, genuinely cyan in a bottling hall |
| blue | a blue syrup |
| magenta | a blackcurrant or raspberry syrup |

**Text strategy.** Labels are the point of a labeller and the biggest text risk here; the bottles are specified as running unlabelled before the labeller, which is genuine line order.

**Answer-mark carrier.** A red silicone band round the chosen bottle's neck.

**Fit conditions.** The one setting in this library where an item leaves a row and the row closes up, driven by a real mechanism. Top-down is essential: from the side the bottles overlap. Not for a family that needs the removed item to stay visible.

**Answer risks.**
- T22 - glass under a hard top light throws rim highlights that can read as extra blobs; keep the source broad
- T21 - the chain runs and the camera must not; state a locked-off camera
- T24 - two bottles of the same syrup colour break the identity binding
- T27 - a line runs at a fixed rate; the clip re-bases it and the brief must not state bottles per minute

### READ-57 - Lane-closure cone taper

`lane_closure_cone_taper_row` * `state-change-sequence`, `count-and-compare` * **camera:** from the side at eye level * *street / transport / outdoor*

> **Refines:** the 'road maintenance lane closure' setting in the object vocabulary - extended here with a specified cone subtype, its construction and its wear, and with the taper treated as an editable row

**Activity.** Setting out a lane closure: cones are placed along the taper at a set spacing and the run is extended or closed up as the works move along the carriageway.

**Surface.** A worn asphalt carriageway with a white lane line running beside the taper, a tar-banded crack repair and a fine grit scatter; it is matte and dark, and the lane line reads as one clean pale stripe.

**Surround.** A rural A-road: a grass verge with a marker post, a hedge on the far side, a works van with its beacon off parked beyond the taper, a chevron sign frame turned edge-on, and open sky.

**Lighting.** Plain daylight under high cloud from the side; cones are designed to read in exactly this light, and the flat sky means no cone casts a shadow long enough to read as a second object.

**Active object.** Traffic cones set out along the taper at even spacing, 750 mm one-piece cones, each in the same form so that position and spacing are the only variables, with a coloured sleeve band on each.

**Construction features.**
- a one-piece moulded cone with a square base skirt and a moulded handle at the apex
- a reflective sleeve band seated in a moulded recess
- moulded ribs running down the cone from apex to skirt
- a hollow base with moulded ballast pockets, visible at the skirt edge
- a stacking ridge inside the cone mouth

**Material response.** Moulded PVC with a satin surface that holds a strong hue; the reflective sleeve is retro-reflective and matte in daylight rather than glossy; asphalt is dead matte and gives no bounce colour.

**Use marks.**
- a scuffed skirt edge on the cones nearest the live lane
- tyre rubber transferred to one cone's windward rib
- a dulled reflective sleeve on the oldest cone, only on the traffic-facing side

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a works van parked beyond the taper | who set the cones out | background, past the row |
| a chevron sign frame turned edge-on | the closure's own signing, deliberately unreadable | context band, verge, outside the row |
| a marker post on the verge | the road's own furniture | context band, verge |
| a bundle of spare cone sleeves in the van's open door | the setting-out job | background, at the van |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red cone body, the standard |
| orange | an orange cone body, the other standard |
| yellow | a yellow sleeve band |
| green | a green sleeve band, used on some utility schemes |
| cyan | **gap** - not standard on road furniture; a cyan cone would be an invention |
| blue | a blue sleeve band, the water-utility colour |
| magenta | **gap** - not available |

**Text strategy.** Cone collars and signs carry contractor names and legends; the cones are specified plain and the chevron frame is turned edge-on so nothing is readable.

**Answer-mark carrier.** A red-and-white barrier tape tie on the chosen cone's handle.

**Fit conditions.** A row with even slots on open ground, ideal for inserting copies to meet a count. Its hue range is narrow - road furniture is red, orange and a few sleeve colours - so it is wrong for a multi-hue family. Not for a top-down camera.

**Answer risks.**
- T15 - road-furniture colour is standardised; a cyan or magenta cone is not credible
- T24 - every cone is the same hue, so binding must be on position, never on colour
- T20 - a receding taper foreshortens hard; shoot broadside or the spacing rule becomes unreadable
- T26 - no contractor legends, no sign faces, no road markings that spell anything

### READ-58 - Dojo entrance step

`dojo_genkan_shoe_row` * `state-change-sequence`, `count-and-compare` * **camera:** from directly above * *sports / domestic*

**Activity.** Before a class: sandals are lined up along the step in the order people arrived, and the row is closed up as pairs are taken away to the rack.

**Surface.** A polished concrete entrance step with a hardwood nosing and a tatami edge beyond it; the concrete has a soft even sheen with the aggregate just showing, and the tatami's rush weave reads as a fine parallel texture at the frame edge.

**Surround.** A martial-arts hall entrance: a shoe rack of open cubbies on the left, a sliding screen half open to the mat area, a wall hook with a folded towel, a broom stood in the corner, a window high in the wall.

**Lighting.** Soft daylight from the high window with a neutral ceiling fitting; flat top light is what a top-down row needs, and the polished concrete is kept out of the specular angle so it does not mirror the sandals.

**Active object.** Pairs of moulded sandals set out in a row along the step, toes to the mat, each pair a single colour, all the same pattern so colour and position are the only variables.

**Construction features.**
- a moulded footbed with a toe ridge and an arch relief
- a two-post strap anchored through the sole with visible plug ends
- a moulded tread pattern on the sole, seen where one sandal is turned
- a bevelled sole edge with a moulded parting line
- a heel cup moulded into the footbed

**Material response.** Moulded EVA with a matte, slightly rubbery finish that holds a saturated hue without any gloss - one of the safest tracked materials here; the concrete and rush are both neutral.

**Use marks.**
- a compressed footbed under the ball of the foot on the most-worn pair
- a polished strap post where it is pulled on
- grit caught in the tread of the pair nearest the door

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a shoe rack of open cubbies | where the pairs are being moved to | context band, left, outside the row |
| a broom stood in the corner | sweeping the mat before class | context band, corner |
| a folded towel on a wall hook | the class in progress | background wall |
| a sliding screen half open | the way through to the mat | background, beyond the step |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red pair |
| orange | an orange pair |
| yellow | a yellow pair |
| green | a green pair |
| cyan | a turquoise pair - EVA moulding covers cyan easily |
| blue | a blue pair |
| magenta | a magenta pair |

**Text strategy.** Brand marks on footwear are the text risk; the sandals are specified unbranded, and no name cards are on the cubbies.

**Answer-mark carrier.** A red cord tie laid on the step beside the chosen pair.

**Fit conditions.** A top-down row with free spacing on a neutral ground - a clean host for insert, delete and shift-along families. No people may be in frame, which is the awkward part of a shoe row and must be stated. Not for a side camera.

**Answer risks.**
- T24 - a pair is two objects of one hue; decide whether the tracked unit is the pair or the single sandal and stage accordingly
- T22 - polished concrete will mirror at a low angle; the top-down camera avoids it, and the brief must say the floor is dry
- T29 - do not let the pair being moved be the only neatly aligned one
- T26 - no brand marks, no name cards on the cubbies

### READ-59 - Gondola station line

`gondola_station_cabin_line` * `state-change-sequence`, `count-and-compare` * **camera:** from the side at eye level * *transport / outdoor*

**Activity.** Cabins are being taken out of the garage and clipped onto the haul rope one at a time, so the spacing along the line closes up as each one joins.

**Surface.** A galvanised rail running through the station, with the cabins' hangers riding it on their trolleys; the rail's top face is polished bright by the trolleys and the rest is spangled matte, so it reads as one bright line under a row of dark hangers.

**Surround.** A mountain gondola station: the bullwheel and drive gear at the far end, the garage doors standing open, a mesh platform with a loading edge, the valley and a ridge of conifers beyond, thin high cloud.

**Lighting.** High-altitude daylight, very bright and slightly cool, with the station roof shading the rail run; cabins sit in open shade so their painted panels read as flat colour and the glazing does not flare.

**Active object.** Eight-seat gondola cabins hanging from their hangers on the rail, evenly spaced, each cabin's lower body panel a different colour, doors closed.

**Construction features.**
- a hanger arm with a grip housing and a visible spring pack
- a trolley with two rollers running the rail, each on a visible axle boss
- a glazed cabin shell with a rubber-set window band and a door seal
- a roof ventilation hatch with a latch
- a moulded bumper rail round the cabin's lower body

**Material response.** Painted GRP cabin shells with a satin finish; tinted glazing kept out of the specular angle; galvanised steelwork spangled and matte.

**Use marks.**
- paint worn to primer on the bumper rail only, where cabins touch in the garage
- a polished roller face on each trolley
- grease darkening on the grip housing's underside

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| the open garage doors | where the cabins come from | background, end of the rail |
| a step platform at the loading edge | boarding | context band, below the cabin line |
| a coil of hauling rope on a drum | station maintenance | context band, far end, off the rail |
| a tool box open on the platform | the morning check | context band, platform, clear of the cabins |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-panelled cabin |
| orange | an orange cabin |
| yellow | a yellow cabin |
| green | a green cabin |
| cyan | a turquoise cabin - lift liveries genuinely use it |
| blue | a blue cabin |
| magenta | a magenta cabin, used on some resort fleets |

**Text strategy.** Cabin numbers and resort names are the text risk; the fleet is specified unnumbered and unbranded.

**Answer-mark carrier.** A red strap tied round the chosen cabin's hanger arm.

**Fit conditions.** A row on a rail where insertion genuinely shifts everything along - a rare physical justification for a reflow. Cabins are large: nothing else in frame may contradict that scale. Not for a top-down camera.

**Answer risks.**
- T32 - a gondola cabin is a three-metre object; keep the tool box and platform honestly scaled
- T22 - tinted glazing will mirror the valley; keep the cabins in open shade and the sun behind the roof
- T24 - one livery colour per cabin, and the tool box must not repeat one
- T20 - a receding rail foreshortens the spacing; shoot broadside so the reflow is readable

### READ-60 - Petanque piste bead scorer

`petanque_piste_bead_scorer` * `state-change-sequence`, `count-and-compare`, `clock-and-dial-reading` * **camera:** from the side at eye level * *sports / play / outdoor*

**Activity.** Scoring an end on a village piste: beads are slid along the scorer's wires as the points are agreed, and the run of beads at one end is the score for that side.

**Surface.** A weathered chestnut post-and-rail fence at the piste end, silvered on the weather face and brown in the lee, with the scorer screwed to the rail; the timber is matte with a raised grain, and the wires read as two thin bright lines across it.

**Surround.** A village petanque piste: a gravel terrain raked flat, a plane tree shading one end, a bench with a jacket over it, a low wall to the road and a boules bag on the ground.

**Lighting.** Dappled afternoon light through the plane tree with open sky above; the brief specifies the scorer itself is in even shade rather than dapple, because a leaf shadow across the beads would break the count.

**Active object.** A two-wire bead scorer screwed to the fence rail: two horizontal wires in turned wooden end blocks, each carrying a run of turned wooden beads that slide along it, one colour per side.

**Construction features.**
- turned end blocks with a drilled wire seat and a wedged pin
- beads turned with a slight barrel profile and a drilled through-hole
- a tensioning eye at one end where the wire is twisted off
- a mounting plate with two countersunk screws through the rail
- a lacquer build that pools at the bead hole mouths

**Material response.** Turned beech under a coloured lacquer, satin rather than glossy so each bead holds one flat hue; the wire is thin and deliberately untracked; the weathered rail is a wholly matte ground.

**Use marks.**
- lacquer worn thin at the hole mouths where the beads ride the wire
- a bright wire polish only over the run the beads travel
- a weather-checked end block on the sunny side

**Context props** (all outside the task envelope).

| prop | why it is there | where it sits |
|---|---|---|
| a boules bag open on the gravel | the game in progress | context band, ground, below the scorer |
| a bench with a jacket over it | the players' things | context band, left, off the fence |
| a raking board leaning on the fence | levelling the terrain between ends | context band, right, clear of the wires |
| a circle-marking hoop on the gravel | where the throw is made | background, on the piste |

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a run of red beads for one side |
| orange | an orange bead run |
| yellow | a yellow bead run |
| green | a green bead run |
| cyan | a turquoise bead run - toy and game lacquers cover cyan |
| blue | a blue bead run |
| magenta | a magenta bead run |

**Text strategy.** Scoreboards are the archetypal digit carrier; a bead scorer replaces them entirely, so a count becomes a run of physical objects with no numeral anywhere.

**Answer-mark carrier.** A red cord tie on the wire beside the chosen bead run.

**Fit conditions.** The purest no-digit counter in this library - use it wherever a family's readout is a number. Beads are 20 mm, so frame tight. The wires are thin and must never be the tracked element.

**Answer risks.**
- T26 - this setting exists to remove a numeral; nothing else in frame may carry one
- T30 - the wire is thin and will be dropped by the gate; the tracked identity is the bead run
- T24 - the two runs must differ in hue by more than a shade, or the two sides merge
- T22 - dapple must be kept off the beads or a leaf shadow reads as a gap in the run

