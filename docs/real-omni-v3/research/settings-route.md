# Setting library: Route and navigation (ROUTE-01 .. ROUTE-60)

Group: **Route and navigation** - mechanic classes `route-following`, `grid-navigation`, `maze-solving`, `graph-connection`, `directed-traversal`.
Machine-readable twin: [`settings-route.json`](settings-route.json). Written 2026-09-17 against `gates-rulebook.md`, `design-character-standard.md`, `real-object-vocabulary.md`, `answer-preservation-traps.md`, `prior-campaign-diagnosis.md`, `family-mechanics-map.md` and the S01-S30 library in `docs/blender-natural-2500-reference-guide.md`.

**What this is not.** Nothing here is measured. It is a bank of staging concepts; whether any of them improves a score is untested, and the design gallery at `127.0.0.1:8766` says the same about its own proposals.

## How this library was constrained

- **Head-noun cap honoured in full.** The prior campaign put 79 percent of its scenes on a table, a desk or a board. Not one of these 60 settings uses `table`, `desk`, `board`, `bench`, `counter`, `tray`, `panel` or `mat` as its primary working surface. The surfaces are lawns, snow, ice, water, apron concrete, pool tile, ship plating, ballast, tilth, module glass, container roofs, kerb asphalt, stadium turf, weir concrete, verge grass, carriageway, vineyard inter-row, damp sand, farmyard mud, hedge-maze turf, maze floor plywood, a labyrinth playfield, corn stubble, kart asphalt, archive floor, peat channel, scrapyard hardstanding, putting turf, car-park deck, resin warehouse floor, a baking sheet, a flood-and-drain bed, an oak bin rack, a pigeonhole wall, allotment plots, a mosaic floor, a grow-rack face, marshalling lanes, salt pans, supermarket vinyl, apiary meadow, printed carpet, a tidal mudflat, a rack face, polytunnel mulch, gravel courtyard, hoop linen, pontoon decking, a cork wall, a brick wall, a cake top, model ballast, belt rubber, model asphalt, terrazzo, flume gelcoat, singletrack tread and harbour water.
- **Zero uses of the banned list.** No drafting furniture, desk lamps, mugs, blueprints, rulers, pencils, cutting mats, whiteboards, inspection trays, lightboxes, tool cabinets or sample racks. No answer is ever realised as a projection, an overlay or a printed decal.
- **Zero uses of the cap-at-one generic containers** (`workbench`, `workshop`, `laboratory bench`, `inspection station`, `packing counter`, `calibration panel`, `demonstration plinth`, `assembly board`, `test rig`, `control console`, `sample lineup`), leaving that budget entirely to the other five authors.
- **Quota contribution.** This group is deliberately outdoor-heavy, because routes, mazes and networks exist outdoors and the prior campaign scored 0 of 201 there.
- **Every object carries a named subtype with real proportions, at least four construction features, a material response and two or three sited use marks** - the four axes the prior campaign scored 1, 3, 11 and 3 out of 201 on.

## The three constraints that killed most candidate settings

1. **Turn radius (T13).** Grid and maze families need an agent that pivots. That rules out dollies, boats, sweepers, tugs, locomotives and cars for any cell-scale right angle, and it is why this library separates *pivoting agents* (differential-drive mowers and robots, tracked carriers, omni-wheel shuttles, gantries, balls and markers) from *steered vehicles* reserved for smooth routes. Every entry states which it is.
2. **The scene must not answer the question (T29).** A hedge maze with a worn path along the solution, a mown stripe along the route, a washed row, a watered plot, a swept kerb strip, trodden corridors - each records the answer before the clip plays. Every setting here that leaves a physical trace states that the trace may exist only behind the agent, or must be uniform everywhere.
3. **Saturated hue on a neutral ground (T30, T24).** The tracker keys on saturation, so grey machines on grey floors ship nothing. Each setting names how every hue it can support is carried, and names the hues it cannot support - almost always because the ground already owns them, green being the commonest casualty outdoors.

## Where cyan and magenta actually come from here

Cyan and magenta are the hard hues, because grown, quarried and trade-standard goods do not come in them. In this library they are carried by: utility marking flags and locate paint under the published colour code (ROUTE-16); vitreous glass mosaic tesserae (ROUTE-38); halophilic algae in a salt crystalliser, where the magenta *is* the process (ROUTE-41); horticultural LED bars (ROUTE-39); anodising dye (ROUTE-10, ROUTE-13, ROUTE-35); dyed sailcloth (ROUTE-14); gel and butterfly-pea food colour (ROUTE-33, ROUTE-53); stranded cotton floss (ROUTE-49); patch-cord jackets (ROUTE-46); irrigation microtube and soft ties (ROUTE-47, ROUTE-52); painted or printed shells - robots, luggage, die-cast, lexan bodies (ROUTE-22, ROUTE-25, ROUTE-44, ROUTE-56, ROUTE-57); and trail waymark discs (ROUTE-59). Where a setting cannot carry a hue honestly it says so rather than inventing a cyan tractor.

## Relation to the S01-S30 library

Nine of the thirty S-entries fall inside this group. None is restated; each is re-specified to the construction-detail bar and, where the S-entry named a generic container, moved off it. The other 51 settings are new.

| S-entry | becomes | what changed |
|---|---|---|
| S12 residential swimming pool | ROUTE-06 | the cleaner now has named tracks, sprockets, cleats, a latched hatch and a swivel cable; the mosaic floor is specified as a hue field that removes two hues from the tracked set |
| S13 park maintenance path | ROUTE-12 | moved from a park path to a residential kerb line; gutter-brush construction, hopper hinge and beacon named; the swept strip is declared an answer-leak and constrained to trail the machine |
| S14 canal maintenance basin | ROUTE-05 | moved from a basin to a working lock flight, which supplies the directed constraint; hull, strake, portholes, vents, fenders and tiller named, and the turning radius stated as a hard exclusion |
| S15 warehouse picking aisle | ROUTE-31 | recast from a picking aisle to a fiducial-grid fulfilment floor, because the picking aisle is a corridor and the grid family needs a lattice; the drive unit pivots, which the S-entry never established |
| S16 greenhouse propagation bench | ROUTE-34 | the capped head noun is gone: the surface is a galvanised flood-and-drain bed, and the agent is a pipe-rail gantry whose two axes match an orthogonal cell walk exactly |
| S17 scrap-metal sorting yard | ROUTE-28 | bale stacks are now specified as the dark wall mass for the layout rebuild, and the wheeled handler is declared unsuitable for cell-scale corners rather than left ambiguous |
| S18 museum storage aisle | ROUTE-26 | recast as mobile shelving, which physically opens exactly one aisle - a constraint the S-entry did not have - with an autonomous scanner instead of a pushed cart, since hands are banned |
| S24 electronics assembly bench | ROUTE-46 | moved off the capped bench noun onto a vertical rack face; the false-edge risk that the S-entry raised in one line is now the setting reason and its first stated risk |
| S25 recording studio patch station | ROUTE-46 | merged into the same entry rather than kept as a near-identical sibling, which is precisely the sibling-distinction failure the design standard names |

S11 (film dolly on curved track) is deliberately **not** carried over. It is the design gallery R1 study, it is already the most-used route image in the programme, and a railed bogie fails the turn-radius test for every grid and maze family in this group. ROUTE-08 and ROUTE-54 cover rail-bound routes with different objects, activities and surrounds.

## Index

| id | name | classes | camera | domain_tag |
|---|---|---|---|---|
| ROUTE-01 | College quad boundary-wire mowing round | route-following, grid-navigation | from directly above | `college_quad_robot_mower` |
| ROUTE-02 | Nursery piste grooming at dusk | route-following, directed-traversal | from a low three-quarter angle | `ski_piste_groomer_dusk` |
| ROUTE-03 | Community rink resurfacing lap | route-following | from directly above | `ice_rink_resurfacer_lap` |
| ROUTE-04 | Baggage tug on the apron service road | route-following, directed-traversal | from directly above | `airport_baggage_tug_apron` |
| ROUTE-05 | Narrowboat working a lock flight | route-following, directed-traversal | from the side at eye level | `canal_lock_flight_narrowboat` |
| ROUTE-06 | Tiled pool floor cleaning run | route-following, maze-solving | from directly above | `pool_floor_cleaner_run` |
| ROUTE-07 | Hull-cleaning crawler in dry dock | route-following, grid-navigation | from the side at eye level | `drydock_hull_crawler` |
| ROUTE-08 | Garden railway rockery line | route-following | from a low three-quarter angle | `garden_railway_rockery_line` |
| ROUTE-09 | Market-garden row weeding pass | route-following, grid-navigation | from directly above | `market_garden_weeding_robot` |
| ROUTE-10 | Rooftop solar array cleaning rail | route-following, grid-navigation | from directly above | `rooftop_pv_cleaning_robot` |
| ROUTE-11 | Container stack yard gantry | grid-navigation, directed-traversal | from directly above | `port_container_stack_gantry` |
| ROUTE-12 | Kerbside sweeping round | route-following | from a low three-quarter angle | `street_sweeper_kerb_route` |
| ROUTE-13 | Cable camera over a stadium infield | route-following | from directly above | `stadium_cable_camera_run` |
| ROUTE-14 | Model yacht on the boating pond | route-following | from directly above | `park_boating_pond_yacht` |
| ROUTE-15 | Fish pass on a river weir | directed-traversal, route-following | from directly above | `river_fish_pass_weir` |
| ROUTE-16 | Service locate flagged along a park verge | route-following, graph-connection | from directly above | `utility_locate_flags_verge` |
| ROUTE-17 | Cone taper on a carriageway closure | route-following, directed-traversal | from directly above | `lane_closure_cone_taper` |
| ROUTE-18 | Vineyard row pruning ties | route-following, graph-connection | from directly above | `vineyard_row_pruning_ties` |
| ROUTE-19 | Beach rake tractor on damp sand | route-following | from directly above | `beach_rake_tractor_sand` |
| ROUTE-20 | Livestock handling raceway | maze-solving, directed-traversal | from directly above | `livestock_handling_raceway` |
| ROUTE-21 | Hedge maze morning cut | maze-solving, route-following | from directly above | `hedge_maze_morning_cut` |
| ROUTE-22 | Micromouse competition maze | maze-solving, grid-navigation | from directly above | `micromouse_competition_maze` |
| ROUTE-23 | Tilt labyrinth with a glass marble | maze-solving, route-following | from directly above | `tilt_labyrinth_marble` |
| ROUTE-24 | Corn maze at harvest dusk | maze-solving | from directly above | `corn_maze_harvest_dusk` |
| ROUTE-25 | Tyre-wall kart circuit with a radio car | route-following, maze-solving | from directly above | `kart_circuit_tyre_walls` |
| ROUTE-26 | Mobile shelving stocktake run | maze-solving, grid-navigation | from directly above | `archive_mobile_shelving_run` |
| ROUTE-27 | Reedbed channel survey boat | maze-solving, graph-connection, route-following | from directly above | `reedbed_channel_survey_boat` |
| ROUTE-28 | Scrap yard alley handler | maze-solving, grid-navigation | from directly above | `scrapyard_alley_handler` |
| ROUTE-29 | Crazy golf hole with routed rails | maze-solving, route-following | from directly above | `crazy_golf_routed_rails` |
| ROUTE-30 | Underground car park one-way level | directed-traversal, grid-navigation, maze-solving | from a low three-quarter angle | `underground_carpark_one_way` |
| ROUTE-31 | Fulfilment floor drive unit | grid-navigation, directed-traversal | from directly above | `fulfilment_floor_drive_unit` |
| ROUTE-32 | Rooftop deck valet shuttle | grid-navigation | from directly above | `rooftop_deck_valet_shuttle` |
| ROUTE-33 | Patisserie depositor over shell rows | grid-navigation, route-following | from directly above | `patisserie_depositor_rows` |
| ROUTE-34 | Glasshouse propagation gantry | grid-navigation, route-following | from directly above | `glasshouse_propagation_gantry` |
| ROUTE-35 | Cellar bin-rack retrieval crane | grid-navigation | from the side at eye level | `wine_cellar_bin_crane` |
| ROUTE-36 | Sorting office pigeonhole carriage | grid-navigation, directed-traversal | from the side at eye level | `sorting_office_pigeonhole_carriage` |
| ROUTE-37 | Allotment plot irrigation boom | grid-navigation, route-following | from directly above | `allotment_plot_irrigation_boom` |
| ROUTE-38 | Mosaic floor conservation gantry | grid-navigation, graph-connection | from directly above | `mosaic_floor_conservation_gantry` |
| ROUTE-39 | Vertical farm rack shuttle | grid-navigation, directed-traversal | from the side at eye level | `vertical_farm_rack_shuttle` |
| ROUTE-40 | Ferry marshalling lanes | grid-navigation, directed-traversal | from directly above | `ferry_marshalling_lanes` |
| ROUTE-41 | Salt pan harvesting grid | grid-navigation, route-following | from directly above | `salt_pan_harvesting_grid` |
| ROUTE-42 | Supermarket aisle shelf scan | route-following, grid-navigation | from directly above | `supermarket_aisle_shelf_scan` |
| ROUTE-43 | Apiary hive grid inspection | grid-navigation, route-following | from directly above | `apiary_hive_grid_crawler` |
| ROUTE-44 | Nursery floor coding robot | grid-navigation, directed-traversal | from directly above | `nursery_coding_robot_carpet` |
| ROUTE-45 | Tidal oyster trestle grid | grid-navigation, route-following | from directly above | `tidal_oyster_trestle_grid` |
| ROUTE-46 | Machine room patch field | graph-connection, directed-traversal | from the side at eye level | `machine_room_patch_field` |
| ROUTE-47 | Polytunnel drip manifold runs | graph-connection | from directly above | `polytunnel_drip_manifold` |
| ROUTE-48 | Beer garden festoon rigging | graph-connection, directed-traversal | from a low three-quarter angle | `beer_garden_festoon_rigging` |
| ROUTE-49 | Embroidery eyelet joining | graph-connection | from directly above | `embroidery_eyelet_joining` |
| ROUTE-50 | Marina pontoon mooring lines | graph-connection | from directly above | `marina_pontoon_mooring_lines` |
| ROUTE-51 | Expedition wall route cord | graph-connection, route-following | from the side at eye level | `expedition_wall_route_cord` |
| ROUTE-52 | Espalier orchard wire tying | graph-connection | from the side at eye level | `espalier_orchard_wire_tying` |
| ROUTE-53 | Celebration cake piped linking | graph-connection, route-following | from directly above | `celebration_cake_piped_linking` |
| ROUTE-54 | Club layout point network | directed-traversal, graph-connection, route-following | from directly above | `club_layout_point_network` |
| ROUTE-55 | Parcel hub diverter run | directed-traversal, route-following | from directly above | `parcel_hub_diverter_run` |
| ROUTE-56 | Model town one-way system | directed-traversal, grid-navigation | from directly above | `model_town_one_way_system` |
| ROUTE-57 | Terminal travelator network | directed-traversal, route-following | from a low three-quarter angle | `terminal_travelator_network` |
| ROUTE-58 | Hatchery grading flume | directed-traversal | from directly above | `hatchery_grading_flume` |
| ROUTE-59 | Forest trail network dumper | directed-traversal, route-following, maze-solving | from a low three-quarter angle | `forest_trail_network_dumper` |
| ROUTE-60 | Harbour channel buoyage at dusk | directed-traversal, route-following | from the side at eye level | `harbour_channel_buoyage_dusk` |

---

## ROUTE-01 - College quad boundary-wire mowing round

`college_quad_robot_mower` - route-following, grid-navigation - *from directly above*

**Activity.** the dawn mowing round a robotic mower makes across a walled college lawn, held to its route by a buried boundary wire.

**Surface.** close-mown perennial ryegrass at 25 mm, dense enough to hold a wheel track for a few minutes; dew on the untouched half returns a broad soft sheen while the cut half reads matte, and a sunken drain cover and one bald patch break the rhythm near the west wall.

**Surround.** an enclosed quadrangle: knapped-flint walls on three sides over a stone plinth course, a gravel perimeter walk with a rolled steel edging strip, a wall-trained wisteria on wires, and a colonnade throwing hard shadow bars across the gravel but never onto the lawn.

**Lighting.** low early sun from the east at a grazing angle, so each wheel track casts its own thin shadow and the wet and dry halves of the lawn separate; open sky fills the shadows and no lamp appears.

**Active object.** a 34 cm-cut domestic robotic mower, roughly 600 x 440 x 250 mm, the size of a large cat lying down.

**Construction features.**
  - a floating cutting deck hung on a visible external pivot arm so the deck stands a few millimetres proud of the shell
  - three swinging razor blades on a slow disc, visible through the gap between deck and grass at the leading edge
  - two deeply lugged drive tyres at the rear and a single unfaired swivel caster at the nose
  - a bump-sensing outer shell separated from the chassis by a continuous 3 mm gap line, with a lift handle recessed into the tail
  - a pair of bare charging contact blades projecting under the nose

**Material response.** satin powder-coat on the shell, which holds its hue evenly at every angle, against matte carbon-black tyre rubber and the bright unpainted steel of the contact blades; wet grass films the lower shell and reads glossy where it does.

**Use marks.**
  - a green sap stain banded along the lower 15 mm of the shell where it brushes the sward
  - the two charging blades polished bright while the rest of the nose is dulled
  - a scuffed arc on the left bumper at wall height where it has felt its way along the flint

**Context props** (all outside the task envelope).
  - a charging dock hard against the flint wall on the gravel walk, outside the mown envelope
  - a cast-iron hose reel bracketed to the wall beyond the gravel
  - a stack of cut turf repair plugs on the gravel at the far corner
  - a galvanised clippings hopper standing on the walk, never on the grass
  - a low stone sundial on the far side of the perimeter walk

**Colour carriers.**
  - **red** - a red powder-coated mower shell, a stock domestic finish
  - **orange** - an orange-shelled municipal-spec machine, high-visibility by design
  - **yellow** - a yellow-shelled machine, the second stock fleet colour
  - **cyan** - a turquoise anodised deck trim ring, dyed rather than painted
  - **blue** - a blue powder-coated shell
  - **magenta** - a magenta shell from a consumer colour range
  - *unsupported here:* green
  - *note:* green is the ground here and can never be a tracked hue in this setting

**Fit conditions** (when this setting is and is not appropriate).
  - not for families whose abstract path has diagonal steps: a differential-drive mower pivots and drives straight, it does not travel obliquely
  - not where the abstract route crosses itself repeatedly, since fresh wheel tracks then record the whole route
  - not for families needing more than two tracked movers, since a second mower on one lawn has no reason to exist

**Answer-preservation risks.**
  - T29 - mown stripes or a fresh wheel track can trace the answer route before the clip plays; specify a uniformly mown sward, no stripe aligned to the solution, no persisting track
  - T23 - the drain cover and the bald patch must sit outside every cell the route touches
  - T13 - satisfied here: a differential-drive mower genuinely pivots on the spot, so 90 degree cell turns are legitimate
  - T30 - tyres and deck are black and untrackable; the tracked hue must be the powder-coated shell, the largest area seen from above

---

## ROUTE-02 - Nursery piste grooming at dusk

`ski_piste_groomer_dusk` - route-following, directed-traversal - *from a low three-quarter angle*

**Activity.** the last grooming pass of the evening on a beginners slope, a snowcat laying corduroy down a fixed line before the lifts close.

**Surface.** machine-made piste snow, wind-crusted and faintly blue in shade, holding crisp tiller corduroy ribs about 80 mm apart where it has been worked and a rougher scuffed surface where it has not; a shallow drift shoulder builds against the marker line.

**Surround.** an open beginners slope falling to a lift station of dark steel pylons and hanging chairs, a snow fence of slatted timber along the fall line, a spruce edge with snow-loaded branches, and a valley of blue haze beyond.

**Lighting.** late alpenglow from behind the ridge with the slope in cold blue shade and a warm rim on the machine roof, plus its own tungsten work lamps throwing two warm cones onto untouched snow.

**Active object.** a piste-grooming snowcat, roughly 6 m over the tiller with the cab shoulder about 3 m up.

**Construction features.**
  - wide rubber-padded steel tracks over five road wheels and an idler, with grouser bars that articulate visibly over the crown of a roller
  - a hydraulically raked front blade on twin rams with a wing hinge at each end
  - a rear tiller housing on a parallelogram linkage with the comb flap trailing behind it
  - a six-window glazed cab with a wiper arc, exterior mirror stalks and a roof lamp bar
  - an articulated centre pivot with hydraulic hoses looped across it

**Material response.** glossy automotive enamel on cab and bonnet against wholly matte black track rubber, oil-filmed chrome ram rods and clear polycarbonate lamp lenses; packed snow is slightly translucent and takes a blue bounce in shade.

**Use marks.**
  - polished bare steel on the leading 60 mm of the blade edge where snow has scoured the paint away
  - ice packed into the track grousers and hanging in beads under the tiller flap
  - grit haze on the lower cab glass confined to the wiper parking arc

**Context props** (all outside the task envelope).
  - a piste marker line of slender poles along the slope edge, clear of the graded envelope
  - a snow gun on its tower at the top of the slope, tilted and idle
  - a stack of rolled safety netting against the snow fence
  - a fuel bowser parked off-piste by the lift station
  - the lift station bullwheel and hanging chairs beyond the fence

**Colour carriers.**
  - **red** - the standard red cab-and-bonnet fleet enamel of an alpine groomer
  - **orange** - a municipal orange machine, and orange-flagged piste poles
  - **yellow** - a yellow resort machine
  - **green** - a green machine from a second operator
  - **blue** - a blue machine and blue-tipped poles marking an easy run
  - *unsupported here:* cyan, magenta
  - *note:* snow takes a blue cast in shade so a cyan mover loses separation from its own ground; magenta has no reason to exist on a piste

**Fit conditions** (when this setting is and is not appropriate).
  - not for grid or maze families: a machine of this length cannot take a 90 degree cell turn, and counterrotating its tracks to pivot tears the piste
  - not where the abstract route reverses, since a groomer backing up leaves an unexplained double corduroy
  - not where the answer depends on reading a hue in shadow, since the blue shade shift is large

**Answer-preservation risks.**
  - T13 - reserve for smooth, large-radius abstract paths; measure the tightest turn against the machine length first
  - T29 - corduroy already laid records where the machine has been, so lay it only where the abstract has already travelled at frame zero
  - T25 - alpenglow plus blue shade moves measured hue badly; keep the tracked body in the warm rim light
  - T21 - a low three-quarter view over a slope invites a drifting camera; the camera lock clause must be explicit

---

## ROUTE-03 - Community rink resurfacing lap

`ice_rink_resurfacer_lap` - route-following - *from directly above*

**Activity.** the between-periods flood at a community ice rink, the resurfacer walking its fixed spiral and laying a wet sheet behind it.

**Surface.** rink ice cut with hundreds of fine skate scars in the untreated half and a glassy wet film in the freshly flooded half, the painted blue line, red centre line and faceoff circles reading through from below, and a frosted kick-plate all round.

**Surround.** a small-town arena: dasher boards with acrylic screens above them, a players gate hinged open, tiered timber seating in shadow, an overhead truss with lamp arrays, and a scoring clock hood high on the end wall with a dark blank face.

**Lighting.** cold overhead metal-halide arrays throwing broad soft pools that double as bright smears in the wet film, so the flooded band reads mirror-glossy and the cut band reads chalky.

**Active object.** an ice resurfacer about 4 m long, the seat empty and the machine walking under its own control.

**Construction features.**
  - a snow tank body with a top-hinged dump door and a visible hydraulic ram
  - a full-width conditioner housing at the rear with a blade holder, a squeegee lip and a towel roller behind it
  - an auger tunnel across the front face with its drive chain and sprocket exposed at one end
  - four studded ice tyres on unfaired hubs, the front pair steered on a visible track rod
  - a water tank with an amber sight tube on the flank and a brass drain cock at its base

**Material response.** enamel on the tank body reflecting the arrays as soft rectangles, bare chain and sprocket steel bright with oil, a translucent amber sight tube, and ice giving a true mirror return in the flooded band only.

**Use marks.**
  - ice scale crusted white around the conditioner mouth and along the squeegee lip
  - tyre studs polished bright at their tips while the tread rubber stays dull
  - a drip stain running from the brass drain cock down the flank

**Context props** (all outside the task envelope).
  - a rubber-lined machine gate open in the dasher boards at the far end, outside the traced route
  - a goal frame stood on its side against the boards
  - a stack of rink barriers behind the boards
  - a hose coil hung on the wall by the gate
  - the players gate hinged open beyond the boards

**Colour carriers.**
  - **red** - a red-liveried resurfacer body, and the red centre line under the ice
  - **orange** - an orange machine body
  - **yellow** - a yellow machine body
  - **green** - a green machine body
  - **blue** - a blue machine body, and the blue line under the ice
  - *unsupported here:* cyan, magenta
  - *note:* rink line paint is standardised red and blue, and those lines are static ground, so a mover taking either hue needs an explicit separation check

**Fit conditions** (when this setting is and is not appropriate).
  - not for grid or maze families: a steered four-wheel machine cannot make a cell-to-cell right angle
  - not where the abstract route revisits a cell, since the wet band would already be there
  - not for families with more than one mover, since a second resurfacer on one sheet is implausible

**Answer-preservation risks.**
  - T29 - the flooded band is a permanent record of the route and must trail the machine, never precede it
  - T13 - the turning circle must be checked against the abstract path before use
  - T22 - wet ice is a real mirror and will duplicate the machine as a second blob of its hue; specify a broken matte film rather than a full mirror
  - T24 - the red centre line and blue line are large saturated static areas; a red or blue mover needs its hue tolerance checked against them

---

## ROUTE-04 - Baggage tug on the apron service road

`airport_baggage_tug_apron` - route-following, directed-traversal - *from directly above*

**Activity.** a baggage tug running a train of dollies from the belt hall to a stand, keeping inside the painted service road that rings the apron.

**Surface.** worn concrete apron slabs with expansion joints filled by black sealant, painted service-road edge lines and a lead-in line, rubber deposits and fuel ghosting in the traffic lane, and a shallow drainage channel crossing one slab run.

**Surround.** an airfield apron: a stand with the jet bridge folded back, ground power and air units on their chocks, a fuel hydrant pit cover flush in the concrete, a grass strip with approach lighting beyond the perimeter road, terminal glazing across the way.

**Lighting.** flat overcast daylight with a second lower contribution from apron flood masts, so the painted lines read clean and the concrete keeps its grey without hotspots.

**Active object.** a baggage tug about 3 m long and 1.5 m wide, towing two flatbed dollies.

**Construction features.**
  - a full roll cage over the open cab with a canvas roof panel laced to it
  - a heavy tow pintle hook at the tail with its safety pin on a chain
  - solid-tyred wheels on unpainted steel rims with lifting eyes visible
  - a front bumper bar standing clear of the body on two brackets
  - a beacon on a spring stalk above the cage

**Material response.** single-colour industrial enamel over steel, deliberately matte so it holds hue under the flood masts, against black solid tyres, galvanised bumper brackets and a translucent amber beacon dome.

**Use marks.**
  - paint chipped back to primer on the corners of the front bumper bar
  - a polished band in the pintle hook throat where the dolly eyes ride
  - black rubber transfer on the lower body panel behind each rear wheel

**Context props** (all outside the task envelope).
  - a chock pair lying against the stand line, clear of the service road
  - a ground power unit parked on the far side of the stand
  - an empty container dolly parked nose-in beyond the road edge
  - a windsock on its mast at the apron boundary
  - a fire extinguisher trolley at the stand head, outside the driven lane

**Colour carriers.**
  - **red** - a red fire-service liveried tug
  - **orange** - an orange ground-handling livery, the commonest apron colour
  - **yellow** - a yellow ground-handling livery and the yellow lead-in line
  - **green** - a green handler livery
  - **cyan** - the blue-cyan of an inset taxiway edge light lens, a colour fixed by international rule
  - **blue** - a blue handler livery
  - *unsupported here:* magenta
  - *note:* the yellow lead-in line is a large static saturated stripe; a yellow mover must be separated from it or the line repainted white for that variant

**Fit conditions** (when this setting is and is not appropriate).
  - not for maze families: apron service roads are wide and few, and a tight corridor network has no aviation analogue
  - not for families whose mover must reverse direction on the spot
  - strong for directed families because the service road and lead-in lines are genuinely one-way markings

**Answer-preservation risks.**
  - T13 - an articulated tug with two dollies cannot take a right-angle corner; use only for smooth routes
  - T23 - chocks, hydrant covers and the extinguisher trolley must be outside the driven envelope, since any one closes a lane
  - T26 - stand numbers and registrations are text and are banned; specify plain painted lines and blank signage faces
  - T24 - a second tug or a second amber beacon adds a blob of a tracked hue

---

## ROUTE-05 - Narrowboat working a lock flight

`canal_lock_flight_narrowboat` - route-following, directed-traversal - *from the side at eye level*

**Activity.** a narrowboat working up a staircase of locks, held to the channel because the channel is the only water there is.

**Surface.** canal water, dark green-brown and nearly opaque, with a slow surface skin carrying drifting seed and a pollen slick along the lee bank; the boat throws a low shouldered bow wave and a flat scar behind the stern.

**Surround.** a lock flight in a cut: brick and blue-engineering chamber walls with a ladder recess, balance beams over the gates with painted wooden ends, a paved towpath worn hollow along the line of travel, a lock-keepers hut with a slate roof, hawthorn hedging above the coping.

**Lighting.** broken sunlight through canopy leaves, so mobile dapple runs across the hull and the water carries a broken specular; the brick chamber sits in cool shade and the towpath in warm light.

**Active object.** a traditional-livery narrowboat, 17 m long and 2.1 m in the beam, with about 600 mm of freeboard.

**Construction features.**
  - a long steel hull with a pronounced bow rake, a rubbing strake running the full length and a flat counter at the stern
  - brass-ringed portholes and framed cabin side windows with visible glazing bars
  - two mushroom roof vents and a stove chimney with a chain collar
  - rope fenders hung at bow and stern and a button fender on the counter
  - a tiller bar socketed into the rudder post with the swan-neck visible

**Material response.** high-gloss coach enamel on the cabin sides against matte bitumen blacking below the rubbing strake, polished brass rings and tarred hemp fenders that drink light entirely; the water returns a broken wind-ruffled reflection rather than a mirror.

**Use marks.**
  - rust weeping in a thin line under each porthole ring
  - blacking scuffed to bare steel along the rubbing strake where it has kissed the chamber wall
  - a green algal band along the waterline, heavier at the stern

**Context props** (all outside the task envelope).
  - a windlass hooked over a balance beam on the towpath, outside the channel
  - mooring bollards set into the coping ahead of the chamber
  - a coil of mooring line on the towpath edge
  - a lock-keepers hut with its door shut, beyond the coping
  - a life ring on a post at the chamber head

**Colour carriers.**
  - **red** - traditional canal livery red on the cabin side panels
  - **orange** - the ochre-orange of a traditional panel scheme
  - **yellow** - buttercup yellow coachlining and panel infill
  - **green** - the classic bottle-green cabin side
  - **blue** - a deep royal blue cabin side
  - *unsupported here:* cyan, magenta
  - *note:* canal livery is a trade tradition with a fixed palette; a cyan or magenta boat destroys the reason the scene reads as real

**Fit conditions** (when this setting is and is not appropriate).
  - not for grid, maze or any family needing a pivot: a displacement hull cannot translate sideways or turn inside its own length
  - not where two movers must pass each other, since a lock chamber holds one boat
  - use for smooth single-route families and for directed families where the flight sets the direction

**Answer-preservation risks.**
  - T13 - a 17 m hull has an enormous turning radius, so any abstract corner rules this setting out
  - T22 - even a ruffled canal returns a coloured reflection of the hull that can read as a second object of the tracked hue
  - T29 - the open or closed state of the gates ahead announces where the boat is going; keep every gate in the same state
  - T32 - the boat must not be scaled down beside full-size lock furniture, or the scene reads as a model

---

## ROUTE-06 - Tiled pool floor cleaning run

`pool_floor_cleaner_run` - route-following, maze-solving - *from directly above*

**Activity.** the scheduled cycle of a robotic pool cleaner crawling a domestic pool floor before the covers come off.

**Surface.** a pool floor of 25 mm glass mosaic in a single field colour with pale grout lines forming a fine regular lattice, seen through 1.4 m of still water so a caustic net plays across it; a darker band marks the slope to the deep end and the main drain grille sits flush.

**Surround.** a walled garden pool: a coping course of sawn limestone, a tiled surround with a drainage channel, loungers folded and stacked against the wall, clipped box hedging on two sides, and a pump housing with louvred doors.

**Lighting.** high sun through still water, so a mobile caustic net crosses everything on the floor and the cleaner carries its own moving highlight; the surround sits in hard light and the floor in cooler filtered light.

**Active object.** a tracked robotic pool cleaner, roughly 400 x 350 x 280 mm, working hard against the floor.

**Construction features.**
  - two continuous rubber tracks over visible drive sprockets, with individual cleats articulating over the front idler
  - a top intake grille with a latched filter hatch beside it
  - a pair of front scrubbing rollers with helical bristle rows
  - a floating cable leaving the top on a swivel so it twists rather than winds up
  - moulded side handles and a bump skirt around the lower body

**Material response.** matte ABS shell which holds hue through the water column, black track rubber, bright stainless sprocket faces and a translucent hatch lens; every surface carries the moving caustic net, so specular is broken rather than mirrored.

**Use marks.**
  - a chalky scale line along the lower skirt where it rides the floor
  - bristle rows worn short at the outer ends of each roller
  - the cable jacket kinked where it leaves the swivel

**Context props** (all outside the task envelope).
  - a telescopic skimmer pole laid on the surround beyond the coping
  - a folded pool cover on its reel at the far end
  - a stack of two loungers against the wall
  - the pump housing with louvred doors beyond the surround
  - a limestone step into the shallow end, outside the cleaned envelope

**Colour carriers.**
  - **red** - a red-shelled model, unusual but sold
  - **orange** - an orange-shelled model
  - **green** - a green-shelled model
  - **cyan** - a turquoise shell, a real product colour, or a turquoise mosaic field when the mover is not blue
  - **blue** - the standard blue cleaner shell, which is what these machines are actually made in
  - *unsupported here:* yellow, magenta
  - *note:* the mosaic floor is a huge saturated field; whichever hue it takes is unavailable to any tracked element, and blue or cyan can serve only one of the two

**Fit conditions** (when this setting is and is not appropriate).
  - not for families needing a fast mover, since a pool cleaner crawls and the generator tends to invent speed
  - not where the tracked hue is in the same family as the pool floor
  - good for gentle corners or a wide-corridor maze, where the corridor is at least twice the machine width

**Answer-preservation risks.**
  - T30 - through 1.4 m of water a dark shell reads near-black; the shell must be strongly saturated or the clip is unmeasurable
  - T25 - the water column shifts every hue toward cyan-blue; check the shift before choosing the tracked hue
  - T29 - a cleaned track against a dusted floor records the route, so specify a uniformly clean floor
  - T13 - a tracked machine pivots by counterrotating, which is legitimate, but the pivot must be slow

---

## ROUTE-07 - Hull-cleaning crawler in dry dock

`drydock_hull_crawler` - route-following, grid-navigation - *from the side at eye level*

**Activity.** a magnetic crawler washing a ship hull plate by plate in dry dock, working a fixed lane pattern down the shell plating.

**Surface.** the ship side shell: welded steel plates with proud seam beads on a strake pattern, a boot-top stripe, weld runs and a fouling line, chalky anti-fouling below and satin enamel above; the plate seams give a real countable rectangular field.

**Surround.** a dry dock: stepped concrete altars down to the dock floor, keel blocks under the hull, a staging tower on castors, hoses and an air line looping down from the dock top, and the caisson gate at the far end.

**Lighting.** flat maritime overcast plus two portable flood heads on the dock wall raking across the plating, which throws every weld seam and dent into relief and separates washed plating from unwashed.

**Active object.** a magnetic wheeled hull crawler, about 700 x 550 x 300 mm, hanging on a vertical steel wall.

**Construction features.**
  - four magnetic wheels with bright machined rims and a visible air gap to the plate
  - a water swivel and lance shroud on the underside with the spray fan escaping at its edges
  - a control umbilical of hose and cable leaving the tail through a strain-relief boot
  - a lifting bail across the top with a recovery line shackled to it
  - an inclinometer housing and a bumper frame standing proud of the shell

**Material response.** two-pack enamel on the crawler holding a saturated hue against grey plating, machined aluminium wheel rims, black hose, and a wet band of plating that reads mirror-dark beside chalky dry anti-fouling.

**Use marks.**
  - rust bloom transferred onto the crawler bumper frame at its lowest corner
  - the wheel rims polished bright at the contact band and dull elsewhere
  - salt crust dried in a fan behind the lance shroud

**Context props** (all outside the task envelope).
  - a staging tower on castors standing on the dock altar, clear of the washed lanes
  - a coiled pressure hose on the dock top
  - keel blocks under the hull at the dock floor
  - a portable flood head on a tripod at the dock wall
  - a drain grating in the dock floor below the work

**Colour carriers.**
  - **red** - a red crawler body, or the classic red anti-fouling below the boot top as a static field
  - **orange** - a safety-orange crawler body
  - **yellow** - a yellow crawler body, the commonest for visibility on grey steel
  - **green** - a green crawler body
  - **blue** - a blue crawler body
  - *unsupported here:* cyan, magenta
  - *note:* if the anti-fouling is red then a red mover is unusable; specify black or grey anti-fouling instead

**Fit conditions** (when this setting is and is not appropriate).
  - not for families with a free-falling or ballistic component, since the crawler is magnetically held
  - excellent where the abstract grid is a rectangular field, because the plate seams already are one
  - not where more than two movers are needed

**Answer-preservation risks.**
  - T30 - grey plating and a grey machine is the classic unmeasurable pairing; the crawler must be strongly saturated
  - T29 - washed plates stay visibly wet and record the route; only plates already behind the machine at frame zero may be wet
  - T23 - the umbilical must never cross a lane the machine has still to visit, or it reads as a barrier
  - T13 - a four-magnet crawler skids rather than pivots, so use gentle turns or accept a wide arc

---

## ROUTE-08 - Garden railway rockery line

`garden_railway_rockery_line` - route-following - *from a low three-quarter angle*

**Activity.** a garden-scale live-steam locomotive being run in around a rockery circuit after a winter rebuild.

**Surface.** a granite-chipping ballast shoulder carrying brass rail on stained hardwood sleepers, the chippings sharp-edged and dusty, the railheads polished to a bright continuous line by running while web and foot stay dull and weathered.

**Surround.** a suburban rockery: alpine planting in gritty scree pockets, a dwarf conifer, a low retaining wall of stacked slate pieces, a lawn edge beyond, and a small timber loco shed with its doors hooked open at the circuit head.

**Lighting.** bright hazy garden daylight with soft-edged shadows, enough to make the polished railhead a continuous highlight line and to let steam read against the dark conifer.

**Active object.** a 16 mm-scale live steam 0-4-0 tank locomotive, about 300 mm over buffers.

**Construction features.**
  - a boiler barrel with a visible lap seam and riveted bands, a dome and a whistle standing proud
  - outside cylinders with slide bars and a connecting rod that swings visibly with the wheels
  - spoked driving wheels with counterweights and a brass tyre edge
  - a hinged smokebox door with a dart handle and a visible hinge strap
  - sprung buffers on shanks and a screw coupling hanging from the hook

**Material response.** brushed brass fittings and lined enamel on the tanks against soot-black smokebox paint; live steam adds a real translucent plume; ballast is entirely matte and railhead entirely specular, the strongest material contrast in the scene.

**Use marks.**
  - heat bloom discolouring the enamel immediately behind the smokebox
  - oil weeping from the axle boxes and gathering grit along the frame lower edge
  - buffer heads polished bright only in the centre

**Context props** (all outside the task envelope).
  - a loco shed with doors hooked open at the circuit head, off the ballast
  - a water can standing on the retaining wall
  - a rail-cleaning block resting on scree beyond the sleeper ends
  - a low signal post with its arm down, planted outside the ballast shoulder
  - a stack of spare sleepers against the retaining wall

**Colour carriers.**
  - **red** - the lined crimson-lake livery of a small tank engine
  - **orange** - an industrial orange works livery
  - **yellow** - a yellow contractors livery
  - **green** - the classic lined green tank engine livery
  - **blue** - a lined blue livery, a real preserved-railway scheme
  - *unsupported here:* cyan, magenta
  - *note:* railway liveries are trade-standard; cyan and magenta do not occur and would break the reason the object reads as a locomotive

**Fit conditions** (when this setting is and is not appropriate).
  - not for grid or maze families: a locomotive can only go where rail goes, and rail has a minimum radius
  - not for families whose mover must stop and reverse without a reason
  - use where the abstract route is a single smooth curve with a start and a rest point

**Answer-preservation risks.**
  - T13 - track radius is a hard physical constraint and the abstract curve must be checked against it
  - T32 - a 300 mm locomotive beside full-size alpine planting is a scale trap; fix the scale anchor as the sleeper length and check every prop against it
  - T26 - number plates and works plates are text and must be specified away
  - T22 - the polished railhead returns a coloured reflection of the boiler that can read as a second blob

---

## ROUTE-09 - Market-garden row weeding pass

`market_garden_weeding_robot` - route-following, grid-navigation - *from directly above*

**Activity.** a lightweight weeding robot walking a salad bed, straddling one row at a time and stepping across to the next at the headland.

**Surface.** a raked seed bed of dark friable tilth in raised beds, the rows reading as evenly spaced lines of seedlings with compacted paler wheeling strips between them; a dried crust on the ridge crowns and damp soil in the wheel ruts.

**Surround.** a market garden: an alder windbreak along the north side, a polytunnel with its door rolled up at the far end, a standpipe with coiled layflat hose, a stack of empty harvest crates at the headland, and a grass access strip.

**Lighting.** clear midday sun almost overhead, so rows cast short shadows and the tilth reads as fine random relief; the machine casts a compact shadow directly beneath it.

**Active object.** a light autonomous weeding robot on a straddle frame, about 1.8 m across and 1.2 m tall.

**Construction features.**
  - a straddle frame of square-section tube with corner gussets and bolt-through joints
  - four independently steered wheel legs with the steering motor visible at the top of each
  - a toolbar slung under the frame carrying hoe blades on spring tines
  - a camera mast with a shade hood at the frame centre
  - a battery box slung between the rear legs with a latch and a vent grille

**Material response.** powder-coated tube frame holding one strong hue, matte agricultural tyre rubber, unpainted galvanised toolbar and a matte black camera hood; wet soil clings to the tyre lugs and reads glossy where fresh.

**Use marks.**
  - soil packed into the tyre lugs and flung in a fan onto the inside of each leg
  - hoe blades polished bright on their working faces and rusty on their backs
  - paint worn through to galvanising on the toolbar clamp lands

**Context props** (all outside the task envelope).
  - a stack of empty harvest crates at the headland, off the beds
  - a standpipe with coiled layflat hose at the field edge
  - a hedge-side irrigation reel on its trolley
  - the polytunnel door rolled up at the far end
  - a line of bird-scare tape on canes along the windbreak

**Colour carriers.**
  - **red** - a red powder-coated frame, a farm-machinery convention
  - **orange** - an orange frame, the commonest colour for field robots on safety grounds
  - **yellow** - a yellow frame
  - **cyan** - a turquoise anodised toolbar clamp set, dyed metal rather than paint
  - **blue** - a blue frame, a second machinery-trade convention
  - **magenta** - a magenta crop-row marker disc on the toolbar
  - *unsupported here:* green
  - *note:* the crop is green and covers most of the frame, so a green tracked element cannot be separated from it

**Fit conditions** (when this setting is and is not appropriate).
  - not where the abstract route needs a fast mover
  - good for grid families because beds and rows are already a countable orthogonal lattice
  - not where the mover must leave the bed system, since a straddle frame is tied to the row spacing

**Answer-preservation risks.**
  - T29 - hoed ground looks different from unhoed ground and records the route; the whole bed must read as worked
  - T23 - the reel, crates and hose must stay on the headland, since any of them in a bed deletes a cell
  - T13 - four independently steered legs can crab and pivot, so orthogonal cell steps are defensible here
  - T30 - the crop canopy is a large green field and a green mover is unmeasurable in it

---

## ROUTE-10 - Rooftop solar array cleaning rail

`rooftop_pv_cleaning_robot` - route-following, grid-navigation - *from directly above*

**Activity.** an automatic cleaning robot running the length of a rooftop solar array before the summer yield check, parking at the end of each row.

**Surface.** a field of framed photovoltaic modules in rows: dark blue-black cells in a visible 6 x 10 lattice behind glass, silver busbars, anodised frames making a crisp rectangular grid, and a dry pollen film on unwashed modules against clean wet glass behind the machine.

**Surround.** a flat industrial roof: a single-ply membrane with welded seams and ballast pavers at the perimeter, a parapet with a coping, air-handling units on frames, a cable tray run on blocks, and a service ladder cage at one corner.

**Lighting.** high sun with a slight haze, so module glass returns a broad soft sheen rather than a hard mirror and the anodised frames edge-light into bright lines.

**Active object.** an array-cleaning robot about 1.2 m across the brush, riding the module frame edges.

**Construction features.**
  - a helical brush drum across the full width with visible bristle rows and end bearings
  - two guide rollers per side gripping the anodised module frame, on a sprung tension arm
  - a water bar above the brush with a line of nozzle bosses
  - a drive belt and pulley exposed on one end plate
  - a lifting handle and a battery tray with a hinged lid on the top face

**Material response.** powder-coated end plates and shroud holding a saturated hue against dark cell glass and silver-anodised frames; brush bristles are matte and slightly translucent, and washed glass gives a specular band that dusty glass does not.

**Use marks.**
  - bristle ends splayed and shortened at the two outer rows
  - a pale mineral scale line along the water bar under each nozzle boss
  - guide rollers polished glassy on their running faces

**Context props** (all outside the task envelope).
  - an air-handling unit on its frame beyond the array, outside every row
  - a cable tray run on blocks along the parapet
  - a ballast paver walkway at the array edge
  - a service ladder cage at the roof corner
  - a coiled wash hose on a wall reel at the parapet

**Colour carriers.**
  - **red** - a red powder-coated shroud
  - **orange** - an orange shroud, common for roof-visible plant
  - **yellow** - a yellow shroud
  - **green** - a green shroud
  - **cyan** - a turquoise anodised frame trim or roller set, teal being a stock anodising dye
  - **magenta** - a magenta anodised end cap
  - *unsupported here:* blue
  - *note:* the cell field is a large dark blue area, so a blue tracked object loses separation from it

**Fit conditions** (when this setting is and is not appropriate).
  - not for maze families, since an array has rows and no corridors
  - excellent for grid families: the module lattice is genuinely countable and orthogonal
  - not where the mover must leave the plane of the array

**Answer-preservation risks.**
  - T29 - washed modules read wet and glossy, recording the route; keep the wash state uniform or confined to rows already passed at frame zero
  - T30 - the dark cell field swallows an unsaturated machine, so the shroud hue must be strong
  - T22 - module glass is a real reflector and will return sky and machine; specify hazed non-mirror glass
  - T13 - a rail-guided machine cannot pivot, so use for row-and-step routes only

---

## ROUTE-11 - Container stack yard gantry

`port_container_stack_gantry` - grid-navigation, directed-traversal - *from directly above*

**Activity.** a rail-mounted gantry crane working a container stack, moving its trolley over the block to lift one box from its slot.

**Surface.** the top plane of a container stack: corrugated box roofs in a dense orthogonal block with visible corner castings, lashing bridges between rows, a service lane of asphalt with painted slot lines between blocks, and standing rainwater in a few roof pans.

**Surround.** a container terminal: the crane portal legs and rails down each side of the block, a reach stacker parked at the block end, a lighting mast, a chain-link boundary with a rail siding beyond, a quay crane silhouette on the skyline.

**Lighting.** flat coastal overcast with a cool cast, so box colours read at full saturation without hotspots and the corrugations give a fine regular shadow rhythm.

**Active object.** the gantry trolley and its spreader, the spreader about 12 m long, running on the crane girder over the stack.

**Construction features.**
  - a spreader frame with four twistlock cones at the corners and their indicator arms
  - four hoist ropes reeved to the trolley with visible sheaves
  - a trolley with flanged wheels on the girder rail and a festoon cable loop
  - a machinery house on the trolley deck with a louvred vent face
  - a walkway with a tubular handrail around the spreader head

**Material response.** marine enamel on the spreader against galvanised walkway grating and bright wire rope; container roofs are chalky oxidised enamel that holds strong hue without gloss, which is exactly what a hue gate wants.

**Use marks.**
  - paint scuffed to primer on the spreader corner guides where they have landed on castings
  - rust streaking below each corner casting on the boxes
  - twistlock cones polished bright on their cam faces

**Context props** (all outside the task envelope).
  - a reach stacker parked at the block end, off the stack
  - a lighting mast beyond the crane rail
  - a stack of empty timber dunnage at the service lane edge
  - a chain-link boundary fence with a rail siding beyond
  - a buffer stop at the far end of the crane runway

**Colour carriers.**
  - **red** - a red container roof, a standard shipping-line colour
  - **orange** - an orange box roof
  - **yellow** - a yellow box roof
  - **green** - a green box roof
  - **blue** - a blue box roof, the single commonest
  - **magenta** - a magenta-pink box roof, unusual but real on some leasing fleets
  - *unsupported here:* cyan
  - *note:* shipping-line liveries do not include a true cyan; if the family needs one, carry it on an anodised spreader guide rather than a box

**Fit conditions** (when this setting is and is not appropriate).
  - not for maze families, since a stack has no corridors
  - ideal for grid families: the slot layout is a true countable lattice and the crane genuinely moves on two orthogonal axes
  - not where the mover must travel diagonally

**Answer-preservation risks.**
  - T13 - a gantry moves only along its two axes, a perfect match for orthogonal cell steps and a total mismatch for a diagonal one
  - T24 - many boxes share a small palette, so a tracked box hue will be duplicated across the stack unless the block is specified as a single-colour field with one distinct box
  - T26 - container numbers, line names and placards are text and must be specified away entirely
  - T23 - lashing bridges and dunnage must not sit over a slot the route uses

---

## ROUTE-12 - Kerbside sweeping round

`street_sweeper_kerb_route` - route-following - *from a low three-quarter angle*

**Activity.** an early sweeping round along a suburban kerb line, the machine holding the gutter and lifting its brushes at each dropped crossing.

**Surface.** a granite kerb and the asphalt gutter beside it: a seam of grit and leaf litter in the channel, a tar band along the road joint, and a swept strip behind the machine a shade darker and cleaner than the unswept strip ahead.

**Surround.** a residential street: brick garden walls with iron gates, a street tree in a grille pit, a pillar post box, a parked car half in frame beyond the sweeping line, a low hedge run with a gap at a driveway.

**Lighting.** early side sun down the street, raking along the kerb face so gutter litter casts long thin shadows and the wet swept strip gives back a soft sheen.

**Active object.** a compact municipal road sweeper about 4.5 m long with a 1.2 m suction mouth.

**Construction features.**
  - twin gutter brushes on angled hubs with individual bristle bundles and a lift ram at each
  - a suction mouth on skids with a rubber flap curtain along its trailing edge
  - a hopper body with a tipping hinge at the rear and a sight window in the flank
  - a glazed cab with mirror arms on tubular stalks and a roof beacon bar
  - a water tank with a filler neck and a strainer basket visible under its cap

**Material response.** gloss fleet enamel on hopper and cab against matte rubber flap curtain, bright unpainted brush hub steel and the dull black of wet asphalt; a wet swept strip is the scene's only mirror.

**Use marks.**
  - gutter-brush bristles worn to a taper on the outer ends of both heads
  - a grit-blasted band on the hopper lower flank behind the suction mouth
  - paint polished off the suction mouth skids

**Context props** (all outside the task envelope).
  - a pillar post box on the pavement behind the kerb, clear of the swept line
  - a street tree in its grille pit
  - a wheeled bin standing against a garden wall, off the carriageway
  - an iron gate in a brick wall
  - a gully grating in the kerb line ahead of the machine

**Colour carriers.**
  - **red** - a red contractor livery
  - **orange** - municipal orange, overwhelmingly the commonest sweeper livery and the reason the object reads instantly
  - **yellow** - a yellow municipal livery
  - **green** - a green municipal livery, common for parks fleets
  - **blue** - a blue contractor livery
  - *unsupported here:* cyan, magenta
  - *note:* fleet colour is a trade convention; the amber beacon is also a fixed saturated orange the tracked hue must be separated from

**Fit conditions** (when this setting is and is not appropriate).
  - not for grid or maze families: a steered chassis with a real turning circle cannot take a cell corner
  - not where the mover must reverse, since a sweeper reversing is a different operation
  - use for a single smooth route with a clear stop

**Answer-preservation risks.**
  - T29 - the swept strip records the route exactly and must trail the machine, never run ahead
  - T13 - check the abstract corner radius against a 4.5 m wheelbase before use
  - T24 - the amber beacon is a saturated orange source; an orange mover needs its separation checked
  - T23 - the wheeled bin and the gully grating must sit outside the swept envelope

---

## ROUTE-13 - Cable camera over a stadium infield

`stadium_cable_camera_run` - route-following - *from directly above*

**Activity.** a cable-suspended camera pod running its rehearsed line over an athletics infield before an evening meeting.

**Surface.** the infield from above: a mown grass oval with alternating roller bands, the red-brown polymeric running track ringing it with white lane lines, a long-jump runway and sand pit, and the throwing circles reading as pale discs.

**Surround.** an athletics stadium: a single covered stand with a truss roof, floodlight masts at the corners, tiered open seating on three sides, a scoreboard hood with a dark blank face, and cable anchor towers at two corners with their winches.

**Lighting.** late-afternoon sun low enough to lay mast shadows across the track but not the infield, with the first floodlights coming up, so the grass keeps its colour and the pod carries a warm rim.

**Active object.** a cable-suspended camera pod on a four-rope rig, the pod about 900 mm long.

**Construction features.**
  - a two-axis gimbal yoke with a counterweight arm, the camera hanging inside it
  - a rope carriage above with four grooved sheaves and a guard plate over each
  - a lens hood with a machined ring and a matte shade
  - cooling slots along the pod flank with a fan grille behind them
  - a safety strop shackled from the carriage to the pod body

**Material response.** anodised aluminium carriage with a visibly brushed grain under the dye, a matte non-reflective pod shell, a glass lens front returning one hard highlight, and thin steel rope catching a single bright line.

**Use marks.**
  - rope grooves worn shiny in the sheave throats
  - the lens hood shade felt rubbed bald at one edge
  - anodising faded along the carriage top face where it sits in the sun

**Context props** (all outside the task envelope).
  - a cable anchor tower with its winch at the stadium corner, far outside the flight line
  - a hurdle stack on the infield edge
  - a starting-block trolley parked on the track apron
  - a floodlight mast beyond the stand
  - a rolled protective cover at the throwing circle

**Colour carriers.**
  - **red** - a red anodised carriage, with the red-brown track surface as a static field
  - **orange** - an orange anodised carriage
  - **yellow** - a yellow anodised carriage
  - **cyan** - a teal anodised carriage, a stock dye
  - **blue** - a blue anodised carriage
  - **magenta** - a magenta anodised carriage, also a stock dye
  - *unsupported here:* green
  - *note:* anodising dye is why this setting carries cyan and magenta honestly; green is the infield and is unavailable

**Fit conditions** (when this setting is and is not appropriate).
  - not for grid or maze families, since a rope rig has no cells and no corridors
  - not where the mover must stop abruptly, since a suspended pod swings
  - good for a single smooth aerial route above a static scene

**Answer-preservation risks.**
  - T21 - a flying camera pod invites the generator to move the observing camera too; the camera lock clause is critical here
  - T32 - the pod is small against a stadium and must still occupy the abstract element's pixel footprint or it disappears
  - T26 - the scoreboard must be specified dark and blank, since any digit is banned
  - T30 - a matte black pod is untrackable, so the anodised carriage must carry the hue and must read at delivered size

---

## ROUTE-14 - Model yacht on the boating pond

`park_boating_pond_yacht` - route-following - *from directly above*

**Activity.** a radio-sailing club running a practice leg across a municipal boating pond, the yacht holding one tack between two marks.

**Surface.** still pond water over a pale concrete basin, dark green-grey with a fine cats-paw ripple in patches and glassy calm elsewhere, a scum line of pollen along the lee edge, the basin floor faintly visible in the shallows, and a thin V of wake behind the hull.

**Surround.** a municipal park: a coped concrete basin edge with a low railing, a gravel walk, plane trees with mottled bark, an open-sided shelter with a pitched roof, and a bandstand roof beyond the trees.

**Lighting.** bright overcast, so the water reads as a soft grey field with no hard sky reflection and the sail keeps an even tone across its whole area.

**Active object.** a one-metre class radio yacht, hull 1 m long with a 1.5 m rig.

**Construction features.**
  - a fin keel with a torpedo bulb visible through the water and a rudder on a separate post
  - a deck with a hatch, a mast step and a boom vang tackle
  - sail panels with visible seam lines, batten pockets and a sail window
  - shroud wires to chainplates with bottlescrews
  - a bow bumper and a transom drain bung

**Material response.** glossy gel-coated hull, matte sailcloth holding a flat even hue, fine bright rigging wire, and a water surface that is part mirror and part matte where the ripple runs.

**Use marks.**
  - a scuff band on the bow bumper from launching against the coping
  - a crease line in the sail at the tack
  - waterline algae on the gel coat, heavier to leeward

**Context props** (all outside the task envelope).
  - a pair of marker buoys anchored outside the sailed leg
  - a launching trolley resting on the coping
  - an open-sided park shelter beyond the walk
  - a railing run along the pond edge
  - a duck raft moored in the far corner, well outside the leg

**Colour carriers.**
  - **red** - a red sail panel or a red gel-coated hull
  - **orange** - an orange sail panel
  - **yellow** - a yellow sail panel
  - **green** - a green hull
  - **cyan** - a cyan sail panel, also standard sailcloth
  - **blue** - a blue hull
  - **magenta** - a magenta sail panel, common in racing sailcloth
  - *note:* dyed sailcloth is why this setting carries the full gamut honestly

**Fit conditions** (when this setting is and is not appropriate).
  - not for grid, maze or any family requiring a pivot or a right-angle turn: a sailing hull can do neither
  - not where the route must run directly into the implied wind
  - best for one smooth leg with a defined start and finish

**Answer-preservation risks.**
  - T13 - a keelboat has a wide turning circle and cannot travel sideways, so a cornered abstract path rules this out
  - T22 - a glassy patch returns a full mirror of the coloured sail and can read as a second object of the tracked hue
  - T29 - the two marker buoys must not sit so as to announce the destination when the destination is the answer
  - T32 - props must be scaled to a one-metre yacht, not to a full-size boat

---

## ROUTE-15 - Fish pass on a river weir

`river_fish_pass_weir` - directed-traversal, route-following - *from directly above*

**Activity.** a pool-and-traverse fish pass beside a weir, where water and anything riding it can only move through the notches in one fixed order.

**Surface.** a stepped run of concrete pools, each notch spilling a white tongue into the pool below; wetted concrete is dark with algal green at the margins, the dry crest pale and chalky, and each pool surface carries a standing foam pattern that repeats pool to pool.

**Surround.** a river weir: a masonry crest with a scoured apron, a gauge recess in the wall with a plain face, willow and alder on the far bank, a fenced access path along the near bank, and a debris rack upstream of the intake.

**Lighting.** bright diffuse riverside daylight from a broken sky, so aerated water reads brilliant white against dark wet concrete and the foam patterns hold their shape.

**Active object.** the coloured survey float being tracked through the pass, about 120 mm long, riding the flow pool by pool.

**Construction features.**
  - a moulded float body with a keel fin and a moulded seam around its widest line
  - a recessed antenna pocket with a rubber grommet
  - a lanyard eye moulded into the nose with a stainless shackle
  - a screwed end cap with a knurled rim and a visible O-ring groove
  - a ballast collar around the tail giving it an upright attitude in the water

**Material response.** matte polyurethane body that keeps a flat even hue when wet, a bright stainless shackle, a translucent antenna grommet, and water alternating between white aeration and dark transmission.

**Use marks.**
  - a scuffed band on the nose where it has knocked a notch wall
  - a dulled ring on the end cap knurling
  - a thin algal film in the ballast collar groove

**Context props** (all outside the task envelope).
  - a debris rack across the intake upstream, outside the pass
  - a gauge recess in the wall with a plain unmarked face
  - a fenced access path along the bank
  - a stilling baffle in the bottom pool
  - a coil of rope on the bank head wall

**Colour carriers.**
  - **red** - a red-bodied float, a standard hydrological survey colour
  - **orange** - an orange float, the commonest survey colour by far
  - **yellow** - a yellow float
  - **green** - a green float
  - **cyan** - a cyan float from the same coding set
  - **blue** - a blue float
  - **magenta** - a magenta float from a tag colour-coding set
  - *note:* survey floats are colour-coded by convention, which gives a saturated hue a documented reason

**Fit conditions** (when this setting is and is not appropriate).
  - not for grid families, since pools form a chain and not a lattice
  - ideal for directed families: water flows one way, so every edge is genuinely directed
  - not where the mover must move against the flow without a mechanism

**Answer-preservation risks.**
  - T29 - the flow direction announces where the float can go, which is correct for a directed family and fatal where the direction is the answer
  - T30 - white aeration around a small float can blow out its hue; keep the float in a calm pool corner, not in the tongue
  - T22 - the pool surface reflects the float, so check the reflection is not counted
  - T27 - pool-to-pool timing is set by the abstract clip and must not be re-based on a real spill rate

---

## ROUTE-16 - Service locate flagged along a park verge

`utility_locate_flags_verge` - route-following, graph-connection - *from directly above*

**Activity.** a utility locate before a dig, marking flags going into a grass verge one at a time along the traced line of a buried service.

**Surface.** a mown grass verge over made ground, thin and scuffed where feet cross it, with a bare soil scar along an old reinstatement line and a rolled-gravel footway on one side; the turf is dense enough that a flag staff stands where it is pushed.

**Surround.** a park edge: railings on a dwarf wall, a beech hedge behind, a footway with a dropped kerb, an inspection chamber cover flush in the footway, and a parked works van at the far end with its side door slid back.

**Lighting.** soft high overcast with no hard shadow, which lets a fluorescent vinyl flag hold its full saturation and keeps the turf reading as texture rather than tone.

**Active object.** a survey marking flag, a 102 x 127 mm heat-sealed vinyl flag crimped onto a 533 mm steel wire staff.

**Construction features.**
  - the vinyl folded and crimped around the wire with the crimp bead visible at the fold
  - a wrinkled fly edge that has taken a set from being bundled
  - a slight bend in the staff where it was pushed past a stone
  - a fluorescent face that stays saturated in shade, with a duller reverse
  - a small puckered turf dimple around the staff at the ground line

**Material response.** fluorescent PVC that reads as a flat, self-luminous colour field with no specular at all, against bright drawn steel wire and matte grass; the flag is one of the few objects that keeps its exact hue in shadow.

**Use marks.**
  - grass sap greening the lowest 30 mm of the staff
  - a crease across the flag where it sat folded in the bundle
  - one flag with a nicked fly edge from the bundle band

**Context props** (all outside the task envelope).
  - a works van at the verge end with its side door slid back, off the marked line
  - a bundle of unused flags standing in a bucket on the footway
  - a cable locator receiver leaning against the railings
  - an inspection chamber cover flush in the footway
  - a coil of barrier tape on the dwarf wall

**Colour carriers.**
  - **red** - red flags marking electric, a colour fixed by the uniform utility colour code
  - **orange** - orange flags marking communications
  - **yellow** - yellow flags marking gas
  - **green** - green flags marking sewer
  - **cyan** - purple-blue flags marking reclaimed water, the closest documented cyan in the code
  - **blue** - blue flags marking potable water
  - **magenta** - pink flags marking temporary survey
  - *note:* this is the single best colour carrier in the whole group: seven saturated hues that a published code says must be placed one at a time along a route

**Fit conditions** (when this setting is and is not appropriate).
  - ideal where the answer is an ordered trail of markers appearing one per step
  - not where the mover is a vehicle, since nothing drives here
  - not for families needing dozens of marks in a small frame, since a 100 mm flag will not read at delivered size unless the run is short

**Answer-preservation risks.**
  - T28 - a flag is a compact dense colour patch and survives the codec well, which is exactly what a mark or trail element needs; keep the flag face square to the camera
  - T29 - the old reinstatement scar must not lie along the flagged line, or the route is given away before the first flag
  - T23 - the chamber cover and the flag bucket must be off the traced line
  - T24 - the unused flag bundle is a saturated blob of the tracked hue; it must be out of frame or a different service colour

---

## ROUTE-17 - Cone taper on a carriageway closure

`lane_closure_cone_taper` - route-following, directed-traversal - *from directly above*

**Activity.** a lane closure being set out, cones going down one at a time along the taper so traffic is guided across into the running lane.

**Surface.** worn asphalt carriageway: a polished wheel track either side of a coarser centre strip, a white lane line with its reflective beads picking up light, a patch repair with a tar-sealed perimeter, and a scatter of grit against the kerb.

**Surround.** a two-lane road: a steel safety barrier on one side, a grass embankment behind it, a lighting column with a plain shroud, a works van drawn up on the hard strip with its rear doors open, and an arrow trailer with a blank dark face.

**Lighting.** flat late-afternoon overcast with the road surface damp but not wet, so the asphalt reads dark and even and the cone sleeves stay strongly saturated without hotspots.

**Active object.** a 750 mm road traffic cone with a retroreflective sleeve, on a weighted square base.

**Construction features.**
  - a one-piece moulded cone with a broad square base and a moulded finger recess under the apex
  - a separately applied retroreflective sleeve with a visible butt seam at the back
  - moulded ribs running from base to apex and a lifting flange around the base edge
  - a hollow base underside with moulded stacking ribs visible on a tipped cone
  - a base weight ring seated in a moulded channel

**Material response.** flexible PVC with a slightly waxy matte sheen that holds hue at every angle, a retroreflective sleeve that is duller than the body in flat light and blazes when lit head on, and asphalt that is wholly matte.

**Use marks.**
  - a scuffed black band low on the cone body where it has been dragged on the road
  - road grit ground into the base underside ribs
  - a sleeve edge lifting slightly at the butt seam on one cone

**Context props** (all outside the task envelope).
  - a works van drawn up on the hard strip with its rear doors open, outside the taper
  - a stack of nested cones in the van tail
  - an arrow trailer with a plain dark face on the verge
  - a steel safety barrier run along the embankment
  - a gully grating in the kerb line beyond the taper

**Colour carriers.**
  - **red** - a red-sleeved cone used for a closed lane
  - **orange** - the standard orange cone body, a colour fixed by traffic regulation
  - **yellow** - a yellow-sleeved cone used on some maintenance schemes
  - **green** - a green-sleeved cone used to mark a permitted exit
  - **blue** - a blue-sleeved cone used to mark a utility access
  - *unsupported here:* cyan, magenta
  - *note:* traffic furniture is regulated, which is the reason the hue reads as real, and it is also why cyan and magenta cannot appear

**Fit conditions** (when this setting is and is not appropriate).
  - excellent where the answer is an ordered line of markers laid down one at a time
  - not where the marks must appear in a non-monotonic order, since a taper is laid in sequence
  - not for grid families, since a carriageway has no cells

**Answer-preservation risks.**
  - T28 - a cone is a tall object seen from directly above as a small ring, so the trail marker must be specified as the cone base footprint, not the apex
  - T29 - the arrow trailer must stay blank and must not point along the answer
  - T23 - the van and the cone stack must be outside the taper envelope
  - T26 - road signage and van livery are text and must be specified away

---

## ROUTE-18 - Vineyard row pruning ties

`vineyard_row_pruning_ties` - route-following, graph-connection - *from directly above*

**Activity.** a winter pruning round in a trained vineyard, coloured ties going onto the fruiting cane of each vine in order down the row.

**Surface.** the inter-row floor of a vineyard: a mown sward strip between compacted wheelings, flint gravel showing through the thin turf, prunings dropped along the vine line, and a shallow surface rut where the tractor runs.

**Surround.** a hillside vineyard: rows of cordon-trained vines on posts with three catch wire runs, end posts braced with anchor wires, a headland turning strip, a hedge with a gate, and a bird-netting roll left standing at the row end.

**Lighting.** low winter sun across the rows so the posts throw long parallel shadows down the inter-row, making the row rhythm unmistakable while the vine wood reads as fine dark relief.

**Active object.** a coloured vine tie ring on the cane of a cordon-trained vine, the ring about 40 mm across on a trunk 60 mm thick.

**Construction features.**
  - a moulded ring with an overlapping catch tongue and a ratchet detent
  - a ribbed grip band around the outer face of the ring
  - a moulded hinge line where the ring folds around the cane
  - a wire-guide notch that seats the ring against the catch wire
  - the sawn cane end beside the ring showing pith and one seasons growth ring

**Material response.** matte injection-moulded polypropylene that reads as a solid unbroken colour patch, against fissured grey vine bark, bright galvanised catch wire and a matte creosoted post; the plastic is the only saturated thing in the scene.

**Use marks.**
  - ultraviolet chalking on the outer face of a tie left from last season
  - bark crushed slightly where a ring has been on too long
  - a chipped catch tongue on one ring

**Context props** (all outside the task envelope).
  - a bird-netting roll standing at the row end, off the inter-row
  - a pruning bin on a sled at the headland
  - an anchor post with its brace wire at the row end
  - a spare tie box hooked over an end post
  - a hedge gate beyond the headland

**Colour carriers.**
  - **red** - a red tie from a standard vineyard colour-coding set
  - **orange** - an orange tie
  - **yellow** - a yellow tie
  - **cyan** - a turquoise tie, the sets are dyed polypropylene and cover the gamut
  - **blue** - a blue tie
  - **magenta** - a magenta tie
  - *unsupported here:* green
  - *note:* ties are colour-coded to record the vintage or the pruning decision, which gives the hue a reason; green is the sward and cannot be tracked

**Fit conditions** (when this setting is and is not appropriate).
  - good where the answer is an ordered set of marks along a single line
  - not where the marks must move, since a tie stays where it is put
  - not for families with a vehicle mover, since the tractor would not be in shot from above

**Answer-preservation risks.**
  - T28 - a 40 mm ring is near the lower legibility limit at delivered size; use a dense run of ties or a closer framing
  - T29 - cut prunings on the ground record which vines have been done, so specify the prunings as evenly scattered along the whole row
  - T23 - the bin sled and the netting roll must sit on the headland, outside the row envelope
  - T30 - vine bark and sward are both unsaturated, which is good: the ties are the only hue in frame

---

## ROUTE-19 - Beach rake tractor on damp sand

`beach_rake_tractor_sand` - route-following - *from directly above*

**Activity.** the early beach clean, a raking tractor working a fixed sweep of the tideline and leaving combed sand behind it.

**Surface.** damp quartz sand holding a crisp footprint edge, combed into fine parallel rake lines behind the machine and left pocked with shell fragments and dried weed ahead of it; a darker wet band marks the last tide reach.

**Surround.** a municipal beach: a groyne of tarred timber running to the water, a sea wall with steps and a handrail, a line of beach huts with closed doors above the wall, a litter bin on a post at the ramp head, and open water at the top of frame.

**Lighting.** early sun low over the sea, so the rake lines and every shell cast a long thin shadow and the damp band returns a soft sheen; the dry sand higher up reads pale and matte.

**Active object.** a compact beach-cleaning tractor with a towed rake, about 3.5 m over the rake.

**Construction features.**
  - a tine rake frame on parallel link arms with individual spring tines and a depth skid at each end
  - a mesh collection basket on a hinged tipping frame
  - chunky agricultural tyres with a wide lug pattern and a bright wheel nut ring
  - a roll bar over the empty seat with a grab handle welded to it
  - a sand-shield guard over the exhaust and a mesh radiator grille

**Material response.** single-colour agricultural enamel reflecting the low sun as a soft band, matte tyre rubber caked with wet sand, galvanised mesh basket that catches the sun in a fine sparkle, and sand that is entirely matte.

**Use marks.**
  - wet sand packed into the tyre lugs and thrown onto the mudguard inner face
  - tine tips polished bright for the last 40 mm and rusted above
  - salt bloom dulling the enamel on the seaward side only

**Context props** (all outside the task envelope).
  - a tarred timber groyne running down the beach, outside the raked strip
  - a litter bin on a post at the ramp head
  - a line of beach huts with closed doors above the sea wall
  - a stack of stacked deck chairs beside the ramp
  - a lifebuoy station on the sea wall

**Colour carriers.**
  - **red** - a red tractor bonnet and wing, a stock agricultural livery
  - **orange** - an orange municipal machine
  - **yellow** - a yellow machine
  - **green** - a green agricultural livery, one of the two most common
  - **blue** - a blue agricultural livery, the other
  - *unsupported here:* cyan, magenta
  - *note:* agricultural liveries are trade-fixed; carry cyan on an anodised toolbar fitting if a family demands it, never on the bonnet

**Fit conditions** (when this setting is and is not appropriate).
  - not for grid or maze families, since a towed rake cannot corner tightly
  - not where the route reverses, since raked sand would be disturbed twice
  - good for one long sweep with a defined stop

**Answer-preservation risks.**
  - T29 - combed sand is a perfect record of the route and must only exist behind the machine
  - T13 - a towed implement widens every corner; check the abstract radius
  - T32 - the machine is the scale anchor; shells and weed must be sized against it, not against a close-up
  - T22 - the wet band returns a soft reflection of the bonnet colour that can read as a faint second blob

---

## ROUTE-20 - Livestock handling raceway

`livestock_handling_raceway` - maze-solving, directed-traversal - *from directly above*

**Activity.** a sheep handling system set up for a routine check, the race and its one-way gates set so the flock can only take one path through.

**Surface.** a trampled farmyard of compacted chalk and mud with straw trodden into it, the race floor boarded with grooved timber, standing water in two hollows, and a hard-standing apron of concrete at the pen mouth.

**Surround.** a working farmyard: a stone barn with an open cart entrance, a straw bale stack under a corrugated lean-to, a galvanised water trough on a plinth, a field gate hung on a stone pier, and a wire fence to pasture beyond.

**Lighting.** bright overcast so the galvanised hurdles read as clean grey lines with no blown highlights, and the dark race walls hold a consistent low value all the way round.

**Active object.** a modular galvanised sheep race and hurdle system forming the corridor walls, hurdles about 1.8 m long and 1 m tall.

**Construction features.**
  - hurdle panels of horizontal rails in a tubular frame with a swaged joint at each corner
  - pin-and-eye hinge couplings between panels, with a spare pin on a chain
  - a one-way backing gate with a sprung latch and a stop bar
  - a sliding guillotine gate in a vertical channel with a rope and pulley
  - a shedding gate with a three-way pivot and a foot-operated linkage

**Material response.** hot-dip galvanised tube with a visible spangle pattern, matte and almost specular-free, against creosoted timber boarding, wet mud that reads glossy and dry straw that reads bright and matte.

**Use marks.**
  - galvanising rubbed through to bright steel on the top rail where stock rub past
  - mud splashed to a consistent height up the lower rails and no higher
  - a rope groove worn into the pulley cheek of the guillotine gate

**Context props** (all outside the task envelope).
  - a straw bale stack under the corrugated lean-to, beyond the pens
  - a galvanised water trough on a plinth outside the race
  - a field gate hung on a stone pier at the yard entrance
  - a stack of spare hurdles leaned against the barn wall
  - a feed bag on the hard standing at the yard edge

**Colour carriers.**
  - **red** - a red raddle mark on the working stock and red-handled gate latches
  - **orange** - an orange plastic ear-tag or an orange gate marker
  - **yellow** - a yellow plastic gate marker
  - **green** - a green plastic gate marker
  - **blue** - a blue raddle or blue gate marker
  - **magenta** - a magenta raddle crayon mark, a real livestock coding colour
  - *unsupported here:* cyan
  - *note:* raddle and tag colours are a documented stock-coding convention; there is no cyan in that palette

**Fit conditions** (when this setting is and is not appropriate).
  - use for corridor families where walls are metal rather than dark, and only when the dark-wall rebuild is NOT being used, since galvanised tube is bright
  - not where the corridor must be narrower than a hurdle panel
  - strong for directed families because the one-way gates are the constraint made physical

**Answer-preservation risks.**
  - T23 - the spare hurdles and the feed bag must be outside every corridor, because one leaned panel closes a passage and changes the maze
  - T29 - trampled ground records where stock have been; specify uniform trampling throughout
  - T30 - galvanised steel carries no hue at all, so every tracked element must be a plastic or raddle marker
  - T13 - satisfied: a corridor of this width permits a pivot at every junction

---

## ROUTE-21 - Hedge maze morning cut

`hedge_maze_morning_cut` - maze-solving, route-following - *from directly above*

**Activity.** the morning mowing of a formal hedge maze, a small mower working the gravel-free turf paths between clipped yew walls.

**Surface.** fine mown turf paths of uniform width running between hedge walls, every path mown to exactly the same height and direction so no path looks more used than another, with a shallow mower-roller band and one mole hill well outside the solution.

**Surround.** a formal garden: dense clipped yew hedging over 2 m tall reading as near-black in plan, a stone-flagged entrance apron, a clipped beech buttress at each corner, a lead cistern on a plinth beyond the maze, and parkland trees past the boundary.

**Lighting.** high, slightly hazy morning sun so the hedge walls throw a narrow shadow into each path but never cover it, and the turf holds an even green across the whole plan.

**Active object.** a compact pedestrian-width mower running under its own control, about 500 mm across the deck.

**Construction features.**
  - a rolled rear roller in two halves with a visible centre gap, which is what lays the band
  - a grass box clipped onto a moulded catcher throat with a latch either side
  - a height-of-cut lever with a toothed quadrant on the deck flank
  - two lugged drive wheels and a front skid bar
  - a folding handle stub with a locking cam, folded flat

**Material response.** powder-coated deck holding a strong flat hue, matte black roller rubber, bare aluminium deck lip polished by the grass, and turf that is wholly diffuse; the yew is so dark it reads as a value floor.

**Use marks.**
  - a bright polished lip along the deck front edge where clippings pass
  - grass staining on the roller ends only
  - a chipped corner of the grass box where it knocks the hedge at a turn

**Context props** (all outside the task envelope).
  - a lead cistern on a plinth beyond the maze boundary, outside every path
  - a stone-flagged entrance apron at the maze mouth
  - a besom and a barrow parked on the apron
  - a clipped beech buttress at a corner outside the walls
  - a bench seat on the apron, well outside the hedge

**Colour carriers.**
  - **red** - a red powder-coated mower deck
  - **orange** - an orange deck
  - **yellow** - a yellow deck, the commonest garden-machinery colour
  - **cyan** - a turquoise deck from a consumer range
  - **blue** - a blue deck
  - **magenta** - a magenta deck from a consumer range
  - *unsupported here:* green
  - *note:* yew and turf occupy the dark and mid greens; a green mover cannot be separated from either

**Fit conditions** (when this setting is and is not appropriate).
  - requires the dark-wall layout rebuild, because a generative editor simplifies a maze plan badly; the yew must be specified near-black so the wall mask is recoverable
  - every coloured prop must be either out of frame or bound as a static element, since the wall rebuild inpaints unbound saturated pixels away
  - not where the corridor is narrower than twice the mower width

**Answer-preservation risks.**
  - T29 - this is the classic trap: a worn or differently mown path along the solution answers the maze. Every path must be cut identically, in the same direction, with no wear and no gravel
  - T23 - the barrow, besom and bench must all be on the apron, never in a path, since one prop closes a corridor
  - T13 - a pedestrian mower pivots on its drive wheels, so right-angle junction turns are legitimate
  - T30 - the near-black yew is deliberately outside the tracked hue set; only the mower carries colour

---

## ROUTE-22 - Micromouse competition maze

`micromouse_competition_maze` - maze-solving, grid-navigation - *from directly above*

**Activity.** a micromouse heat at a robotics meeting, a small autonomous robot solving a standard walled maze laid out on a sports hall floor.

**Surface.** the maze base of matte black painted plywood sheets butted on a visible joint grid, each cell floor flat and identical, with a faint sanding witness in the paint and two shallow screw counterbores per sheet at the edges.

**Surround.** a sports hall: a sprung timber floor with court lines running under and past the maze, folded seating stacked against the wall, a wall-bar rack, a rolled crash mat on a trolley, and high clerestory windows.

**Lighting.** even overhead hall lighting with no single strong key, so the maze walls stay uniformly dark and the robot keeps a consistent hue wherever it is in the plan.

**Active object.** a micromouse robot, about 90 x 80 x 40 mm, low and wide with four wheels.

**Construction features.**
  - four silicone tyres on machined rims with visible hub screws
  - a stack of two circuit boards on standoff pillars with a battery pack between them
  - a row of angled infrared sensor heads along the leading edge with their lenses proud
  - a moulded shell clipped over the boards, with a cut-out for the sensor row
  - a bare copper contact pad pair on the underside for the charger

**Material response.** matte painted shell with a saturated flat colour, black silicone tyres, a green fibreglass board edge and gold contact pads; the maze walls are so dark and so matte that the robot is the only hue in the plan.

**Use marks.**
  - tyre edges rounded and dulled from cornering
  - a scuff along the shell flank at wall height from one bad turn
  - solder flux residue ghosting around the contact pads

**Context props** (all outside the task envelope).
  - a folded seating stack against the hall wall, outside the maze
  - a rolled crash mat on a trolley beyond the maze base
  - a wall-bar rack on the far wall
  - a plastic storage crate of spare maze wall sections on the floor beyond the base
  - a charging dock on the floor at the maze corner, outside the base

**Colour carriers.**
  - **red** - a red-painted robot shell
  - **orange** - an orange shell
  - **yellow** - a yellow shell
  - **green** - a green shell, noting the exposed board edge is also green
  - **cyan** - a cyan shell, since a painted or 3D-printed shell can be any colour
  - **blue** - a blue shell
  - **magenta** - a magenta shell for the same reason
  - *note:* a printed or painted robot shell is dyed manufactured goods, so it carries the full gamut honestly; the maze itself stays black

**Fit conditions** (when this setting is and is not appropriate).
  - the natural home for a walled grid maze with a small pivoting agent; use the dark-wall layout rebuild
  - not where the corridor must be wide, since micromouse cells are small by definition
  - not for families needing a second agent, since heats are run one mouse at a time

**Answer-preservation risks.**
  - T13 - satisfied completely: a differential-drive micromouse turns on the spot, which is what a cell-to-cell right angle requires
  - T29 - no path may look more travelled than another; keep every cell floor identical and add no dust track
  - T23 - the spare wall-section crate and the charging dock must be off the maze base entirely
  - T30 - the maze is deliberately black so it cannot be mistaken for a tracked element; only the shell carries hue

---

## ROUTE-23 - Tilt labyrinth with a glass marble

`tilt_labyrinth_marble` - maze-solving, route-following - *from directly above*

**Activity.** a wooden tilt labyrinth being played on a nursery floor, the marble being steered between the pegs and holes toward the finish.

**Surface.** the labyrinth playfield: a beech ply floor printed with nothing at all, pierced by round drilled holes with slightly furred rims, with dark stained timber wall strips glued on edge to form the corridors and a hand-polish sheen only in the middle of the field.

**Surround.** a nursery playroom: a low-pile carpet with a worn traffic path, a stack of board-game boxes against the skirting, a fabric toy basket, a radiator with a shelf above it, and a window with the bottom half of a blind drawn.

**Lighting.** soft window light from one side, low enough to give every wall strip its own thin cast shadow inside the field and to put one clean specular arc on the marble.

**Active object.** a 16 mm glass playing marble in a beech tilt labyrinth about 300 mm square.

**Construction features.**
  - a cylinder of coloured glass twisted through the clear body of the marble, visible as an internal ribbon
  - a faint mould seam ring around the marble equator
  - drilled holes in the playfield with furred rims and a visible ply edge inside
  - dark wall strips glued on edge with a fine glue line at the base of each
  - two knurled tilt knobs on the frame sides with brass ferrules

**Material response.** clear glass with an internal saturated ribbon that acts as the hue carrier while the glass itself throws one hard specular, against matte beech ply, satin stained wall strips and a totally diffuse carpet; the marble is the only glossy thing in the frame.

**Use marks.**
  - hole rims furred and darkened where the marble has dropped through most often
  - a bright polish path in the ply where play is heaviest, kept away from the solution corridors
  - one wall strip with a compressed corner where the marble has struck it

**Context props** (all outside the task envelope).
  - a stack of board-game boxes against the skirting, off the playfield
  - a fabric toy basket on the carpet beyond the frame
  - a radiator shelf on the wall behind
  - a folded play rug at the edge of frame
  - a small stool beside the field, outside it

**Colour carriers.**
  - **red** - a red glass ribbon in the marble
  - **orange** - an orange ribbon
  - **yellow** - a yellow ribbon
  - **green** - a green ribbon
  - **cyan** - a turquoise ribbon, a standard marble colour
  - **blue** - a blue ribbon
  - **magenta** - a magenta ribbon, also standard
  - *note:* marble ribbons are dyed glass and cover the full gamut; note that a glass sphere carries a hard white specular that can punch a hole in the hue blob, so specify a frosted or satin-finish marble for gated work

**Fit conditions** (when this setting is and is not appropriate).
  - good for a corridor maze whose agent has no heading, since a marble can change direction instantly
  - not where the agent must stop dead, since a marble on a tilting field keeps rolling
  - not where the field must be larger than a played toy, or the scale reads wrong

**Answer-preservation risks.**
  - T30 - a clear marble with a small internal ribbon may be too little saturated area to gate; specify a satin-finish opaque marble when the mover must be tracked
  - T29 - the polish path in the ply records where play usually goes and must not lie along the solution
  - T12 - a marble genuinely rolls, so the abstract path must not require it to slide or to stop on a slope
  - T23 - no prop may lie on the playfield, since one would close a corridor

---

## ROUTE-24 - Corn maze at harvest dusk

`corn_maze_harvest_dusk` - maze-solving - *from directly above*

**Activity.** an evening walk-through check of a cut corn maze before it opens, with a small utility vehicle pacing the corridors.

**Surface.** cut stubble floor between standing maize walls: the stubble evenly chopped to one height throughout, dry chaff scattered uniformly, and tractor cleat marks from the original cutting run visible across every corridor equally so none looks preferred.

**Surround.** a harvest field: a mature maize block standing 2.5 m tall and dark in the low light, a headland of cut stubble around the whole maze, a straw bale ring at the entrance, a field gate onto a farm track, and a distant treeline.

**Lighting.** late golden hour with the sun almost down, so the maize walls read as a deep uniform dark mass and the corridor floors take a warm low light; no artificial source appears.

**Active object.** a compact electric utility vehicle, about 2.4 m long with an open cargo bed.

**Construction features.**
  - a tubular roll frame over the cab with a fabric roof laced at four corners
  - a tipping cargo bed on a rear hinge with a drop tailgate and two latch handles
  - knobbly turf tyres on stamped steel wheels with a visible centre cap
  - a brush guard bar across the nose on two bolted brackets
  - an underseat battery box with a vent slot and a hinged lid

**Material response.** matte utility enamel that holds hue in golden-hour light, a canvas roof that reads as flat woven texture, matte tyre rubber, and maize leaves with a slight waxy sheen that keeps the walls from going flat black.

**Use marks.**
  - maize leaf rub polishing the paint along both flanks at wall height
  - dry chaff packed into the tyre lugs and heaped on the bed floor at one corner
  - the tailgate latch handles worn bare of paint

**Context props** (all outside the task envelope).
  - a straw bale ring at the maze entrance, outside the corridors
  - a field gate onto a farm track at the headland
  - a stack of two wooden pallets at the headland
  - a water bowser on a trailer parked on the headland
  - a bird-scarer post at the field corner

**Colour carriers.**
  - **red** - a red utility vehicle body, a stock farm colour
  - **orange** - an orange body
  - **yellow** - a yellow body
  - **cyan** - a turquoise body from a leisure-spec range
  - **blue** - a blue body
  - **magenta** - a magenta body from the same range
  - *unsupported here:* green
  - *note:* the maize is green even when dark, so a green vehicle risks merging with the walls under the hue tolerance

**Fit conditions** (when this setting is and is not appropriate).
  - requires the dark-wall layout rebuild; specify the maize as a deep, uniformly dark mass so the wall mask is recoverable
  - not where the corridor is narrower than about twice the vehicle width
  - not where the agent must pivot on the spot, since this vehicle is steered

**Answer-preservation risks.**
  - T29 - trodden corridors are the classic corn-maze giveaway; every corridor must be equally trodden and equally chaffed
  - T13 - a steered utility vehicle cannot take a 90 degree corridor turn at the cell scale; either widen the corridors or use a pivoting agent instead
  - T23 - the bowser, pallets and bales must all be on the headland, since one of them in a corridor changes the maze
  - T25 - golden-hour light warms every hue; check the tracked hue against the tolerance in this light before committing

---

## ROUTE-25 - Tyre-wall kart circuit with a radio car

`kart_circuit_tyre_walls` - route-following, maze-solving - *from directly above*

**Activity.** a radio-controlled car being run around a kart circuit out of hours, the tyre stacks forming the walls it has to keep between.

**Surface.** a worn asphalt kart circuit: a polished racing line a shade darker than the rest, rubber marbles swept to the outside of the corners, painted kerb blocks at the apexes with their paint chipped, and a drain slot crossing the back straight.

**Surround.** a karting centre: stacked tyre walls bolted through in threes, a chain-link debris fence on posts, a scaffold timing tower with a blank fascia, a paddock of parked karts under an open-sided canopy, and a mown field beyond the fence.

**Lighting.** flat bright overcast so the asphalt reads a consistent mid-grey with no glare and the tyre walls stay uniformly near-black in plan.

**Active object.** a 1:10 radio-controlled touring car, about 400 mm long.

**Construction features.**
  - a polycarbonate shell painted from the inside, with body-post holes and clip pins standing proud
  - double-wishbone suspension at each corner with visible coil-over dampers
  - a shaft-driven chassis with the centre spur gear visible under a cut-out
  - foam-inserted rubber tyres on dished rims with a wear band across the shoulder
  - a receiver box with a hinged lid and an aerial tube standing up at the rear

**Material response.** inside-painted polycarbonate that gives a deep even colour with a glassy outer sheen, matte rubber tyres, bright anodised damper bodies and a matte asphalt ground; the tyre walls absorb light almost entirely.

**Use marks.**
  - the shell scuffed dull along one front corner from a barrier hit
  - rubber pick-up stuck to the tyre shoulders
  - one body clip pin bent from repeated removal

**Context props** (all outside the task envelope).
  - a paddock of parked karts under an open-sided canopy, beyond the debris fence
  - a scaffold timing tower with a blank fascia outside the circuit
  - a stack of spare tyres against the fence
  - a marshals post shelter on the infield, outside the driven line
  - a chain-link debris fence on posts

**Colour carriers.**
  - **red** - a red-painted shell
  - **orange** - an orange shell
  - **yellow** - a yellow shell
  - **green** - a green shell
  - **cyan** - a cyan shell, inside-painted polycarbonate covering the full gamut
  - **blue** - a blue shell
  - **magenta** - a magenta shell for the same reason
  - *note:* a hand-painted lexan body is the most reliable full-gamut carrier available to a vehicle

**Fit conditions** (when this setting is and is not appropriate).
  - good for a smooth circuit route, and for a wide-corridor maze where the tyre walls are the corridor
  - not where the agent must pivot on the spot, since a steered car cannot
  - not for families needing more than one car, since a second identical shell would steal the binding

**Answer-preservation risks.**
  - T29 - the polished racing line records the usual route; it must not coincide with the abstract answer path
  - T13 - a 1:10 touring car has a real steering lock; a right-angle corner at cell scale is impossible for it
  - T24 - the spare tyre stack and the parked karts must not carry the tracked hue
  - T32 - a 400 mm car against full-size kerbs is a scale trap; fix the kerb block length as the anchor

---

## ROUTE-26 - Mobile shelving stocktake run

`archive_mobile_shelving_run` - maze-solving, grid-navigation - *from directly above*

**Activity.** an overnight stocktake in a records store, a small scanning robot working the one aisle the mobile shelving has opened.

**Surface.** a sealed concrete floor with the mobile shelving rails set flush in it, a fine dust film everywhere except a swept band along the rails, floor joints at regular intervals, and a painted aisle-edge line on both sides of the open bay.

**Surround.** a records store: dark steel shelving bays packed with uniform grey archive boxes, a hand-wheel on each bay end, a fire door with a push bar, a dehumidifier standing against the end wall with its hose to a drain, and a ceiling of exposed duct.

**Lighting.** cool linear luminaires along the ceiling, giving even soft light down the open aisle and leaving the closed bays in a consistent deep shadow that reads as the wall mass.

**Active object.** a low autonomous scanning robot, about 450 x 380 x 220 mm, with a vertical scan mast.

**Construction features.**
  - a vertical scan mast on the deck with a sensor head and a shade hood
  - two differential drive wheels with a sprung suspension arm each, plus two casters
  - a lidar turret in a recessed well at the nose with a slot window all round
  - a bumper skirt on four leaf springs with a visible gap line
  - a docking contact plate at the tail with two spring-loaded pins

**Material response.** matte painted shell that keeps an even hue in cool light, black rubber tyres, a smoked polycarbonate lidar window and grey archive board that is entirely unsaturated; the robot is the only colour in a grey room.

**Use marks.**
  - a rub line along the shell flank at shelf-upright height
  - the docking pins burnished bright at their tips
  - dust gathered in the bumper gap line on the leading face only

**Context props** (all outside the task envelope).
  - a dehumidifier standing against the end wall with a hose to a drain, outside every aisle
  - a book trolley parked against a closed bay end
  - a fire door with a push bar in the end wall
  - a hand-wheel on each bay end, outside the open aisle
  - a wall-mounted hygrometer housing with a plain face

**Colour carriers.**
  - **red** - a red-painted robot shell
  - **orange** - an orange shell
  - **yellow** - a yellow shell
  - **green** - a green shell
  - **cyan** - a cyan shell
  - **blue** - a blue shell
  - **magenta** - a magenta shell
  - *note:* the entire room is grey and unsaturated by design, so any tracked hue is available and none of it competes with the ground

**Fit conditions** (when this setting is and is not appropriate).
  - use where the corridor structure is dark and the agent pivots; with the dark-wall rebuild the shelving mass becomes the wall mask
  - not where more than one aisle must be open at a time, since mobile shelving physically opens one
  - not for families needing an outdoor scale

**Answer-preservation risks.**
  - T23 - the trolley and dehumidifier must be outside every corridor; one in an aisle removes a route
  - T29 - the swept band along the rails must not lie along the answer route
  - T30 - satisfied by design: everything but the robot is grey, which is ideal for the tracker
  - T13 - satisfied: a differential drive robot pivots at a junction

---

## ROUTE-27 - Reedbed channel survey boat

`reedbed_channel_survey_boat` - maze-solving, graph-connection, route-following - *from directly above*

**Activity.** an autonomous survey boat mapping the cut channels of a reedbed, working the network of open water between reed stands.

**Surface.** dark peat-stained water in cut channels, nearly black in plan with a slight sheen, carrying duckweed drift at the margins and a fine wind ripple in the wider reaches; the channel edges are hard where the reed stand begins.

**Surround.** a wetland reserve: dense reed stands reading as a uniform dark mass, a sluice with a penstock at one corner, a timber walkway on piles skirting the bed, a hide with shuttered openings, and open grazing marsh beyond.

**Lighting.** flat bright overcast with no sun disc, so the water holds a consistent dark value and the reed mass does not blow out; the boat carries no highlight strong enough to break its hue.

**Active object.** an autonomous catamaran survey boat, about 1.2 m long on twin hulls.

**Construction features.**
  - twin moulded hulls joined by two cross tubes with clamp collars
  - a sensor pod slung between the hulls with a transducer stalk below the waterline
  - two shrouded thrusters at the transoms with weed guards over them
  - a hinged equipment hatch on the deck plate with a rubber seal and two toggle catches
  - a short mast with an antenna and a lifting bail at its base

**Material response.** matte gel-coated hulls that hold an even hue when wet, a translucent hatch seal, anodised cross tubes and a peat-dark water that gives almost no reflection; the reed mass is matte and directionally streaked.

**Use marks.**
  - a duckweed tidemark along both hull sides at the waterline
  - weed guard mesh distorted on one thruster
  - gel coat dulled on the bow of the upwind hull

**Context props** (all outside the task envelope).
  - a sluice with a penstock at the bed corner, outside the channels
  - a timber walkway on piles skirting the bed
  - a hide with shuttered openings beyond the walkway
  - a marker post pair at the channel mouth, outside the mapped network
  - a moored punt against the walkway

**Colour carriers.**
  - **red** - a red gel-coated hull
  - **orange** - an orange hull, the commonest survey colour for visibility on water
  - **yellow** - a yellow hull
  - **cyan** - a turquoise hull, gel coat is pigmented and covers the gamut
  - **blue** - a blue hull
  - **magenta** - a magenta hull
  - *unsupported here:* green
  - *note:* the reed mass and duckweed are green and fill the frame, so a green hull cannot be separated

**Fit conditions** (when this setting is and is not appropriate).
  - suits a corridor network with wide, smoothly curving channels, not a tight orthogonal maze
  - a twin-hull boat with two thrusters can rotate on the spot, so junction turns are possible if slow
  - not where the agent must stop dead, since a hull carries way

**Answer-preservation risks.**
  - T13 - differential thrust allows a pivot, but the boat is 1.2 m long and the channel must be wide enough that the pivot does not clip the reed
  - T29 - a wake or a duckweed parting records the route; specify still water with no persisting wake
  - T23 - the punt and the marker posts must not sit in a channel, since a blocked channel is a different network
  - T30 - dark peat water and a dark hull would be unmeasurable; the hull must be strongly saturated

---

## ROUTE-28 - Scrap yard alley handler

`scrapyard_alley_handler` - maze-solving, grid-navigation - *from directly above*

**Activity.** a materials handler working the alleys of a scrap yard between stacked bales, moving from the weighbridge end toward one bay.

**Surface.** an oil-stained asphalt hardstanding with tyre polish in the alleys, puddles holding a rainbow film in two hollows, swarf and torn sheet fragments swept to the bale feet, and a painted bay-edge line that has been half worn away.

**Surround.** a scrap yard: cubic compressed metal bales stacked two high forming the alley walls, a weighbridge plate set into the ground at the entrance, a portacabin with its blinds down, a tyre stack against the boundary wall, and a mobile crane parked with its boom lowered.

**Lighting.** flat industrial overcast so the bale faces read as a consistent dark mass of crushed metal without specular flare, and the puddles are the only bright thing in plan.

**Active object.** a compact wheeled materials handler with a grab, about 5 m long with the boom folded.

**Construction features.**
  - an orange-peel grab on a rotator with five tines and their pivot pins visible
  - a two-section boom with hydraulic rams and hose runs clipped along the top
  - a cab raised on a riser column with a mesh front guard
  - four solid tyres on unpainted rims with a spacer ring visible
  - a counterweight slab bolted to the rear of the turret

**Material response.** industrial enamel over steel, deliberately matte so it holds hue in flat light, against black solid tyres, bare hydraulic ram chrome and crushed-metal bales whose faces are a chaotic dark grey; the machine is the only clean hue in the yard.

**Use marks.**
  - paint scoured to primer on the grab tine backs
  - a bright band on the boom pivot boss where the pin turns
  - oil filmed on the ram rod with a drip line down the boom underside

**Context props** (all outside the task envelope).
  - a portacabin with its blinds down, outside every alley
  - a tyre stack against the boundary wall
  - a weighbridge plate set into the ground at the entrance
  - a mobile crane parked with its boom lowered, beyond the bays
  - a skip standing on the hardstanding at the yard edge

**Colour carriers.**
  - **red** - a red machine livery
  - **orange** - an orange machine livery, the commonest for this equipment class
  - **yellow** - a yellow livery
  - **green** - a green livery
  - **blue** - a blue livery
  - *unsupported here:* cyan, magenta
  - *note:* heavy plant liveries are trade-fixed; if a family needs cyan or magenta, carry it on a moulded bay marker rather than on the machine

**Fit conditions** (when this setting is and is not appropriate).
  - requires the dark-wall layout rebuild, since the bale stacks are the wall mass
  - not where the alley is narrower than twice the machine width
  - not where the agent must pivot at a junction, since a wheeled handler steers

**Answer-preservation risks.**
  - T13 - a wheeled handler cannot take a right-angle alley turn; either widen the alleys or choose a pivoting agent
  - T23 - the skip and the tyre stack must be outside every alley, since either one closes a route
  - T29 - tyre polish in an alley records which alleys are used; keep the polish uniform across all of them
  - T24 - the puddle rainbow film can register as a saturated blob; specify clean dark puddles or remove them

---

## ROUTE-29 - Crazy golf hole with routed rails

`crazy_golf_routed_rails` - maze-solving, route-following - *from directly above*

**Activity.** a seaside crazy golf course being checked before opening, a ball being run through the rails of one hole from tee to cup.

**Surface.** short-pile artificial putting turf on a concrete base, with a slight nap direction visible as a band, a sand scatter blown in from the beach, a worn patch at the tee plate, and the cup rim sitting flush with a clean collar around it.

**Surround.** a seaside crazy golf course: dark-stained timber rails forming the hole boundaries, a low picket fence around the site, a hut with a shutter closed, a line of deck chairs stacked against the fence, and the promenade railing and sea beyond.

**Lighting.** bright but hazy coastal daylight, so the turf reads as an even field with a soft nap band and the dark rails hold a consistent low value that separates them cleanly from the turf.

**Active object.** a 42.7 mm dimpled golf ball, painted a solid colour rather than white.

**Construction features.**
  - a full dimple pattern with a visible seam-free moulded surface and a small paint witness dot
  - a slightly proud parting flash where the two mould halves met
  - a matte painted finish that scatters rather than glints, unlike a tournament ball
  - the cup with a moulded rim collar and a liner visible inside it
  - the timber rails with a routed top roundover and a plugged screw every 300 mm

**Material response.** matte painted surlyn that keeps an even hue on every dimple face, against synthetic turf that is wholly diffuse, dark stained timber with a satin sheen on the routed edge, and concrete visible at the hole entry.

**Use marks.**
  - a scuffed crescent on the ball from the cup liner
  - a worn pale patch in the turf at the tee plate, well away from the route
  - paint rubbed off the rail roundover where balls strike it most

**Context props** (all outside the task envelope).
  - a hut with its shutter closed beyond the picket fence
  - a stack of deck chairs against the fence
  - a ball basket hooked on the fence post
  - a promenade railing and the sea beyond the site
  - a bin on a post at the path edge

**Colour carriers.**
  - **red** - a red painted ball
  - **orange** - an orange ball
  - **yellow** - a yellow ball
  - **cyan** - a cyan ball, also standard
  - **blue** - a blue ball
  - **magenta** - a magenta ball, a standard crazy-golf colour
  - *unsupported here:* green
  - *note:* crazy golf balls are dyed manufactured goods across the gamut; green is the turf and cannot be tracked

**Fit conditions** (when this setting is and is not appropriate).
  - good for a corridor route with rails, because a ball has no heading and can turn at any angle
  - not where the agent must stop on a slope or start itself, since a ball needs a strike
  - not for a fine cell grid, since the rails are coarse

**Answer-preservation risks.**
  - T12 - a ball genuinely rolls and a rolling ball will not stop dead; check that the abstract path has a plausible stop
  - T29 - wear on a rail records where balls usually go and must not lie along the answer
  - T13 - satisfied: a sphere has no turning radius at all
  - T23 - the ball basket and bin must be outside the rails

---

## ROUTE-30 - Underground car park one-way level

`underground_carpark_one_way` - directed-traversal, grid-navigation, maze-solving - *from a low three-quarter angle*

**Activity.** an out-of-hours transit across one level of an underground car park, where painted arrows and the ramp directions decide which way anything may go.

**Surface.** a power-floated concrete deck with an anti-slip coating in the lanes, painted bay lines and directional arrows, a tyre-polish sheen in the running lanes, a drainage channel with a grating down the centre, and expansion joints crossing the deck.

**Surround.** an underground level: square concrete columns with rubber corner guards, a low soffit with sprinkler pipework and cable tray, ramps rising at both ends, a bin store behind a mesh gate, and a lift lobby with a glazed door.

**Lighting.** cool linear luminaires between the columns giving a consistent even light with a slight fall-off between fittings, and the coated deck returning a broad soft sheen rather than a mirror.

**Active object.** a small autonomous parking shuttle carrying a wheel dolly, about 2.4 m long and low enough to run under a car sill.

**Construction features.**
  - a low chassis with four scissor lift pads on visible ram columns
  - two omni-directional wheel modules at each end with their steering rings exposed
  - a bump strip around the entire perimeter with a gap line above it
  - a lidar turret recessed into the deck plate with a slot window
  - a battery drawer on a slide with a latch handle on the flank

**Material response.** matte industrial paint that holds hue under cool lamps, black omni-wheel rollers, machined steering ring faces and grey concrete; the coated deck is the only mildly reflective surface.

**Use marks.**
  - rubber transfer on the bump strip at both ends
  - the lift pads polished bright where tyres seat
  - a scuffed corner guard on one column at shuttle height, not on the route

**Context props** (all outside the task envelope).
  - a bin store behind a mesh gate beyond the lanes
  - a lift lobby with a glazed door at the far wall
  - a wheel stop block at the head of a bay outside the route
  - a fire hose reel cabinet on a column, above the deck
  - a stack of folded barrier posts against the wall

**Colour carriers.**
  - **red** - a red-painted shuttle body and red bay markings for reserved bays
  - **orange** - an orange shuttle body
  - **yellow** - a yellow shuttle body and yellow lane arrows
  - **green** - a green shuttle body and green bay markings
  - **blue** - a blue shuttle body and blue accessible bay markings
  - *unsupported here:* cyan, magenta
  - *note:* painted floor markings already own yellow, blue and red in this setting; whichever the markings take is unavailable to the shuttle

**Fit conditions** (when this setting is and is not appropriate).
  - strong for directed families, since arrows and ramp directions are the constraint made physical
  - suits a grid family because bays and lanes form a countable lattice
  - omni-wheel modules genuinely permit a pivot or a sideways step, which is rare and useful

**Answer-preservation risks.**
  - T13 - satisfied unusually well: omni wheels allow orthogonal cell steps and sideways translation, both of which most vehicles cannot do
  - T29 - the painted arrows tell the viewer the permitted directions, which is right for a directed family and fatal where the direction is the answer
  - T24 - painted bay markings are large saturated areas; a shuttle sharing their hue will confuse the gate
  - T26 - bay numbers, level letters and signage are text and must be specified away

---

## ROUTE-31 - Fulfilment floor drive unit

`fulfilment_floor_drive_unit` - grid-navigation, directed-traversal - *from directly above*

**Activity.** a goods-to-person fulfilment floor, a low drive unit stepping square by square under the stored pods to fetch one of them.

**Surface.** a resin-coated warehouse floor laid out as a true square lattice by adhesive fiducial markers at every cell centre, the coating satin and slightly scuffed along the traffic diagonals, with a floor joint every few cells and a shallow depression where a pod foot has stood for months.

**Surround.** a fulfilment hall: a mesh safety fence with an interlocked gate, storage pods of open shelving standing on their feet at the field edge, a charging row along one wall, a conveyor takeaway beyond the fence, and exposed roof steel with high-bay lighting above.

**Lighting.** high-bay lighting giving even, almost shadowless illumination across the whole field, which is exactly what keeps the fiducial lattice readable and every cell identical in tone.

**Active object.** a low orange drive unit, roughly 750 x 600 x 400 mm, built to run beneath a pod.

**Construction features.**
  - a rotating lift disc set into the top deck with a raised anti-slip pattern and a visible bearing ring
  - two central drive wheels and four corner casters, all below a continuous skirt
  - a downward camera window in the deck underside centred on the lift axis
  - a bumper skirt on the full perimeter with a gap line and two indicator slots
  - a charging shoe on one flank with two sprung copper contacts

**Material response.** matte industrial paint that holds hue under high-bay light with no hotspot, black tyre rubber, a bright machined bearing ring and a resin floor that returns only a broad soft sheen.

**Use marks.**
  - the lift disc anti-slip pattern polished flat in a ring where pods have seated
  - the charging shoe contacts burnished to bright copper
  - a rub band on the skirt at one corner from a fence upright

**Context props** (all outside the task envelope).
  - a charging row along the wall outside the field
  - a mesh safety fence with an interlocked gate at the field edge
  - two storage pods standing on their feet at the field edge, off the routed cells
  - a conveyor takeaway beyond the fence
  - a spill kit station mounted on the fence post

**Colour carriers.**
  - **red** - a red-bodied unit from a second fleet
  - **orange** - the standard orange drive-unit body, the colour this machine class is actually built in
  - **yellow** - a yellow-bodied unit
  - **green** - a green-bodied unit
  - **cyan** - a cyan-bodied unit, since the shell is painted and can take any colour
  - **blue** - a blue-bodied unit
  - **magenta** - a magenta-bodied unit for the same reason
  - *note:* the floor is deliberately neutral and the fiducials are small, so the full gamut is available to the mover

**Fit conditions** (when this setting is and is not appropriate).
  - the best available match for a discrete orthogonal grid: this machine is built to move cell to cell and to rotate on the spot
  - not where the path has diagonal steps, since the fleet convention is orthogonal travel only
  - not where the field must be small, since a warehouse field reads as many cells

**Answer-preservation risks.**
  - T13 - satisfied precisely: differential drive gives an on-the-spot pivot and cell-to-cell travel
  - T23 - the two parked pods must sit off every routed cell, since a pod foot occupies a cell and deletes it
  - T24 - a second drive unit of the same colour would steal the binding; specify exactly one unit on the field
  - T29 - scuffing along the traffic diagonals must not coincide with the answer route

---

## ROUTE-32 - Rooftop deck valet shuttle

`rooftop_deck_valet_shuttle` - grid-navigation - *from directly above*

**Activity.** an automated valet moving one car between marked bays on the open top deck of a multi-storey, out of hours.

**Surface.** an open concrete deck with a textured anti-slip coating, white bay lines and hatched no-park zones freshly painted, weathering streaks running toward the drainage outlets, a rain-shadow pattern under the parapet, and a surface crack sealed with a black band.

**Surround.** a top parking deck: a concrete parapet with a coping and a mesh infill above it, a stair core with a glazed door, a mast with a plain unlit lamp head, ventilation cowls in a row along the far edge, and a city skyline beyond the parapet.

**Lighting.** flat early daylight after rain, so the wet-dark and dry-pale patches of coating give the deck real texture while the bay lines stay crisp and the shuttle body holds an even hue.

**Active object.** an automated valet shuttle, a flat 3 m platform on four steered wheel modules.

**Construction features.**
  - four independently steered wheel modules with their turret rings visible above the deck line
  - a pair of telescopic arms folded into the platform edge with roller cradles on them
  - a perimeter bump strip on rubber mounts with a visible gap line
  - a lidar mast at each diagonal corner with a slotted shroud
  - a cable channel along the platform edge with a snap-on cover

**Material response.** matte two-pack paint over aluminium extrusion that keeps a flat even colour, black polyurethane tyres, bright anodised turret rings and a textured deck coating that is entirely diffuse; the rain wet patches are the only reflective areas.

**Use marks.**
  - tyre polish on the platform edge where the cradles roll
  - the turret rings bright at the running band and dull elsewhere
  - paint chipped at one lidar shroud corner from a parapet clip

**Context props** (all outside the task envelope).
  - a stair core with a glazed door beyond the bays
  - a row of ventilation cowls along the far deck edge
  - a wheel stop block at the head of an unused bay, outside the route
  - a rolled drainage mat by the outlet at the deck edge
  - a mesh infill panel on the parapet

**Colour carriers.**
  - **red** - a red-painted platform
  - **orange** - an orange platform
  - **yellow** - a yellow platform, noting yellow hatching may also be on the deck
  - **green** - a green platform
  - **cyan** - a cyan platform, since two-pack paint can be mixed to any hue
  - **blue** - a blue platform, noting blue accessible-bay paint may also be on the deck
  - **magenta** - a magenta platform
  - *note:* bay-marking paint is white here by choice precisely so the platform can take any hue

**Fit conditions** (when this setting is and is not appropriate).
  - good for a coarse grid where each cell is a parking bay
  - four steered modules can crab sideways and pivot, so orthogonal steps are legitimate
  - not where the mover must be small relative to a cell, since the platform fills a bay

**Answer-preservation risks.**
  - T13 - satisfied: steered wheel modules give both a sideways step and an on-the-spot rotation
  - T29 - the wet and dry patches must not be arranged so that the answer bay reads as the only clean one
  - T23 - the wheel stop and the drainage mat must lie outside every bay the route enters
  - T32 - the platform is the scale anchor; the parapet and cowls must be sized against a real bay

---

## ROUTE-33 - Patisserie depositor over shell rows

`patisserie_depositor_rows` - grid-navigation, route-following - *from directly above*

**Activity.** a piping depositor working across a sheet of macaron shells, laying a bead of coloured ganache on the rows in a set order.

**Surface.** a perforated aluminium baking sheet with a silicone liner, its shallow embossed circles setting out a true grid of shell positions, a fine flour dusting in the corners, one shell footprint ring where a shell was lifted, and a wiped band where the scraper has passed.

**Surround.** a patisserie production room: a rack of sheets on runners, a stainless mixer with its bowl lowered, a chocolate tempering bowl with a spatula resting across it, a wall of white tiles with a stainless splashback, and a cooling rack of finished shells at the far edge.

**Lighting.** broad soft overhead light with a slight side component, which makes each shell foot cast a thin crescent shadow and lets the wet ganache bead read glossy against the matte shell.

**Active object.** a gantry piping depositor head on a two-axis frame, the nozzle block about 120 mm across.

**Construction features.**
  - a star nozzle tip in a threaded coupling ring with a visible thread run-out
  - a pinch valve body above the nozzle with a clamped silicone tube through it
  - a vertical lift slide on two polished rods with a visible spring return
  - a belt-driven axis carriage with an exposed toothed belt and idler pulley
  - a hopper with a clamp band and a sight window in its wall

**Material response.** food-grade stainless with a brushed grain against translucent silicone tube, matte anodised carriage and a piped ganache bead that is dense, glossy and holds a hard edge, which is exactly what a mark gate wants.

**Use marks.**
  - a ganache film dried in the nozzle threads only
  - a polished band on both slide rods over the working stroke
  - a flour rim inside the hopper clamp band

**Context props** (all outside the task envelope).
  - a rack of sheets on runners at the far wall, outside the working sheet
  - a stainless mixer with its bowl lowered beyond the rack
  - a tempering bowl with a spatula across it on the far side
  - a cooling rack of finished shells at the frame edge
  - a bench scraper hooked on the rack upright

**Colour carriers.**
  - **red** - a raspberry ganache bead, coloured with gel
  - **orange** - an apricot bead
  - **yellow** - a lemon bead
  - **green** - a pistachio bead
  - **cyan** - a butterfly-pea bead, whose cyan is real and food-safe
  - **blue** - a blue-spirulina bead, a genuine natural colour
  - **magenta** - a blackcurrant or beetroot bead, a standard patisserie magenta
  - *note:* gel and natural food colours cover the gamut, and a piped bead is the densest, most codec-robust marker in the vocabulary

**Fit conditions** (when this setting is and is not appropriate).
  - the strongest setting available where the answer is a trail of marks appearing one at a time in order
  - the gantry moves on two axes only, so orthogonal cell steps are exact and diagonals are impossible
  - not where the marks must later move or vanish, since a piped bead stays

**Answer-preservation risks.**
  - T28 - satisfied better than any alternative: a piped bead is dense, saturated and hard-edged, so it survives h264 where a chalk or spray mark does not
  - T23 - the scraper and the cooling rack must be off the working sheet
  - T29 - the wiped band and the lifted-shell ring must not mark out the answer positions
  - T25 - warm overhead light plus a glossy bead can throw a white specular through the bead centre; keep the key broad and soft

---

## ROUTE-34 - Glasshouse propagation gantry

`glasshouse_propagation_gantry` - grid-navigation, route-following - *from directly above*

**Activity.** a propagation gantry stepping over a flood-and-drain bed of plug cells, stopping over one cell at a time during a watering-in pass.

**Surface.** a galvanised flood-and-drain bed with a shallow standing film of water in its corrugations, holding plug trays whose cells form a dense regular lattice; each cell carries a peat plug with a moist crumb rim, and a lime-scale ring marks the flood height on the bed wall.

**Surround.** a commercial glasshouse: a gutter-connected roof with vent lights part-open, a heating pipe run along the bed edge doubling as a rail, a shade screen furled overhead, a hose station with a lance on a hook, and rows of beds receding beyond.

**Lighting.** diffuse daylight through glass and a furled screen, shadowless and cool, so the plug lattice reads clearly and the standing water gives a single soft sheen without glare.

**Active object.** a propagation gantry head on a pipe-rail carriage, the head about 400 mm across.

**Construction features.**
  - a pipe-rail carriage with two flanged wheels riding the heating pipe and a sprung guide roller
  - a cross-slide beam with a rack-and-pinion drive and an exposed pinion
  - a nozzle cluster on the head with four swirl tips on a manifold
  - a moisture probe on a sprung parallel linkage that drops into a cell
  - a drip tray under the manifold with a drain spigot

**Material response.** hot-dip galvanised carriage with visible spangle against a powder-coated head, translucent water film on the bed, matte peat plugs and glossy wet plug leaves; the head is the only saturated colour.

**Use marks.**
  - lime scale crusted in the nozzle tips and along the drip spigot
  - the pipe rail polished bright only where the wheels run
  - peat staining on the probe tip and its lowest 20 mm

**Context props** (all outside the task envelope).
  - a hose station with a lance on a hook at the bed end, off the bed
  - a stack of empty plug trays on the bed end wall
  - a shade screen furled overhead, well above the plane of work
  - a heating pipe run along the far bed edge
  - a labelled-free plant marker pot standing on the bed wall

**Colour carriers.**
  - **red** - a red powder-coated gantry head, and red plug-tray plastic
  - **orange** - an orange plug tray, a standard horticultural colour
  - **yellow** - a yellow plug tray
  - **cyan** - a turquoise plug tray from a dyed-polypropylene range
  - **blue** - a blue plug tray, also standard
  - **magenta** - a magenta plug tray from the same range
  - *unsupported here:* green
  - *note:* the seedlings are green and fill every cell, so green cannot be a tracked hue; plug-tray plastic is dyed and carries the rest

**Fit conditions** (when this setting is and is not appropriate).
  - a very strong grid match: plug cells are a genuine countable lattice and the gantry moves on two axes
  - not where the agent must leave the bed or travel diagonally
  - not where the answer depends on a cell being empty, since an empty plug cell is hard to read at delivered size

**Answer-preservation risks.**
  - T13 - satisfied: a rail-and-cross-slide gantry is orthogonal by construction
  - T29 - watered plugs darken visibly and record the route; watering must be uniform or confined to cells already visited at frame zero
  - T23 - the tray stack and hose lance must be off the bed, since either removes cells
  - T30 - the galvanised bed and the peat are unsaturated, which is good; the head must carry a strong hue

---

## ROUTE-35 - Cellar bin-rack retrieval crane

`wine_cellar_bin_crane` - grid-navigation - *from the side at eye level*

**Activity.** a retrieval crane in a temperature-controlled cellar, travelling along a rack face to draw one bottle from its bin.

**Surface.** the rack face itself: an oak bin frame of square cells with chamfered rails, each cell holding bottle punts end on, the oak darkened with cellar age, a chalk-dust bloom on the lower rails and a slightly proud cell divider where a rail has moved.

**Surround.** a private cellar: a brick barrel vault with lime-washed joints, a slate floor with a drainage channel, a second rack face opposite, a humidity unit in a recess with a plain grille, and an arched doorway with a heavy door standing open.

**Lighting.** low-level linear lighting washing along the rack face from one end, so each cell mouth is a soft pocket of shadow and the bottle punts catch a rim of light; nothing glares.

**Active object.** a rack-face retrieval crane on a floor rail and a top guide, its carriage about 500 mm wide.

**Construction features.**
  - a mast running on a floor rail bogie with a top guide roller pair in a channel
  - a lift carriage on a toothed belt with a visible counterweight in the mast
  - a telescopic fork with a soft cradle and two rubber-faced grippers
  - a cable chain looping along the mast with its links clearly articulated
  - a proximity sensor head on a bracket at the fork root

**Material response.** anodised aluminium mast with a brushed grain under the dye, matte black belt, rubber gripper faces and aged oak that is wholly matte; the bottle glass is the only specular element and it is dark.

**Use marks.**
  - the floor rail polished bright only in the running band
  - chalk dust wiped clear in an arc where the fork reaches most often
  - the gripper faces glazed smooth at their contact patches

**Context props** (all outside the task envelope).
  - a humidity unit in a wall recess with a plain grille, off the rack face
  - a slate floor drainage channel below the rack
  - an arched doorway with a heavy door standing open at the aisle end
  - a stack of empty timber cases against the vault wall
  - a thermometer housing on the wall with a plain blank face

**Colour carriers.**
  - **red** - a red capsule foil on the bottle neck, and a red-anodised carriage
  - **orange** - an orange capsule foil
  - **yellow** - a yellow capsule foil
  - **green** - a green capsule foil
  - **cyan** - a turquoise-anodised carriage, the dye covering teal
  - **blue** - a blue capsule foil
  - **magenta** - a magenta capsule foil, which producers do use
  - *note:* capsule foils are dyed manufactured goods and give each bottle a small but strongly saturated identity patch that survives in a dark cellar

**Fit conditions** (when this setting is and is not appropriate).
  - a clean vertical grid: bins are a countable lattice and the crane moves on two orthogonal axes
  - not where the agent must travel diagonally or leave the face
  - not where the tracked element must be large, since a capsule foil is small at delivered size unless framed close

**Answer-preservation risks.**
  - T30 - a cellar is dark and a foil is small; check the tracked element clears the minimum blob area before committing
  - T26 - wine labels are dense text and must be specified away entirely; use unlabelled bottles stored punt-out
  - T23 - the case stack must be clear of the rack face
  - T13 - satisfied: mast plus lift carriage is orthogonal by construction

---

## ROUTE-36 - Sorting office pigeonhole carriage

`sorting_office_pigeonhole_carriage` - grid-navigation, directed-traversal - *from the side at eye level*

**Activity.** the night sort at a delivery office, a carriage travelling a wall of pigeonholes to drop one item into its slot.

**Surface.** a wall of steel pigeonholes: a dense regular lattice of open compartments with rolled front lips, a card retaining ledge in each, powder-coated in a single flat colour with the paint rubbed to bare metal along the lips, and one compartment with a bent lip from a jam.

**Surround.** a delivery office: a concrete floor with a painted walkway line, wheeled roll cages parked in a row, a bagging frame with empty pouches hanging, a wall clock with a plain face and no numerals, and a roller shutter closed at the loading end.

**Lighting.** cool linear luminaires overhead throwing a soft even wash down the wall, so every compartment mouth is an equally dark pocket and no part of the lattice is favoured.

**Active object.** a horizontal-and-vertical carriage on the pigeonhole wall, its drop head about 300 mm across.

**Construction features.**
  - a horizontal beam on two end bogies with V-rollers running a top track
  - a vertical drop head on a belt with a tensioner pulley visible at the beam end
  - a hinged dropper flap at the head mouth with a return spring
  - a festoon cable loop hanging in a shallow catenary from the beam
  - an end-of-travel buffer with a rubber cap on each side

**Material response.** powder-coated steelwork against bright rolled compartment lips, a black rubber buffer cap and matte anodised head; the whole scene is deliberately low-saturation so the carried item is the only colour.

**Use marks.**
  - the top track polished bright only inside the travel range
  - the dropper flap edge worn shiny at its contact line
  - paint rubbed to bare metal on the compartment lips at hand height

**Context props** (all outside the task envelope).
  - wheeled roll cages parked in a row on the floor, below and clear of the wall
  - a bagging frame with empty pouches hanging at the wall end
  - a roller shutter closed at the loading end
  - a wall clock with a plain blank face
  - a stack of flattened trays leaning against the wall base

**Colour carriers.**
  - **red** - a red carried item and a red powder-coated wall
  - **orange** - an orange carried item
  - **yellow** - a yellow carried item
  - **green** - a green carried item
  - **cyan** - a cyan carried item, since the items are dyed polypropylene wallets
  - **blue** - a blue carried item
  - **magenta** - a magenta carried item for the same reason
  - *note:* colour-coded route wallets are a real sorting convention, so the hue has a reason and the wall itself can be kept neutral

**Fit conditions** (when this setting is and is not appropriate).
  - a strong vertical grid: pigeonholes are countable and the carriage is orthogonal by construction
  - not where the agent must move diagonally
  - not for families needing an outdoor or naturally lit scene

**Answer-preservation risks.**
  - T26 - a sorting office is full of addresses, route codes and numerals; every one must be specified away, and this setting is unusable for families whose cells are identified by digits
  - T23 - the roll cages and trays must not stand in front of any compartment the route uses
  - T13 - satisfied: beam plus drop head is orthogonal
  - T24 - a second identical wallet of the tracked hue in a compartment would steal the binding

---

## ROUTE-37 - Allotment plot irrigation boom

`allotment_plot_irrigation_boom` - grid-navigation, route-following - *from directly above*

**Activity.** a shared allotment on a summer evening, a travelling irrigation boom stepping plot by plot along the site path.

**Surface.** a block of rectangular allotment plots divided by trodden grass paths, each plot a different worked texture of tilth, mulch or straw, the paths of equal width and equal wear throughout, and a standpipe apron of slabs at one corner.

**Surround.** an allotment site: a chestnut paling fence, a run of self-built sheds with felt roofs, a water butt on blocks at each shed, a comfrey bin, a row of fruit cordons on posts along the boundary, and open playing fields beyond the fence.

**Lighting.** warm low evening sun raking across the plots, so each bed edge casts a long shadow that makes the plot lattice unmistakable while the paths stay evenly lit.

**Active object.** a travelling irrigation boom on a hose reel carriage, the boom 4 m across.

**Construction features.**
  - a hose reel drum with the layflat hose visibly wound in even courses
  - a boom of galvanised tube with sprinkler bodies at fixed spacings, each on a swivel
  - a turbine drive housing at the reel end with a gear cover and a speed lever
  - two spudded ground wheels with lugged rims and a bearing cap
  - a folding outrigger leg at each corner with a pin and lynch clip

**Material response.** galvanised tube and powder-coated drum flanges against orange layflat hose, matte wet soil and dry straw; a fine spray adds a translucent veil that must be kept off the tracked element.

**Use marks.**
  - hose scuffing on the drum flange lip where it feeds on
  - soil packed on the ground wheel spuds and flung onto the frame
  - limescale crusting on three of the sprinkler swivels

**Context props** (all outside the task envelope).
  - a run of self-built sheds with felt roofs along the fence, outside the plots
  - a water butt on blocks beside each shed
  - a comfrey bin at the site corner
  - a chestnut paling fence around the whole site
  - a wheelbarrow tipped on its nose against a shed

**Colour carriers.**
  - **red** - a red-flowered runner bean row and red plot marker pegs
  - **orange** - the orange layflat hose, which is what irrigation hose is actually made in
  - **yellow** - a yellow plot marker peg and yellow-flowered courgettes
  - **cyan** - a turquoise-dyed netting or a turquoise marker peg
  - **blue** - a blue water butt and blue marker pegs
  - **magenta** - a magenta dahlia row, a real allotment plant
  - *unsupported here:* green
  - *note:* the site is overwhelmingly green, so green cannot be tracked; marker pegs and dyed plastics carry the rest

**Fit conditions** (when this setting is and is not appropriate).
  - good for a coarse grid where a cell is a whole plot
  - not for a fine lattice, since plots are large and few
  - not where the mover must pivot, since the boom is drawn along a line

**Answer-preservation risks.**
  - T29 - a watered plot darkens and records the route; watering must be confined to plots already behind the machine at frame zero
  - T23 - the barrow and butts must stay off the plots and paths in the route
  - T30 - the scene is dominated by green foliage; a green tracked element is unmeasurable here
  - T25 - low warm sun shifts every hue; check the tracked hue in this light

---

## ROUTE-38 - Mosaic floor conservation gantry

`mosaic_floor_conservation_gantry` - grid-navigation, graph-connection - *from directly above*

**Activity.** the conservation of a Roman mosaic floor, a low gantry stepping over the tessellated field to reset one tessera at a time.

**Surface.** an excavated mosaic floor: a dense field of cut stone and vitreous glass tesserae in a regular grid of setting beds, lime mortar joints of even width, a lifted patch where the bedding failed, a light dust film brushed uniformly, and a datum string line stretched clear of the working area.

**Surround.** a conservation shelter over an excavation: scaffold uprights with timber walk boards at the field edge, a soil section wall with a stepped profile, a spoil barrow on the ramp, tarpaulin walls lit from behind, and a trench sump with a pump hose.

**Lighting.** a raking portable light from one side that reveals the tesserae as individual cut cubes with their own facets, plus soft ambient from the tarpaulin walls so nothing falls to black.

**Active object.** a low conservation gantry on padded rails, the setting head about 150 mm across.

**Construction features.**
  - two padded rails on adjustable feet with a spirit vial set into one
  - a cross carriage on linear bearings with an exposed leadscrew and a knurled adjuster
  - a vacuum pick head with a compliant rubber cup and a bleed hole
  - a fine-jet mortar syringe on a parallel arm with a graduated barrel and no printed marks
  - a camera arm with a ring light and a folding hinge

**Material response.** anodised aluminium carriage, matte black bearings, translucent rubber cup and vitreous glass tesserae that are the strongest saturated colour in the frame, set against wholly matte lime mortar and stone.

**Use marks.**
  - mortar dust settled in the leadscrew threads only
  - the rubber cup rim glazed smooth at its contact ring
  - one rail pad compressed flat where the gantry sits most

**Context props** (all outside the task envelope).
  - a spoil barrow on the excavation ramp, off the floor
  - scaffold uprights with timber walk boards at the field edge
  - a trench sump with a pump hose at the far corner
  - a tray of loose tesserae resting on a walk board, not on the mosaic
  - a datum string line stretched clear of the working area

**Colour carriers.**
  - **red** - a red vitreous glass tessera, a staple mosaic colour
  - **orange** - an orange tessera
  - **yellow** - a yellow tessera
  - **green** - a green tessera
  - **cyan** - a turquoise tessera, which is a staple of vitreous glass ranges and the most reliable natural cyan available anywhere in this group
  - **blue** - a cobalt blue tessera
  - **magenta** - a magenta tessera from a modern conservation range
  - *note:* vitreous glass mosaic is the single best full-gamut flat object in the vocabulary, cyan included

**Fit conditions** (when this setting is and is not appropriate).
  - excellent for a fine grid or for a connect-the-nodes family where the nodes are tesserae
  - not for a vehicle family, since nothing drives here
  - not where the tracked element must be large, since a 20 mm tessera needs a close framing to read

**Answer-preservation risks.**
  - T28 - individual tesserae are small; if a mark must be drawn, it should span several tesserae so the stroke clears the coverage bar
  - T23 - the loose-tessera tray and the string line must never cross the field the route uses
  - T29 - the lifted patch must not sit on the answer path, or it marks it out
  - T32 - at delivered size a 20 mm tessera is under the legibility floor; frame close or use the 50 mm size

---

## ROUTE-39 - Vertical farm rack shuttle

`vertical_farm_rack_shuttle` - grid-navigation, directed-traversal - *from the side at eye level*

**Activity.** a growing tower being worked overnight, a shuttle travelling the rack face to pull one growing channel out of its level.

**Surface.** the rack face: a grid of growing channels stacked on levels, each channel mouth a shallow rectangular opening with a moulded lip, a nutrient drip line running along every level, a mineral bloom on two channel lips and a wet sheen in the return gutter.

**Surround.** a vertical farm grow room: an aisle between two rack faces, a foil-faced insulated wall, a nutrient dosing skid behind a mesh guard, a fan coil unit high on the wall, and a sealed door with a viewing port at the aisle end.

**Lighting.** magenta-pink horticultural LED bars on every level, an even and unmistakable field colour that washes the aisle, plus a neutral maintenance strip above the shuttle track so the machine itself is not colour-cast.

**Active object.** a rack-face shuttle on a mast, its extraction head about 600 mm wide.

**Construction features.**
  - a mast on a floor rail with a top guide roller running in a channel
  - an extraction head with two sprung latch fingers and a roller bed
  - a cable chain looping along the mast with clearly articulated links
  - a vertical lift belt with a visible toothed profile and a tension idler
  - a bumper bar at the mast foot on two rubber mounts

**Material response.** food-safe stainless and anodised aluminium against white channel plastic, translucent drip tube and the matte foil wall; every surface is low-gloss because the LED field would otherwise flare.

**Use marks.**
  - latch fingers polished bright at their tips
  - mineral scale ringing the two channel lips nearest the drip header
  - the floor rail bright only in the running band

**Context props** (all outside the task envelope).
  - a nutrient dosing skid behind a mesh guard at the aisle end, outside the face
  - a fan coil unit high on the wall
  - a stack of clean empty channels on a dolly at the aisle end
  - a sealed door with a viewing port
  - a hose coil hung on the wall bracket

**Colour carriers.**
  - **red** - a red-anodised shuttle head or a red channel end cap
  - **orange** - an orange end cap
  - **yellow** - a yellow end cap
  - **green** - the crop in the channels, which is a large static field
  - **cyan** - a turquoise-anodised head
  - **blue** - the blue LED component and blue end caps
  - **magenta** - the horticultural LED field itself, a magenta-pink that exists for a documented reason and is the most honest magenta in this group
  - *note:* because the LED field is magenta, every tracked hue must be checked under that cast: a white-balanced shot will not save a hue that sits near magenta

**Fit conditions** (when this setting is and is not appropriate).
  - a strong vertical grid: channels and levels are countable and the shuttle is orthogonal
  - not where the answer depends on a hue near magenta or near the LED cast
  - not for families needing daylight

**Answer-preservation risks.**
  - T25 - this is the textbook coloured-light trap: a magenta LED field shifts every measured hue, so either use the neutral maintenance strip over the tracked object or pick this setting only for magenta-carrying families
  - T13 - satisfied: mast plus lift is orthogonal
  - T23 - the channel dolly must stand outside the rack face
  - T30 - white channel plastic under magenta light reads pink and can register as a tracked hue; specify grey channels instead

---

## ROUTE-40 - Ferry marshalling lanes

`ferry_marshalling_lanes` - grid-navigation, directed-traversal - *from directly above*

**Activity.** a ferry terminal between sailings, a marshalling vehicle crossing the painted lane blocks to reposition a lane divider.

**Surface.** a concrete marshalling apron painted into a lattice of numbered lane blocks, the paint worn thin in the wheel tracks and thick at the block corners, a tar-sealed joint every few blocks, salt bloom near the linkspan and a drainage channel crossing two lanes.

**Surround.** a ferry terminal: a linkspan with its hydraulic rams at the quay edge, a check-in canopy on slender columns, a wave wall with a handrail, a row of lane divider posts on their bases, a berthed vessel bow visor beyond the linkspan, and open harbour water.

**Lighting.** bright coastal daylight with high cloud, so the painted lattice reads at full contrast, the concrete keeps an even value and nothing casts a shadow long enough to cross a lane block.

**Active object.** a marshalling utility vehicle with a rear post carrier, about 4 m long.

**Construction features.**
  - a flatbed rear with a post carrier rack and two ratchet straps
  - a beacon bar on the cab roof with two lens sections and a mounting foot
  - a nudge bar across the nose with rubber end caps on brackets
  - a hydraulic post-setting arm folded along the bed side with a visible ram
  - chunky block-tread tyres on unfaired steel rims

**Material response.** high-visibility fleet paint that stays saturated in coastal glare, matte tyre rubber, bright galvanised post carrier and a concrete apron that is entirely matte; salt bloom dulls everything at the quay edge.

**Use marks.**
  - salt corrosion blooming on the post carrier feet only
  - paint scuffed on the nudge bar rubber caps
  - tyre rubber transfer on the bed edge where posts are dragged on

**Context props** (all outside the task envelope).
  - a check-in canopy on slender columns beyond the lanes
  - a row of spare lane divider posts on bases stacked at the apron edge
  - a wave wall with a handrail along the quay
  - a berthed vessel bow visor beyond the linkspan
  - a lifebuoy station on the wave wall

**Colour carriers.**
  - **red** - a red-liveried marshalling vehicle and red lane divider posts
  - **orange** - an orange-liveried vehicle, the commonest for a working apron
  - **yellow** - a yellow vehicle and yellow lane paint
  - **green** - a green-liveried vehicle
  - **blue** - a blue-liveried vehicle
  - *unsupported here:* cyan, magenta
  - *note:* if the lane paint is yellow then a yellow vehicle is unusable; specify white lane paint when the family needs yellow

**Fit conditions** (when this setting is and is not appropriate).
  - good for a coarse grid where a cell is a lane block
  - not where the agent must pivot at a block corner, since this vehicle is steered
  - strong for directed families, because marshalling lanes are genuinely one-way

**Answer-preservation risks.**
  - T26 - lane numbers are the defining feature of a real marshalling apron and are banned; specify plain painted blocks with no numerals, which also rules this setting out for families whose cells carry digits
  - T13 - a steered 4 m vehicle cannot make a block-to-block right angle; widen the blocks or choose another setting
  - T23 - the spare post stack must be off every lane block in the route
  - T24 - the beacon bar is a saturated amber source and must be separated from an orange mover

---

## ROUTE-41 - Salt pan harvesting grid

`salt_pan_harvesting_grid` - grid-navigation, route-following - *from directly above*

**Activity.** a solar salt works at the end of the season, a small harvester crossing the lattice of evaporation pans to work one crystalliser.

**Surface.** a lattice of shallow evaporation pans divided by compacted earth bunds of even width, each pan a different stage of evaporation and therefore a different colour, with a salt crust rim at every waterline and cart ruts along the bund tops.

**Surround.** a coastal salt works: a feeder channel with a timber sluice gate, a conical salt stack under a tarpaulin at the works end, a pump house with a corrugated roof, a causeway track raised above the pans, and salt marsh and open sea beyond.

**Lighting.** high hard sun with a strong sky bounce, so the wet pans read as flat mirrors of the sky in places and the crystallised pans read chalk-bright; the bunds hold their earth colour.

**Active object.** a light salt harvester on flotation tyres, about 3.5 m long with a side-discharge conveyor.

**Construction features.**
  - a gathering auger across the nose with a visible flighting spiral and end bearing
  - a side-discharge conveyor on a hinged frame with a rubber belt and a tensioner
  - four wide flotation tyres on rims with a visible bolt circle
  - a stainless hopper with a sloped floor and a corrosion-resistant liner seam
  - a folding operator canopy on two struts, folded flat

**Material response.** marine-grade stainless and epoxy-coated steel that resist the brine, with a deliberately matte finish; salt crust is chalky and opaque, brine is either mirror-flat or milky, and the bund earth is entirely diffuse.

**Use marks.**
  - salt crust built up on the auger flighting ends and on the tyre sidewalls
  - the conveyor belt edge frayed at one side only
  - epoxy paint blistered along the hopper lower seam

**Context props** (all outside the task envelope).
  - a conical salt stack under a tarpaulin at the works end, off the pans
  - a pump house with a corrugated roof beyond the causeway
  - a timber sluice gate in the feeder channel
  - a stack of harvest sleds on the causeway
  - a marker pole at the pan corner, on the bund

**Colour carriers.**
  - **red** - a red-brown pan at the densest stage
  - **orange** - an orange-toned pan at an intermediate stage
  - **yellow** - a yellow-ochre pan margin
  - **green** - a green pan at low density where algae differ
  - **cyan** - a turquoise shallow pan, which occurs where the brine is thin over pale crust
  - **blue** - a blue pan reflecting the sky at low density
  - **magenta** - a pan at high brine density coloured deep pink by halophilic algae, a genuinely occurring and strongly saturated magenta with a real biological reason
  - *note:* salt pans are one of the very few natural settings that carry magenta and cyan honestly, because the colour is the process

**Fit conditions** (when this setting is and is not appropriate).
  - an excellent coarse grid: pans are a countable lattice and the bunds are the walls between them
  - not where the agent must enter a pan the abstract keeps empty, since a machine in a pan destroys the crust
  - not for families needing an indoor or controlled light

**Answer-preservation risks.**
  - T24 - pan colours are large saturated fields; a tracked mover must not share a hue with any pan in frame
  - T22 - a mirror-flat pan doubles everything above it and can create a second blob of the tracked hue; specify wind-ruffled or crusted pans
  - T29 - worked pans look different from unworked ones and record the route; keep the worked state uniform or behind the machine
  - T13 - a four-wheel harvester steers, so bund-to-bund right angles are not available at cell scale

---

## ROUTE-42 - Supermarket aisle shelf scan

`supermarket_aisle_shelf_scan` - route-following, grid-navigation - *from directly above*

**Activity.** an overnight availability scan in a supermarket, a tall scanning robot running the aisle grid at walking pace.

**Surface.** a polished homogeneous vinyl floor with a fine embedded sparkle, aisle-end floor graphics worn at the corners, a buffed lane down each aisle centre, a floor joint at the bay lines, and a shallow trolley-wheel polish along the main run.

**Surround.** a supermarket at night: gondola shelving bays with plain unbranded facings, chilled cabinets with their night blinds pulled down, a promotional end cap stripped to bare shelf, a stack of roll cages at the aisle end, and the ceiling grid with half the lights on.

**Lighting.** half-lit night mode: alternate ceiling fittings on, so the aisle floor has a regular rhythm of brighter and dimmer bands that must never align with the answer route, and the robot carries a consistent hue in both bands.

**Active object.** a tall autonomous shelf-scanning robot, about 1.8 m high on a 600 mm footprint.

**Construction features.**
  - a vertical camera mast with a column of lens ports behind a smoked strip
  - a differential drive base with two powered wheels and four casters under a skirt
  - a lidar band recessed at knee height with a continuous slot window
  - a handle recess and a lift point moulded into the mast top
  - a charging shoe pair on the base flank with sprung contacts

**Material response.** matte painted mast and base that hold hue in half light, smoked polycarbonate lens strip, black tyre rubber and a vinyl floor that returns a broad soft sheen; the shelving is deliberately unbranded and low-saturation.

**Use marks.**
  - the charging shoe contacts burnished bright
  - a rub band on the base skirt at shelf-toe height
  - dust settling in the lidar slot on the leading side only

**Context props** (all outside the task envelope).
  - a stack of roll cages at the aisle end, outside every aisle in the route
  - chilled cabinets with night blinds pulled down along the far aisle
  - a stripped promotional end cap beyond the route
  - a wet floor sign folded flat against the gondola end
  - a pallet truck parked nose-in at the back aisle

**Colour carriers.**
  - **red** - a red-painted robot mast
  - **orange** - an orange mast
  - **yellow** - a yellow mast
  - **green** - a green mast
  - **cyan** - a cyan mast
  - **blue** - a blue mast
  - **magenta** - a magenta mast
  - *note:* the entire store is specified unbranded and low-saturation so the mover owns every hue; this is a deliberate inversion of a real supermarket, and it must be stated in the brief or the editor will fill the shelves with packaging

**Fit conditions** (when this setting is and is not appropriate).
  - good where aisles and bays form a coarse grid and the agent pivots at aisle ends
  - not where packaging must be visible, since real packaging is wall-to-wall text
  - not where more than one robot is needed

**Answer-preservation risks.**
  - T26 - a supermarket is the most text-dense environment in this whole library; every facing, shelf edge and sign must be specified blank, and any family whose task involves reading is ruled out
  - T13 - satisfied: a differential drive base pivots at an aisle end
  - T29 - the buffed lane and the lighting bands must not align with the answer route
  - T23 - the roll cages and pallet truck must be outside every aisle the route uses

---

## ROUTE-43 - Apiary hive grid inspection

`apiary_hive_grid_crawler` - grid-navigation, route-following - *from directly above*

**Activity.** a spring inspection round at an out-apiary, a low tracked carrier moving between hives set out on a grid of stands.

**Surface.** a wildflower meadow mown into a grid of access strips between hive stands, the standing sward left long in the blocks and the strips cut short and even, with a bare scuffed patch at each stand foot and a mole run crossing one block.

**Surround.** an out-apiary: painted hive boxes on low stands, a hawthorn hedge on two sides, a water trough on a post at the meadow edge, a stack of spare supers under a weighted cover, a stile in the hedge, and a wooded ridge beyond.

**Lighting.** bright breezy spring daylight with fast-moving cloud, so the meadow alternates between sun and soft shade; the hive paint stays saturated in both, which is why painted boxes are the colour carrier here.

**Active object.** a low tracked equipment carrier, about 1.2 m long with a flat load deck.

**Construction features.**
  - two rubber tracks over visible drive sprockets and three road wheels each
  - a flat load deck with stake pockets at the corners and a ratchet strap reel
  - a folding tiller handle with a twist grip and a cable run clipped along it
  - a skid plate under the nose with a bolted-on wear strip
  - a battery box on the deck underside with a hinged lid and a vent

**Material response.** powder-coated frame and deck against matte track rubber, bright bare steel at the skid plate wear strip, and hive boxes in flat exterior paint which is the most saturated thing in the meadow.

**Use marks.**
  - grass sap greening the track cleats and the lower frame
  - the skid plate wear strip polished bright at its leading edge
  - propolis smeared on the deck edge at one corner

**Context props** (all outside the task envelope).
  - a stack of spare supers under a weighted cover at the meadow edge
  - a water trough on a post beyond the stands
  - a stile in the hawthorn hedge
  - a smoker resting on the spare super stack, off the strips
  - a hedge-side fence line with a strainer post

**Colour carriers.**
  - **red** - a red-painted hive box
  - **orange** - an orange-painted hive box
  - **yellow** - a yellow-painted hive box
  - **cyan** - a turquoise-painted hive box
  - **blue** - a blue-painted hive box
  - **magenta** - a magenta-painted hive box
  - *unsupported here:* green
  - *note:* beekeepers paint hives in strong distinct colours so bees orient to the right entrance, which is a documented reason for a full-gamut palette in a meadow; green is the sward and cannot be tracked

**Fit conditions** (when this setting is and is not appropriate).
  - good for a coarse grid where a cell is a hive stand and the strips are the corridors
  - not where the agent must move faster than a walking carrier
  - not where a cell must read as empty, since an empty stand is subtle from above

**Answer-preservation risks.**
  - T24 - hive colours are chosen to be distinct, so if the mover shares a hue with a hive the gate will bind the wrong object; reserve one hue for the carrier and give the hives the rest
  - T23 - the smoker and super stack must be off every strip in the route
  - T29 - the cut strips must be equally cut, with no strip mown more recently than another
  - T13 - a tracked carrier can counterrotate, so a strip-to-strip right angle is legitimate

---

## ROUTE-44 - Nursery floor coding robot

`nursery_coding_robot_carpet` - grid-navigation, directed-traversal - *from directly above*

**Activity.** a nursery coding session set up before the children arrive, a floor robot stepping across a printed carpet grid from its start square.

**Surface.** a heavy-duty loop-pile carpet printed with a square grid of plain coloured cells and no numerals or letters, the pile flattened along the doorway traffic line, a faint pressure ring where a storage tub stands, and a taped joint between two carpet pieces at one edge.

**Surround.** a nursery room: low open storage cubes along one wall, a soft play block stack, a reading tent with its flap tied back, a window with a blind at half height, and a coat rail with plain pegs at child height.

**Lighting.** soft daylight through a half-lowered blind plus a warm ceiling fitting, giving even light with a gentle gradient across the carpet; the robot shell keeps a consistent hue in both halves.

**Active object.** a rechargeable floor coding robot, a rounded 130 x 130 x 100 mm body.

**Construction features.**
  - large soft-touch directional buttons moulded into the top shell with a raised arrow relief
  - a translucent dome over an internal lamp that glows through the shell
  - two wide drive wheels on a sprung axle with a moulded tread pattern
  - a charging socket in a rubber-flapped recess on the tail
  - a clip-on carriage hitch moulded into the nose

**Material response.** soft-touch moulded ABS with a satin finish that holds hue evenly, a translucent dome, matte tyre rubber and loop-pile carpet that is entirely diffuse; the robot is deliberately the glossiest thing on the floor.

**Use marks.**
  - the directional button reliefs polished smooth from use
  - a scuffed nose where the robot has run into the storage cubes
  - carpet fluff caught around the wheel axle ends

**Context props** (all outside the task envelope).
  - low open storage cubes along the wall, off the printed grid
  - a soft play block stack in the corner
  - a reading tent with its flap tied back beyond the grid
  - a stack of plain activity cards face-down on a storage cube
  - a coat rail with plain pegs on the wall

**Colour carriers.**
  - **red** - a red robot shell and red printed carpet cells
  - **orange** - an orange shell
  - **yellow** - a yellow shell and yellow carpet cells
  - **green** - a green shell and green carpet cells
  - **cyan** - a cyan shell
  - **blue** - a blue shell and blue carpet cells
  - **magenta** - a magenta shell
  - *note:* both the robot and the carpet cells are dyed manufactured goods, so the gamut is complete, but the mover and the cells must never share a hue

**Fit conditions** (when this setting is and is not appropriate).
  - the cleanest small-scale grid match available: this machine is designed to move exactly one cell per step and to turn ninety degrees on the spot
  - not where the environment must read as adult or industrial
  - not where the mover must travel diagonally, since the machine cannot

**Answer-preservation risks.**
  - T13 - satisfied completely, and this is the setting to reach for when the abstract path is a strict orthogonal cell walk
  - T24 - printed carpet cells are large saturated areas; the robot hue must differ from every cell hue by a comfortable margin
  - T29 - the flattened traffic line must not run along the answer route
  - T26 - number and letter tiles are the norm in a real nursery and are banned; specify plain coloured cells only

---

## ROUTE-45 - Tidal oyster trestle grid

`tidal_oyster_trestle_grid` - grid-navigation, route-following - *from directly above*

**Activity.** a low-water round on an oyster farm, a quad and trailer working the lanes between trestle rows to turn the bags on one trestle.

**Surface.** a tidal mudflat at low water: firm rippled sand with standing water in the ripple troughs, tractor lanes compacted between the trestle rows, worm casts scattered evenly, and a weed line marking the last high tide across one corner.

**Surround.** an oyster farm: steel trestle rows in a regular grid holding mesh bags, a shingle causeway to the shore, a workboat lying over on the mud, marker withies at the lease corners, a low sea wall with a slipway, and open estuary beyond.

**Lighting.** bright flat estuary light under high cloud, so the wet sand returns a broad sheen without glare, the trestles read as clean dark lines and the bag mesh keeps its colour.

**Active object.** a utility quad with a flatbed trailer, about 3.5 m over the coupling.

**Construction features.**
  - a tubular trailer chassis with a drop-down tailgate on two hinge straps
  - balloon low-pressure tyres with a wide shallow tread and a visible bead ring
  - a rear rack with a lashing rail and two bungee hooks
  - a coupling hitch with a lynch pin and a jockey wheel folded up
  - a bash plate under the nose with bolt heads proud

**Material response.** marine-primed enamel over steel with a matte finish that survives salt, black balloon tyre rubber, galvanised trestle steel with a dulled spangle, and dyed polyethylene mesh bags that hold a saturated colour against grey mud.

**Use marks.**
  - salt and mud crusted in the tyre bead ring and flung up the trailer front panel
  - the bash plate polished bright on its leading edge
  - galvanising dulled to a chalky grey on the seaward trestle legs only

**Context props** (all outside the task envelope).
  - a workboat lying over on the mud beyond the lease, outside every lane
  - a shingle causeway to the shore at one edge
  - marker withies at the lease corners
  - a stack of empty mesh bags on the causeway
  - a slipway in the low sea wall beyond the flat

**Colour carriers.**
  - **red** - a red mesh oyster bag, a standard grading colour
  - **orange** - an orange mesh bag, the commonest
  - **yellow** - a yellow mesh bag
  - **green** - a green mesh bag
  - **cyan** - a turquoise mesh bag from the same range
  - **blue** - a blue mesh bag
  - **magenta** - a magenta mesh bag from an extended grading range
  - *note:* oyster bags are colour-coded by mesh size and stock age, which gives a full-gamut palette a working reason on a grey mudflat

**Fit conditions** (when this setting is and is not appropriate).
  - good for a coarse grid where a cell is a trestle position and the lanes are the corridors
  - not where the agent must pivot at a lane junction, since a quad and trailer cannot
  - not where the tide state must change, since the whole scene depends on low water

**Answer-preservation risks.**
  - T13 - a quad with a trailer needs a wide corner; use for row-and-return routes, not cell-to-cell right angles
  - T23 - the bag stack and the withies must be on the causeway or lease corners, never in a lane
  - T29 - turned bags look different from unturned ones and record the route; keep the turned state behind the machine
  - T22 - standing water in the ripples returns a broken reflection that can register as extra blobs of a bag colour

---

## ROUTE-46 - Machine room patch field

`machine_room_patch_field` - graph-connection, directed-traversal - *from the side at eye level*

**Activity.** a change window in a broadcast machine room, coloured patch cords being run between socket rows so only the intended circuits are joined.

**Surface.** a vertical rack face of socket rows: machined socket bezels in a regular horizontal run, a brushed aluminium fascia between rows, cable management bars with rolled edges, captive fixing screws in oval slots, and a fine dust shadow above each bar.

**Surround.** a machine room: two rack bays with mesh doors swung open, a floor of perforated raised tiles with a lifting handle hole, a cable riser brush plate at the floor, a cooling duct overhead with a diffuser, and a fire suppression nozzle on the wall.

**Lighting.** cool even ceiling lighting plus a spill of green and amber equipment indicators, arranged so the indicator spill never lands on the socket rows the patch cords occupy.

**Active object.** a quarter-inch patch cord with moulded strain reliefs, 600 mm long, plugged between two sockets.

**Construction features.**
  - a moulded strain relief boot at each end with a stepped taper and a visible moulding seam
  - a machined plug barrel with a knurled grip band and a sprung tip
  - a braided jacket with a visible weave direction that changes as the cord curves
  - a socket bezel with a chamfered mouth and a spring latch slot
  - a cable management bar with a rolled edge over which the cord drapes

**Material response.** braided textile jacket that holds a flat saturated colour with no specular, machined nickel plug barrels giving two hard highlights per cord, brushed aluminium fascia with an anisotropic streak, and matte black rack steel.

**Use marks.**
  - plug barrel knurling polished smooth where it is gripped
  - the jacket flattened where it has hung over the management bar
  - one bezel mouth chamfer brightened by repeated insertion

**Context props** (all outside the task envelope).
  - a mesh rack door swung open at the bay edge, outside the patch field
  - a cable riser brush plate at the floor below the racks
  - a spare cord hank hung on a hook at the bay upright
  - a cooling diffuser overhead
  - a perforated floor tile with its lifting handle hole beside the bay

**Colour carriers.**
  - **red** - a red braided patch cord
  - **orange** - an orange cord
  - **yellow** - a yellow cord
  - **green** - a green cord
  - **cyan** - a cyan cord, since patch cord jackets are dyed across the full range
  - **blue** - a blue cord
  - **magenta** - a magenta cord for the same reason
  - *note:* colour-coded patching is a working convention, so every hue has a reason; the rack itself must be kept black and the indicator spill kept off the field

**Fit conditions** (when this setting is and is not appropriate).
  - the natural home for a connect-the-pairs family, because a cord physically joins exactly two sockets and nothing else
  - not where an edge must be straight, since a real cord hangs in a catenary
  - not for families whose nodes must move

**Answer-preservation risks.**
  - T23 - this is the trap this setting exists to guard: no spare cord, no cable tie, no management bar may read as an extra edge between two sockets; state that only task edges are patched
  - T26 - a real patch field is covered in port labels and numbering; every one must be specified away
  - T30 - black rack steel and nickel barrels are unsaturated, which is good: the cords carry all the hue
  - T29 - a socket that is obviously the only free one answers the question; keep the free sockets plural and evenly distributed

---

## ROUTE-47 - Polytunnel drip manifold runs

`polytunnel_drip_manifold` - graph-connection - *from directly above*

**Activity.** an irrigation manifold being reconfigured in a polytunnel, microtubes being run from manifold ports to individual pots before the season starts.

**Surface.** a bark-mulched growing bed with a woven ground cover under it showing at the edges, a compacted walking strip down the centre, damp patches where the last test run wetted the mulch, and a header pipe lying along the bed edge on saddle clips.

**Surround.** a polytunnel: hooped steel frame with a polythene skin drum-tight and slightly milky, a roll-up side vent half open, a water butt with a tap at the tunnel end, a staging of empty pots on runners, and an outdoor bed visible through the vent.

**Lighting.** soft diffused daylight through the milky polythene, shadowless and slightly cool, which keeps every microtube the same tone along its whole run and stops any part of the network being favoured.

**Active object.** a 4 mm microtube run from a manifold port to a pot stake, about 700 mm long.

**Construction features.**
  - a barbed manifold port with a moulded collar and a visible barb ridge
  - a moulded pot stake with a tube clip and a splayed foot
  - a compression elbow mid-run with a nut and a taper seat
  - a manifold body with numbered-free port bosses cast in a row
  - a saddle clip holding the header pipe with a screw through its flange

**Material response.** matte extruded polyethylene tube that reads as a clean flat colour line, translucent compression fittings, a chalky mulch that is entirely diffuse and a milky polythene skin that acts as one enormous soft source.

**Use marks.**
  - bark dust dulling the tube along the lengths that lie on the mulch, but not where it lifts
  - a lime scale ring at two barb collars
  - the header pipe flattened slightly under one saddle clip

**Context props** (all outside the task envelope).
  - a water butt with a tap at the tunnel end, outside the bed
  - a staging of empty pots on runners along the far side
  - a roll-up side vent half open in the skin
  - a coil of spare tube hung on a hoop upright
  - a hand fork stood in the mulch at the bed corner, off the network

**Colour carriers.**
  - **red** - a red microtube run, sold for flow coding
  - **orange** - an orange run
  - **yellow** - a yellow run
  - **cyan** - a turquoise run, since irrigation microtube is dyed across the range
  - **blue** - a blue run
  - **magenta** - a magenta run
  - *unsupported here:* green
  - *note:* microtube is colour-coded by flow rate, which is a working reason for a full palette; green is the planting and cannot be tracked

**Fit conditions** (when this setting is and is not appropriate).
  - good for a connect-the-pairs family where each edge is a physical tube between two named ports
  - not where edges must cross without touching, since two tubes crossing on mulch read as a junction
  - not where a node must move

**Answer-preservation risks.**
  - T23 - the spare tube coil and the hand fork must be outside the network area, since a loose tube reads as an extra edge
  - T29 - a wetted pot records which ports are already connected; keep the bed uniformly damp or uniformly dry
  - T30 - bark and ground cover are unsaturated, which is ideal; the tubes carry all the hue
  - T28 - a 4 mm tube is thin and may fall under the tracker's thin-object rule; use a 7 mm supply tube if the edge must be measured

---

## ROUTE-48 - Beer garden festoon rigging

`beer_garden_festoon_rigging` - graph-connection, directed-traversal - *from a low three-quarter angle*

**Activity.** festoon lighting being rigged across a pub garden at dusk, catenaries being run from post to post before opening.

**Surface.** a self-binding gravel courtyard rolled firm, with a slight camber to a gully, rain-washed pale in the open and darker under the canopy, a weed line at the wall base and a scuffed arc where the gate swings.

**Surround.** a pub garden: rendered walls with a stone plinth, oak posts set in the gravel with galvanised post shoes, a pergola beam at one side, a long trestle seat against the wall, a log store under a lean-to, and a lit window in the building beyond.

**Lighting.** last blue light in the sky with the festoon bulbs just switched on, so each bulb is a small bright source and the gravel takes a cool ambient; the contrast between warm bulb and blue ambient is the scene's whole material story.

**Active object.** a festoon run of lacquered bulbs on a rubber cable, the run about 6 m between posts.

**Construction features.**
  - moulded rubber lampholders spaced evenly along the cable, each with a shoulder flange
  - a stainless catenary wire beside the cable with a thimble and grip at each end
  - a turnbuckle at the post end with visible thread and a locknut
  - an eye bolt through the post with a washer bearing plate
  - lacquered bulb glass with a visible filament cage inside

**Material response.** lacquered coloured glass that transmits rather than reflects, so the bulb is a saturated light source and not a painted object, against matte rubber cable, bright stainless catenary wire and entirely diffuse gravel.

**Use marks.**
  - lacquer worn thin at the bulb crown where it is handled during changes
  - a green bloom on the brass thread of one lampholder
  - the post eye bolt washer bedded into the timber

**Context props** (all outside the task envelope).
  - a long trestle seat against the wall, outside the rigging area
  - a log store under a lean-to at the garden end
  - a folded parasol strapped in its base at the wall
  - a gravel gully grating at the courtyard low point
  - a lit window in the building beyond the posts

**Colour carriers.**
  - **red** - a red lacquered festoon bulb
  - **orange** - an orange bulb
  - **yellow** - a yellow bulb
  - **green** - a green bulb
  - **cyan** - a turquoise bulb, which festoon ranges do include
  - **blue** - a blue bulb
  - **magenta** - a magenta bulb from the same range
  - *note:* a lacquered bulb is an emissive colour carrier, which keeps its hue in blue dusk light where a painted object would not; this is one of very few settings where the tracked element emits

**Fit conditions** (when this setting is and is not appropriate).
  - good for a connect-the-nodes family where posts are nodes and catenaries are edges
  - not where an edge must be a straight line, since a festoon hangs
  - not where the scene must be brightly lit, since the bulbs only read against a dim ambient

**Answer-preservation risks.**
  - T23 - a stray guy line, a parasol cord or a hanging basket chain would read as an extra edge; state that only task edges are strung
  - T25 - a lit bulb throws its own colour onto the post and gravel near it, which shifts nearby measured hues; keep bulbs of different hues well separated
  - T29 - an already-fitted eye bolt on a post announces which posts get connected; put eye bolts on every post
  - T22 - the bulbs reflect in a wet gravel patch and can duplicate as extra blobs; keep the gravel dry

---

## ROUTE-49 - Embroidery eyelet joining

`embroidery_eyelet_joining` - graph-connection - *from directly above*

**Activity.** a piece of counted work in progress, floss being carried between worked eyelets so that only the intended pairs are joined on the surface.

**Surface.** even-weave linen stretched drum-tight in a hoop, its warp and weft giving a fine regular lattice, a slight sheen where the weave crosses, a soft tension dimple at each worked eyelet and a faint hoop ring pressed into the cloth at the edge.

**Surround.** a textile studio: a padded chair back, a spool stand with unwound threads, a tin of needles with the lid off, a folded length of cloth over a chair arm, and a window with a linen blind giving even side light.

**Lighting.** soft north light from one side, raking just enough to raise the weave as a fine relief and to give each floss strand its own thread of highlight without flare.

**Active object.** a six-strand cotton floss carry between two worked eyelets, the eyelets 8 mm across and the carry 60 to 120 mm long.

**Construction features.**
  - a worked eyelet with its threads pulled to a clean round hole and a raised whipped rim
  - a floss carry lying proud of the cloth with the six strands visible as a rope twist
  - a needle parked in the cloth well outside the worked area, its eye catching light
  - a hoop with a brass tension screw and a visible inner ring seam
  - a knot-free start worked under the eyelet rim, visible as a slight thickening

**Material response.** mercerised cotton with a soft directional sheen that changes along the twist, matte linen ground, brass hoop fitting with one hard highlight; the floss is the only saturated colour and holds it evenly along the whole carry.

**Use marks.**
  - a slight fuzz on the floss where it has passed through the cloth several times
  - the hoop ring pressed into the linen at the edge only
  - a thread-worn shine on the brass tension screw

**Context props** (all outside the task envelope).
  - a spool stand with unwound threads beyond the hoop
  - a needle tin with the lid off at the frame edge
  - a folded length of cloth over a chair arm
  - a small pair of scissors resting outside the hoop
  - a linen blind at the window behind

**Colour carriers.**
  - **red** - a red floss carry
  - **orange** - an orange carry
  - **yellow** - a yellow carry
  - **green** - a green carry
  - **cyan** - a turquoise carry, a staple floss colour
  - **blue** - a blue carry
  - **magenta** - a magenta carry, also a staple
  - *note:* stranded cotton floss is dyed across a very large range and is one of the most reliable full-gamut carriers in the group

**Fit conditions** (when this setting is and is not appropriate).
  - good for a small connect-the-pairs family at close framing
  - not where the edges must be thick, since a floss carry is a thin line and may fall under the tracker's thin-object rule
  - not for any family with a moving agent

**Answer-preservation risks.**
  - T28 - a six-strand carry is about 2 mm wide; if the edge must be measured, use a thicker perle thread or a closer framing so the stroke clears the minimum width
  - T23 - the scissors and the parked needle must lie outside the hoop area, since either could read as an edge
  - T29 - a pencil or chalk guideline on the cloth would give the answer away and must be specified absent
  - T30 - linen is unsaturated, which is ideal; the floss carries all the hue

---

## ROUTE-50 - Marina pontoon mooring lines

`marina_pontoon_mooring_lines` - graph-connection - *from directly above*

**Activity.** a boat being made fast at a visitors pontoon, lines run from cleat to cleat so only the intended points are tied.

**Surface.** a floating pontoon of grooved composite decking with anti-slip inserts, a wet band where the last wash came over, a dark algal shadow along the shaded edge, mooring cleats bolted through with visible backing washers, and a timber fender strip on the outer edge.

**Surround.** a marina: rows of pontoon fingers with berthed hulls, a shore gangway hinged at the quay, a service post with a hose bracket and no visible dials, a chandlery shed on the quay, and open water with a breakwater beyond.

**Lighting.** bright overcast with a cool marine cast, so the decking reads as a flat textured field, the rope keeps an even tone along its whole lay and nothing throws a glare off the water.

**Active object.** a 12 mm three-strand polyester mooring line run between two cleats, the run about 2 m.

**Construction features.**
  - a three-strand lay with the twist clearly visible along the whole run
  - a whipped end with a spliced eye and a visible tuck sequence
  - a cleat with two horns, a bolted base and a chamfered throat
  - a thimble in the eye with a shackle through it
  - a chafe sleeve of leather seized over the line at the fairlead

**Material response.** matte polyester rope that holds a flat colour with a slight fuzz halo, composite decking that is entirely diffuse, bright stainless cleats giving two hard highlights, and water that stays outside the working area.

**Use marks.**
  - the line flattened and glazed where it has ridden a cleat horn
  - chafe fuzz raised on the line only where it passes the fairlead
  - the cleat throat polished bright while its base stays dull

**Context props** (all outside the task envelope).
  - a shore gangway hinged at the quay beyond the pontoon
  - a service post with a hose bracket at the finger root
  - a berthed hull alongside the far finger
  - a fender hung over the outer edge, outside the tied area
  - a coiled spare line on the pontoon edge well clear of the cleats

**Colour carriers.**
  - **red** - a red-flecked polyester line, a standard rope colourway
  - **orange** - an orange line, very common in mooring rope
  - **yellow** - a yellow line
  - **green** - a green line
  - **cyan** - a turquoise line from the same range
  - **blue** - a blue line, the single most common
  - **magenta** - a magenta-flecked line from a fancy braid range
  - *note:* rope is dyed and fleck-coded by the maker, so a working palette is available; keep the fleck fine so the line reads as one hue

**Fit conditions** (when this setting is and is not appropriate).
  - good for connect-the-pairs where cleats are nodes and lines are edges
  - not where an edge must be perfectly straight, since a mooring line sags
  - not where a node must move

**Answer-preservation risks.**
  - T23 - the spare coil and the fender lanyard must be well clear, because either reads as an extra edge between cleats
  - T29 - a cleat that is obviously the only unused one answers the question; keep unused cleats plural
  - T30 - stainless cleats and grey decking are unsaturated, which is good; the lines carry the hue
  - T22 - a wet deck band returns a soft reflection of a coloured line and can read as a faint duplicate

---

## ROUTE-51 - Expedition wall route cord

`expedition_wall_route_cord` - graph-connection, route-following - *from the side at eye level*

**Activity.** a trip being planned in a club room, pin flags going into a wall map and cord run between them to mark the legs of a route.

**Surface.** a cork-faced wall, warm tan and mottled with pressed granules, fully matte with a fine granular micro-shadow, carrying a plain unprinted contour sheet with a soft bow at one corner and a dense field of old pin holes in the lower half.

**Surround.** a mountaineering club room: a timber-clad wall with a coat rail of plain pegs, a rope bag standing in the corner, a wood stove with its door shut, a folding chair leaning against the wall, and a window with condensation at its lower edge.

**Lighting.** warm tungsten from a single ceiling pendant off to one side, so the cork reads granular and the pin heads each carry a small hard highlight while the cord stays evenly lit along its run.

**Active object.** a 10 mm domed map push pin in a cork wall, with a 2 mm cord run between pins.

**Construction features.**
  - a glossy moulded dome head with a sprue witness at the crown
  - a slight neck where the head meets the bright steel pin
  - a shadow ring cast on the cork around each head
  - a dimple in the cork where the pin entered, slightly torn on one
  - the cord half-hitched around the pin neck with the tail visible

**Material response.** glossy polystyrene heads that give a strong hue with one hard specular, matte braided cord that holds a flat colour, bright steel pins, and cork that is entirely diffuse and warm; the tungsten key is the only warm element and must be checked against the hue tolerance.

**Use marks.**
  - a burnished patch on one pin head from being pressed in repeatedly
  - the cork torn very slightly at one pin dimple
  - the cord fuzzed where it has been tied and untied at one pin

**Context props** (all outside the task envelope).
  - a rope bag standing in the corner below the wall
  - a coat rail with plain pegs beside the map
  - a folding chair leaning against the wall under the map
  - a wood stove with its door shut at the far wall
  - a spare cord hank hung on a peg, off the map

**Colour carriers.**
  - **red** - a red pin head and red cord
  - **orange** - an orange pin head
  - **yellow** - a yellow pin head
  - **green** - a green pin head
  - **cyan** - a cyan pin head, since push pin packs are full-gamut
  - **blue** - a blue pin head
  - **magenta** - a magenta pin head
  - *note:* push pins and braided cord are both dyed manufactured goods and cover the gamut; the cork ground is warm tan and conflicts only with orange

**Fit conditions** (when this setting is and is not appropriate).
  - good where the answer is an ordered set of marks appearing one at a time, or a connect-the-pairs family
  - not where the marks must be large, since a 10 mm head is under the legibility floor unless the framing is close
  - not where a printed map is needed, since contour sheets carry names and heights and text is banned

**Answer-preservation risks.**
  - T28 - a 10 mm pin head is small; use a dense run of pins or frame close so the trail clears the coverage bar
  - T26 - any real map is covered in place names and grid numbers; the sheet must be specified as plain unprinted contours
  - T25 - the tungsten pendant warms every hue on the wall; check the tracked hue under that cast
  - T29 - the old pin-hole field must be spread evenly and must not outline the answer route

---

## ROUTE-52 - Espalier orchard wire tying

`espalier_orchard_wire_tying` - graph-connection - *from the side at eye level*

**Activity.** winter training in a walled orchard, new growth being tied to horizontal wires so each shoot is joined to the exact bar it belongs on.

**Surface.** a lime-mortared brick wall carrying horizontal training wires on vine eyes, the brick weathered with a lichen crust at the top course, mortar recessed by frost in places, wires taut with a visible sag between eyes, and a clean band of brick behind each trained tier.

**Surround.** a walled kitchen garden: a coped brick wall with a doorway under a brick arch, gravel path along the foot, box-edged beds, a lean-to fruit store with its door ajar, and bare fruit trees in the open ground beyond.

**Lighting.** low winter sun across the wall face, so every wire casts a thin shadow line onto the brick, the tie ends stand out and the shoot bark reads as fine texture.

**Active object.** a coloured soft tie joining a trained shoot to a training wire, the tie about 120 mm long.

**Construction features.**
  - a wire-cored soft tie with a moulded rubber jacket showing its extrusion ridge
  - a twisted closure with the two ends cut square
  - a vine eye screwed into the mortar with a visible thread and shoulder
  - a wire tensioner in line with a turned barrel and drilled ends
  - the pruned spur beside the tie showing a clean angled cut and a raised callus

**Material response.** matte rubber jacket that gives a flat unbroken hue, dull galvanised wire, weathered brick that is wholly diffuse and bark that is fissured and grey; the ties are the only saturated elements on the wall.

**Use marks.**
  - one tie with its jacket split at the twist, showing the wire core
  - a bright band on the tensioner barrel where it has been turned
  - bark slightly flattened where an older tie has been on too long

**Context props** (all outside the task envelope).
  - a lean-to fruit store with its door ajar at the wall end
  - a gravel path along the wall foot with a cane bundle laid on it
  - a box-edged bed in front of the wall
  - a brick arch doorway in the wall beyond the trained tier
  - a pruning basket on the path, off the wall

**Colour carriers.**
  - **red** - a red soft tie
  - **orange** - an orange tie
  - **yellow** - a yellow tie
  - **green** - a green tie, noting the wall is bare in winter so green is available here
  - **cyan** - a turquoise tie, since soft ties are extruded in a full range
  - **blue** - a blue tie
  - **magenta** - a magenta tie
  - *note:* soft ties are colour-coded by year in many orchards, which gives the palette a reason; the winter wall is leafless so even green is usable

**Fit conditions** (when this setting is and is not appropriate).
  - good for connect-the-pairs where the nodes are wire positions and the edges are ties
  - not where an edge must span a long distance, since a tie is short
  - not for families needing motion

**Answer-preservation risks.**
  - T23 - the cane bundle and the pruning basket must be off the wall face entirely, since a leaning cane reads as an extra edge
  - T29 - a wire that already carries a tie announces which tier is in use; distribute existing ties evenly across all tiers
  - T28 - a 120 mm tie is small at delivered size; frame close or use a longer tie length
  - T30 - brick and bark are unsaturated, which is good, but the low winter sun warms the brick toward orange, so check an orange tie against it

---

## ROUTE-53 - Celebration cake piped linking

`celebration_cake_piped_linking` - graph-connection, route-following - *from directly above*

**Activity.** a celebration cake being finished, piped lines being run between placed sugar flowers so only the intended blooms are linked by a swag.

**Surface.** a sugarpaste-covered cake top, smoothed with a faint polishing sheen and a barely visible seam at the edge, a light dusting of cornflour at one corner, a pin-prick guide mark at the centre, and a shallow indent where a flower was lifted and reset.

**Surround.** a home kitchen finished for a job: a stone worktop with a turntable stand, a cooling rack with offcuts, a piping bag stand with nozzles upright in a jar, a tiled splashback with a grout grid, and a window with a half-drawn blind.

**Lighting.** broad soft daylight from one side plus a bounce card opposite, so the piped bead reads glossy against the matte sugarpaste and each sugar flower keeps a soft shadow that separates it from the surface.

**Active object.** a piped royal icing swag joining two sugar flowers, the bead 6 mm wide and the swag about 90 mm long.

**Construction features.**
  - a star-tip ridge running the whole length of the bead
  - a thicker start blob and a drawn-out tail where the pressure eased
  - a sugar flower with individually wired petals and a piped centre
  - a calyx moulded at the flower base with a visible seam
  - a stem wire taped and pushed into a posy pick set into the paste

**Material response.** royal icing with a satin sheen that dulls as it sets, matte sugarpaste that is wholly diffuse, wired petals with a dusted matte finish and a stone worktop kept outside the working area; the bead is the densest and hardest-edged colour in the frame.

**Use marks.**
  - a faint cornflour dusting at one corner of the cake top, away from the swags
  - a tiny drag mark where the nozzle touched down
  - the flower calyx slightly crushed where it was pressed into the paste

**Context props** (all outside the task envelope).
  - a turntable stand under the cake, at the frame edge
  - a piping bag stand with nozzles upright in a jar beyond the cake
  - a cooling rack with offcuts on the far side
  - a tilting palette knife resting on the rack, not on the cake
  - a tiled splashback with a grout grid behind

**Colour carriers.**
  - **red** - a red gel-coloured icing bead
  - **orange** - an orange bead
  - **yellow** - a yellow bead
  - **green** - a green bead
  - **cyan** - a cyan bead, achievable with gel or with butterfly pea
  - **blue** - a blue bead
  - **magenta** - a magenta bead, a standard gel colour
  - *note:* a piped royal icing bead is the densest, hardest-edged marker in the whole vocabulary and is the safest choice wherever a mark must clear a coverage gate

**Fit conditions** (when this setting is and is not appropriate).
  - excellent for connect-the-pairs at close framing and for families whose answer is a drawn stroke
  - not where the edges must be long, since a swag of more than about 120 mm sags
  - not where a node must move after placement

**Answer-preservation risks.**
  - T28 - satisfied better than any alternative: an icing bead is dense, saturated and hard-edged, so it survives the codec where chalk or spray does not
  - T23 - the palette knife and nozzle jar must be off the cake top entirely
  - T29 - the lifted-flower indent must not sit on a node the answer uses
  - T25 - a warm kitchen key will shift a pale bead; use a bounce card and keep the key neutral

---

## ROUTE-54 - Club layout point network

`club_layout_point_network` - directed-traversal, graph-connection, route-following - *from directly above*

**Activity.** a model railway club testing a newly wired fan of points, a locomotive running the only route the set points allow.

**Surface.** a ballasted trackbed on cork underlay: granite-grade ballast glued and graded to a clean shoulder, sleepers with chairs moulded on, rail heads polished bright by running and rail sides weathered rust, point blades lying hard against their stock rails with a visible gap on the open side.

**Surround.** a club layout room: a fiddle yard of parallel roads at one end, a scenic backscene of open fields, a control lead running to a hand-held throttle on a hook, a tool tin with the lid off on the layout edge, and a lighting valance above.

**Lighting.** an even valance strip above the layout plus a slight warm fill, arranged so every route through the point fan is lit identically and none reads as preferred.

**Active object.** an HO-scale four-axle diesel locomotive, about 180 mm over couplers.

**Construction features.**
  - separately applied handrail wire in moulded stanchions along the walkway
  - a roof fan grille and radiator screen with visible mesh
  - bogie sideframes with brake shoes and journal boxes picked out
  - a coupler pocket with a working knuckle at each end
  - moulded grab irons and a windscreen wiper on the cab front

**Material response.** satin model enamel that holds a flat hue at model scale, bright nickel-silver railhead, matte ballast that is entirely diffuse, and clear glazing that gives one small highlight per cab window.

**Use marks.**
  - railhead polish confined to the running band, identical on every road so no route is favoured
  - a fingerprint burnish on the loco roof where it is lifted
  - ballast displaced very slightly at one point tie bar

**Context props** (all outside the task envelope).
  - a fiddle yard of parallel roads beyond the point fan
  - a hand-held throttle on a hook at the layout edge
  - a tool tin with the lid off on the layout edge, off the trackbed
  - a scenic backscene of open fields behind
  - a rerailing ramp lying on the layout edge, clear of the rails

**Colour carriers.**
  - **red** - a red locomotive livery
  - **orange** - an orange livery
  - **yellow** - a yellow livery
  - **green** - a green livery
  - **blue** - a blue livery
  - *unsupported here:* cyan, magenta
  - *note:* railway liveries are trade-standard; for a cyan or magenta family carry the hue on a point-lever coding disc rather than on the locomotive

**Fit conditions** (when this setting is and is not appropriate).
  - strong for directed families, because a set point physically permits one route and forbids the other
  - not where the agent must leave the rails or pivot
  - not where more than one locomotive is needed, since two on one circuit would collide

**Answer-preservation risks.**
  - T29 - the set of the point blades tells the viewer the permitted route before the clip plays, which is correct for a directed family and fatal where choosing the route is the answer
  - T26 - running numbers, works plates and backscene signage are text and must be specified away
  - T13 - a bogie locomotive follows the rail, so the abstract path must match the track geometry exactly
  - T32 - an HO locomotive beside a full-size tool tin is a scale trap; keep the tin out of frame or model-scaled

---

## ROUTE-55 - Parcel hub diverter run

`parcel_hub_diverter_run` - directed-traversal, route-following - *from directly above*

**Activity.** a night sort at a parcel hub, one parcel riding the belt network while the pop-up diverters decide which chute it takes.

**Surface.** a belt sortation line: black rubber belting with a visible tracking rib and a vulcanised splice crossing at an angle, pop-up wheel diverters set flush in the belt line with their wheel rows canted, roller sections between belts, and a fine dust film in the roller gaps.

**Surround.** a parcel hub: a mezzanine leg with a mesh guard, chute mouths dropping to bagging stations, an emergency pull cord running the length of the line, a stack of empty cages at the aisle end, and roof steel with high-bay lighting above.

**Lighting.** even high-bay lighting giving an almost shadowless field, so the black belting reads as a consistent dark ground and a coloured parcel holds exactly the same hue at every point along the line.

**Active object.** a rigid corrugated parcel, about 300 x 220 x 150 mm, riding the belt.

**Construction features.**
  - a double-wall corrugated box with the flute arcs visible at the cut edge
  - a taped centre seam with the tape ends wrapped down the sides
  - a crushed corner where it was stacked, with the liner split slightly
  - a moulded plastic strap running the girth with a crimped seal
  - the diverter wheel rows canted in the belt, each wheel on its own visible shaft

**Material response.** coated corrugated board that holds a printed colour flatly with no gloss, black belt rubber that is nearly specular-free, bright roller steel and matte galvanised guarding; the parcel is the only colour on a black line.

**Use marks.**
  - belt tracking rib worn bright on one edge only
  - a scuff on the parcel base from the last chute
  - dust packed into the roller gaps but wiped clean on the belt centre

**Context props** (all outside the task envelope).
  - chute mouths dropping to bagging stations beyond the belt edges
  - a stack of empty cages at the aisle end, off the line
  - a mezzanine leg with a mesh guard beside the line
  - an emergency pull cord along the line, above the belt plane
  - a spare belt roll standing on end at the aisle end

**Colour carriers.**
  - **red** - a red-coated parcel
  - **orange** - an orange parcel
  - **yellow** - a yellow parcel
  - **green** - a green parcel
  - **cyan** - a cyan parcel, since coated board takes any printed colour
  - **blue** - a blue parcel
  - **magenta** - a magenta parcel for the same reason
  - *note:* the black belt is the ideal ground for a hue gate, so any tracked hue is available; the parcel must carry no printed text at all, which is unusual for a parcel and must be stated

**Fit conditions** (when this setting is and is not appropriate).
  - strong for directed families, because a diverter physically permits one branch and forbids the other
  - not where the agent must move against the belt direction
  - not for families needing daylight or an outdoor scene

**Answer-preservation risks.**
  - T26 - a real parcel is covered in labels and barcodes; every one must be specified away, which also rules this setting out for families that must read an identifier
  - T29 - the set of the diverters announces the route before the parcel arrives, which is right for a directed family and fatal where the branch is the answer
  - T23 - the cage stack and belt roll must be off the line, since either would read as a blockage
  - T27 - belt speed sets the timing; do not re-base the abstract clip's timing on a plausible belt rate

---

## ROUTE-56 - Model town one-way system

`model_town_one_way_system` - directed-traversal, grid-navigation - *from directly above*

**Activity.** a model town being set up for a photography session, a die-cast car placed at one end of the one-way system whose arrows fix which way traffic may run.

**Surface.** a moulded asphalt road surface at model scale with a fine aggregate texture, painted centre and edge lines, directional arrows and give-way triangles at each junction, weathering powder in the gutters, and a patch repair with a sealed edge.

**Surround.** a model town: kerbed pavements with moulded flag joints, terraced building facades with plain unlettered shopfronts, a cast-iron lamp column at each corner, a pillar post box, a small park with rail fencing, and a low backscene of sky.

**Lighting.** a broad soft key from one side with a fill card opposite, scaled so the shadow length reads correctly for a miniature and the road markings stay crisp.

**Active object.** a 1:64 die-cast car, about 76 mm long, in a plain single-colour finish.

**Construction features.**
  - a zinc-alloy body with a visible base rivet under the chassis
  - a chromed window and interior insert seen through the glazing
  - free-spinning wheels on a bare wire axle with a visible axle end
  - a moulded grille and lamp detail picked out at the nose
  - a panel gap moulded around the doors and bonnet

**Material response.** high-gloss die-cast enamel that returns one strong highlight, chromed insert that flares, matte moulded asphalt and satin kerb stone; the glossy car against the matte road is the scene's material contrast.

**Use marks.**
  - a paint chip at one roof edge from handling
  - the axle ends burnished bright
  - weathering powder settled in the gutters and along the kerb line, evenly on every street

**Context props** (all outside the task envelope).
  - a pillar post box on the pavement at a junction corner, off the carriageway
  - a cast-iron lamp column at each corner
  - a small park with rail fencing beyond the streets
  - a bus shelter on the pavement with plain glazing
  - a stack of two moulded pallets in a service yard behind the terrace

**Colour carriers.**
  - **red** - a red die-cast body
  - **orange** - an orange body
  - **yellow** - a yellow body
  - **green** - a green body
  - **cyan** - a cyan body, since die-cast paint covers the full range
  - **blue** - a blue body
  - **magenta** - a magenta body for the same reason
  - *note:* die-cast paint is the full gamut, but it is high gloss; specify a flat or satin finish so a specular hotspot does not punch a hole in the hue blob

**Fit conditions** (when this setting is and is not appropriate).
  - strong for directed families, since the painted arrows are the constraint and are pictograms rather than text
  - suits a coarse grid where a cell is a block
  - not where the car must pivot on the spot, since a car steers

**Answer-preservation risks.**
  - T13 - a 1:64 car has a real steering geometry; a block-to-block right angle at a junction is fine but a cell-scale pivot is not
  - T26 - shopfront names, road signs and number plates are text and must all be specified away
  - T32 - this is a miniature and must be lit and propped as one; any full-size object in frame destroys it
  - T24 - a second die-cast car of the same colour would steal the binding; specify one car only

---

## ROUTE-57 - Terminal travelator network

`terminal_travelator_network` - directed-traversal, route-following - *from a low three-quarter angle*

**Activity.** an early-morning transfer hall with a lone case riding the travelators, where each belt runs one way and decides which link is usable.

**Surface.** a terrazzo concourse floor with marble chips in a pale matrix, polished to a wet-look gloss that returns soft vertical smears, brass expansion strips set flush at bay lines, a buffed lane along the main walking line, and a matte inlay band at each travelator threshold.

**Surround.** an airport transfer hall: travelator runs with brushed balustrades and rubber handrails, a glazed curtain wall with mullions, a mezzanine soffit with linear coves, a row of empty seating frames, and a cleaning cart parked against a column.

**Lighting.** cool cove lighting along the soffit plus daylight through the curtain wall, giving a broad even field with soft vertical reflections in the terrazzo and no hard key anywhere.

**Active object.** a four-wheel spinner suitcase, about 550 x 350 x 250 mm, riding a travelator.

**Construction features.**
  - a moulded polycarbonate shell with deep recessed ribs and a visible mould draft
  - a zip run with a double pull and a visible tooth chain
  - four spinner wheel housings with a bearing cap and a visible castor pivot
  - a telescopic handle in a moulded well with a release button proud of the top
  - corner bumpers moulded thicker than the shell around them

**Material response.** polycarbonate with a satin finish that holds a saturated hue and shows the rib relief, black rubber handrail, brushed stainless balustrade with an anisotropic streak, and polished terrazzo that is the only mirror in frame.

**Use marks.**
  - rib crests scuffed pale along the two edges that ride the belt
  - one corner bumper flattened and greyed
  - the handle release button polished bright at its centre

**Context props** (all outside the task envelope).
  - a row of empty seating frames against the glazed wall, off the travelator line
  - a cleaning cart parked against a column beyond the run
  - a wayfinding totem with a plain blank face at the hall junction
  - a waste unit with two apertures beside the seating
  - a glazed curtain wall with mullions behind

**Colour carriers.**
  - **red** - a red polycarbonate shell
  - **orange** - an orange shell
  - **yellow** - a yellow shell
  - **green** - a green shell
  - **cyan** - a cyan shell, since luggage shells are moulded across the full range
  - **blue** - a blue shell
  - **magenta** - a magenta shell, one of the most common luggage colours
  - *note:* luggage is dyed manufactured goods and covers the gamut; the concourse is deliberately neutral so nothing competes

**Fit conditions** (when this setting is and is not appropriate).
  - strong for directed families, since a travelator runs one way and the link is unusable against it
  - not where the agent must pivot or change level without a mechanism
  - not for grid families, since a concourse has no cells

**Answer-preservation risks.**
  - T22 - polished terrazzo returns a soft vertical smear of the case colour that can register as a second blob; specify a honed, non-mirror finish if the gate is tight
  - T26 - an airport is dense with signage and text; every face must be specified blank
  - T21 - a long concourse invites a travelling camera; the camera lock clause must be explicit
  - T29 - the running direction of each belt announces the permitted links, which is right for a directed family only

---

## ROUTE-58 - Hatchery grading flume

`hatchery_grading_flume` - directed-traversal - *from directly above*

**Activity.** a fish hatchery grading run, water carrying a marked float down a flume network where each gate sends it into one channel and no other.

**Surface.** a fibreglass flume floor under fast shallow water: a pale gelcoat base with a visible woven texture, standing waves over the gate sills, an algal green film in the slack corners, and a lime scale band at the normal water line.

**Surround.** a hatchery building: fibreglass rearing tanks in rows with standpipes, a header tank on a gantry with an overflow, a feed hopper on legs, a wall of glazed block with a floor drain channel, and a roller shutter half open to daylight.

**Lighting.** cool daylight through a half-open shutter plus even ceiling fittings, so the water surface is legible without glare and the flume floor reads as a consistent pale ground.

**Active object.** a marked grading float, a 90 mm moulded body riding the flume.

**Construction features.**
  - a moulded body with a flat planing underside and a visible parting line
  - a recessed identification disc seat with a snap ring
  - a lanyard eye at the nose with a knotted cord tail
  - a ballast plug screwed into the tail with a slotted head
  - the gate sill it passes over, with a rubber seal strip and two pivot lugs

**Material response.** matte polypropylene that holds a flat hue when wet, a translucent snap ring, fibreglass gelcoat that is smooth and pale, and fast water that is mostly transparent with white standing waves at the sills.

**Use marks.**
  - a scuffed band across the planing underside
  - algal staining in the ballast plug slot
  - the lanyard cord frayed at its cut end

**Context props** (all outside the task envelope).
  - fibreglass rearing tanks in rows beyond the flume
  - a header tank on a gantry with an overflow above the far wall
  - a feed hopper on legs at the building end
  - a floor drain channel along the wall
  - a dip net hung on the wall bracket, off the flume

**Colour carriers.**
  - **red** - a red float body, a standard grading colour
  - **orange** - an orange float
  - **yellow** - a yellow float
  - **green** - a green float
  - **cyan** - a cyan float, since grading floats are moulded across the range
  - **blue** - a blue float
  - **magenta** - a magenta float
  - *note:* grading floats are colour-coded by batch, a real working reason; the pale gelcoat ground conflicts with nothing

**Fit conditions** (when this setting is and is not appropriate).
  - strong for directed families, since water flows one way and a set gate permits exactly one channel
  - not where the agent must stop mid-flume, since the current will not allow it
  - not for grid families, since a flume is a branching chain

**Answer-preservation risks.**
  - T29 - the gate settings announce the permitted channel, which is correct for a directed family and fatal where the channel is the answer
  - T30 - white standing water over a small float can blow out its hue; keep the float in the smooth run, not on a sill
  - T27 - the flow speed sets the timing and must not be allowed to re-base the abstract clip's own timing
  - T22 - a shallow fast surface throws broken reflections that can register as extra small blobs

---

## ROUTE-59 - Forest trail network dumper

`forest_trail_network_dumper` - directed-traversal, route-following, maze-solving - *from a low three-quarter angle*

**Activity.** trail maintenance in a forest bike park, a tracked mini-dumper carrying gravel along waymarked one-way singletrack to a wash-out.

**Surface.** a compacted singletrack tread of crushed stone bedded into forest soil, edged with leaf litter, a berm banked at one corner with its face brushed smooth, root steps crossing the tread at two points, and a puddle sitting in a braking hole.

**Surround.** a forest bike park: standing conifers with brashed lower trunks, waymark discs on posts at each junction, a brash pile from thinning, a fallen trunk cut and rolled off the trail, and a fire road visible through the trees.

**Lighting.** broken canopy light with moving dapple on the trail and a cooler ambient under the trees, calibrated so the dapple never falls on the tracked object long enough to change its measured hue.

**Active object.** a tracked mini-dumper, about 1.6 m long with a tipping skip.

**Construction features.**
  - two rubber tracks over sprockets and idlers with individual cleats visible over the front roller
  - a tipping skip on a front hinge with two lift rams and a spill lip
  - a folding operator platform at the tail with a mesh tread and a hinge pin
  - a tubular control tower with twin levers and a rubber boot at each base
  - a belly plate under the frame with bolt heads proud and a drain plug

**Material response.** matte machine enamel that holds hue under dapple, black track rubber, bright bare steel at the skip lip where gravel runs out, and a forest floor that is wholly diffuse; the wet puddle is the only reflective thing.

**Use marks.**
  - gravel polish on the skip lip and the inner front wall only
  - soil packed into the track cleats and thrown onto the frame sides
  - the belly plate scoured bright along its leading edge

**Context props** (all outside the task envelope).
  - a brash pile from thinning, well off the tread
  - waymark discs on posts at each junction, plain coloured and unlettered
  - a cut trunk rolled off the trail into the litter
  - a tool cache box strapped to a stump beyond the trail
  - a fire road visible through the trees

**Colour carriers.**
  - **red** - a red machine body and red waymark discs
  - **orange** - an orange machine body and orange waymark discs
  - **yellow** - a yellow body and yellow discs
  - **cyan** - a turquoise waymark disc from the same grading set
  - **blue** - a blue body and blue discs
  - **magenta** - a magenta waymark disc, which trail grading systems do use
  - *unsupported here:* green
  - *note:* trail waymark discs are colour-graded by difficulty, a documented reason for a wide palette; the forest is green and green cannot be tracked

**Fit conditions** (when this setting is and is not appropriate).
  - good for a branching route network with one-way waymarking, and for a wide-corridor maze
  - not where the agent must pivot in a narrow corridor, since the machine is 1.6 m long even though it can counterrotate
  - not where the light must be even, since canopy dapple is the point of the setting

**Answer-preservation risks.**
  - T25 - moving dapple is the main hazard here; specify the tracked body in a consistently lit section and keep the dapple on the trail floor
  - T29 - a freshly gravelled section records where the machine has been and must only lie behind it
  - T23 - the brash pile and the cut trunk must be clear of every branch in the network, since either would close a route
  - T13 - a tracked dumper counterrotates, so junction turns are legitimate if the corridor is wide enough

---

## ROUTE-60 - Harbour channel buoyage at dusk

`harbour_channel_buoyage_dusk` - directed-traversal, route-following - *from the side at eye level*

**Activity.** a small workboat coming in on the last of the light, holding the buoyed channel where the lateral marks define which side may be passed.

**Surface.** harbour water at slack tide, dark and slightly oily-calm with a long low swell, a tide line of weed drifting through, the channel itself unmarked on the water so nothing but the buoys defines it, and the boat throwing a soft wake shoulder.

**Surround.** a working harbour: a stone pier with a ladder and mooring rings, a lit beacon on the pier head, fishing boats rafted against the quay, a fuel berth with its hose reel covered, low hills darkening behind, and a lit town edge along the shore.

**Lighting.** last blue light with the buoy lights and pier beacon lit, so each mark is a small saturated source against a low-key scene; the boat hull keeps a residual daylight hue on its upper works.

**Active object.** a lateral channel buoy, a 1.8 m pillar buoy with a topmark and a lantern, moored in the channel.

**Construction features.**
  - a pillar body over a float collar with a visible weld seam and lifting lugs
  - a lattice tower carrying a solar lantern with a fresnel lens ring
  - a topmark of a can or cone bolted to the tower head
  - a mooring shackle and chain at the base, running down out of sight
  - a radar reflector cage set inside the lattice

**Material response.** marine enamel over steel with a chalky weathered finish that holds a strong hue even in blue light, a fresnel lantern that emits rather than reflects, bare galvanised lattice, and near-black water that returns a broken coloured streak under each mark.

**Use marks.**
  - weed and shell growth banding the float collar at the waterline
  - guano bleaching the topmark upper surface only
  - enamel chalked and faded on the seaward face of the pillar

**Context props** (all outside the task envelope).
  - a stone pier with a ladder and mooring rings beyond the channel
  - fishing boats rafted against the quay, outside the fairway
  - a fuel berth with its hose reel covered at the quay
  - a lit beacon on the pier head
  - a mooring dolphin standing off the fairway edge

**Colour carriers.**
  - **red** - a red can buoy, the port-hand mark under the international lateral system
  - **yellow** - a yellow special mark
  - **green** - a green cone buoy, the starboard-hand mark under the same system
  - **blue** - a blue-lensed shore light on the pier
  - *unsupported here:* orange, cyan, magenta
  - *note:* buoyage colour is fixed by international rule, which is exactly what makes red and green mean something here; a family needing any other hue should not use this setting

**Fit conditions** (when this setting is and is not appropriate).
  - strong for directed families, since the lateral marks tell a vessel which side may be passed and that is the constraint
  - not where the palette needs more than red, green and yellow
  - not for grid or maze families, since a fairway has no cells

**Answer-preservation risks.**
  - T29 - the buoyage announces the permitted side, which is the point for a directed family and fatal where the side is the answer
  - T25 - blue dusk shifts every measured hue toward blue; check red and green against the tolerance under this light or raise the ambient
  - T22 - each lit mark lays a coloured streak on the water that can read as a second blob of its own hue
  - T15 - buoyage colour is semantic; never remap red and green, since doing so inverts the meaning of the scene

---
