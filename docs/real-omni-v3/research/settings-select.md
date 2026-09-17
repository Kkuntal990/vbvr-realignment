# Setting library - Selection & annotation

60 natural staging concepts for the `shape-selection`, `odd-one-out`, `annotation-marking`, `region-identification` and `pattern-continuation` mechanic classes. Machine-readable twin: [`settings-select.json`](settings-select.json) - this page is rendered from that file, so the two cannot disagree.

## What a setting is, and what it is not

A setting is a complete staging concept - an activity, a working surface, a surround, a light, an active object class with its construction - that a family in one of these classes can be re-staged into. It is **not** a variant spec: it names no family, binds no hue and writes no `elements` list. A family planner picks one setting, checks its `fit_conditions` and `answer_risks` against that family's five samples, and writes the spec from it.

Every entry clears the construction-detail bar of [`design-character-standard.md`](design-character-standard.md): a named object subtype with real proportions, at least four named construction features spanning several feature kinds, a material response, two or three location-specific use marks, and three to six context props each with a reason to be present and a stated position outside the task envelope.

## The two constraints that decided this list

**1. The answer is a mark, not a motion.** Sixteen of the seventeen `annotation-marking` families and every `geometry-drawing` family are static scenes whose only change is the answer stroke arriving. So each setting carries an extra `mark_carriers` field - beyond the required schema - naming at least two *physical* ways a saturated stroke can appear on the answer object in that scene. The prior campaign realised 37 percent of its answer marks as projections or AR overlays; that treatment is banned, and the mark gate (coverage >= 0.5, spill <= 3.0, a 14 px stroke that must survive h264) is why a dense, hard-edged deposit beats a chalk smudge.

**2. Colour is the hardest constraint, not detail.** Every tracked object must keep its abstract hue, the ground must sit at least 25 OpenCV hue units away from all of them, and the mark hue must clear every object hue by 12 units. So each entry states, hue by hue, how a saturated task colour is carried *naturally* in that scene, and says plainly where a hue is unavailable. Grown, quarried and trade-standard goods have no cyan and almost no magenta; dyed manufactured goods have every hue. That single division decides which settings can host which samples.

## Relationship to the S01-S30 library

Eight entries extend a setting from [`../../blender-natural-2500-reference-guide.md`](../../blender-natural-2500-reference-guide.md); the other 52 are new. Each extension changes the working surface, the surround or the object construction, because the S-entry as written does not clear the detail bar or trips a gate:

| this entry | extends | what changed and why |
|---|---|---|
| SELECT-01 | S23 pastry cutting and icing station | moved onto a marble pastry slab, flood-icing construction named, and the piped icing bead adopted as the answer mark - a dense hard-edged deposit that clears the 50 percent coverage bar |
| SELECT-31 | S20 stained-glass assembly bench | moved off the bench onto a vertical whitewashed easel so the glass is backed by white rather than transmitting the surface through it; scoring, grozing and foiling named as construction |
| SELECT-33 | S07 ceramic tile workshop | re-sited on a kiln shelf after unpacking, so glaze pooling, the unglazed foot and the batt wash become the material story |
| SELECT-34 | S21 machined gasket quality control | granite surface plate instead of a metal bench, and coloured silicone specified in place of the default black nitrile, which has no hue and is untrackable |
| SELECT-36 | S08 soapmaker's packing bench | moved to the cure room and a slatted curing shelf; wire-cut faces, bevels and soda ash named |
| SELECT-47 | S19 tailor's cutting table | one of two textile descendants - a vertical flannel design wall, whose whole purpose is testing a repeating layout with a gap in it |
| SELECT-48 | S19 tailor's cutting table | the other textile descendant, deliberately unlike SELECT-47 - a varnished sail-loft floor, hot-knife cut panels, and dyed spinnaker cloth as the only hue carrier |
| SELECT-49 | S22 ceramic mosaic restoration | a limestone working slab with a raking lamp; smalti named as the hue carrier and gold-leaf tesserae explicitly barred from tracked roles |

## Coverage

| mechanic class | settings |
|---|---|
| `annotation-marking` | 59 |
| `odd-one-out` | 59 |
| `pattern-continuation` | 33 |
| `region-identification` | 19 |
| `shape-selection` | 40 |

| camera | settings |
|---|---|
| from a low three-quarter angle | 6 |
| from directly above | 41 |
| from the side at eye level | 13 |

| hue | settings that can carry it naturally |
|---|---|
| red | 60 |
| orange | 60 |
| yellow | 60 |
| green | 60 |
| cyan | 52 |
| blue | 55 |
| magenta | 59 |

## Index

| id | name | domain_tag | camera | classes |
|---|---|---|---|---|
| SELECT-01 | Iced biscuit finishing slab | `iced_biscuit_slab` | from directly above | shape-selection, odd-one-out, annotation-marking, pattern-continuation |
| SELECT-02 | Macaron shell cooling rack | `macaron_cooling_rack` | from directly above | odd-one-out, annotation-marking, pattern-continuation |
| SELECT-03 | Agar confectionery slate | `agar_jelly_slate` | from directly above | shape-selection, odd-one-out, annotation-marking |
| SELECT-04 | Bento packing box | `bento_compartment_box` | from directly above | region-identification, odd-one-out, annotation-marking |
| SELECT-05 | Market grading crate | `market_grading_crate` | from directly above | odd-one-out, region-identification, annotation-marking |
| SELECT-06 | Sugar-paste cake stand | `sugarpaste_cake_stand` | from directly above | shape-selection, pattern-continuation, annotation-marking |
| SELECT-07 | Coloured pasta worktop | `pasta_semolina_worktop` | from directly above | shape-selection, odd-one-out, pattern-continuation, annotation-marking |
| SELECT-08 | Mithai steel thali | `mithai_steel_thali` | from directly above | shape-selection, odd-one-out, pattern-continuation, annotation-marking |
| SELECT-09 | Cocktail garnish zinc bartop | `citrus_zinc_bartop` | from directly above | odd-one-out, shape-selection, annotation-marking |
| SELECT-10 | Fishmonger's ice display | `fish_ice_display` | from a low three-quarter angle | odd-one-out, region-identification, annotation-marking |
| SELECT-11 | Climbing-gym route-setting wall | `route_setting_wall` | from the side at eye level | shape-selection, odd-one-out, annotation-marking |
| SELECT-12 | Kite festival on damp sand | `kite_beach_sand` | from directly above | shape-selection, odd-one-out, annotation-marking |
| SELECT-13 | Curling house on pebbled ice | `curling_house_ice` | from directly above | region-identification, annotation-marking, odd-one-out |
| SELECT-14 | Chalked hopscotch on playground asphalt | `hopscotch_playground_asphalt` | from directly above | region-identification, odd-one-out, annotation-marking, pattern-continuation |
| SELECT-15 | Board-game hex terrain cloth | `hex_terrain_gamecloth` | from directly above | shape-selection, pattern-continuation, odd-one-out, annotation-marking |
| SELECT-16 | Dog-agility field jump wings | `agility_field_wings` | from a low three-quarter angle | shape-selection, odd-one-out, annotation-marking |
| SELECT-17 | Piste marker poles in packed snow | `piste_marker_snow` | from directly above | odd-one-out, annotation-marking, pattern-continuation |
| SELECT-18 | Angler's float and lure jetty | `tackle_jetty_planking` | from directly above | shape-selection, odd-one-out, annotation-marking, pattern-continuation |
| SELECT-19 | Crazy-golf obstacle hole | `minigolf_course_turf` | from directly above | shape-selection, odd-one-out, region-identification, annotation-marking |
| SELECT-20 | PE sorting hoops on a hall floor | `pe_hoops_hall_floor` | from directly above | region-identification, odd-one-out, shape-selection, annotation-marking |
| SELECT-21 | Traffic sign blank yard | `sign_blank_yard` | from a low three-quarter angle | shape-selection, odd-one-out, annotation-marking |
| SELECT-22 | Harbour buoy slipway | `buoy_slipway_concrete` | from a low three-quarter angle | shape-selection, odd-one-out, annotation-marking |
| SELECT-23 | Waste depot bin line-up | `wheelie_bin_depot` | from the side at eye level | odd-one-out, region-identification, annotation-marking |
| SELECT-24 | Trackside rail clip set-out | `rail_clip_ballast` | from directly above | odd-one-out, pattern-continuation, annotation-marking, shape-selection |
| SELECT-25 | Car-park bay marking set-out | `parking_bay_asphalt` | from directly above | region-identification, odd-one-out, annotation-marking |
| SELECT-26 | Lashing gear hardstanding | `lashing_gear_hardstanding` | from directly above | odd-one-out, pattern-continuation, annotation-marking |
| SELECT-27 | Injection-moulding shot samples | `moulding_shot_runner` | from directly above | shape-selection, odd-one-out, pattern-continuation, annotation-marking |
| SELECT-28 | Powder-coating line hooks | `powder_coat_hooks` | from the side at eye level | odd-one-out, shape-selection, annotation-marking, pattern-continuation |
| SELECT-29 | Dye-house skein rail | `dye_house_skeins` | from the side at eye level | odd-one-out, pattern-continuation, annotation-marking |
| SELECT-30 | Warehouse pallet colour zones | `pallet_zone_floor` | from directly above | region-identification, odd-one-out, annotation-marking |
| SELECT-31 | Stained-glass cutting easel | `glass_cutting_easel` | from the side at eye level | shape-selection, odd-one-out, annotation-marking |
| SELECT-32 | Hardware shop fastener bin front | `fastener_bin_front` | from the side at eye level | pattern-continuation, odd-one-out, annotation-marking, region-identification |
| SELECT-33 | Pottery kiln shelf of glaze tiles | `kiln_shelf_glaze_tiles` | from directly above | shape-selection, odd-one-out, annotation-marking, pattern-continuation |
| SELECT-34 | Gasket QC surface plate | `gasket_surface_plate` | from directly above | shape-selection, odd-one-out, annotation-marking |
| SELECT-35 | Leather clicker-press bed | `leather_clicker_bed` | from directly above | shape-selection, odd-one-out, pattern-continuation, annotation-marking |
| SELECT-36 | Soapmaker's curing shelf | `soap_curing_shelf` | from directly above | shape-selection, odd-one-out, pattern-continuation, annotation-marking |
| SELECT-37 | Apiary hive fronts | `apiary_hive_fronts` | from a low three-quarter angle | odd-one-out, shape-selection, annotation-marking, pattern-continuation |
| SELECT-38 | Archaeological string-grid trench | `dig_string_grid` | from directly above | region-identification, odd-one-out, annotation-marking, shape-selection |
| SELECT-39 | Allotment timber-edged beds | `allotment_bed_edging` | from directly above | region-identification, odd-one-out, annotation-marking, pattern-continuation |
| SELECT-40 | Greenhouse propagation module | `propagation_module_bed` | from directly above | pattern-continuation, region-identification, odd-one-out, annotation-marking |
| SELECT-41 | Botanic-garden leaf survey | `leaf_survey_gravel` | from directly above | shape-selection, odd-one-out, annotation-marking |
| SELECT-42 | Tidal rock-ledge float line | `rockledge_float_line` | from directly above | odd-one-out, shape-selection, annotation-marking |
| SELECT-43 | Back-garden washing line | `washing_line_pegs` | from the side at eye level | pattern-continuation, odd-one-out, annotation-marking |
| SELECT-44 | Village-fete bunting rope | `fete_bunting_rope` | from directly above | pattern-continuation, shape-selection, odd-one-out, annotation-marking |
| SELECT-45 | Picket-fence repaint | `picket_fence_repaint` | from the side at eye level | pattern-continuation, odd-one-out, shape-selection, annotation-marking |
| SELECT-46 | Forest orienteering control cluster | `orienteering_forest_floor` | from directly above | odd-one-out, region-identification, annotation-marking |
| SELECT-47 | Quilter's flannel design wall | `quilt_design_wall` | from the side at eye level | pattern-continuation, shape-selection, odd-one-out |
| SELECT-48 | Sailmaker's loft floor | `sailmaker_loft_floor` | from directly above | shape-selection, odd-one-out, annotation-marking |
| SELECT-49 | Mosaic conservation slab | `mosaic_conservation_slab` | from directly above | shape-selection, odd-one-out, region-identification, annotation-marking |
| SELECT-50 | Bookbinder's sewing frame | `bookbinder_sewing_frame` | from a low three-quarter angle | pattern-continuation, odd-one-out, annotation-marking |
| SELECT-51 | Lino-cut press platen | `linocut_press_platen` | from directly above | shape-selection, odd-one-out, annotation-marking, pattern-continuation |
| SELECT-52 | Haberdashery button drawer | `haberdashery_button_drawer` | from directly above | odd-one-out, shape-selection, pattern-continuation, annotation-marking |
| SELECT-53 | Tile-setter's screed floor | `tilesetter_screed_floor` | from directly above | shape-selection, pattern-continuation, odd-one-out, annotation-marking |
| SELECT-54 | Model-boat pond coping | `model_boat_pond_coping` | from directly above | shape-selection, odd-one-out, annotation-marking, pattern-continuation |
| SELECT-55 | Surfboard fin rack | `surf_fin_rack` | from the side at eye level | shape-selection, odd-one-out, annotation-marking, pattern-continuation |
| SELECT-56 | Chandler's candle dipping frame | `candle_dip_frame` | from the side at eye level | odd-one-out, pattern-continuation, annotation-marking, shape-selection |
| SELECT-57 | Staff-room cork wall | `cork_wall_pins` | from the side at eye level | region-identification, odd-one-out, shape-selection, annotation-marking |
| SELECT-58 | Culture-dish pair on a drainer | `petri_dish_pair` | from directly above | region-identification, odd-one-out, annotation-marking |
| SELECT-59 | Laundrette net-bag rail | `laundrette_net_bags` | from the side at eye level | odd-one-out, pattern-continuation, annotation-marking |
| SELECT-60 | Aquarium-shop gravel shelf | `aquarium_gravel_shelf` | from directly above | odd-one-out, shape-selection, region-identification, annotation-marking |

---

## SELECT-01 - Iced biscuit finishing slab

`iced_biscuit_slab` · **from directly above** · `shape-selection`, `odd-one-out`, `annotation-marking`, `pattern-continuation`

**Activity.** A bakery's finishing station: cutter-cut shortbread blanks are flooded with coloured royal icing and laid out to set before they are boxed.

**Surface.** A honed Carrara marble pastry slab, cool white with grey veining, chalk-matte where swept flour has settled into the veins; light lands as a broad diffuse bounce with no mirror image, and a faint translucency shows at the chipped front arris. Wear: a 200 mm arc where the rolling pin runs has been polished smoother and paler than the rest of the stone.

**Surround.** The cool end of a small-town bakery - a white metro-tiled splashback behind the slab, a stack of wire cooling racks leaning against it, and the dark mouth of a deck oven further back on the left.

**Lighting.** A north-facing sash window to the left gives broad, soft, cool light; a warm strip under the extraction hood fills from the right. Together they separate the satin of set royal icing from the chalk-matte marble and put exactly one soft highlight on each iced dome.

**Object class.** Cutter-cut shortbread blanks, 60-90 mm across and 8 mm thick, flooded with gel-coloured royal icing - circles, hexagons, pentagons, rounded triangles and squares from a nested cutter set.

**Construction features.**

- a crisp cutter profile with a slightly proud rim where the dough pulled away from the steel
- a 2 mm piped outline dam standing above the flooded centre
- a shallow baked crumb sidewall visible under the icing at the edge
- dimpled docking-pin holes showing as faint craters through the flood
- a browned bottom arris that reads as a thin darker line around each blank

**Materials.** Set royal icing is satin and faintly chalky - it holds a dye evenly with no specular hotspot. The biscuit edge is matte and slightly translucent at the crumb. The marble bounces a cool fill into the shadow side of every dome.

**Use marks.**

- a fingerprint burnish at the lower-right edge of one blank where it was lifted off the rack
- a hairline crack in the icing directly over one docking hole
- flour caked into the slab's chipped front arris, nowhere else

**Context props** (all outside the task envelope).

- a scraped-out flooding bowl with a spoon laid across it, 150 mm beyond the top edge of the layout, because the flood was just decanted
- a stand of coiled piping bags at the left margin, nozzles up, well clear of the blanks
- a wire cooling rack entering the frame at the right edge, holding the batch that has already set
- an icing-sugar dredger standing at the back-left corner of the slab

**Colour carriers.**

| hue | carried by |
|---|---|
| red | cherry-red gel flood icing |
| orange | apricot gel flood icing |
| yellow | lemon gel flood icing |
| green | pistachio gel flood icing |
| cyan | turquoise gel, a stock cake-decorating colour |
| blue | royal-blue gel flood icing |
| magenta | fuchsia gel flood icing |

**Mark carriers.**

- a 6 mm piped bead of royal icing in a contrasting gel colour run right around the answer blank - dense, hard-edged, no halo
- a 12 mm strip of rolled fondant laid as a closed loop around the answer blank

**Fit conditions.**

- NOT for a predicate whose margin is under 3 percent of an edge length - baking rounds a cutter profile by about 1 mm, enough to flip a nearest-to-square ranking
- NOT for scenes needing more than about eight candidates; a slab holds eight legibly at 960x640
- NOT for families whose answer is a thin drawn line - the icing bead is the only stroke this scene can carry
- NOT for any family needing motion; nothing here can move without a hand in frame

**Answer risks.**

- T16 - baked spread rounds corners and can break an exact side-count or aspect-ratio predicate; specify chilled, cutter-cut blanks with no spread
- T29 - do not let the answer blank be the only cleanly flooded one; every distractor must be finished to the same standard
- T28 - choose the bead hue only after listing every flood colour in that sample plus the marble, and keep 12 hue units clear of each
- T32 - a 60 mm biscuit must sit exactly where the abstract shape sat and fill the same footprint

## SELECT-02 - Macaron shell cooling rack

`macaron_cooling_rack` · **from directly above** · `odd-one-out`, `annotation-marking`, `pattern-continuation`

**Activity.** A patisserie's cool end: baked macaron shells are paired and graded by diameter before they are filled.

**Surface.** A chrome wire cooling rack on a 12 mm pitch standing over a speckled enamel baking sheet; the wires throw hard thin shadows onto the black-blue enamel, whose white speckles pick up small hard pinpoints. Wear: the chrome is rubbed through to grey steel along the two bearing wires that always take the sheet's weight.

**Surround.** A stainless splashback behind, a mobile rack of shallow sheet pans against it, and the dark glass door of a blast chiller further back on the right.

**Lighting.** A long diffused strip over the pass plus cool daylight from a high window. The combination renders the matte meringue crust without a hotspot and makes the ruffled foot of every shell read as its own small shadowed collar.

**Object class.** French macaron shells, 45 mm across and about 12 mm high, domed, each with a ruffled foot.

**Construction features.**

- the pied - a 3 mm ruffled collar of risen batter around the base
- a smooth domed crown left by the rested batter
- a flattened piping nipple at the centre of each crown
- a flat, faintly concave underside where the shell sat on the silicone
- hairline crazing across one crown that was baked in the oven's hot corner

**Materials.** Matte almond meringue holds its dye evenly and produces no specular highlight; the cocoa-coloured underside is duller still. The chrome wire supplies the only true specular in the frame, and it is thin.

**Use marks.**

- a thumb dent in the foot of the shell that was lifted off the silicone first
- caster sugar caught in the wire crossings under the left of the row
- a scorch shadow on one crown, on the oven side

**Context props** (all outside the task envelope).

- a piping bag slumped in its stand at the top-left, beyond the rack edge, because the next batch is waiting
- a shallow bowl of ganache with a palette knife laid across it at the right margin
- a stack of glassine interleaving sheets at the back edge of the sheet pan
- a folded cloth at the bottom-left corner, outside the shells

**Colour carriers.**

| hue | carried by |
|---|---|
| red | raspberry-dyed shell |
| orange | apricot shell |
| yellow | lemon shell |
| green | pistachio shell |
| cyan | a turquoise mojito shell - a standard patisserie colour |
| blue | blue-lavender shell |
| magenta | cassis shell |

**Mark carriers.**

- a piped ganache bead in a contrasting colour run around the answer shell
- a fine ribbon of coloured tempered chocolate laid as a closed loop

**Fit conditions.**

- NOT for grid, maze or route families - the wire rack is a ruled line field the gates may key on
- NOT for polygon side-count predicates; a macaron is always a disc
- GOOD for size ranking, colour multiplicity, leftmost-or-rightmost and count predicates
- NOT usable when candidates must differ in size by more than about a third - shells come in a narrow range

**Answer risks.**

- T20 - a dome foreshortens off-axis, so a diameter ranking needs the camera truly overhead
- T29 - vary the browning across all shells so the answer is not the only unblemished one
- T28 - the bead hue must clear every shell dye in that sample by 12 hue units
- T24 - never let two shells of the same dye touch; they merge into one blob

## SELECT-03 - Agar confectionery slate

`agar_jelly_slate` · **from directly above** · `shape-selection`, `odd-one-out`, `annotation-marking`

**Activity.** A Japanese confectionery kitchen: set agar jellies are cut with metal moulds and plated for a seasonal box.

**Surface.** A riven black serving slate, near-black with a faint rust band along one cleft; its cleft facets catch specular in irregular patches and leave the rest of the stone matte. Wear: a pale chalky bloom where the slate is wiped after every service, concentrated in a band along the front edge.

**Surround.** A compact wagashi kitchen - a cedar-panelled wall with a hanging noren to the left, a water-stone sink with a dripping tap further back, and a cold cabinet's dark glass at the right rear.

**Lighting.** A single soft overhead diffuser directly over the slate plus a low bounce card at the front. Agar is translucent, so the bounce lights it from beneath the edge and the hue glows rather than sitting on the surface.

**Object class.** Cut agar-agar jellies, 40-70 mm across and 15 mm deep - squares, lozenges, hexagons and rounded triangles cut by nested tinplate moulds.

**Construction features.**

- a glass-clean vertical cut face where the mould passed, with a slight drag lip at the bottom
- a domed meniscus on the top face from setting in a shallow pan
- a suspended inclusion layer - whole azuki beans or a leaf - held in the middle third
- a flat base carrying a faint impression of the setting pan's corner radius
- one jelly cut against the grain of the set, showing a slightly cloudy fracture face

**Materials.** Agar reads as a firm, transmissive gel: light passes through and the colour deepens in the thicker centre; the top meniscus gives a single soft catchlight, and the slate under it goes dark so the hue reads at full saturation.

**Use marks.**

- a bead of syrup pooled against the lower-left side of one jelly where it was lifted
- a single fingerprint fogging the top meniscus of the jelly nearest the front edge
- a wipe streak on the slate outside the layout, running front-to-back

**Context props** (all outside the task envelope).

- the nested tinplate mould set stacked at the top-right corner, beyond the slate, because they were just used
- a wetted bamboo spatula resting across a small dish at the left margin
- a folded damp cloth at the bottom-right corner, off the slate
- a shallow pan of unset agar with its skin forming, at the back edge of the frame

**Colour carriers.**

| hue | carried by |
|---|---|
| red | shiso-red agar |
| orange | apricot-nectar agar |
| yellow | yuzu agar |
| green | matcha agar |
| cyan | butterfly-pea agar at neutral pH, a genuinely cyan food colour |
| blue | deep butterfly-pea agar |
| magenta | butterfly-pea agar acidified with yuzu, which shifts it to magenta |

**Mark carriers.**

- a piped line of thickened fruit syrup in a contrasting colour drawn around the answer jelly
- a coloured sugar-paste cord laid as a closed loop on the slate around the answer jelly

**Fit conditions.**

- NOT for families needing more than six candidates - a serving slate cannot hold more without crowding
- NOT for a predicate depending on a razor-exact vertical edge; the meniscus rounds the top arris by 2-3 mm
- GOOD for shape class, colour multiplicity and odd-one-out
- NOT for anything requiring the candidates to stand upright - agar sits flat

**Answer risks.**

- T16 - a mould-cut edge is exact but the top meniscus is not; state that the predicate is read from the base outline
- T22 - a transmissive jelly is not an opaque occluder; never use this setting for an occlusion family
- T25 - a warm key shifts a pale agar hue; keep the key neutral
- T28 - the syrup line must be opaque, not translucent, or the mark gate loses coverage

## SELECT-04 - Bento packing box

`bento_compartment_box` · **from directly above** · `region-identification`, `odd-one-out`, `annotation-marking`

**Activity.** A lunchbox kitchen: cut vegetable and konnyaku pieces are packed into the two compartments of a lacquered bento box to an order list.

**Surface.** The interior of an urushi-lacquered bento box - a deep vermilion lacquer floor with a mirror-dark divider wall across it, splitting the box into a larger left compartment and a smaller right one. The lacquer gives a soft gloss that reflects the diffuser as one stretched band along the divider. Wear: the lacquer on the divider's top edge is worn matte where chopsticks scrape it every service.

**Surround.** A compact packing kitchen - a stainless prep surface running away behind the box, a wall of small white tiles, and a rank of stacked empty boxes with their lids at the back-left.

**Lighting.** A broad overhead softbox with a black flag at the front to kill the lacquer's second reflection. Both compartments are lit equally, so the region a piece belongs to is never decided by brightness.

**Object class.** Cut food pieces 25-45 mm across - konnyaku lozenges, blanched vegetable rounds, moulded fish-cake discs and stamped carrot flowers.

**Construction features.**

- a stamped floral or star profile cut clean through the full 8 mm thickness
- a bevelled top arris where the cutter chamfered the edge
- a pale core visible at the cut face against a darker skin
- a fine knife-hatch on the underside of each konnyaku lozenge so it grips the lacquer
- the divider's rebated lip, moulded to take the lid

**Materials.** Lacquer is glossy and deep; the food pieces are matte to semi-matte and sit against it with no colour bleed. Wet-cut faces carry a thin sheen that dries off within the shot.

**Use marks.**

- a bright scratch across the lacquer in the far-right corner of the small compartment, outside the packing area
- a drop of blanching water pooled in the left compartment's back corner
- one worn matte patch on the divider top where the lid slides

**Context props** (all outside the task envelope).

- a nested set of stamping cutters standing beyond the box's top edge, because they were just used
- a pair of cooking chopsticks laid across a rest at the right margin, outside the box
- a sheet of waxed divider paper half-drawn from its pack at the back-left
- a lidded pot of sesame at the bottom-left corner, off the box

**Colour carriers.**

| hue | carried by |
|---|---|
| red | stamped carrot flowers, with the vermilion lacquer carrying the same family in the surround |
| orange | kabocha squash pieces |
| yellow | tamagoyaki rounds and yellow takuan |
| green | blanched okra rounds and edamame |
| magenta | beet-pickled turnip discs |

*Cannot carry naturally:* cyan, blue.

**Mark carriers.**

- a piped line of coloured sesame paste drawn around the answer piece
- a thin silicone divider cord in a contrasting colour laid as a closed loop

**Fit conditions.**

- NOT when a tracked element must be cyan or a true blue - this food palette has neither
- NOT for size-ranking predicates with margins under 5 percent - hand-cut food varies
- EXCELLENT for region identification: the divider is a physical, unmistakable enclosure boundary
- NOT for families with more than about ten candidates

**Answer risks.**

- T15 - the identity hue must be native to the food, not painted on
- T23 - nothing may sit on the divider; a prop bridging the two compartments destroys the region predicate
- T29 - both compartments must be equally full and equally tidy, or the named region becomes obvious
- T31 - some evaluators key on the region colour; check before choosing the lacquer hue

## SELECT-05 - Market grading crate

`market_grading_crate` · **from directly above** · `odd-one-out`, `region-identification`, `annotation-marking`

**Activity.** An open-air market stall at first light: produce is graded into slatted crates before the awning goes up.

**Surface.** The open top of a stacked slatted crate lined with crumpled kraft - warm mid-brown paper with a fibre fleck, matte, its fold ridges catching a soft gradient. Wear: the crate's corner posts are splintered and paler where the stack rubs, and the kraft is stained translucent with juice in one corner.

**Surround.** A street market before opening - a striped canvas awning overhead casting a soft coloured band across the back of the frame, the tail of a van with its doors open on the left, and further crates stacked shoulder-high behind.

**Lighting.** Early open-shade daylight, cool and wholly diffuse, with a warm bounce off the awning canvas. It renders the waxy bloom on the produce and keeps the crate's slat-gap shadows from going black.

**Object class.** Graded produce, 50-120 mm - bell peppers, vine tomatoes, aubergines, citrus and squash, each a different cultivar rather than a different paint job.

**Construction features.**

- a stalk socket with a dried calyx still attached
- lobed shoulder ribs that define each pepper's silhouette from above
- a waxy bloom broken by handling into a visible fingerprint-shaped patch
- a stem scar with a raised corky ring
- the crate's slat gaps and stapled corner posts framing the arrangement

**Materials.** Produce skins are semi-gloss and roll the light around their curvature, so a hue reads strongest on the shoulder and darkens into the contact shadow; the kraft liner is wholly matte and neutral-warm.

**Use marks.**

- a pressure bruise on the underside shoulder of the fruit at the front-left, where it sat on the stack
- juice staining the kraft in a single corner, not across the liner
- a splintered pale patch on one crate post at the right

**Context props** (all outside the task envelope).

- a two-pan balance with brass pans at the top-left, beyond the crate, because grading is the activity
- a rolled-up awning strap hanging down at the right edge of the frame
- an empty nested crate stack at the back edge, clear of the graded fruit
- a bundle of folded paper bags wedged behind the crate's far post

**Colour carriers.**

| hue | carried by |
|---|---|
| red | red bell peppers and vine tomatoes |
| orange | oranges and orange peppers |
| yellow | lemons and yellow peppers |
| green | green peppers, limes and courgettes |
| magenta | radicchio heads and magenta kohlrabi |

*Cannot carry naturally:* cyan, blue.

**Mark carriers.**

- a length of coloured grading tape laid as a closed loop around the answer item
- a coloured rubber produce band stretched around the answer item

**Fit conditions.**

- NOT when a tracked element must be cyan or blue - this is a grown-goods domain and neither hue exists in it
- NOT for exact shape predicates; produce outlines are irregular by nature
- GOOD for colour multiplicity, size ranking and a two-crate region predicate
- NOT for a family that needs a dark controlled ground - the kraft is warm and mid-toned

**Answer risks.**

- T15 - a hue produce cannot carry must not be forced; pick another setting instead
- T16 - lobes and stalks make an outline predicate ambiguous
- T20 - a rounded fruit foreshortens; keep the camera overhead for any size ranking
- T29 - do not let the answer item be the only unbruised one

## SELECT-06 - Sugar-paste cake stand

`sugarpaste_cake_stand` · **from directly above** · `shape-selection`, `pattern-continuation`, `annotation-marking`

**Activity.** A cake decorator's finishing station: cut sugar-paste shapes are laid out in the border sequence they will be applied in.

**Surface.** The plate of a revolving cast-iron cake stand, 300 mm across, powder-coated off-white and lightly dusted with cornflour; the coating is chalk-matte with a thin rolled rim that takes one clean highlight. Wear: the rim's coating is chipped to bare iron at the two points where the stand is always gripped to spin it.

**Surround.** A decorator's corner - a run of shallow drawers with their fronts closed behind, a roll of acetate collar standing on end against the wall, and a rolling pin resting in its cradle further back.

**Lighting.** A single large diffuser at 45 degrees from the left with a white bounce opposite. Sugar paste is faintly translucent, so the raking angle shows the thickness of each cut piece and the tiny cutter burr on its underside.

**Object class.** Rolled sugar-paste pieces cut with plunger cutters, 25-60 mm across and 3 mm thick - pentagons, hexagons, teardrops, five-point stars and squares.

**Construction features.**

- a plunger-cutter profile with a clean vertical wall and a faint burr underneath
- an embossed vein or quilt pattern pressed into the top face by the plunger
- a dusted underside that stops the piece sticking, visible as a paler rim
- a slight cupping where the piece dried on a foam former
- one piece still attached to its offcut sheet at the back of the layout

**Materials.** Sugar paste is dense and matte with a faint waxy sheen where it was smoothed; it holds a gel dye through its full thickness, so the cut edge is the same hue as the face - which is what makes an edge-based predicate readable.

**Use marks.**

- a cornflour thumbprint at the trailing edge of the piece rolled last
- a hairline dry-crack in the thinnest piece, at its narrowest point
- the stand's rim chipped to iron at the two gripping points

**Context props** (all outside the task envelope).

- a nested plunger-cutter set stood on the drawer front behind the stand, because the shapes were just cut
- a small dish of edible glue with a brush across it at the left margin, off the plate
- the offcut sheet of rolled paste draped over the stand's foot at the bottom-right
- a foam drying pad at the right margin holding pieces from the previous batch

**Colour carriers.**

| hue | carried by |
|---|---|
| red | red-dyed sugar paste |
| orange | orange sugar paste |
| yellow | lemon-yellow paste |
| green | leaf-green paste |
| cyan | turquoise paste, a stock decorating colour |
| blue | royal-blue paste |
| magenta | fuchsia paste |

**Mark carriers.**

- a rolled sugar-paste cord in a contrasting colour laid as a closed loop around the answer piece
- a piped royal-icing bead around the answer piece

**Fit conditions.**

- NOT for families needing candidates larger than about 60 mm - a 300 mm stand crowds beyond that
- EXCELLENT for exact polygon side counts, because plunger cutters are die-exact
- NOT for anything requiring depth or standing objects; everything here lies flat
- NOT for a maze or grid family - there is no structure to carry cells

**Answer risks.**

- T16 - keep the embossing clear of the outline so it cannot add an apparent extra side
- T29 - the offcut sheet must not sit under or near the answer piece
- T28 - the cord hue must clear every paste dye in that sample
- T32 - scale the piece to the abstract shape's footprint, not to real cake practice

## SELECT-07 - Coloured pasta worktop

`pasta_semolina_worktop` · **from directly above** · `shape-selection`, `odd-one-out`, `pattern-continuation`, `annotation-marking`

**Activity.** A fresh-pasta workshop: extruded and hand-cut shapes are laid out on semolina to dry before being weighed into portions.

**Surface.** A solid beech worktop under a heavy dusting of coarse semolina - warm pale brown grain showing through a pale granular layer that scatters light completely and takes a crisp impression of anything set down on it. Wear: a shallow dished area in the centre where dough has been kneaded on this spot for years, and a darker oiled band along the front lip.

**Surround.** A pasta laboratory - a brass-die extruder against the back wall, wooden drying frames hung above and behind, and a flour bin with its lid tipped back at the left.

**Lighting.** Low raking daylight from a side window plus a soft overhead fill. The rake makes the semolina texture read, throws a small crisp shadow under every piece, and separates matte dough from the worktop.

**Object class.** Fresh pasta shapes 30-70 mm - farfalle, quadrucci, stamped stars, garganelli tubes and hand-cut lozenges, coloured by vegetable purees.

**Construction features.**

- the pinched centre waist of each farfalle with its two fan folds
- a crimped, saw-toothed edge left by the fluted cutting wheel
- the ridged comb impression rolled into each garganelli before it was wrapped
- a cut end showing the laminated sheet layers where the dough was folded
- a semolina-dusted underside that stops the piece sticking

**Materials.** Fresh dough is entirely matte with a slightly floury bloom; the puree colour is in the dough, so the cut edge matches the face. Nothing here is glossy, which makes it unusually safe for the hue gate.

**Use marks.**

- the same thumb-and-finger pinch mark at the waist of every farfalle
- a smeared semolina arc at the front-left where the scraper passed
- a single dough crumb welded to the worktop at the back-right, outside the layout

**Context props** (all outside the task envelope).

- a fluted cutting wheel laid on its side at the top-left, beyond the drying pieces
- a wooden garganelli comb at the right margin, off the layout
- a bench scraper leaning against the flour bin at the back edge
- a folded linen drying cloth at the bottom-left corner

**Colour carriers.**

| hue | carried by |
|---|---|
| red | beetroot and tomato dough |
| orange | carrot and paprika dough |
| yellow | saffron and plain egg dough |
| green | spinach and nettle dough |
| magenta | deep beetroot dough |

*Cannot carry naturally:* cyan, blue.

**Mark carriers.**

- a squeezed line of coloured vegetable-puree dough laid as a closed loop around the answer piece
- a strand of coloured pasta cord laid as a ring on the semolina

**Fit conditions.**

- NOT when a tracked element must be cyan or blue - neither exists in this material class
- GOOD for shape class, odd-one-out and pattern continuation along a drying row
- NOT for a metric aspect-ratio predicate - hand-cut dough varies by several percent
- NOT for any family whose objects must be rigid and stand upright

**Answer risks.**

- T16 - crimped edges are ambiguous under a side-count predicate; use stamped or straight wheel-cut shapes there
- T17 - fresh dough is compliant; state that the pieces are dried firm and do not deform
- T29 - do not make the answer piece the only one still moist and shiny
- T30 - plain egg dough is barely saturated; a tracked element must use a strong puree colour

## SELECT-08 - Mithai steel thali

`mithai_steel_thali` · **from directly above** · `shape-selection`, `odd-one-out`, `pattern-continuation`, `annotation-marking`

**Activity.** The back of a sweet shop: set trays of barfi are cut into diamonds and squares and arranged for the display.

**Surface.** A large stainless steel thali with a rolled rim, brushed to a fine circular grain that gives an anisotropic sheen rather than a mirror; against the sweets it reads as a neutral mid-grey. Wear: concentric knife scores radiate from the centre where the cutting wheel always runs, and the rim is dented at one knock-out point.

**Surround.** A mithai shop's back room - steel shelving with nested thalis, a marble setting slab further back with a cooling batch on it, and a beaded curtain over the doorway to the shop.

**Lighting.** A warm overhead pendant and a cooler strip from the shop beyond. Set khoya is dense and matte, edible silver leaf is a mirror; the two sources separate them and keep the leaf from blowing out.

**Object class.** Cut barfi pieces, 35-50 mm across and 12 mm deep - diamonds, squares, hexagons and rounds, each a different recipe rather than a different dye.

**Construction features.**

- a clean vertical cut face showing the full depth of the set fudge
- a pressed top face carrying the setting tray's own texture
- a laid-on square of edible silver leaf with a torn, crinkled edge
- a pistachio or rose-petal inset pressed into the crown of some pieces
- a slightly compressed bottom arris where the piece was lifted with a palette knife

**Materials.** Set khoya is dense, matte and faintly grainy; silver leaf is a true mirror and must be kept small; the brushed steel scatters the pendant into a soft band rather than a hard reflection.

**Use marks.**

- a palette-knife smear on the cut face of the piece lifted first, at the row's left end
- a scatter of pistachio crumbs in one quadrant of the thali, outside the arrangement
- the thali's rim dented at the knock-out point

**Context props** (all outside the task envelope).

- the cutting wheel and a palette knife laid across the thali's far rim, outside the pieces
- a small dish of chopped pistachio at the top-right, beyond the arrangement
- a stack of paper cases at the left margin, ready for boxing
- the marble setting slab with the next uncut batch, visible at the back edge

**Colour carriers.**

| hue | carried by |
|---|---|
| red | rose-flavoured barfi |
| orange | saffron-mango barfi |
| yellow | besan and saffron barfi |
| green | pistachio barfi |
| magenta | rose-and-beet barfi |

*Cannot carry naturally:* cyan, blue.

**Mark carriers.**

- a piped line of coloured sugar syrup drawn around the answer piece
- a strip of coloured edible ribbon laid as a loop on the thali

**Fit conditions.**

- NOT when an element must be cyan or blue
- GOOD for exact straight-edged shape predicates, because a cutting wheel is die-straight
- NOT where silver leaf would sit on a tracked object; a mirror surface destroys its hue
- NOT for families needing more than about twelve candidates on one thali

**Answer risks.**

- T16 - keep cut edges sharp; a compressed arris rounds a corner and can flip a near-square ranking
- T30 - plain khoya is near-neutral; any tracked piece must carry a saturated recipe colour
- T28 - the syrup line must be opaque and at least 12 hue units from every piece
- T29 - silver leaf must not appear only on the answer piece

## SELECT-09 - Cocktail garnish zinc bartop

`citrus_zinc_bartop` · **from directly above** · `odd-one-out`, `shape-selection`, `annotation-marking`

**Activity.** A cocktail bar's mise en place before service: citrus wheels, dehydrated slices and picked garnishes are laid out in the order they will be used.

**Surface.** A zinc bartop with a rolled front edge, mid-grey with a mottled patina that goes almost pewter where it is polished and chalky where it is not; it gives a soft broad sheen and no mirror. Wear: two dark rings etched into the patina where the same two bottles always stand, at the back of the frame.

**Surround.** A back-bar of bottles out of focus behind, a speed rail along the bar's inner edge, a brass rail overhead with hanging glassware, and the dark opening of the ice well to the left.

**Lighting.** Low warm pendants over the bar plus a cool strip inside the back-bar. The mix backlights every translucent citrus slice so its segment structure reads, while the pendants keep the zinc dark enough for the hues to separate.

**Object class.** Citrus wheels and garnish discs 40-80 mm - orange, blood-orange, lime and grapefruit wheels, dehydrated slices and mandoline-cut rounds.

**Construction features.**

- radial segment walls meeting at a fibrous central core
- a pith ring of different density between flesh and peel
- the oil-pitted peel band around the rim, visible as a dimpled edge
- a mandoline cut face flat enough to lie perfectly level
- a dehydrated slice curled slightly at one edge as it dried

**Materials.** Fresh citrus is translucent and wet - it glows where the back-bar strip passes through it and carries a small wet catchlight; dehydrated slices are matte and paler. Zinc is a neutral non-mirror ground that lets both read.

**Use marks.**

- a juice ring left where the first wheel was lifted, at the left of the row
- a knife nick in the zinc at the front-right corner, outside the layout
- a pale chalky patina patch under where the ice scoop usually sits

**Context props** (all outside the task envelope).

- a jigger and a bar spoon crossed at the top-left, beyond the garnishes, because the station is being set
- a covered garnish caddy with its lid tipped back at the right margin
- a folded bar cloth at the bottom-left corner, off the layout
- a soda gun in its holster at the back edge of the frame

**Colour carriers.**

| hue | carried by |
|---|---|
| red | blood-orange wheels and a cocktail cherry |
| orange | orange wheels |
| yellow | lemon wheels |
| green | lime wheels |
| blue | a butterfly-pea infused sphere, verified for hue before use |
| magenta | hibiscus-dyed dehydrated wheels |

*Cannot carry naturally:* cyan.

**Mark carriers.**

- a coloured bar twine laid as a closed loop around the answer garnish
- a piped line of coloured fruit gel

**Fit conditions.**

- NOT when a tracked element must be cyan
- NOT for polygon predicates; everything here is a disc
- GOOD for size ranking, colour multiplicity and positional predicates
- NOT for a family that needs a bright ground - the zinc is deliberately dark

**Answer risks.**

- T22 - a translucent wheel is not an occluder and a wet zinc patch can mirror; keep the surface dry
- T25 - warm pendants shift every hue; state a neutral key for any colour-identity family
- T29 - do not make the answer garnish the only fresh one among dried ones
- T30 - a dehydrated slice desaturates; tracked elements must be fresh fruit

## SELECT-10 - Fishmonger's ice display

`fish_ice_display` · **from a low three-quarter angle** · `odd-one-out`, `region-identification`, `annotation-marking`

**Activity.** A market fishmonger builds the morning display: fish and shellfish are bedded into crushed ice on either side of a steel divider.

**Surface.** A raked bed of crushed ice, bright white and faceted, with a stainless divider strip splitting it into a near and a far bed; the ice sparkles with hard pinpoints at grazing light and pools blue in its own shadows. Wear: a meltwater channel has cut along the bed's low edge and drains to a grate at the front-right.

**Surround.** A covered market hall - a tiled stall front below, a hanging scale above and to the right, a shutter half-up at the back, and further stalls receding into shade.

**Lighting.** Cool overcast daylight through the hall's roof lights with a neutral strip inside the stall. The cold sources keep the ice white and stop the fish reading warm - which matters because every identity hue here is a skin or shell colour.

**Object class.** Whole fish and shellfish 150-350 mm - red mullet, mackerel, gurnard, langoustines and crab claws, bedded head-to-tail.

**Construction features.**

- a lateral line running the length of each fish with the scale rows angled off it
- the gill plate, a separate hard flap with a bright edge
- a dorsal fin with its individual spines visible
- a carapace with segmented rostrum and jointed claw hinges on the langoustines
- the divider strip's folded lip where it is bedded into the ice

**Materials.** Wet fish skin is iridescent and semi-specular over a saturated base colour; the ice is a hard white scatterer; shells are matte to satin. Contrast is high, so the identity hue lives in the flank, not in a highlight.

**Use marks.**

- meltwater beading along the lower flank of the fish nearest the drain
- a torn fin on the fish at the back of the near bed, where it was lifted from the crate
- ice crushed flat in two hand-shaped hollows where the bed was patted down

**Context props** (all outside the task envelope).

- a blank folded price slate propped against the stall's far post, outside the beds
- a coil of hose looped on a hook at the left edge, because the bed is washed down hourly
- a stack of drained crates at the back-right, beyond the display
- a pair of shears hanging from the scale hook above and behind the beds

**Colour carriers.**

| hue | carried by |
|---|---|
| red | red mullet and cooked crab claws |
| orange | salmon flanks and langoustine shells |
| yellow | gurnard fins and yellow-tail flanks |
| green | green-lipped mussel shells and samphire bedded at the edge |
| blue | mackerel backs carry a genuine saturated blue-green |

*Cannot carry naturally:* cyan, magenta.

**Mark carriers.**

- a length of coloured food-grade tape pressed into the ice around the answer item
- a coloured marker flag on a short wire pushed into the ice, where the family allows a marker standing proud

**Fit conditions.**

- NOT when a tracked element must be cyan or magenta
- NOT for metric shape predicates - the camera is oblique and fish outlines are organic
- EXCELLENT for a two-region predicate, since the divider is a real visible boundary
- NOT for families needing eight or more equal candidates

**Answer risks.**

- T20 - the low three-quarter camera foreshortens badly; never use it for a size or length ranking
- T22 - wet ice reflects; a reflection can read as a duplicate object
- T29 - both beds must be equally stocked so the named region is not the obvious one
- T30 - a grey fish flank is untrackable; tracked elements must be the saturated species

## SELECT-11 - Climbing-gym route-setting wall

`route_setting_wall` · **from the side at eye level** · `shape-selection`, `odd-one-out`, `annotation-marking`

**Activity.** A bouldering gym between sessions: a setter has bolted a new problem onto a panel and the holds of the graded route are being checked against the ones left from the old set.

**Surface.** A birch-ply climbing wall face finished in textured grip paint, a flat mid-grey that reads as fine sandpaper and kills specular entirely; a regular field of black T-nut holes punctuates it on a 200 mm grid. Wear: two pale chalk-smeared arcs at the height where hands grab most, and the paint worn back to ply around three heavily used T-nuts.

**Surround.** A warehouse-conversion bouldering gym - a dark steel truss overhead, a crash-pad floor below the panel, a brush and tape rack on the wall to the right, and further overhanging panels receding on the left.

**Lighting.** Cool high bay fixtures above plus a bounce off the pale crash pads below. The bounce fills the underside of each hold so its bolt hole and profile read, and no hold is left as a silhouette.

**Object class.** Polyurethane climbing holds 60-220 mm across, of distinct classes - crimps, slopers, pinches, jugs and a pentagon-faced foothold - each bolted flush to the panel.

**Construction features.**

- a counterbored bolt hole at the centre of each hold with the cap screw seated below the surface
- a machined flat backing face that lands flush on the panel, visible as a hard shadow line
- a moulded incut lip with a defined radius along the gripping edge
- a set-screw hole at the hold's edge that stops it spinning
- a mould parting line running around the hold's widest section

**Materials.** Polyurethane holds have a gritty matte skin that scatters light completely and holds a saturated dye at full strength from any angle - the single most hue-stable object class in this library. The cap screws give the only specular points in the frame.

**Use marks.**

- chalk packed into the incut lip of the two holds at grabbing height, and nowhere else
- a rubber smear from a shoe rand across the top face of one foothold
- the panel's grip paint polished smooth in a fan below the largest jug

**Context props** (all outside the task envelope).

- a stiff hold brush hanging from a lanyard at the right edge of the panel, clear of the route
- a set of unbolted spare holds in an open crate on the crash pad at the bottom-left, outside the panel
- a torque driver resting on the crate lid at the bottom-right
- a roll of coloured route tape hooked on a screw at the top-right corner of the panel

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red polyurethane sloper |
| orange | an orange crimp |
| yellow | a yellow jug |
| green | a green pinch |
| cyan | a teal foothold - a stock hold-manufacturer colour |
| blue | a blue volume-backed hold |
| magenta | a magenta pocket hold |

**Mark carriers.**

- a loop of coloured route tape stuck to the panel right around the answer hold, which is exactly how a set is marked in real life
- a chalk ring drawn on the grip paint around the answer hold

**Fit conditions.**

- NOT for metric predicates - an eye-level camera on a vertical panel foreshortens holds away from centre
- NOT for grid families unless the T-nut field is meant to be the grid; it is a regular hole pattern the gates may key on
- EXCELLENT for colour multiplicity, shape class and odd-one-out, because a route IS a colour-keyed subset
- NOT for families needing the objects to lie flat or to move

**Answer risks.**

- T29 - a real route is marked by colour, so a colour-keyed predicate is answered by the setting itself; use this setting only where the predicate is NOT colour, or make every hold a different colour so no route reads
- T20 - foreshortening on a vertical panel breaks size and aspect predicates
- T28 - the tape loop hue must clear every hold colour in that sample by 12 units
- T24 - a spare hold of a tracked colour in the crate can be counted as a duplicate; keep the crate's holds neutral

## SELECT-12 - Kite festival on damp sand

`kite_beach_sand` · **from directly above** · `shape-selection`, `odd-one-out`, `annotation-marking`

**Activity.** A beach kite festival at low tide: flyers have laid their kites out flat on the hard sand to rig them, sail up, before the wind builds.

**Surface.** Damp, firm, wave-rippled sand - warm pale grey-gold with the ripple crests catching a grazing sparkle and the troughs holding a thin sheen of water. Wear: a crescent of bootprints curving in from the bottom-left where the flyers walked down, and a drag furrow where one kite bag was pulled across.

**Surround.** A wide low-tide beach - a tide line of dark weed running across the top of the frame, a breakwater of dark timber groynes further out, and the pale blur of dunes beyond.

**Lighting.** High overcast, wholly diffuse, with a faint warm cast off the dry sand beyond the tide line. It renders ripstop nylon as a flat, evenly saturated field with no hotspot, and each spar throws a thin hard-edged shadow that traces the frame beneath the sail.

**Object class.** Rigged single-line kites laid sail-up, 600-1400 mm across - deltas, diamonds, a box kite face-down, a parafoil and a rokkaku.

**Construction features.**

- carbon spars slotted into moulded nock fittings at each corner
- a reinforced spine pocket stitched in a contrasting webbing down the centreline
- double-stitched seams between sail panels, visible as raised lines
- a bridle of knotted line running to a tow point with a small ring
- a hemmed and taped trailing edge with a tensioning knot at one tip

**Materials.** Ripstop nylon is matte with a faint sheen along the weave and a visible square ripstop grid; the dyed panels hold a strong saturated hue evenly; carbon spars are near-black and thin, reading as lines rather than objects.

**Use marks.**

- sand grains caught along the damp lower edge of the sail nearest the water
- a repair patch of contrasting ripstop over an old tear near one wingtip
- a frayed, slightly darkened bridle knot at the tow point of the most-flown kite

**Context props** (all outside the task envelope).

- a winder with its line wound on, lying on the sand two kite-widths to the left of the layout
- a zipped kite sleeve rolled open at the top of the frame, beyond the sails
- a windsock on a short pole planted at the right edge of the frame, well outside the kites
- a canvas tool roll with spare nocks, open at the bottom-right corner

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red ripstop sail panel |
| orange | an orange leading-edge panel |
| yellow | a yellow sail |
| green | a green rokkaku panel |
| cyan | a turquoise ripstop panel - a stock kite-cloth colour |
| blue | a royal-blue delta |
| magenta | a magenta parafoil cell |

**Mark carriers.**

- a length of coloured flying line laid out on the sand as a closed loop around the answer kite
- a line of coloured sand or crushed shell trickled around the answer kite

**Fit conditions.**

- NOT for families with more than about six candidates - kites are large and a beach layout thins out fast
- GOOD for exact shape class (delta, diamond, box) because a kite's outline IS its type
- NOT for occlusion families; a flat sail on sand cannot occlude anything
- NOT when the scene must be indoors or the light must be directional

**Answer risks.**

- T16 - a slack sail bellies and changes its outline; state that every kite is rigged taut and pinned flat
- T21 - wind is the obvious way this scene moves; the motion sentence must say the kites lie still and the camera is locked off
- T29 - do not make the answer kite the newest or the only undamaged one
- T32 - a 1400 mm kite against a 45 mm macaron is the kind of cross-setting scale error that never appears within one frame here, but the kite must still fill the abstract shape's footprint

## SELECT-13 - Curling house on pebbled ice

`curling_house_ice` · **from directly above** · `region-identification`, `annotation-marking`, `odd-one-out`

**Activity.** An ice technician walks the sheet between ends: stones sit where they came to rest inside and outside the painted house while the scoring positions are checked.

**Surface.** Freshly pebbled curling ice - a white base with four painted concentric rings frozen beneath the surface, the whole covered in a fine dome-shaped pebble that scatters light into a soft sparkle and makes the painted colour read through a faint milky veil. Wear: two straight matte tracks where the last stones ran, and a scuffed patch by the hack at the far end.

**Surround.** A curling rink - dasher boards with plain panels at the sides, a low roof of dark trusses, a bench and a scoreboard frame out of focus at the far end with nothing legible on it.

**Lighting.** Even cool overhead fluorescents the full length of the sheet plus the white bounce of the ice itself. Flat and shadowless by design, which is exactly what a region predicate needs: nothing in the frame is brighter inside the house than outside it.

**Object class.** Curling stones, 290 mm across the running band and 114 mm high, with moulded polypropylene handles in team colours.

**Construction features.**

- a striking band ground around the stone's widest circumference
- a cup ground into the underside leaving a narrow running band that touches the ice
- a bolt boss through the stone's centre carrying the handle
- a moulded handle with a finger-shaped grip, a gooseneck and a thumb rest
- the four painted house rings, each a separate frozen layer with a crisp edge

**Materials.** Polished granite is dark and semi-specular with a grain of mica flecks; the polypropylene handles are matte and strongly coloured, which is where all of this scene's hue lives; the pebbled ice is a bright omnidirectional scatterer.

**Use marks.**

- a chipped striking band on one stone where it took a hard hit
- a scuffed, slightly polished handle grip on the stone nearest the hack
- frost building in the shadow of each stone's cup, on the ice not the stone

**Context props** (all outside the task envelope).

- two brushes with their pads down, leaning against the dasher at the left edge, well outside the house
- a stone rack holding the unused end's stones at the top edge of the frame
- a pebbling can standing upright by the dasher on the right, outside the sheet's playing area
- a slider and a gripper pair set down beside the rack

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red stone handle and the inner house ring, which is red by convention |
| orange | an orange-handled junior stone |
| yellow | a yellow stone handle |
| green | a green-handled practice stone |
| blue | the outer house ring, blue by convention |
| magenta | a magenta-handled club stone |

*Cannot carry naturally:* cyan.

**Mark carriers.**

- a short length of coloured measuring cord laid in a loop on the ice around the answer stone
- a coloured rubber ice marker disc set beside and around the answer stone

**Fit conditions.**

- NOT for shape predicates - every stone is the same disc
- OUTSTANDING for nested-region and innermost-ring predicates, because concentric rings are the sport's own geometry
- NOT when the ground must be dark; this scene is almost entirely white
- NOT when a tracked element must be cyan - stone handles do not come in it

**Answer risks.**

- PROHIBITION 4 - the red and blue house rings are large saturated regions; a tracked element of either hue will merge with the ring, so bind on handle colours that clear both
- T29 - the scoring stone must not be the only one inside the house
- T22 - polished granite reflects the lights; keep the key broad so no stone carries a second bright blob
- T28 - a red mark is unusable here because the inner ring is red

## SELECT-14 - Chalked hopscotch on playground asphalt

`hopscotch_playground_asphalt` · **from directly above** · `region-identification`, `odd-one-out`, `annotation-marking`, `pattern-continuation`

**Activity.** A primary-school playground at lunch: a hopscotch court has been chalked out and bean bags and quoits have been dropped into the squares as the game was left.

**Surface.** Weathered asphalt playground, warm grey with exposed aggregate and old paint ghosts, matte with a slight polish in the traffic lanes; the chalk sits on it as a soft granular white. Wear: a dark patch of tar repair across one corner and a worn shine where the gate line crosses.

**Surround.** A school yard - a green mesh fence along the top of the frame with a hedge beyond, a painted court line running off to the right, and a low brick wall with a bench at the left edge.

**Lighting.** Bright overcast, wholly diffuse, no cast shadows to speak of. Chalk reads as chalk rather than as paint, and every bean bag keeps an even hue with no hot side.

**Object class.** Playground kit 120-260 mm - canvas bean bags, rubber quoits, flat rubber spot markers and a wooden throwing puck, scattered in and around the chalked squares.

**Construction features.**

- double-stitched seams around each bean bag with a bound edge and a lapped corner
- a moulded rubber quoit with a hexagonal section and a mould parting line around its ring
- a spot marker with a dished centre and a ribbed underside that grips the asphalt
- a filled bean bag's slumped shape showing the bean mass pooling to the low side
- the chalked court's lines, laid in two passes so the corners are double-drawn

**Materials.** Canvas is wholly matte and dye-saturated; rubber is matte with a faint sheen along mould lines; the asphalt is dark and neutral, so every coloured object separates from it by a wide margin.

**Use marks.**

- a grass stain on the underside corner of the bean bag nearest the fence
- chalk dust ground into the ribbed underside of the spot marker that has been trodden on
- a scuffed, paler arc of asphalt where the throwing line is toed

**Context props** (all outside the task envelope).

- an open chalk tin on the low wall at the left edge, outside the court, because the court was just drawn
- a mesh ball bag slumped against the wall at the bottom-left corner
- a skipping rope coiled on the bench at the left, clear of the squares
- a drain grate at the top-right corner of the frame, outside the court

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red canvas bean bag |
| orange | an orange rubber quoit |
| yellow | a yellow spot marker |
| green | a green bean bag |
| cyan | a turquoise rubber quoit - a standard PE-equipment colour |
| blue | a blue spot marker |
| magenta | a magenta bean bag |

**Mark carriers.**

- a coloured chalk line drawn on the asphalt around the answer object - keep the stroke fat, because chalk's soft halo costs coverage
- a loop of coloured skipping rope laid around the answer object

**Fit conditions.**

- NOT where the abstract has fine drawn structure that would compete with the chalked court; the court itself is a line field
- EXCELLENT for a two-region predicate: the chalked squares are visibly distinct enclosures
- NOT for metric size predicates with tight margins - bean bags slump and change their apparent size
- NOT when the scene must be indoors or lit directionally

**Answer risks.**

- T28 - chalk spreads a soft halo; specify a dense, fat stroke or use the rope loop instead
- T23 - no prop may lie on a chalked line; a prop that closes a square breaks the region predicate
- T17 - a bean bag deforms; if the predicate is an outline, use the rigid quoits and markers instead
- T29 - the named region must be no tidier or emptier than the other

## SELECT-15 - Board-game hex terrain cloth

`hex_terrain_gamecloth` · **from directly above** · `shape-selection`, `pattern-continuation`, `odd-one-out`, `annotation-marking`

**Activity.** A game cafe before opening: a modular hex map is being laid out on the play cloth and the spare terrain pieces are set out beside it for the next scenario.

**Surface.** A heavy napped wool play cloth in deep charcoal, wholly diffuse with a faint nap sheen that runs in one direction; the tiles sink very slightly into the pile and each throws a soft contact shadow. Wear: a pale fuzzed band along the fold line where the cloth is always creased, and a small bare patch where a hot mug once stood, at the far corner.

**Surround.** A game cafe - a wall of shelved boxes behind with plain spines to camera, a pendant shade low over the play area, and a second play cloth on the next surface further back, out of focus.

**Lighting.** A low pendant directly above with a soft bounce card at the front. The pendant grazes each tile's chamfered edge so its side count reads as a ring of tiny bright bevels, which is exactly what a polygon predicate needs.

**Object class.** Laser-cut acrylic and laminated board terrain tiles 55-80 mm across flats and 3-6 mm thick - hexes, squares, pentagons, triangles and one irregular coast piece.

**Construction features.**

- a laser-cut edge with a slightly polished, flame-glossed face and a crisp arris
- a chamfered top arris on the laminated tiles, exposing the card core as a pale line
- a linen-embossed face texture on the laminated pieces
- a peg hole and matching stub that key adjacent tiles together
- a moulded stacking rim on the acrylic pieces so two can sit flat on each other

**Materials.** Cast acrylic is semi-translucent: the colour deepens at the cut edge and glows where the pendant passes through it. Laminated board is matte. The charcoal cloth returns almost nothing, so the tiles carry all the colour in the frame.

**Use marks.**

- a scuffed corner on the tile that is always drawn first, at the stack's top
- a thumbprint burnished into the matte face of one laminated tile at its grip corner
- a hairline crack radiating from one peg hole on the oldest acrylic piece

**Context props** (all outside the task envelope).

- a lidded component tin with its lid tipped back at the top-left, beyond the map, because the pieces came out of it
- a stack of unshuffled blank-backed cards at the right margin, face down
- a cloth bag of spare pegs with its drawstring open at the bottom-left corner
- a folded scenario cloth draped over the shelf edge behind the play area

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red translucent acrylic hex |
| orange | an amber acrylic tile |
| yellow | a yellow laminated tile |
| green | a green acrylic hex |
| cyan | a turquoise acrylic tile - standard in laser-cut acrylic ranges |
| blue | a blue acrylic hex |
| magenta | a magenta acrylic tile |

**Mark carriers.**

- a loop of coloured cotton cord laid on the cloth around the answer tile
- a coloured silicone marker ring dropped over the answer tile, as used to mark ownership in real play

**Fit conditions.**

- OUTSTANDING for exact polygon side-count predicates - laser cutting is exact and the chamfer shows every side
- NOT for families whose objects must be opaque occluders; acrylic transmits
- NOT for outdoor or natural-light requirements
- NOT for grid-navigation families unless the hex field IS the grid, since the tile edges form a strong line structure

**Answer risks.**

- T3 - overlapping translucent tiles compute their own colour; never let two tracked tiles overlap
- T16 - the chamfer must be even on every side, or a side-count predicate gains a false edge
- T22 - acrylic on a dark cloth can throw a coloured caustic; keep the pendant broad
- T28 - the cord hue must clear every acrylic tint in that sample

## SELECT-16 - Dog-agility field jump wings

`agility_field_wings` · **from a low three-quarter angle** · `shape-selection`, `odd-one-out`, `annotation-marking`

**Activity.** A club training field between rounds: jump wings, weave bases and tunnel bags have been carried out and stood in a line for the next course to be set.

**Surface.** Mown club turf, mid-green with mower stripes running left to right; the pile catches a directional sheen along each stripe, and the ground is firm enough that every base leaves a crisp small shadow. Wear: a bald semicircle of compacted earth in front of the line where dogs take off, and a mud ridge along the gateway at the right.

**Surround.** A rural training field - a post-and-rail fence along the top of the frame with a hedge behind, a marquee with its sides rolled up at the far left, and a line of parked trailers beyond the fence.

**Lighting.** Late-afternoon sun low from the left through thin cloud, with open sky filling from above. The rake models each wing's frame and separates the coloured plastic from the turf, while the sky fill stops the shadow sides going black.

**Object class.** Agility furniture 400-900 mm - moulded jump wings of distinct outline (a wheel wing, a picket wing, a plain rectangular wing), weave-pole bases and a tunnel sandbag.

**Construction features.**

- a moulded socket strip up each wing's inner face with stepped cup holes for the bar
- a welded frame joint with a visible fillet at each corner of the wing
- a wide splayed foot plate with a ground spike hole at each end
- a snap-in bar cup with a retaining lip that lets the bar fall
- the weave base's hinged pole sockets with their locking collars

**Materials.** Moulded polypropylene is matte with a slight waxy sheen and a strong through-dye; the powder-coated steel is flat and chalky; turf is diffuse and directional. Nothing here is glossy enough to blow a hue.

**Use marks.**

- grass stain and dried mud in the underside of the foot plates only
- a UV-faded band across the top of the wing that always faces south
- a scuffed, paler bar cup on the wing that takes the most knocks

**Context props** (all outside the task envelope).

- a course-plan clipboard face-down on a folding chair at the left edge, outside the line
- a stack of spare bars leaning on the fence at the top-right, beyond the equipment
- a rolled tunnel bag slumped at the bottom-right corner of the frame
- a water bowl and jug by the marquee at the far left

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red moulded wing |
| orange | an orange bar cup and wing |
| yellow | a yellow weave base |
| green | a green wing - but note the turf is also green, so only a strongly saturated wing separates |
| cyan | a teal wing from a club's own set |
| blue | a blue wing |
| magenta | a magenta wing |

**Mark carriers.**

- a loop of coloured course-marking tape tied around the answer wing
- a circle of coloured marking spray on the turf around the answer wing, which is how a course position is recorded

**Fit conditions.**

- NOT for metric predicates - the low three-quarter camera foreshortens the line badly
- NOT when a tracked element must be green, because the turf owns that hue
- GOOD for shape class and odd-one-out among visibly different wing outlines
- NOT for families needing more than six candidates

**Answer risks.**

- PROHIBITION 4 - the turf is a large green field; keep every tracked hue at least 25 OpenCV units from it
- T20 - an oblique camera reorders apparent heights; never rank size here
- T29 - do not put the answer wing at the clean end of the line while the rest are muddy
- T21 - state that the camera is locked off; a field scene invites a handheld look

## SELECT-17 - Piste marker poles in packed snow

`piste_marker_snow` · **from directly above** · `odd-one-out`, `annotation-marking`, `pattern-continuation`

**Activity.** A resort's morning check: a piste-service crew has laid out replacement marker poles and their coloured toppers in the snow before planting them along the run edge.

**Surface.** Wind-packed piste snow, blue-white and faceted where a groomer's corduroy has been half filled in; it scatters light omnidirectionally and holds a crisp sharp-edged shadow for every object. Wear: a pair of ski tracks cutting diagonally through the corduroy, and a boot-packed hollow where the crew stood.

**Surround.** A ski area at mid-morning - a snow fence running across the top of the frame, the dark treeline beyond it, a snowmobile parked at the right with its skis dug in, and a lift pylon further out.

**Lighting.** High sun through thin cloud with an enormous bounce from the snow itself. Extremely bright and near-shadowless, so colour is carried entirely by the poles' plastic; the fabric flags are backlit enough to glow slightly.

**Object class.** Piste marker poles and toppers 300-1500 mm - hollow fibreglass poles with moulded coloured caps, clip-on discs and small stitched flags.

**Construction features.**

- a moulded cap with an internal collar that grips the pole end
- a pultruded fibreglass pole with a visible longitudinal fibre grain
- a stitched flag hem with a spiral binding around the pole
- a clip-on disc with a sprung split collar that lets it slide
- a sharpened planting ferrule at the pole's base with a compression ring

**Materials.** The caps and discs are matte through-dyed polypropylene that keeps full saturation in the flat snow light; the flags are matte polyester; the poles are semi-gloss and read as pale lines. Snow is the brightest possible ground, so hues read as darker patches rather than brighter ones.

**Use marks.**

- a UV-chalked, faded upper face on the caps that have been out all season, against fresher ones
- ice welded into the split collar of one disc
- a splintered, fuzzed ferrule on the pole that has been planted in frozen ground

**Context props** (all outside the task envelope).

- a bundle of spare poles strapped to the snowmobile's rack at the right edge, outside the layout
- a planting auger stood upright in the snow at the top-left corner
- a coil of boundary rope dropped at the bottom-left, clear of the poles
- an open equipment box on the snowmobile's tail, beyond the frame's working area

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red run-marker cap |
| orange | an orange caution cap |
| yellow | a yellow boundary disc |
| green | a green easy-run cap |
| cyan | a turquoise club marker, available in moulded plastic but not a standard piste colour - say so if used |
| blue | a blue run cap |
| magenta | a magenta race-line disc |

**Mark carriers.**

- a length of coloured boundary rope laid in a loop on the snow around the answer pole
- a stripe of coloured snow-marking dye sprayed around the answer pole, which is standard race-course practice

**Fit conditions.**

- OUTSTANDING contrast: a white ground means every hue separates cleanly, and the abstract's white background maps onto it almost directly
- NOT when the family needs a dark ground or strong directional shadow
- NOT for shape predicates - poles and discs offer only two outlines
- GOOD for colour multiplicity, size ranking of discs and pattern continuation along a row

**Answer risks.**

- T25 - snow bounce is blue; a colour-identity family needs a neutral grade stated in the brief
- T30 - a white or grey topper is invisible to the tracker; every tracked topper must be saturated
- T29 - a run's colour semantics can give the answer away; do not use real run-grading colours where the predicate is about colour
- T22 - low sun on snow creates long blue shadows that can read as objects; keep the light high

## SELECT-18 - Angler's float and lure jetty

`tackle_jetty_planking` · **from directly above** · `shape-selection`, `odd-one-out`, `annotation-marking`, `pattern-continuation`

**Activity.** A match angler sets up on a lake jetty: floats, lures and shot are laid out on the planking in the order they will be tried.

**Surface.** Weathered larch jetty planking, silver-grey and lifted into a fine fibrous nap by the weather, with black bolt washers at the joist lines; it is wholly matte and the plank gaps read as dark parallel lines. Wear: a dark damp band along the plank ends at the water side, and two pale worn patches where the box feet always stand.

**Surround.** A reservoir jetty in early light - dark still water filling the right of the frame beyond the planking, a reed bed at the top, a moored punt against the far end, and wooded banks in haze.

**Lighting.** Flat early overcast with a broad bounce off the water. Painted balsa and moulded lure bodies are semi-gloss, so the soft source gives each a single long highlight that follows its axis and shows its shape rather than blowing it out.

**Object class.** Coarse-fishing floats and lures 40-180 mm - waggler floats, a bodied crystal float, spoon blades, a jointed plug and a set of quill floats.

**Construction features.**

- a whipped eye at the float's base, wound with thread and varnished over
- a turned balsa body with a visible shoulder where the taper changes
- a split-ring and swivel joint between a lure's two body sections
- a stamped and dished spoon blade with a rolled edge
- a moulded lure body with a through-wire visible at the nose and tail loops

**Materials.** Varnished balsa is semi-gloss with the grain showing through the paint; spoon blades are bright metal and must be kept out of any tracked role; the plank nap is completely matte, so the coloured float tips sit against it with maximum contrast.

**Use marks.**

- a chipped paint tip on the float that has taken the most casts
- a hook-point scratch across one spoon blade near its trailing hole
- damp darkening on the plank under the box feet, not across the whole deck

**Context props** (all outside the task envelope).

- an open tackle box with its cantilever trays fanned at the top-left, beyond the layout, because the kit came out of it
- a rod rest clamped to the jetty rail at the right edge, clear of the deck layout
- a landing net folded against the rail at the bottom-right corner
- a bait tub with its lid off at the top-right, outside the working area

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red float tip |
| orange | a fluorescent orange float tip |
| yellow | a yellow float tip |
| green | a green-bodied plug |
| cyan | a turquoise soft-plastic lure - a stock tackle colour |
| blue | a blue-backed plug |
| magenta | a magenta soft-plastic lure |

**Mark carriers.**

- a loop of coloured fly-tying thread laid around the answer item
- a short length of brightly coloured pole elastic laid as a ring on the planking

**Fit conditions.**

- NOT for families where the plank lines would compete with abstract structure; the planking is a strong parallel line field
- GOOD for size and length ranking under the overhead camera, and for shape class among float types
- NOT when metal blades would carry a tracked hue - polished metal has none
- NOT for occlusion families

**Answer risks.**

- T30 - a spoon blade or a plain quill has no hue; tracked elements must be the painted tips and bodies
- T32 - a 40 mm float is too small at 960x640 unless the camera is close; prefer the 120-180 mm lures for tracked roles
- T28 - the thread loop must be thick enough to survive h264; use pole elastic if in doubt
- T29 - do not let the answer float be the only one with a fresh tip

## SELECT-19 - Crazy-golf obstacle hole

`minigolf_course_turf` · **from directly above** · `shape-selection`, `odd-one-out`, `region-identification`, `annotation-marking`

**Activity.** A seaside crazy-golf course opening up: the obstacle blocks for one hole have been lifted off for painting and set back down on the carpet to be matched up before they are bolted.

**Surface.** Short-pile green mini-golf carpet stretched over a plywood deck, with a dished cup and a taped seam running across it; the pile is directional so light reads as a soft band, and each block leaves a crisply compressed shadow ring. Wear: a bald worn track from the tee strip to the cup, and a frayed lifting edge at the taped seam.

**Surround.** A promenade course - low painted timber kerbs framing the hole, a windbreak hedge along the top of the frame, a ticket hut with its shutter up at the far left, and the pale line of a seafront railing beyond.

**Lighting.** Bright coastal overcast, wholly diffuse, with a faint warm bounce from the timber kerbs. Painted marine ply is semi-gloss, so the flat light gives each block one broad even highlight and holds its colour across its whole face.

**Object class.** Painted marine-ply obstacle blocks 150-400 mm - a pentagonal bumper, a hexagonal island, triangular deflectors, a square tunnel block and a curved ramp segment.

**Construction features.**

- a rebated foot that drops into a matching recess in the deck
- counterbored bolt holes with plugged caps on the top face
- a routed roundover along the top arris where balls strike
- a laminated ply edge showing its plies as a striped band
- a tunnel mouth with a chamfered lead-in on one block

**Materials.** Marine paint is semi-gloss and thick enough to soften the arrises slightly; the ply edge grain drinks paint and reads darker; the carpet is a flat matte green that separates cleanly from every hue but green itself.

**Use marks.**

- a battered, paint-chipped face on the block that takes the most strikes, on its ball side only
- sand collected in the routed roundover of the block nearest the seafront edge
- a bleached top face on the block that always faces the sun, against fresher paint on its sides

**Context props** (all outside the task envelope).

- a paint kettle with a brush laid across it on the kerb at the left edge, outside the carpet
- a bag of retrieved balls tipped against the kerb at the bottom-right, off the playing area
- a putter leaning on the hedge at the top-right corner
- a socket wrench and a tin of bolts on the ticket hut's sill, beyond the hole

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted bumper block |
| orange | an orange deflector |
| yellow | a yellow island block |
| green | available as a painted block, but the carpet already owns green - avoid for tracked elements |
| cyan | a turquoise marine-painted ramp, a normal seaside palette |
| blue | a blue tunnel block |
| magenta | a magenta bumper |

**Mark carriers.**

- a loop of coloured cord kerbing laid on the carpet around the answer block
- a ring of coloured line-marking paint on the carpet, as used to mark a tee position

**Fit conditions.**

- NOT when a tracked element must be green - the carpet owns it
- GOOD for exact polygon predicates, because the blocks are saw-cut to a template
- GOOD for a region predicate using the kerbed hole area versus the surrounding deck
- NOT for families needing more than about eight candidates in one hole

**Answer risks.**

- PROHIBITION 4 - keep every tracked hue at least 25 OpenCV units from the carpet green
- T16 - a thick routed roundover blunts a corner; keep the roundover small where side count is the predicate
- T29 - the answer block must not be the only freshly painted one
- T23 - no prop may sit inside the kerbed hole area if the region is the predicate

## SELECT-20 - PE sorting hoops on a hall floor

`pe_hoops_hall_floor` · **from directly above** · `region-identification`, `odd-one-out`, `shape-selection`, `annotation-marking`

**Activity.** A school hall set up for a sorting lesson: two large hoops lie on the floor and the class's shape blocks and beanbags have been dropped in and around them.

**Surface.** Homogeneous vinyl safety flooring in a mid sand-grey with a fine embedded quartz sparkle, matte, overpainted with the faded ghost lines of two different court markings. Wear: a polished lane down the middle where the hall is walked, and a scuffed black rubber transfer arc where equipment is dragged.

**Surround.** A school hall - wall bars on the left wall, a stacked run of benches against the right wall, a stage with its curtain drawn at the top of the frame, and high windows above throwing bands of light onto the far wall.

**Lighting.** High side windows plus even ceiling fittings. Almost shadowless at floor level, so the hoop boundary is read by its own colour and thickness rather than by a cast shadow - which is what a region predicate needs.

**Object class.** PE kit 120-900 mm - two 800 mm moulded hoops, plus foam shape blocks (cubes, triangular prisms, cylinders, a pentagonal prism) and canvas bean bags scattered inside and outside them.

**Construction features.**

- a hoop with its moulded joining sleeve and the two pressed dimples that lock it
- an extruded hoop section with a visible longitudinal seam line
- foam blocks with a skinned moulded surface and a slightly rounded arris
- a bean bag with double-stitched bound seams and a lapped corner
- a blow-moulded cylinder block with a recessed base and a flat stacking top

**Materials.** Moulded polyethylene hoops are matte with a waxy sheen and hold a saturated through-dye; skinned foam is completely matte; canvas is matte. The vinyl floor is neutral and lets every hue read at full strength.

**Use marks.**

- a flat spot and a crease in one hoop where it was stood on
- a compressed corner on the foam block that gets thrown most, at one arris only
- felt-tip name marks banned - instead a faded, sun-bleached patch on the hoop stored by the window

**Context props** (all outside the task envelope).

- a ball cage with its gate closed at the top-right, well beyond the hoops
- a stack of benches against the right wall, outside the working area
- an equipment trolley with folded mats at the bottom-left corner
- a cone stack stood by the wall bars at the left edge

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red moulded hoop and red bean bags |
| orange | an orange hoop |
| yellow | a yellow foam block |
| green | a green bean bag |
| cyan | a turquoise hoop - standard in PE hoop sets |
| blue | a blue foam block |
| magenta | a magenta bean bag |

**Mark carriers.**

- a loop of coloured PE rope laid on the floor around the answer object
- a coloured rubber spot marker ring set around the answer object

**Fit conditions.**

- OUTSTANDING for two-region predicates - a pair of hoops is the canonical physical Venn enclosure
- NOT when the ghost court lines would conflict with abstract structure; specify a plain floor if so
- GOOD for shape class among the foam solids under the overhead camera
- NOT for size predicates with margins under 5 percent - foam blocks compress

**Answer risks.**

- T23 - nothing may lie across a hoop rim; a bridging object destroys the region membership of both sides
- T17 - foam compresses; use the rigid hoops and blow-moulded blocks where an outline is the predicate
- T28 - the rope loop hue must clear both hoop colours and every block in the sample
- T29 - the two hoops must hold comparable numbers of objects, or the named region is obvious

## SELECT-21 - Traffic sign blank yard

`sign_blank_yard` · **from a low three-quarter angle** · `shape-selection`, `odd-one-out`, `annotation-marking`

**Activity.** A highway sign fabricator's yard: pressed aluminium sign blanks in the regulation outlines have been stood out on the hardstanding after spraying, to be matched against the order before the faces go on.

**Surface.** A brushed-concrete yard hardstanding, warm grey with a broomed directional texture and old tyre ghosting; matte with a slight polish in the wheel lanes, and the blanks' feet leave crisp dark contact shadows. Wear: an oil stain fanning out where the forklift always parks, and a chipped expansion joint running across the frame.

**Surround.** A fabrication yard - a roller-shutter workshop door half open at the top-left, a stillage of unpressed blanks against the boundary fence, a palletised stack of posts along the right edge, and a chain-link fence with hedging beyond.

**Lighting.** Bright overcast from a high sky with a warm bounce off the concrete. The flat light keeps the painted faces evenly saturated and lets the rolled edge of every blank read as a thin consistent band - which is how the outline stays exact.

**Object class.** Pressed aluminium sign blanks 300-750 mm - equilateral triangles, circles, octagons, diamonds and rectangles, faces sprayed plain with no legend or symbol.

**Construction features.**

- a rolled or folded edge return on all sides, giving every blank a visible thin rim
- punched fixing holes in a standard pattern near the top and bottom of each blank
- an extruded channel clip riveted across the back, visible where a blank leans forward
- a corner radius pressed to a template, identical on every triangle in the batch
- a folded leg tab that lets the blank stand on the concrete

**Materials.** Sprayed polyester on aluminium is semi-matte and flat-fielded, so a hue stays constant across a large face; the rolled edge picks up a thin brighter line; the concrete is neutral and mid-toned, which keeps every hue separated.

**Use marks.**

- an overspray fringe on the yard concrete directly behind the two blanks sprayed last
- a bright scuff on the folded leg tab of the blank moved most often
- a run in the paint on the lower right of one face, where it was hung to dry

**Context props** (all outside the task envelope).

- a spray booth trolley with its empty hooks at the top-left, beyond the standing blanks, because these came off it
- a stillage of raw unsprayed blanks along the fence at the top-right, outside the layout
- a bundle of channel posts banded together on the ground at the bottom-left corner
- a rivet gun in an open tool tote on the pallet at the right edge

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-sprayed triangle blank, the regulation warning colour |
| orange | an orange works-sign blank |
| yellow | a yellow diversion blank |
| green | a green primary-route blank |
| cyan | a cyan blank exists only as a custom spray; say so explicitly if used |
| blue | a blue information blank |
| magenta | a magenta blank likewise is a custom colour, not a regulation one |

**Mark carriers.**

- a loop of coloured barrier tape taped around the answer blank's face
- a ring of aerosol marking paint sprayed on the concrete around the answer blank's feet

**Fit conditions.**

- OUTSTANDING for exact polygon predicates - a pressed blank is die-exact and its outline IS a regulation shape
- NOT for metric predicates under the oblique camera; switch to overhead with the blanks laid flat if aspect ratio is the answer
- NOT for anything that needs text or a symbol - the faces must stay blank
- NOT for families needing more than about eight candidates

**Answer risks.**

- PROHIBITION 1 - sign faces are the single strongest invitation to render text in this whole library; ban legends, numerals, arrows and symbols explicitly in bans
- T16 - the rolled edge adds a visible rim; state that the predicate is read from the outer outline
- T20 - the three-quarter view turns a circle into an ellipse; never use it for a shape-class predicate that includes circles
- T29 - regulation colour semantics (red equals warning) can leak a colour predicate; use plain custom colours where colour is the answer

## SELECT-22 - Harbour buoy slipway

`buoy_slipway_concrete` · **from a low three-quarter angle** · `shape-selection`, `odd-one-out`, `annotation-marking`

**Activity.** A harbour authority's seasonal lift: navigation buoys have been craned out and set down on the slipway to be cleaned and their shapes checked against the station list.

**Surface.** A tidal concrete slipway, pale grey above the waterline and darkening to weed-green below, cast with transverse grip ribs that hold water in their troughs; the wet band mirrors the sky in broken patches while the dry band stays matte. Wear: a green algal tide band across the lower third and a cracked, rust-stained patch where a chain always drags.

**Surround.** A working harbour - a stone quay wall along the right with iron ladder rungs, a small crane with its jib parked at the top of the frame, moored workboats beyond, and a breakwater in haze.

**Lighting.** Cool coastal overcast with a broad bounce off the water. Painted steel is semi-gloss, so the wide soft source lays a single long highlight down each buoy's shoulder and leaves the hue fully readable on the flank.

**Object class.** Navigation buoys 700-1600 mm - a can buoy (flat-topped cylinder), a conical nun buoy, a spherical buoy, a pillar buoy with a lattice and a spar buoy, laid over or stood on their bases.

**Construction features.**

- a welded lifting eye and shackle at the crown of each buoy
- a bolted access plate with a ring of fasteners on the body
- a mooring eye and swivel at the base with a shackle still fitted
- a lattice topmark frame on the pillar buoy, welded from bar
- a rolled body seam running around the buoy at mid height

**Materials.** Marine enamel on steel is semi-gloss and holds a strong hue on the large flanks; weed and barnacles leave a matte dark band low down; the wet concrete provides a second, reflected light that lifts the buoys' shadow sides.

**Use marks.**

- a barnacle and weed band around each buoy's waterline, at the same height on every one
- rust weeping from the access plate fasteners, in a streak below them only
- a paint-worn crown where the lifting strop bears

**Context props** (all outside the task envelope).

- a coil of chain with its shackle flaked out on the slipway at the bottom-right, outside the buoys
- a pressure washer with its lance hooked on the frame at the left edge, because cleaning is the activity
- a stack of scraped-off fenders against the quay wall at the top-right
- a bucket of shackles and a bar sitting on the crane's outrigger pad at the top-left

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red can buoy - the port-hand colour under IALA A |
| orange | an orange mooring buoy |
| yellow | a yellow special-mark buoy |
| green | a green conical buoy - the starboard-hand colour |
| cyan | not available in this trade-standard palette |
| blue | a blue harbour-authority workboat buoy |
| magenta | not standard in marine livery; would be a custom repaint |

**Mark carriers.**

- a length of coloured mooring line laid in a loop on the slipway around the answer buoy
- a ring of coloured marine chalk drawn on the concrete around the answer buoy's base

**Fit conditions.**

- NOT when a tracked element must be cyan or magenta - marine livery has neither
- EXCELLENT for shape class, since a buoy's whole identity is its silhouette (can, cone, sphere, pillar, spar)
- NOT for metric predicates - the camera is oblique and the buoys are large 3D solids
- NOT when the ground must be dry and uniform; a tidal slipway is half wet by definition

**Answer risks.**

- T22 - the wet band mirrors; a reflected buoy can read as a second object of the same colour
- T29 - buoyage colour semantics answer a colour predicate outright; avoid this setting where colour is the answer
- T20 - a sphere and a cone both read as round in an oblique view; keep the camera high enough that the flat top of the can buoy is visible
- T32 - a 1600 mm buoy sets the scale anchor; every prop must be sized against it

## SELECT-23 - Waste depot bin line-up

`wheelie_bin_depot` · **from the side at eye level** · `odd-one-out`, `region-identification`, `annotation-marking`

**Activity.** A council depot before the round: colour-coded wheeled bins have been pulled out of the store and lined up on the apron for a lid-and-axle check.

**Surface.** A tarmac depot apron, near-black and slightly polished in the wheel lanes with a scatter of pale grit; matte overall, and each bin's wheels sit in a shallow rutted depression. Wear: a fan of pale tyre scrub where vehicles turn, and a drain channel with a grating running across the foreground.

**Surround.** A municipal depot yard - a corrugated store with its door rolled up at the left, a fuel bowser behind a bollard line on the right, a refuse vehicle parked side-on at the back of the frame, and a mesh fence with a hedge beyond.

**Lighting.** Flat mid-morning overcast with a large open sky. Moulded HDPE is matte with a faint waxy sheen, so the soft top light keeps every lid evenly coloured and lets the moulded ribbing read as shallow parallel shadows.

**Object class.** Moulded HDPE wheeled bins 240-1100 litre, 1080-1470 mm tall, with hinged lids in service colours.

**Construction features.**

- a comb-lift bar moulded across the front face under the lid
- hinged lid knuckles that wrap a moulded pin at the back
- vertical stiffening ribs down the body with a stepped taper for nesting
- a moulded axle housing with a rubber-tyred wheel on a pressed steel axle
- a lid seal lip that overhangs the body rim on three sides

**Materials.** Through-dyed HDPE is matte with a slight waxy sheen and no specular anywhere - a very hue-stable class. The tarmac is dark and neutral, so a lid colour separates from it by a wide margin at any exposure.

**Use marks.**

- a lifting-comb scrape polished bright across the front bar of every bin, at the same height
- a split lid corner on the bin that has been dropped, on its hinge side
- grit and dried leaf litter packed into the axle housing of the bin at the line's end

**Context props** (all outside the task envelope).

- a stack of unassembled spare lids against the store wall at the left, outside the line
- a wheeled bin-washing cradle parked at the right edge of the frame, clear of the bins
- a pallet of new axles and wheels at the top-right, beyond the line
- a broom and a shovel leaning by the drain channel at the bottom-left corner

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red bin lid, a standard UK service colour |
| orange | an orange lid for mixed plastics |
| yellow | a yellow clinical-stream lid |
| green | a green garden-waste bin |
| cyan | not a standard service colour; a custom lid would have to be declared |
| blue | a blue paper bin |
| magenta | a magenta lid, used by some authorities for a fourth stream |

**Mark carriers.**

- a strip of coloured hazard tape wrapped around the answer bin's body
- a loop of coloured marking paint sprayed on the tarmac around the answer bin's wheels

**Fit conditions.**

- NOT for shape predicates - the bins differ only in size, not outline
- EXCELLENT for colour multiplicity and odd-one-out, since a bin's identity IS its lid colour
- NOT for metric predicates; the eye-level camera foreshortens the line
- GOOD for a two-zone region predicate using a painted bay line on the apron

**Answer risks.**

- T29 - service colour semantics give away a colour-keyed answer; use plain lids where colour is the predicate
- T20 - at eye level the far bins look smaller; never rank size here
- T24 - two bins of the same lid colour standing side by side merge into one blob; separate them or make each colour unique
- T26 - real bins carry moulded lettering and authority logos; ban them explicitly

## SELECT-24 - Trackside rail clip set-out

`rail_clip_ballast` · **from directly above** · `odd-one-out`, `pattern-continuation`, `annotation-marking`, `shape-selection`

**Activity.** A permanent-way gang prepares a possession: colour-coded rail clips and insulators have been laid out on the ballast shoulder in the order they will be driven.

**Surface.** Granite ballast shoulder - angular grey-blue stone with rust staining along the rail line, heavily micro-shadowed so it reads as a busy dark field with no coherent highlight. Wear: a compacted, paler walking path along the cess where the gang treads, and oil-darkened stone directly under the rail foot.

**Surround.** A rural railway during a possession - the rail and a concrete sleeper crossing the frame at the top, a cess path and a boundary fence on the far side, a cable route trough running parallel, and a hand trolley stood off the track at the right.

**Lighting.** Flat overcast with a large sky. The busy ballast needs a shadowless source or the clips disappear into the stone's own micro-shadowing; the flat light keeps each coated clip a solid patch of colour.

**Object class.** Elastic rail fastening clips and insulators 100-180 mm - e-clips, fast clips, nylon insulators and a shouldered pandrol plate, laid in ordered groups.

**Construction features.**

- a spring-steel bar bent into the clip's toe, heel and central loop, each visible as a distinct section
- a flattened, forged toe that bears on the rail foot
- a moulded nylon insulator with a stepped seat and a keying rib
- a cast shoulder with a driving slot on the plate
- the clip's rolled bar section, round in cross-section and visibly thicker at the loop

**Materials.** Powder-coated spring steel is matte with a slight grain from the coating and carries a strong colour code; the nylon insulators are matte through-dyed; the ballast is dark, neutral and busy. Colour reads because the coated parts are the only smooth things in frame.

**Use marks.**

- coating worn to bright steel on the toe of the clips that have been driven and pulled once
- ballast dust packed into the loop of the clips at the bottom of the pile
- a burred driving slot on the one plate that has been hammered

**Context props** (all outside the task envelope).

- a clip hammer and a driving dolly laid across a sleeper at the top of the frame, outside the layout
- an open crate of spare insulators on the cess path at the left edge
- a coil of measuring tape and a pair of gloves on the cable trough lid at the right edge
- a hand trolley parked on the cess at the top-right, well clear of the clips

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-coated clip, one of the real stiffness codes |
| orange | an orange-coated clip |
| yellow | a yellow insulator |
| green | a green insulator |
| cyan | a cyan-coated clip is possible as a powder coat but is not a real code; declare it if used |
| blue | a blue-coated clip |
| magenta | a magenta insulator from a maintenance colour scheme |

**Mark carriers.**

- a ring of track-marking spray paint on the ballast around the answer clip, which is exactly how a defect is marked
- a loop of coloured cable tie laid around the answer clip

**Fit conditions.**

- NOT when the object must be large - a 180 mm clip is near the bottom of the legible range; frame close
- EXCELLENT for colour multiplicity and pattern continuation along an ordered row
- NOT for exact polygon predicates - a clip is a bent bar, not a plane figure
- NOT when the ground must be smooth; ballast is deliberately busy

**Answer risks.**

- T32 - clips are small; scale the layout so each occupies the abstract object's footprint, and do not shrink them to real-world scale against the rail
- T30 - bare steel clips have no hue; every tracked clip must be coated
- T28 - marking spray fringes; keep the ring fat and dense, and check on the encoded frame
- T29 - the answer clip must not be the only coated one in a pile of bare steel

## SELECT-25 - Car-park bay marking set-out

`parking_bay_asphalt` · **from directly above** · `region-identification`, `odd-one-out`, `annotation-marking`

**Activity.** A lining crew sets out a re-marked car park: wheel stops, bollard bases and cone weights have been dropped in and around two freshly painted bays to hold the layout while the paint cures.

**Surface.** New asphalt, dark and slightly open-textured with visible aggregate, matte with a faint sheen where the roller polished it; two crisp white bay lines and a hatched island are painted onto it in fresh thermoplastic that stands slightly proud. Wear: a tack-coat seam running across the frame and a lighter patch where a previous marking was ground off.

**Surround.** A retail car park at dawn - a kerb and planting bed along the top of the frame, a trolley shelter at the left with its bays empty, a lighting column mid-frame beyond the bays, and a service road with a low wall behind.

**Lighting.** Early flat daylight with no sun. The dark asphalt and the white lines set the contrast, and the soft source keeps the coloured objects evenly lit whether they sit on paint or on tarmac - which stops brightness from encoding region membership.

**Object class.** Car-park furniture 300-1800 mm - moulded rubber wheel stops, cone weights, bollard base rings, a folding barrier foot and stackable delineator posts, laid inside and outside the two painted bays.

**Construction features.**

- a wheel stop with two moulded fixing sockets and a chamfered leading ramp
- a cone weight with a moulded handle recess and a stepped locating boss
- a bollard base ring with a bolt circle and a rubber compression gasket
- a delineator post with a flexible spring collar at its foot
- moulded drainage channels cast across the underside of the wheel stops

**Materials.** Recycled rubber and polyurethane mouldings are wholly matte with a slightly open, granular surface that scatters light and holds a saturated pigment; the thermoplastic lines are bright, slightly glassy and reflect a little; the asphalt is dark and neutral.

**Use marks.**

- tyre rubber transferred onto the leading ramp of the wheel stop nearest the aisle, on that face only
- grit packed into the moulded handle recess of the cone weight that has been dragged
- a paint oversplash line on the asphalt just outside one bay line, from the lining machine

**Context props** (all outside the task envelope).

- a line-marking applicator parked at the top-left, outside the bays, because lining is the activity
- a stack of traffic cones nested against the kerb at the top-right
- a chalk line reel and a tape measure on the kerb at the left edge
- a bucket of bolts and a percussion drill in an open tote at the bottom-right corner

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red rubber wheel stop |
| orange | an orange cone weight |
| yellow | a yellow wheel stop, the common accessible-bay colour |
| green | a green bollard base ring |
| cyan | a cyan electric-vehicle bay marker, which some operators genuinely use |
| blue | a blue delineator post, the accessible-bay convention |
| magenta | a magenta parent-and-child bay marker |

**Mark carriers.**

- a ring of aerosol line-marking paint sprayed on the asphalt around the answer object - the crew's own tool, dense and wide
- a loop of coloured barrier tape weighted onto the ground around the answer object

**Fit conditions.**

- EXCELLENT for region identification: two painted bays are unambiguous enclosures with a physical boundary
- NOT for exact polygon predicates - mouldings have large radii
- GOOD for colour multiplicity and odd-one-out
- NOT when the ground must be pale; new asphalt is nearly black

**Answer risks.**

- T23 - no object may straddle a bay line if region membership is the predicate
- T29 - both bays must hold comparable objects; a bay that is obviously the tidy one leaks the answer
- T28 - white thermoplastic is not a mark hue; the mark must be a saturated aerosol ring clear of every object hue
- T26 - real bays carry painted numerals and symbols; ban all of them

## SELECT-26 - Lashing gear hardstanding

`lashing_gear_hardstanding` · **from directly above** · `odd-one-out`, `pattern-continuation`, `annotation-marking`

**Activity.** A haulage yard's load-securing check: ratchet straps, corner protectors and chain shorteners have been flaked out on the hardstanding and grouped by rating before the trailer is loaded.

**Surface.** A jointed concrete hardstanding, mid-grey with wide sawn joints and a light broom texture; matte, with darker oil ghosts near the parking line and rainwater still lying in the shallowest joints. Wear: a polished arc where trailer legs are cranked down, and a chipped joint arris where a ramp lands.

**Surround.** A distribution yard - a curtainside trailer with its curtain drawn back at the top of the frame, a fuel island and a wash bay to the left, a fence of concrete barriers on the right, and sodium lights on columns beyond.

**Lighting.** Bright overcast with the trailer's curtain acting as a large soft bounce on one side. Webbing is matte and takes colour flatly; the ratchet handles are painted steel with a semi-gloss that catches one clean line each.

**Object class.** Load-securing gear 200-2500 mm - ratchet tensioners, flaked webbing straps, plastic corner protectors, a chain shortener and a pair of anti-slip mats.

**Construction features.**

- a ratchet with a stamped frame, a sprung pawl and a knurled handle grip
- a stitched box-and-cross pattern where the webbing is sewn back on itself
- a forged claw hook with a cast safety latch on a swivel eye
- a moulded corner protector with internal ribs and a chamfered lead-in
- a webbing edge woven with a reinforced selvedge stripe running its length

**Materials.** Polyester webbing is matte and takes a strong solution dye that reads the same at any angle; painted ratchet frames are semi-gloss; the concrete is neutral and mid-toned. The scene's contrast lives in the webbing, which is what a tracked element should be.

**Use marks.**

- frayed selvedge on the strap that has run over a sharp edge, at one point along its length
- paint worn to bright steel on the ratchet handle's knurl, where it is always gripped
- a crushed corner on the protector that took the last load, on its inner face

**Context props** (all outside the task envelope).

- an open gear locker at the top-left, beyond the layout, because the straps came out of it
- a stack of anti-slip mats rolled and banded at the right edge
- a wheel chock set down by the trailer's rear axle at the top of the frame
- a sweeping brush leaning on the barrier fence at the bottom-right corner

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red webbing strap |
| orange | an orange strap and ratchet |
| yellow | a yellow corner protector |
| green | a green strap - the common 2 tonne colour |
| cyan | a cyan strap is available in solution-dyed polyester; declare that it is a custom rating colour |
| blue | a blue strap - the common 4 tonne colour |
| magenta | a magenta strap from a specialist range |

**Mark carriers.**

- a loop of coloured cargo tape stuck around the answer item
- a ring of chalk-based marking spray on the concrete around the answer item

**Fit conditions.**

- NOT for shape predicates - flaked webbing has no stable outline
- GOOD for colour multiplicity, ordered rows and odd-one-out
- NOT when the objects must be rigid with a fixed silhouette; state that straps are flaked flat and do not move
- NOT for families needing a bright or textured ground

**Answer risks.**

- T17 - webbing is compliant and its outline changes; use the ratchets and protectors for any outline-based role
- T26 - real straps carry printed rating labels; ban all of them
- T29 - rating colour conventions can leak a colour answer; use plain-dyed straps where colour is the predicate
- T24 - two straps of the same colour crossing become one blob; keep them separated

## SELECT-27 - Injection-moulding shot samples

`moulding_shot_runner` · **from directly above** · `shape-selection`, `odd-one-out`, `pattern-continuation`, `annotation-marking`

**Activity.** A moulding shop's first-off check: parts from the opening shots of a new tool have been snapped off the runner and laid out in shot order on the anti-fatigue runner beside the machine.

**Surface.** A black nitrile anti-fatigue runner with a moulded diamond tread, wholly matte and light-absorbing, with a bevelled safety edge along the front; the tread reads as a shallow regular relief and returns almost no highlight. Wear: a flattened, polished patch where the operator stands, and a torn corner lifted where a trolley wheel catches it.

**Surround.** An injection-moulding cell - the clamp end of a moulding machine with its guard door closed at the top of the frame, a material hopper and dryer at the left, a conveyor chute and a parts bin at the right, and a rack of mould tools beyond.

**Lighting.** Cool machine-cell lighting from above with a bounce card at the front to lift the parts off the black mat. Moulded thermoplastic is semi-matte with one soft highlight per face, which lets the gate vestige and the parting line read.

**Object class.** Injection-moulded plastic parts 40-120 mm across, 3-8 mm thick - hexagonal spacers, pentagonal caps, triangular brackets, square blanking plates and a circular bezel, still carrying their gate vestiges.

**Construction features.**

- a gate vestige stub at one edge where the part was snapped off the runner
- a mould parting line running around the part's widest section
- ejector-pin witness circles on the back face, three per part in a fixed pattern
- a draft taper on every wall so the part releases, visible as a slight edge slope
- internal ribbing and a boss on the underside of the thicker parts

**Materials.** Through-coloured ABS and polypropylene from masterbatch: semi-matte, dimensionally exact, and saturated to the same value on every face. The black mat returns nothing, so each part is a clean isolated colour patch - close to ideal for the hue gate.

**Use marks.**

- a short flow line fanning from the gate on the part moulded at the coldest setting
- a slight sink mark over the thickest boss on two of the parts, on the back face only
- a scuffed edge on the part that was handled first, at the gate stub

**Context props** (all outside the task envelope).

- a full runner tree with parts still attached, laid at the top-left beyond the layout, because these were snapped from it
- a pair of flush cutters resting on a small dish at the right margin
- a parts bin with the previous shots in it at the bottom-right corner, off the mat
- a sachet of masterbatch pellets with its top folded over at the top-right

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red masterbatch shot |
| orange | an orange shot |
| yellow | a yellow shot |
| green | a green shot |
| cyan | a cyan shot - masterbatch ranges are built to cover the full gamut |
| blue | a blue shot |
| magenta | a magenta shot |

**Mark carriers.**

- a loop of coloured identification tape stuck to the mat around the answer part
- a ring drawn with a coloured paint marker on the mat around the answer part

**Fit conditions.**

- OUTSTANDING for exact polygon and aspect-ratio predicates - a moulded part is as dimensionally exact as any object in this library
- OUTSTANDING for full-gamut colour work, because masterbatch covers every hue with a real reason
- NOT when the ground must be pale; the mat is deliberately black
- NOT for families that need the objects to be large - keep the framing tight

**Answer risks.**

- T16 - the gate vestige is a small protrusion on the outline; place it on a non-critical edge and say so
- T29 - the answer part must not be the only defect-free moulding
- T30 - a black or natural-nylon shot has no hue; every tracked part must be a coloured masterbatch
- T28 - choose the tape hue after listing every masterbatch colour in the sample

## SELECT-28 - Powder-coating line hooks

`powder_coat_hooks` · **from the side at eye level** · `odd-one-out`, `shape-selection`, `annotation-marking`, `pattern-continuation`

**Activity.** A powder-coating shop after the oven: coated parts hang in colour batches on the conveyor rail as they come out to cool and be inspected before unhooking.

**Surface.** An overhead conveyor rail with S-hooks hanging at a fixed pitch; the rail is bare bright steel polished by the trolleys, the hooks are masked and part-coated in a crust of old overspray. Wear: the hooks' contact points are burned back to steel, and the rail carries a dark grease line exactly where each trolley wheel runs.

**Surround.** A coating shop - the oven's insulated door standing open and dark at the left, a spray booth with its filter wall at the right, a floor of sealed grey screed below, and a rack of masked parts waiting beyond.

**Lighting.** Cool workshop fluorescents with a bounce off the pale booth wall. Powder coat has a fine orange-peel texture: the broad source reveals it as a soft even sheen and keeps the colour flat across each face, which is what a colour-multiplicity predicate needs.

**Object class.** Coated steel fabrications 150-500 mm hanging from hooks - perforated brackets, a triangular gusset plate, hexagonal flange rings, a square frame and a circular disc, all freshly coated.

**Construction features.**

- a laser-cut or punched hole pattern through each part with clean cylindrical walls
- a folded flange with a visible bend radius and a relief notch at each corner
- a welded seam with a dressed fillet, still readable under the coating
- a masked hanging hole with the bare steel exposed as a bright ring
- a rolled edge or hemmed lip on the thinner parts

**Materials.** Polyester powder coat is semi-matte with a fine orange-peel and an extremely even hue over a whole panel - the most uniform colour field available in a metal domain. The bare masked areas and the hooks are the only bright metal.

**Use marks.**

- a witness mark where the hook touched, on the inside of the hanging hole only
- a slight coating sag on the lowest edge of the part hung at the batch's end
- old overspray crust built up on the hook shanks, thickest where they are used most

**Context props** (all outside the task envelope).

- a rack of masked, uncoated parts waiting beyond the rail at the left, outside the hanging batch
- a trolley of empty hooks parked under the rail at the right edge
- a powder box with its scoop resting on the lid, on the floor at the bottom-left
- a stack of finished parts interleaved with foam at the bottom-right corner

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-coated bracket |
| orange | an orange-coated gusset |
| yellow | a yellow-coated ring |
| green | a green-coated frame |
| cyan | a turquoise powder - standard in RAL-based powder ranges |
| blue | a blue-coated disc |
| magenta | a magenta powder from a signal-colour range |

**Mark carriers.**

- a loop of coloured heat-resistant tape wrapped around the answer part
- a ring drawn with a coloured paint marker directly on the answer part's face

**Fit conditions.**

- OUTSTANDING for colour work - powder coat gives the flattest, most even large-area hue in this library
- NOT for metric predicates; the eye-level camera foreshortens parts hanging at different distances
- GOOD for shape class among cut-plate outlines, provided the parts hang flat to camera
- NOT for families whose objects must lie on a surface

**Answer risks.**

- T20 - hanging parts swing and sit at different depths; state that every part hangs flat and in one plane
- T21 - a conveyor invites motion; the motion sentence must say the line is stopped and the camera is locked off
- T30 - bare steel has no hue; every tracked part must be coated on the face to camera
- T29 - do not batch the answer part alone on its own hook while the rest hang in pairs

## SELECT-29 - Dye-house skein rail

`dye_house_skeins` · **from the side at eye level** · `odd-one-out`, `pattern-continuation`, `annotation-marking`

**Activity.** A small dye house after a dye day: skeins from each pot hang on the drying rail in the sequence they were dyed, waiting to be graded against the shade card.

**Surface.** A hardwood drying rail slung on cords, its bar worn glass-smooth and darkened by decades of wet yarn; matte with a faint polished sheen along the top of the bar. Wear: two dark cupped hollows where the cords bear, and a band of dye staining along the underside of the bar, different colours in layers.

**Surround.** A dye house - a row of stainless dye pots on a burner run at the left, a stone floor with a drain channel below, a wall of hanging measures and sieves at the right, and steam-bleached limewash on the far wall.

**Lighting.** Soft daylight from a high window plus a warm bounce off the stone floor. Wool is a diffuse volume scatterer, so the side light reveals the twist of every skein and the lighter halo where the fibre catches the light - the detail that makes yarn read as yarn.

**Object class.** Hanked yarn skeins, 350-500 mm long as hung, of distinct constructions - a smooth worsted, a fuzzy woollen single, a plied sock yarn, a slubby handspun and a lustrous mohair blend.

**Construction features.**

- a figure-of-eight tie binding each skein at two points so it cannot tangle
- the visible ply structure - two-ply, three-ply and a single twisted against the others
- a slub where the handspun thickens, repeated at irregular intervals along its length
- a halo of loose fibre standing out from the mohair blend against the smooth worsted
- a cut end whipped and tucked back into the hank

**Materials.** Wool is matte with a faint lustre along the fibre direction; mohair is lustrous and haloed; the dye is in the fibre so colour is even but softened by the fuzz. Depth of shade reads through the hank's thickness, which is why this domain is convincing for colour tasks.

**Use marks.**

- a slightly deeper shade at the top of each skein where it sat lowest in the pot
- dye staining on the rail's underside beneath the two skeins hung last
- a felted, matted patch on the skein that was agitated hardest, on one face

**Context props** (all outside the task envelope).

- a stack of dye pots with their lids leaning at the left edge, beyond the rail, because the dyeing has just finished
- a wooden dolly stick resting across a bucket at the bottom-left
- a swift and a ball winder clamped at the right edge of the frame, off the rail
- a shade card of dyed fibre snippets - no text - pinned to the far wall behind

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a madder- or cochineal-dyed skein |
| orange | a weld-and-madder overdye |
| yellow | a weld or onion-skin yellow |
| green | an indigo-over-weld green |
| cyan | a light indigo dip, which sits genuinely in the cyan band |
| blue | a deep indigo skein |
| magenta | a cochineal magenta |

**Mark carriers.**

- a loop of coloured tying cotton tied around the answer skein
- a coloured felted marker tag threaded through the answer skein's tie

**Fit conditions.**

- NOT for shape predicates - every skein is the same hank
- OUTSTANDING for colour multiplicity and shade ordering, with a real activity behind it
- NOT for metric predicates - a hank's apparent size depends on how it was tied
- NOT when the objects must lie flat or be rigid

**Answer risks.**

- T15 - natural dyes are muted; if a sample needs a strongly saturated hue, say the skeins are acid-dyed rather than plant-dyed
- T25 - a warm bounce from stone shifts every shade; state a neutral grade for colour-identity families
- T17 - hanging yarn swings; state that the rail is still and the camera is locked off
- T29 - do not hang the answer skein apart from the others

## SELECT-30 - Warehouse pallet colour zones

`pallet_zone_floor` · **from directly above** · `region-identification`, `odd-one-out`, `annotation-marking`

**Activity.** A distribution warehouse at shift change: wrapped pallets stand inside two floor-taped staging zones while the outbound loads are checked against the run.

**Surface.** A power-floated concrete warehouse floor, warm grey with sealed joints and a satin polish in the traffic lanes; two staging zones are marked out with bright floor tape whose edges are lifted and dirt-rimmed. Wear: black forklift tyre scuffs arcing through the zones' entrances, and a sealed crack repaired with a darker resin line.

**Surround.** A distribution centre - tall pallet racking running away at the top of the frame, a dock leveller with its door up at the left, a mesh cage of returns at the right, and high bay lighting above.

**Lighting.** High bay fittings directly overhead, cool and even, with the pale racking bouncing fill into the aisles. Almost shadowless, which keeps a pallet inside a zone no brighter than one outside it.

**Object class.** Wrapped pallet loads 800-1200 mm square and 900-1600 mm tall - stretch-wrapped cartons, a banded drum stack, a shrink-hooded stack and a half-height mixed pallet, on plastic and timber pallets.

**Construction features.**

- a plastic pallet's moulded deck lattice with nine feet and forklift aperture bars
- stretch wrap wound in visible overlapping bands with a tucked starting tail
- steel or polyester strapping over corner protectors at two crossings
- a shrink hood welded at the top with a crimped seam along its edge
- a timber pallet's stringer boards with their nail lines and chamfered bottom deck

**Materials.** Stretch wrap is translucent with a soft satin sheen that slightly desaturates whatever is inside it - so any tracked colour must be the pallet or a corner protector, not the goods. Moulded pallets are matte and strongly through-dyed; the floor tape is glossy and bright.

**Use marks.**

- a crushed carton corner at the base of the pallet that has been re-stacked
- a torn wrap tail flapping at one pallet's bottom corner, on the aisle side
- forklift tine gouges on the deck boards of one timber pallet, at tine spacing

**Context props** (all outside the task envelope).

- a hand pallet truck parked against the racking leg at the top-left, outside both zones
- a stack of empty pallets at the right edge, beyond the taped zones
- a wrap dispenser on its wheeled frame at the bottom-left corner
- a mesh cage of damaged returns at the top-right, clear of the staging area

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red moulded plastic pallet |
| orange | an orange corner protector |
| yellow | yellow floor tape and a yellow pallet |
| green | a green moulded pallet |
| cyan | a cyan strapping band, available in polyester |
| blue | a blue moulded pallet - the most common hire-pool colour |
| magenta | a magenta hire-pool pallet |

**Mark carriers.**

- a loop of coloured floor tape laid on the concrete around the answer pallet
- a coloured strapping band run around the answer pallet's body

**Fit conditions.**

- EXCELLENT for a two-region predicate; taped staging zones are a genuine, visible enclosure
- NOT for exact shape predicates - wrapped loads have soft, variable outlines
- NOT for metric predicates at overhead framing with tall loads; use half-height pallets if size is the answer
- NOT when the ground must be dark

**Answer risks.**

- T23 - a pallet must not straddle a tape line if zone membership is the predicate
- T22 - stretch wrap is translucent and reflects the high bays; keep tracked colour on the pallet body
- T26 - real pallets carry printed labels everywhere; ban them
- T29 - both zones must be comparably loaded

## SELECT-31 - Stained-glass cutting easel

`glass_cutting_easel` · **from the side at eye level** · `shape-selection`, `odd-one-out`, `annotation-marking`

**Activity.** A glazier's studio: cut coloured glass pieces are laid up on the whitewashed easel against the cartoon, to be checked for fit before they are foiled.

**Surface.** A whitewashed plywood easel standing near-vertical, its limewash chalky and slightly uneven with old cut marks scored into it; light lands as a flat matte white that acts as a diffuse backing for every piece of glass. Wear: a scatter of fine glass chips ground into the whitewash along the bottom rail, and two nail holes at the top where cartoons are always pinned.

**Surround.** A stained-glass studio - a north-facing window to the left throwing daylight across the easel, a bench of lead came and a soldering iron at the right, a rack of glass sheets stood on edge behind, and a kiln in the far corner.

**Lighting.** North daylight from the left plus the white easel's own bounce. Cathedral glass is transmissive but backed here by white, so each piece reads as a strong even colour with a bright rim at its cut edge - the condition under which a shape predicate is legible.

**Object class.** Hand-cut cathedral and opalescent glass pieces 50-180 mm across and 3 mm thick - triangles, trapezoids, a pentagon, curved-sided leaf shapes and squares.

**Construction features.**

- a scored-and-broken edge showing a fine conchoidal fracture face
- a grozed edge where pliers have nibbled a curve, visible as a row of tiny bites
- the glass's rolled surface texture, distinct on the reeded and hammered pieces
- a copper-foiled edge on the pieces already wrapped, with its burnished crimp
- a seed-and-bubble layer trapped within the thickness of the antique glass

**Materials.** Cathedral glass transmits: against white it is a saturated, even colour field; against a dark object it goes nearly black. The cut edge gathers light and reads as a bright outline, which is a gift for a shape predicate and a hazard for a mark gate.

**Use marks.**

- a slightly chipped point on the piece cut first, at its sharpest corner
- fingerprints in the glass dust on the two pieces handled most
- glass grit accumulated along the easel's bottom rail only

**Context props** (all outside the task envelope).

- a glass cutter and a bottle of cutting oil on the rail at the bottom-left, outside the layup
- grozing pliers hanging on a hook at the right edge of the easel
- a roll of copper foil standing on the bench below the easel at the bottom-right
- an offcut bin of scrap glass on the floor at the left, well outside the frame's working area

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a ruby flashed glass |
| orange | an amber cathedral glass |
| yellow | a straw-yellow cathedral |
| green | a bottle-green cathedral |
| cyan | a turquoise cathedral - a staple stained-glass colour |
| blue | a cobalt cathedral |
| magenta | a fuchsia opalescent |

**Mark carriers.**

- a loop of coloured lead-line tape stuck to the easel around the answer piece
- a ring drawn with a coloured chinagraph pencil on the easel's whitewash

**Fit conditions.**

- EXCELLENT for exact polygon and straight-edge predicates - a scored break is dead straight
- NOT for occlusion families; glass transmits and cannot occlude
- NOT for metric predicates if the easel is not square to camera; state that the easel plane is parallel to the sensor
- NOT when the ground must be dark or textured

**Answer risks.**

- T3 - overlapping transmissive pieces compute their own colour; never let two tracked pieces overlap
- T16 - a grozed edge is nibbled and slightly irregular; use scored straight breaks where side count is the predicate
- T22 - glass throws coloured caustics onto the easel; keep the source broad and frontal
- T28 - the mark must sit on the whitewash, not on the glass, or it is transmitted through and loses contrast

## SELECT-32 - Hardware shop fastener bin front

`fastener_bin_front` · **from the side at eye level** · `pattern-continuation`, `odd-one-out`, `annotation-marking`, `region-identification`

**Activity.** An ironmonger restocks the loose-fastener wall: coloured scoop bins have been pulled forward in their rails and one gap is waiting for the bin that completes the run.

**Surface.** A galvanised bin rail system fixed to a painted brick wall - the rails are dull zinc with a spangled crystalline finish, the brick behind is painted a flat stone colour with the mortar lines showing through. Wear: the rails are rubbed bright along the lip where bins slide in and out, and the paint is chipped at the two rail ends.

**Surround.** A traditional ironmonger's - a run of timber drawers with brass cup handles to the left, a counter with a brass scale beyond, a stepladder folded against the right wall, and shelves of tins receding into shadow.

**Lighting.** Warm shop pendants above with a cool daylight spill from the door at the left. Moulded polypropylene bins are matte and take the colour flatly; the two sources separate the bin fronts from the galvanised rail, which would otherwise flatten out.

**Object class.** Moulded polypropylene scoop bins, 90-240 mm wide fronts, hung in a horizontal run with one gap.

**Construction features.**

- a moulded hanging lip that hooks over the rail, visible as a stepped top edge
- a scooped open front with a rolled grab rim
- internal dividing slots moulded into the side walls for a partition
- a stacking foot moulded into the base so bins nest when stored
- a recessed front panel with a moulded frame around it, where a card would go

**Materials.** Polypropylene is matte with a faint waxy sheen and holds a through-dye at full strength; galvanised steel is dull and slightly sparkly; the painted brick is neutral. The bins carry all the saturation in the frame.

**Use marks.**

- the grab rim polished glossy on the three bins used most, at the exact grip point
- a cracked hanging lip on the bin at the run's end, repaired with a wire
- zinc rubbed bright on the rail under the gap, where a bin has just been lifted out

**Context props** (all outside the task envelope).

- a scoop and a paper bag pad resting on the counter at the bottom-left, outside the rail run
- a bin of mixed fastenings on the floor at the bottom-right, awaiting sorting
- a folded stepladder against the wall at the right edge
- a brass shop scale with its pan on the counter beyond the rails at the left

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red scoop bin |
| orange | an orange bin |
| yellow | a yellow bin |
| green | a green bin |
| cyan | a turquoise bin, a stock colour in storage-bin ranges |
| blue | a blue bin |
| magenta | a magenta bin |

**Mark carriers.**

- a loop of coloured shelf-edge tape run around the answer bin's front
- a coloured elastic band stretched around the answer bin

**Fit conditions.**

- OUTSTANDING for pattern continuation - a bin run with one empty slot is the physical form of a missing-item sequence
- NOT for exact polygon predicates; every bin is the same moulding
- GOOD for colour multiplicity and region membership across two rails
- NOT for metric predicates at eye level - perspective along the rail shrinks the far bins

**Answer risks.**

- T26 - a fastener wall is covered in printed cards and size numbers; ban every one of them and leave the front panels blank
- T20 - perspective along a rail run reorders apparent size; keep the camera square on, or move to overhead
- T29 - the gap must not be the only tidy part of the run
- T28 - the tape hue must clear every bin colour in the sample

## SELECT-33 - Pottery kiln shelf of glaze tiles

`kiln_shelf_glaze_tiles` · **from directly above** · `shape-selection`, `odd-one-out`, `annotation-marking`, `pattern-continuation`

**Activity.** A pottery after an unpacking: glaze test tiles from the firing are set out on the kiln shelf in their batch order to be compared before the next glaze day.

**Surface.** A silicon-carbide kiln shelf, mid-grey and slightly vitrified, wash-coated with a chalky batt wash that has flaked in patches; it is completely matte and dusty, so it returns no highlight and every glazed tile reads at full gloss against it. Wear: a fused glaze drip welded to the shelf near one corner, and a chipped arris where the shelf is levered off its props.

**Surround.** A working pottery - the open door of a top-loading kiln at the top of the frame with its element grooves visible, a wall of glaze buckets with lids on at the left, a wedging slab and a wire further back, and shelves of bisque beyond.

**Lighting.** Cool north daylight from a high window plus a soft bounce off the pale wall. Glaze is glossy: the broad source gives one long soft sheen per tile and lets the glaze pooling read at the lower edge, without blowing a hole through the colour.

**Object class.** Stoneware glaze test tiles, 100 x 40 x 6 mm and larger square and hexagonal test plates, stood flat in rows.

**Construction features.**

- a punched hanging hole near the top edge of each tile
- a thick glaze bead pooled along the tile's lower edge where the glaze ran
- an unglazed foot band along the bottom showing the raw clay body
- visible brush-stroke starts and stops where a second glaze was laid over the first
- a wire-cut back face with its characteristic drag ridges

**Materials.** Fired glaze ranges from high gloss to dry matte within a single batch, and the colour sits under a glassy layer that deepens where it pools - a genuinely rich material response. The raw clay foot is chalk-matte, giving each tile a two-material contrast on its own body.

**Use marks.**

- a chipped corner on the tile that has been handled through several firings
- a kiln-wash speck fused into the glaze on the tile that stood nearest the element
- a thumbprint burnished into the unglazed foot of one tile

**Context props** (all outside the task envelope).

- a hake brush laid across a small glaze bowl at the left margin, outside the tiles
- a pair of kiln props and a stilt stacked at the top-right corner of the shelf
- a bucket of glaze with its lid tipped back on the floor at the bottom-left, off the shelf
- a wire cutting tool hung on a nail on the wall behind the kiln

**Colour carriers.**

| hue | carried by |
|---|---|
| red | an iron-red or a commercial red stain glaze |
| orange | a rutile-orange glaze |
| yellow | a titanium-yellow glaze |
| green | a copper-green glaze |
| cyan | a copper-carbonate turquoise, the classic ceramic cyan |
| blue | a cobalt-blue glaze |
| magenta | difficult at stoneware temperature; use a commercial stain and say so, or avoid |

**Mark carriers.**

- a loop of coloured underglaze pencil or wax-resist line drawn on the shelf around the answer tile
- a coloured silicone tile spacer ring laid around the answer tile

**Fit conditions.**

- NOT when a tracked element must be magenta without a commercial stain
- GOOD for exact edge predicates if the tiles are cut from a rolled slab with a straight-edge and a knife
- NOT for occlusion families
- NOT when glaze gloss would blow the hue; specify satin or matte glazes for tracked tiles

**Answer risks.**

- T16 - a glaze bead thickens one edge; state that the predicate is read from the clay body's outline, not the glaze's
- T26 - test tiles are traditionally pencilled with glaze numbers; ban all writing
- T25 - a warm key shifts a copper glaze towards green; keep the key neutral
- T30 - a dry matte grey-white glaze has no hue; tracked tiles must carry a saturated glaze

## SELECT-34 - Gasket QC surface plate

`gasket_surface_plate` · **from directly above** · `shape-selection`, `odd-one-out`, `annotation-marking`

**Activity.** A seals manufacturer's first-article check: die-cut gaskets from a new tool are laid out on the granite surface plate to be compared with the master before the run is released.

**Surface.** A honed black granite surface plate with mica flecks, near-black with silver pinpoints, almost entirely non-specular with a chalky bloom where dust has settled; its ledges are relieved and its working face is flawless. Wear: a faint dust ring where the master gasket always sits, and one relieved corner chipped and painted over.

**Surround.** A seals workshop - a clicker press with its swinging arm parked at the top of the frame, a rack of cutting dies hanging by their handles at the left, a roll rack of sheet rubber at the right, and an extraction hood above.

**Lighting.** A cool overhead diffuser with a low raking lamp from the left. The rake catches every die-cut edge and the compression witness on each gasket, and the near-black plate throws nothing back, so an outline predicate is as clean as this library gets.

**Object class.** Die-cut elastomer gaskets 60-200 mm across and 2-5 mm thick - annular rings, pentagonal flange gaskets, triangular blanking seals, square frames and an irregular pump cover gasket.

**Construction features.**

- a die-cut edge that is dead perpendicular with a hair-thin cut burr on the exit face
- punched bolt holes in a fixed pitch circle, each with a clean cylindrical wall
- a moulded or skived sealing bead standing proud on one face
- a fabric reinforcement ply visible as a pale line in the cut edge of the thicker gaskets
- a relief slot cut through one web to release trapped fluid

**Materials.** Nitrile, silicone and EPDM sheet are all matte with a soft tooth that scatters light and holds a pigment evenly; silicone comes in the full colour range, nitrile does not. Against black granite the outlines are unambiguous.

**Use marks.**

- a shiny compression witness ring on the one gasket that has been fitted and removed
- a nick in the outer edge of the gasket that was pulled off the die last
- talc dust from the sheet stock caught in the bolt holes of the two lowest gaskets

**Context props** (all outside the task envelope).

- the cutting die for this part resting handle-up on the press bed at the top-left, beyond the layout
- a pair of vernier calipers laid closed at the right margin, on the plate's relieved ledge
- an offcut of sheet rubber with its die impressions, rolled at the bottom-left corner
- a stack of interleaving papers at the top-right, outside the layout

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red silicone gasket, a genuine FDA-grade colour |
| orange | an orange silicone seal |
| yellow | a yellow silicone gasket |
| green | a green fluorosilicone gasket |
| cyan | a blue-green metal-detectable silicone, used in food plant |
| blue | a blue metal-detectable silicone gasket, which is an industry standard |
| magenta | a magenta silicone from a colour-coded seal range |

**Mark carriers.**

- a loop of coloured identification tape laid on the granite around the answer gasket
- a ring drawn with a coloured paint marker on the plate

**Fit conditions.**

- OUTSTANDING for exact geometric predicates - a die-cut gasket is the most dimensionally exact flat object available, and the answer-preservation trap catalogue names gasket blanks specifically for this
- NOT when a tracked element must be black - nitrile's default colour is unusable; specify coloured silicone
- NOT for occlusion or stacking families
- NOT when the ground must be pale

**Answer risks.**

- T16 - the cut burr is on the exit face; lay every gasket the same way up so the outline is identical in kind
- T17 - elastomer is compliant; state that the gaskets lie flat, unstretched and unloaded
- T30 - black nitrile has no hue at all; this is the classic untrackable choice in this domain
- T29 - the answer gasket must not be the only one without a compression witness

## SELECT-35 - Leather clicker-press bed

`leather_clicker_bed` · **from directly above** · `shape-selection`, `odd-one-out`, `pattern-continuation`, `annotation-marking`

**Activity.** A leather goods workshop: die-cut panels for a run of wallets are laid out on the clicker bed in nesting order, dyed sides up, before they are edge-painted.

**Surface.** A polypropylene clicker cutting bed, a translucent milky white slab scored all over with fine crossing cut lines that catch the light as a shallow random relief; matte with a slight waxiness. Wear: a dished, cloudier area in the centre where the die is always struck, and a scarred edge where the bed is levered out and flipped.

**Surround.** A leather workshop - the clicker press head above and behind with its pressure ram, a rack of cutting dies hung on pegs at the left, a roll of vegetable-tanned hide standing on end at the right, and a stitching pony beyond.

**Lighting.** A broad overhead diffuser with a low side light from the left. The rake shows the leather's grain and the bevelled skived edge of each panel; the diffuser keeps the dyed faces evenly coloured across their whole area.

**Object class.** Die-cut leather panels 60-180 mm - rounded rectangles, pentagon card pockets, triangular gussets, a scalloped flap and square wallet backs, in aniline-dyed hides.

**Construction features.**

- a die-cut edge that is perpendicular through the full 1.4 mm thickness
- a skived, feathered bevel along the edges that will be folded
- punched stitch holes in an even pitch along one edge of some panels
- a burnished and edge-painted arris on the panels already finished
- the grain side's natural pore pattern against the fibrous suede flesh side

**Materials.** Aniline-dyed leather is semi-matte with a soft sheen along the grain; the dye penetrates so the cut edge shows the same hue slightly darker; the flesh side is fibrous and paler. Two co-present material responses on one object.

**Use marks.**

- a slightly stretched, glazed corner on the panel that was pulled off the die
- edge paint built up thicker at the start of one burnished edge, where the pen touched down
- a faint die impression left in the bed directly under the layout

**Context props** (all outside the task envelope).

- the cutting die for the flap resting on its edge at the top-left, outside the panels, because it was just used
- an edge-paint pen and a burnishing bone in a shallow dish at the right margin
- a folded hide offcut with its die windows, at the bottom-left corner
- a thread spool rack mounted on the wall behind the press

**Colour carriers.**

| hue | carried by |
|---|---|
| red | an oxblood-to-scarlet aniline hide |
| orange | a tan-orange aniline hide |
| yellow | a mustard aniline hide |
| green | a forest-green hide |
| cyan | a turquoise aniline hide - standard in leathergoods ranges |
| blue | a navy-to-royal blue hide |
| magenta | a fuchsia aniline hide |

**Mark carriers.**

- a loop of coloured waxed thread laid around the answer panel
- a ring drawn with a coloured edge-paint pen on the cutting bed around the answer panel

**Fit conditions.**

- EXCELLENT for exact shape predicates - clicker dies are made to a template and cut identically every strike
- NOT when the cut bed's scored lines would compete with abstract drawn structure
- NOT for occlusion or stacking families unless panels are meant to overlap
- NOT when the objects must be rigid - leather is semi-rigid and will curl at a skive

**Answer risks.**

- T16 - a skived bevel softens an edge; keep skiving off the edges the predicate reads
- T17 - leather curls; state the panels lie flat and are weighted at their corners outside the frame
- T29 - the answer panel must not be the only edge-painted one
- T30 - natural veg-tan is a low-saturation buff; tracked panels must be strongly dyed

## SELECT-36 - Soapmaker's curing shelf

`soap_curing_shelf` · **from directly above** · `shape-selection`, `odd-one-out`, `pattern-continuation`, `annotation-marking`

**Activity.** A cold-process soapmaker's cure room: cut bars stand on the slatted shelf in batch order, four weeks into their cure, being checked before they are stamped and wrapped.

**Surface.** A slatted ash curing shelf lined with unbleached greaseproof paper, the slats showing as regular gaps beneath; the paper is matte with a faint translucency where oil has wicked into it. Wear: oil-darkened ovals exactly where the last batch stood, and a scuffed, fibrous edge where bars are slid off.

**Surround.** A cure room - racks of shelves receding at the left with earlier batches, a small dehumidifier with its grille at the right, a taped window with north light, and a wall of hanging moulds beyond.

**Lighting.** Cool even north daylight with a mild bounce off the white wall. Cured soap has a chalky matte bloom; flat light keeps that bloom from reading as glare and lets the swirl pattern and bevelled edge read.

**Object class.** Cold-process soap bars 85 x 60 x 30 mm and larger slab cuts - rectangles, wedges, hexagonal stamped rounds and triangular ends, in swirled and solid colours.

**Construction features.**

- a wire-cut face with fine parallel drag lines across it
- a bevelled and planed top arris cut with a chamfer tool
- a stamped maker's relief pressed into one face, with no lettering
- a swirl of a second colour cutting through the bar's full depth, visible on both cut faces
- a soda-ash bloom on the top face that was exposed to air in the mould

**Materials.** Cured soap is dense, chalk-matte and slightly translucent at a thin edge; its pigments are through-coloured, so the cut face carries the same hue as the outside. There is no gloss anywhere, which makes it one of the most hue-stable object classes here.

**Use marks.**

- soda ash concentrated on the top face only, never on the cut sides
- an oil stain on the greaseproof paper directly beneath the two oldest bars
- a slightly rounded, powdery arris on the bar that has been handled at each check

**Context props** (all outside the task envelope).

- a wire soap cutter with its frame folded at the top-left, outside the bars, because the batch was just cut
- a stack of silicone loaf moulds at the right margin, beyond the layout
- a bevelling plane resting on a folded cloth at the bottom-left corner
- a roll of greaseproof with its cut edge hanging at the top-right

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a madder-root or red-clay pigmented bar |
| orange | a paprika or annatto bar |
| yellow | a turmeric or yellow-oxide bar |
| green | a spirulina or chromium-oxide green bar |
| cyan | a blue-spirulina or ultramarine-and-green blend, genuinely available in cosmetic pigments |
| blue | an indigo or ultramarine bar |
| magenta | an alkanet or pink-clay bar |

**Mark carriers.**

- a loop of coloured cotton soap-band ribbon laid around the answer bar
- a ring of coloured mica powder trickled onto the paper around the answer bar

**Fit conditions.**

- EXCELLENT for straight-edge and rectangle predicates - a wire cut is dead straight
- GOOD for pattern continuation, because a cure shelf is naturally a row in batch order
- NOT for occlusion or transparency families
- NOT when the ground must be dark; the greaseproof is pale

**Answer risks.**

- T16 - the bevel is the risk here: keep chamfers small and identical on every bar, or a nearest-to-square ranking flips
- T26 - a soap stamp usually carries a maker's name; specify a relief pattern with no letters
- T29 - the answer bar must not be the only ash-free one
- T28 - mica powder spreads; prefer the ribbon loop where the mark gate's spill limit is tight

## SELECT-37 - Apiary hive fronts

`apiary_hive_fronts` · **from a low three-quarter angle** · `odd-one-out`, `shape-selection`, `annotation-marking`, `pattern-continuation`

**Activity.** A beekeeper's spring check of an out-apiary: painted hive boxes and spare roofs have been set out on the grass in the order the colonies will be inspected, each box a different pattern so returning bees find their own.

**Surface.** Rough apiary grass with a mown strip in front of the hive stand, a mixed green with dandelion rosettes and a directional sheen along the mower line; the ground is soft enough that each box foot presses a shallow dark hollow. Wear: a bare compacted patch where the beekeeper stands to work each hive, and a mud lip at the gateway.

**Surround.** A field apiary - a post-and-wire fence with a hawthorn hedge along the top of the frame, a water butt and a hive stand at the left, a wheelbarrow with its handles down at the right, and open pasture beyond.

**Lighting.** Soft sunlight through high cloud from the left with a full sky bounce. Exterior hive paint is a chalky eggshell, so the soft directional light shows the rebated joints and finger-jointed corners without a specular blowout.

**Object class.** Painted timber hive components 460 x 380 mm in plan and 150-300 mm deep - brood boxes, supers, a gabled roof, a mesh floor and a crown board, stood on their sides and ends on the grass.

**Construction features.**

- finger-jointed (box-jointed) corners with the alternating end grain visible
- a routed hand-hold recess along each long side
- a rebated top edge that takes the frame lugs, visible as a stepped ledge
- a mesh varroa floor with its slide-out tray and entrance block
- a gabled roof with a folded metal capping and a ventilated gable end

**Materials.** Exterior eggshell over softwood is chalky and flat with the grain telegraphing through; the metal roof capping is dull galvanised; the grass is diffuse and directional. Paint carries the colour, and it carries it evenly across a large face.

**Use marks.**

- propolis staining around the entrance slot of the box in use, and nowhere else
- paint weathered thin and grey on the south-facing side of the oldest box
- a lichen bloom on the north edge of the roof capping

**Context props** (all outside the task envelope).

- a smoker with its bellows folded, standing on the hive stand at the left, outside the boxes
- a hive tool stuck upright into the turf at the bottom-left corner
- a stack of clean frames in a carrying box at the right edge, beyond the layout
- a water butt with its lid ajar against the fence at the top-right

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted brood box |
| orange | an orange-painted super |
| yellow | a yellow hive front - a traditional apiary colour |
| green | a green hive, though the grass also carries green; keep the paint far more saturated or avoid |
| cyan | a turquoise hive front, common in continental apiaries |
| blue | a blue hive, which bees see well and beekeepers favour |
| magenta | a magenta box, unusual but plausible on a hobby apiary |

**Mark carriers.**

- a loop of coloured hive strap laid around the answer box
- a ring of coloured queen-marking or stock paint dabbed on the grass around the answer box

**Fit conditions.**

- NOT when a tracked element must be green - the grass owns that hue
- NOT for metric predicates; the oblique camera foreshortens the row
- GOOD for colour multiplicity, odd-one-out and ordered rows
- NOT for families needing small objects; a hive box is large and only a few fit the frame

**Answer risks.**

- PROHIBITION 11 - no bees, no beekeeper; the scene must be an empty apiary between inspections
- PROHIBITION 4 - keep every tracked hue at least 25 OpenCV units from the grass green
- T20 - an oblique row reorders apparent size; never rank size here
- T29 - the answer box must not be the only freshly painted one

## SELECT-38 - Archaeological string-grid trench

`dig_string_grid` · **from directly above** · `region-identification`, `odd-one-out`, `annotation-marking`, `shape-selection`

**Activity.** An excavation at the end of a context: finds have been left in situ inside two adjacent string-gridded squares while the plan is drawn and the trench is photographed.

**Surface.** A trowelled excavation surface - fine, evenly scraped soil in two tones where a cut crosses it, matte and slightly damp so it holds a crisp edge and a small hard shadow under every find; taut mason's line divides it into square metres on pegs at the corners. Wear: trowel arcs scraped across the surface in overlapping fans, and a boot-compacted strip along the trench baulk.

**Surround.** An open-air dig - a sondage baulk with its section face at the top of the frame, a spoil heap and a barrow run at the left, a levelling staff propped against a peg at the right, and a gazebo over the finds station beyond.

**Lighting.** Bright overcast, wholly diffuse, deliberately shadowless for recording. The flat light lets the two soil tones separate by colour rather than by shadow, which is exactly what a region predicate needs, and keeps each find evenly lit inside or outside a square.

**Object class.** In-situ finds and markers 40-200 mm - glazed pottery sherds, a bone fragment, corroded metalwork in a tray-free context, coloured plastic find markers and numbered-free ceramic tags.

**Construction features.**

- a sherd's broken edge showing the fabric's core and its glazed surface as separate layers
- a rim sherd's everted profile, distinct from the flat body sherds
- a marker flag's crimped vinyl head folded and swaged onto its wire
- a peg with a nail head and the mason's line hitched under it
- a trowelled cut edge where one context meets the next, a visible change in soil

**Materials.** Damp soil is fully matte and slightly darker than dry; glazed sherds are the only glossy things in frame and hold their colour strongly; vinyl flags are matte and fluorescent, staying saturated even in shade.

**Use marks.**

- damp darkening on the soil where the last trowel pass ran, in a band
- soil packed into the glaze crazing of the largest sherd, on its buried face
- a bent peg at one grid corner where it has been trodden on

**Context props** (all outside the task envelope).

- a trowel and a hand shovel laid on the baulk at the top-left, outside both squares
- a plan frame leaning on the baulk at the right edge
- a find bag box with its lid closed at the bottom-right, off the trench floor
- a levelling staff lying along the trench edge at the bottom-left, outside the grid

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-glazed sherd and a red utility marking flag |
| orange | an orange marking flag |
| yellow | a yellow marking flag |
| green | a green-glazed sherd and a green flag |
| cyan | a turquoise-glazed sherd, a genuine historical glaze colour |
| blue | a blue-glazed sherd and a blue flag |
| magenta | a magenta survey flag - the standard survey-marking colour |

**Mark carriers.**

- a length of coloured mason's line laid on the soil as a closed loop around the answer find
- a ring of coloured sand trickled around the answer find, which is a real recording technique

**Fit conditions.**

- OUTSTANDING for region identification - a string grid is literally a set of labelled enclosures, with a physical boundary a prop cannot fake
- NOT for metric size predicates unless the finds are all at the same level; a sunken find reads smaller
- NOT when the ground must be a single flat colour
- GOOD for shape class among sherd profiles and flag heads

**Answer risks.**

- T23 - nothing may lie across a string line; the line is the region boundary
- T26 - dig recording is full of numbered tags and scales; ban every numeral and letter
- T29 - both squares must hold comparable finds so the named one is not obvious
- T30 - soil-coloured finds are untrackable; tracked elements must be glazed sherds or vinyl flags

## SELECT-39 - Allotment timber-edged beds

`allotment_bed_edging` · **from directly above** · `region-identification`, `odd-one-out`, `annotation-marking`, `pattern-continuation`

**Activity.** An allotment on a planting morning: pots, cloches and cane toppers have been set down across two timber-edged beds while the sowing plan is worked out.

**Surface.** Raked seed-bed tilth inside timber edging planks - dark friable soil, evenly raked with tine lines running one way, matte and slightly damp so each object presses a crisp rim; the edging planks are weathered grey with black staple heads. Wear: a compacted plank path between the beds, and a scalloped edge where the rake always turns.

**Surround.** An allotment site - a runner-bean frame of canes at the top of the frame, a shed with a water butt at the left, a compost bay of pallets at the right, and other plots with netting beyond.

**Lighting.** Bright overcast, wholly diffuse. Terracotta and moulded plastic both read at full saturation with no glare, and the flat light keeps one bed exactly as bright as the other - a requirement for a region predicate.

**Object class.** Allotment kit 90-300 mm - terracotta and moulded pots, a glass bell cloche, moulded cane toppers, plug modules and a seed-labelling stake with a blank face.

**Construction features.**

- a terracotta pot's thrown rim with a rolled lip and a visible throwing ridge inside
- a moulded pot's drainage cross and stacking ribs on its base
- a cane topper's tapered socket and moulded grip ribs
- a bell cloche's rolled glass rim and its knop handle
- the edging board's countersunk fixings into a corner peg

**Materials.** Terracotta is chalk-matte and porous with a salt bloom; moulded polypropylene is matte and through-dyed; the glass cloche is the only transmissive object and must stay untracked. Wet soil is dark and neutral, which separates every hue cleanly.

**Use marks.**

- a white salt bloom on the terracotta pots, heaviest around the rim
- soil splashed up the outside of the two pots nearest the watered end
- moss growing in the angle between the edging plank and the soil, on the shaded side only

**Context props** (all outside the task envelope).

- a watering can with its rose fitted, standing on the plank path at the left, outside both beds
- a hand fork and a dibber stuck into the path edge at the bottom-left
- a bundle of canes leaning on the bean frame at the top-right, beyond the beds
- an opened bag of compost with its top rolled down at the right edge, off the tilth

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red moulded pot and a red cane topper |
| orange | a terracotta pot, whose orange is the material itself |
| yellow | a yellow moulded pot |
| green | a green plug module - though foliage also carries green; keep tracked greens strongly saturated |
| cyan | a turquoise glazed pot |
| blue | a blue moulded pot |
| magenta | a magenta cane topper |

**Mark carriers.**

- a loop of coloured garden twine laid on the soil around the answer pot
- a ring of coloured horticultural grit poured around the answer pot

**Fit conditions.**

- EXCELLENT for a two-region predicate - two timber-edged beds are hard, visible enclosures
- NOT when a tracked element must be green and foliage is in frame
- GOOD for size ranking of pots under the overhead camera
- NOT for precise polygon predicates - thrown and moulded pots are round

**Answer risks.**

- T23 - nothing may sit on an edging plank; that plank is the region boundary
- T22 - the glass cloche transmits and can reveal what is beneath it; keep it out of any occlusion role
- T26 - plant labels are text; every stake must be blank
- T29 - the two beds must be comparably occupied

## SELECT-40 - Greenhouse propagation module

`propagation_module_bed` · **from directly above** · `pattern-continuation`, `region-identification`, `odd-one-out`, `annotation-marking`

**Activity.** A nursery's propagation house: plug modules are being filled cell by cell along a galvanised bed, with one gap left in the run where the next module goes.

**Surface.** A galvanised capillary bed with a sand layer, the zinc showing at the raised edges and the damp sand reading as an even mid-grey; matte with a slightly darker wet fringe where the bed drains. Wear: a scoured pale channel along the bed's centre where modules are slid in and out, and rust staining at two weld points.

**Surround.** A glasshouse - a ridge of glazing bars overhead casting their own thin shadow lines, a misting line on a post at the left, a run of further beds receding at the right, and whitewashed glass at the far end.

**Lighting.** Bright diffuse light through whitened glasshouse glazing, with the glazing bars adding a faint regular shadow. Moulded plastic modules and coloured cell inserts read flatly and evenly, and the damp sand holds its neutral tone.

**Object class.** Moulded plug modules and cell inserts 120-350 mm - 24-cell and 40-cell trays, individual coloured cell blocks, a domed propagator lid and a moulded dibber board.

**Construction features.**

- a vacuum-formed cell grid with tapered cells and a drainage slot at each base
- a stiffening rib rolled around the module's outer rim
- a stacking lug at each corner so modules nest without jamming
- a moulded dibber board with a peg for every cell in the grid
- a propagator dome with moulded vent sliders and a condensation channel

**Materials.** Thermoformed polystyrene is matte and through-dyed; the propagator dome is transmissive and must never carry a tracked colour; damp sand is a neutral, entirely diffuse ground.

**Use marks.**

- algal green staining in the drainage slots of the oldest module, nowhere else
- a cracked corner lug on the module that has been dropped
- compost dust caught along one rim where the tray is always gripped

**Context props** (all outside the task envelope).

- a compost bin with a scoop hooked on its rim at the top-left, beyond the bed, because filling is the activity
- a watering lance hanging from the misting line at the left edge
- a stack of empty modules at the right edge of the bed, outside the run
- a tamper board resting against the bed's end rail at the bottom-right

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red thermoformed module |
| orange | an orange module |
| yellow | a yellow cell insert |
| green | a green module - the trade default, so reserve it for untracked scenery |
| cyan | a turquoise module, available in horticultural plastics |
| blue | a blue module |
| magenta | a magenta cell insert |

**Mark carriers.**

- a loop of coloured horticultural tie tape laid around the answer module
- a ring of coloured vermiculite poured on the sand around the answer module

**Fit conditions.**

- OUTSTANDING for pattern continuation - a run of modules with a single empty slot is exactly a missing-item sequence, with a real reason for the gap
- NOT when the cell grid would compete with an abstract grid; the module IS a grid
- GOOD for a two-region predicate using two beds or two ends of one bed
- NOT for shape predicates - every module is a rectangle

**Answer risks.**

- T23 - the propagator dome must not cover any candidate; it changes both colour and legibility
- PROHIBITION 4 - green is the default horticultural plastic; keep tracked modules well away from it
- T29 - the gap must not be the only clean part of the run
- T26 - plant labels are text; leave every module unlabelled

## SELECT-41 - Botanic-garden leaf survey

`leaf_survey_gravel` · **from directly above** · `shape-selection`, `odd-one-out`, `annotation-marking`

**Activity.** A herbarium survey in a botanic garden: collected leaves have been laid out on the gravel path in species groups to be photographed before pressing.

**Surface.** A self-binding gravel path, warm buff with a fine compacted crust and loose pea gravel at the edges; heavily micro-shadowed so it reads as a busy neutral field, matte throughout. Wear: two wheel ruts from a barrow and a swept fan where the path is brushed at the bed edge.

**Surround.** A botanic garden in autumn - a clipped box edge along the top of the frame, a bed of grasses behind it, a bench at the far left, and the glazed gable of a palm house through the trees.

**Lighting.** Soft overcast with an occasional break, plus a green bounce from the surrounding planting. The flat light lets each leaf's venation and margin read, which is the whole point when the predicate is an outline.

**Object class.** Collected leaves 60-220 mm - maple palmate, oak lobed, ginkgo fan, ash pinnate and a rounded katsura, laid flat and held down at the petiole.

**Construction features.**

- a petiole with its abscission scar where the leaf detached
- a primary midrib with secondary veins branching at a species-specific angle
- a margin that is toothed, entire or lobed depending on the species - the identifying feature
- a ginkgo's dichotomous fan venation with no midrib at all
- a leaf's slightly cupped lamina holding a shallow curve against the gravel

**Materials.** Autumn leaf lamina is semi-matte with a faint waxy cuticle sheen and is slightly translucent when backlit; the colours are genuinely saturated in the red-orange-yellow band. Gravel is busy and neutral, which is the chief risk to a small leaf's silhouette.

**Use marks.**

- an insect gall and a chewed notch on one leaf's margin, on a non-diagnostic edge
- a dried curl at the tip of the leaf collected first
- gravel dust caught in the venation grooves of the two lowest leaves

**Context props** (all outside the task envelope).

- a plant press with its straps loose at the top-left, beyond the layout, because pressing comes next
- a collecting basket with its handle up at the right margin
- a pair of secateurs in a holster laid at the bottom-right corner
- a folded groundsheet at the top-right, outside the leaves

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a maple in full autumn red |
| orange | an orange-turning maple or beech |
| yellow | a ginkgo in full yellow |
| green | a still-green ash or katsura leaf |
| magenta | a purple-magenta smoke-bush leaf |

*Cannot carry naturally:* cyan, blue.

**Mark carriers.**

- a loop of coloured survey twine laid on the gravel around the answer leaf
- a ring of coloured chalk dust trickled on the path around the answer leaf

**Fit conditions.**

- NOT when a tracked element must be cyan or blue - no leaf carries either
- EXCELLENT for shape-class and odd-one-out predicates, since a leaf outline IS its species
- NOT for exact metric predicates - leaves are organically variable
- NOT when the ground must be smooth; gravel is deliberately busy and will eat a small silhouette

**Answer risks.**

- T16 - insect damage changes an outline; keep all chewing on non-diagnostic margins and say so
- T30 - a brown leaf is barely saturated; tracked leaves must be in strong autumn colour or still green
- T32 - a 60 mm leaf disappears against gravel at 960x640; use the larger leaves for tracked roles
- T29 - the answer leaf must not be the only intact one

## SELECT-42 - Tidal rock-ledge float line

`rockledge_float_line` · **from directly above** · `odd-one-out`, `shape-selection`, `annotation-marking`

**Activity.** A pot fisherman's beach-landing: recovered floats, buoys and a coil of line have been laid out on the rock ledge above the tide to dry and be sorted by rig.

**Surface.** A flat wave-cut rock ledge - dark grey-blue siltstone in horizontal beds with shallow water-filled runnels between them; the wet runnels mirror the sky in thin strips while the dry rock stays matte and slightly chalky with salt. Wear: a barnacle band along the ledge's seaward edge and a polished, stepped-on patch where the boat is always beached.

**Surround.** A working cove - a shingle bank at the top of the frame, a winch post and a beached punt at the left, a stack of creels against the cliff at the right, and the sea filling the bottom edge beyond the ledge.

**Lighting.** Flat sea-coast overcast with a strong bounce off the water. Moulded polyethylene floats are matte and hold saturation; the bounce fills the shaded sides so no float reads as two objects.

**Object class.** Pot-fishing floats and buoys 150-450 mm - a moulded pillar float, a spherical trawl float, a foam dahn buoy body, a hard plastic can float and a cork-and-net float.

**Construction features.**

- a moulded rope eye and a through-tube for the pot line
- a mould parting line running around the float's equator
- a rope-worn groove at the eye where the line has cut in
- a foam buoy's skinned surface with its inner core visible at a damaged edge
- a net-wrapped cork float with its knotted mesh and seizing

**Materials.** Rotomoulded polyethylene is matte with a slightly chalky, UV-bleached skin and holds a strong through-colour; the foam bodies are matte; the rock is dark and neutral. Salt bloom is the main desaturating agent, so tracked floats should be recently used.

**Use marks.**

- a salt and weed ring around each float at its own waterline
- a rope-cut groove at the eye of the float that has been in the water longest
- UV chalking on the upper hemisphere of the oldest float, never on its underside

**Context props** (all outside the task envelope).

- a coil of flaked pot line laid at the top-left, well clear of the floats
- a stacked pair of creels against the cliff at the right edge
- a bait bucket with its lid on at the bottom-right corner
- a winch post with a hanging strop at the top of the frame

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red rotomoulded float |
| orange | an orange dahn buoy body - the standard high-visibility colour |
| yellow | a yellow pillar float |
| green | a green trawl float |
| cyan | a turquoise float, available but not a trade standard; declare it if used |
| blue | a blue can float |
| magenta | a magenta float from a boat's own colour code |

**Mark carriers.**

- a loop of coloured pot line laid on the rock around the answer float
- a ring of coloured marine paint on the rock, as used to mark a gear position

**Fit conditions.**

- NOT for metric predicates - a wave-cut ledge is not flat and floats are 3D solids
- GOOD for shape class among float types and for colour multiplicity
- NOT when the ground must be dry and uniform; the runnels hold water by definition
- NOT for families needing eight or more equal candidates

**Answer risks.**

- T22 - the wet runnels mirror; a reflected float can read as a duplicate of the same colour
- T30 - a UV-bleached float desaturates badly; tracked floats must be recently painted or replaced
- T29 - the answer float must not be the only clean one
- T21 - the sea invites motion; state that the camera is locked off and that the water surface stays outside the frame's working area

## SELECT-43 - Back-garden washing line

`washing_line_pegs` · **from the side at eye level** · `pattern-continuation`, `odd-one-out`, `annotation-marking`

**Activity.** A domestic garden on a drying day: a run of coloured pegs is clipped along the line in the order the wash was hung, with one gap where a peg has just been taken off.

**Surface.** A plastic-coated steel washing line, a pale green cord under a slight catenary, with a splice knot at one end and a tensioner at the other; it is semi-gloss so a single specular line runs its length, and each peg breaks that line where it grips. Wear: the coating is worn to the steel core at the two points where the line passes over the prop notch.

**Surround.** A small back garden - a brick wall with a climbing rose at the top of the frame, a shed with a felt roof at the left, a lawn edge and a folded rotary drier at the right, and neighbouring rooflines beyond.

**Lighting.** Bright hazy sun from behind and to the left with open sky filling the front. Moulded pegs are matte and take the through-dye flatly; the backlight rims each peg's spring and shows the line's own highlight passing behind them.

**Object class.** Sprung clothes pegs 70-105 mm - moulded plastic pegs with steel springs, a large-jaw peg and a moulded clip-on peg, clipped in a run along the line.

**Construction features.**

- a torsion spring wound into a moulded seat on each half, its coil clearly visible
- a moulded jaw with ribbed gripping teeth on the inner faces
- a pivot boss and matching hole forming the hinge
- finger pads with moulded grip ridges on the outer tail of each half
- a hanging hook moulded into the tail of the large-jaw peg

**Materials.** Through-dyed polypropylene is matte with a faint waxy sheen and holds colour completely evenly; the springs are bright steel and read as small specular lines; the line itself is the only continuous shiny element.

**Use marks.**

- UV-chalked, faded faces on the pegs that have stayed out all summer, against fresh ones
- a rust stain where one spring has bled onto its own jaw
- a cracked finger pad on the peg that is used most

**Context props** (all outside the task envelope).

- a peg bag hanging from the line's far end at the right edge, outside the run
- a laundry basket standing on the path below at the bottom-left, off the line
- a wooden clothes prop leaning against the shed at the left edge
- a watering can on the wall coping at the top-right corner

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red moulded peg |
| orange | an orange peg |
| yellow | a yellow peg |
| green | a green peg - but the line itself is pale green, so keep tracked greens far more saturated |
| cyan | a turquoise peg, standard in mixed peg packs |
| blue | a blue peg |
| magenta | a magenta peg |

**Mark carriers.**

- a loop of coloured ribbon tied around the answer peg
- a coloured elastic band stretched around the answer peg's jaws

**Fit conditions.**

- OUTSTANDING for pattern continuation - a peg run with a gap is a sequence with a missing element and a natural reason for the gap
- NOT for shape predicates; every peg is the same moulding
- NOT for metric predicates - perspective along the line shrinks the far pegs
- NOT when the objects must be large; frame tight so a 90 mm peg reads at 960x640

**Answer risks.**

- T32 - pegs are small; the framing must make each peg occupy the abstract object's footprint
- T21 - a washing line in a breeze invites motion; state that the line is still and the camera locked off
- T20 - the eye-level run foreshortens; move to a square-on view if any size ranking is involved
- T29 - the gap must not fall at the end of the run where it is trivially visible unless the family needs that

## SELECT-44 - Village-fete bunting rope

`fete_bunting_rope` · **from directly above** · `pattern-continuation`, `shape-selection`, `odd-one-out`, `annotation-marking`

**Activity.** A village green being dressed for a fete: a bunting rope has been laid out along the grass so its flag sequence can be checked before it is hoisted between the poles.

**Surface.** Short-mown village green turf with the rope lying across it, mid-green with mower stripes and a few daisies; the pile takes a directional sheen and the rope presses a shallow line into it. Wear: a worn brown patch where the marquee pegs always go, and a mole hill pushed up near the frame's edge.

**Surround.** A village green - a marquee half-erected at the top of the frame, a trestle of crates at the left, the churchyard wall and a lych-gate at the right, and a cricket pavilion beyond.

**Lighting.** Soft high sun through thin cloud. Cotton bunting is matte and takes a dye evenly; the slight sun gives every flag a soft fold shadow that shows it is cloth and not a printed shape.

**Object class.** Stitched cotton bunting flags 200-300 mm on the hoist - triangular pennants, square flags, swallow-tailed pennants and a scalloped pennant, sewn into a folded cotton tape.

**Construction features.**

- a folded binding tape sewn along the hoist edge, with the flags caught inside the fold
- a double-turned hem along each free edge with the stitch line visible
- a mitred point where the two hem lines meet at the pennant's tip
- a swallow-tail's two hemmed tails with a reinforcing bar tack at the notch
- the tape's loop knots at each end of the run

**Materials.** Cotton is wholly matte with a slight slub texture; the dye is even but softened by the weave; the turf is diffuse. The only failure mode is a flag folding over on itself, which changes its outline.

**Use marks.**

- sun-faded upper faces on the flags that hung outward last year
- a grass stain along the tape where it was dragged out of the box
- a repaired tear with a neat patch on one pennant, away from its point

**Context props** (all outside the task envelope).

- the bunting box with its lid off at the top-left, outside the laid rope, because the run came out of it
- a bundle of guy ropes and pegs at the right edge, clear of the flags
- a stepladder folded on the grass at the bottom-left corner
- a crate of jam jars on the trestle at the top-right, well outside the run

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red cotton pennant |
| orange | an orange pennant |
| yellow | a yellow flag |
| green | a green flag - though the turf also carries green; keep tracked greens strongly saturated |
| cyan | a turquoise cotton flag, a common bunting colour |
| blue | a blue flag |
| magenta | a magenta pennant |

**Mark carriers.**

- a loop of coloured cord laid on the turf around the answer flag
- a coloured fabric tie knotted around the tape either side of the answer flag

**Fit conditions.**

- OUTSTANDING for pattern continuation - a bunting run is a literal repeating sequence with a physical gap where a flag is missing
- NOT when a tracked element must be green
- GOOD for shape class among pennant outlines under the overhead camera
- NOT for metric predicates - sewn cloth varies by several millimetres

**Answer risks.**

- T16 - a folded or rucked flag changes its outline; state that every flag is laid flat and smoothed
- T21 - bunting on grass invites a breeze; say the air is still and the camera is locked off
- PROHIBITION 4 - keep tracked hues 25 units from the turf green
- T29 - the answer flag must not be the only unfaded one

## SELECT-45 - Picket-fence repaint

`picket_fence_repaint` · **from the side at eye level** · `pattern-continuation`, `odd-one-out`, `shape-selection`, `annotation-marking`

**Activity.** A front garden mid-repaint: the fence pickets have been unscrewed and stood along the rail in their original order, most repainted and one gap still to be filled.

**Surface.** A weathered softwood fence rail with the pickets propped along it, the rail's paint flaked back to silvered timber in patches and its screw holes plugged with filler; matte with a chalky old-paint bloom. Wear: two darker rot patches at ground contact and a bright fan of fresh saw dust where a picket was trimmed.

**Surround.** A front garden - a clipped privet hedge along the top of the frame, a tiled path and a gate post at the left, a wheeled bin standing by the gate at the right, and a terrace of houses beyond.

**Lighting.** Soft afternoon sun from the right with a sky fill. Fresh eggshell paint has a slight sheen against the chalky old paint, and the rake shows every picket's shaped head and the routed bevel of its top - the features the shape predicate depends on.

**Object class.** Sawn softwood fence pickets 70-90 mm wide, 800-1200 mm tall and 20 mm thick, with different cut heads - pointed, round-topped, gothic, flat and dog-eared.

**Construction features.**

- a shaped head cut to one of five profiles, the identifying feature of each picket
- a chamfered top arris routed around the head so water runs off
- two counterbored screw holes at rail height with the old plugs still in
- a saw-cut foot with the end grain exposed and paint stopping short of it
- a knot with its resin bleeding through the paint on one picket

**Materials.** Exterior eggshell over softwood is chalky-matte, with the grain telegraphing through and the knot resin reading as a warm stain; the fresh coats are slightly glossier than the weathered ones. Paint carries all the hue and carries it over a large flat face.

**Use marks.**

- paint weathered thinnest at the head of each picket where the rain sits
- a dark ring of moss staining at the foot of the pickets that stood in the border
- a brush drag with a run down one freshly painted picket's left edge

**Context props** (all outside the task envelope).

- an open paint kettle with a brush laid across it on the path at the bottom-left, outside the pickets
- a cordless driver and a tub of screws on the gate post at the left edge
- a sanding block and a folded dust sheet at the bottom-right corner
- a stack of unpainted replacement pickets leaning on the hedge at the top-right

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-painted picket |
| orange | an orange picket |
| yellow | a yellow picket |
| green | a green picket - the hedge also carries green, so keep tracked greens far more saturated |
| cyan | a duck-egg or turquoise picket, an ordinary exterior-paint colour |
| blue | a blue picket |
| magenta | a magenta picket |

**Mark carriers.**

- a loop of coloured masking tape wrapped around the answer picket
- a ring of coloured chalk drawn on the fence rail around the answer picket's base

**Fit conditions.**

- OUTSTANDING for pattern continuation - a repainted run with one gap is a sequence with a missing element
- GOOD for shape class among the five head profiles
- NOT for metric predicates at eye level; perspective along the rail shrinks the far pickets
- NOT when a tracked element must be green

**Answer risks.**

- T16 - a chamfered head rounds a profile; keep the chamfer small where the head shape is the predicate
- T20 - the eye-level run foreshortens; go square-on or overhead for any size ranking
- T29 - the answer picket must not be the only freshly painted one
- T28 - the tape loop must clear every paint colour in that sample

## SELECT-46 - Forest orienteering control cluster

`orienteering_forest_floor` · **from directly above** · `odd-one-out`, `region-identification`, `annotation-marking`

**Activity.** A club sets a forest event: control kites, punch units and marker discs are laid out on the forest floor beside the track while the controls are allocated to the courses.

**Surface.** A needle-carpeted forest floor - a warm brown litter of pine needles and small cones, wholly matte and softly micro-shadowed, with a rooted, slightly domed patch in the middle and a damp darker area at the edge. Wear: a boot-scuffed line where the track runs, exposing the pale mineral soil beneath.

**Surround.** Conifer plantation - straight trunks receding at the top of the frame, a forest ride with a stack of cut timber at the left, a low bramble edge at the right, and dappled light reaching in from a clearing beyond.

**Lighting.** Soft filtered daylight under canopy with dappled patches kept off the layout. Nylon control kites are semi-gloss and slightly translucent; the diffuse under-canopy light keeps them evenly coloured and stops a sun patch from making one control obviously special.

**Object class.** Orienteering control equipment 150-300 mm - three-sided nylon control kites, punch units on their brackets, plastic marker discs and a folding stake base.

**Construction features.**

- a control kite's three stitched square faces sewn into a triangular prism with a stiffened rim
- a hanging cord and toggle at the kite's apex
- a punch unit's moulded shell with a recessed contact well and a mounting slot
- a stake with a moulded foot plate and a ground spike
- a marker disc with a moulded ribbed back and a keyhole hanging slot

**Materials.** Nylon kite cloth is semi-gloss with a visible weave and stays saturated in low light; moulded ABS units are matte; the needle litter is warm, matte and busy. The kites are the only strongly coloured things here.

**Use marks.**

- sap and resin marks on the faces of the kites that hung against a trunk
- a frayed hanging cord on the most-used kite, at the toggle
- needle litter and grit packed into one punch unit's contact well

**Context props** (all outside the task envelope).

- an equipment sack half-emptied at the top-left, beyond the layout, because the kit came out of it
- a bundle of stakes strapped together at the right edge
- a rolled control-description holder, blank, at the bottom-right corner
- a folded hi-vis vest on the timber stack at the top-right

**Colour carriers.**

| hue | carried by |
|---|---|
| red | the red half of a control kite - the sport's own standard colour |
| orange | an orange control disc |
| yellow | a yellow marker disc |
| green | a green punch-unit shell |
| cyan | a cyan marker disc, available but not a sport standard |
| blue | a blue punch-unit shell |
| magenta | a magenta course-marker disc - the standard course-overprint colour |

**Mark carriers.**

- a loop of coloured marking tape laid on the litter around the answer control
- a ring of coloured biodegradable marking spray on the needle floor

**Fit conditions.**

- NOT for metric predicates - the forest floor is uneven and objects sit at different heights
- GOOD for colour multiplicity and odd-one-out
- NOT when the light must be even and controlled; dappled canopy light is the risk here
- NOT when the ground must be a single flat tone

**Answer risks.**

- T25 - canopy light is green-biased and dappled; state a neutral grade and keep dapple off the layout, or a colour-identity family fails
- T29 - the answer control must not be the only one standing upright or the only one in a sun patch
- T30 - a white kite face has no hue; every tracked kite must show its coloured half to camera
- T32 - a 150 mm disc is small on a busy litter floor; frame tight

## SELECT-47 - Quilter's flannel design wall

`quilt_design_wall` · **from the side at eye level** · `pattern-continuation`, `shape-selection`, `odd-one-out`

**Activity.** A quilter's studio: pieced blocks and cut patches are pressed onto the flannel design wall in the layout being tested, with one block position still empty.

**Surface.** A wall-mounted sheet of cotton flannel in warm off-white, stretched over a light frame; the nap grips the fabric patches without pins, and light reads as a completely diffuse, faintly fuzzy field with no highlight at all. Wear: a compressed, shinier band across the middle where patches are pressed on most, and two pin holes at the top corners.

**Surround.** A sewing studio - a thread rack on the left wall with its spools in colour runs, an ironing surface with a padded cover below the wall, a cutting rotary and a ruler hung at the right, and a machine in its extension surface beyond.

**Lighting.** A large north window at the left plus a daylight-balanced lamp on a boom above. Cotton is matte, so the double source flattens the wall evenly and lets the seam allowances and press lines read as fine ridges - the only relief in the scene.

**Object class.** Pieced cotton quilt blocks and cut patches 100-250 mm - half-square triangles, hexagons (English paper pieced), diamonds, squares and a curved drunkard's-path patch.

**Construction features.**

- a pressed seam allowance visible as a ridge and a shadow on the block's face
- a hexagon's basted paper still inside it, its corners tacked at each point
- a bias-cut edge that has been starched and stays straight
- a chain-pieced thread tail left hanging at one patch's corner
- a pieced intersection where four seams meet and are pressed open

**Materials.** Quilting cotton is matte with a fine visible weave and a crisp hand after starching; the dye is even and the seam ridges give each block a shallow relief. The flannel wall returns nothing, so the patches carry all the value contrast.

**Use marks.**

- a pressed-in shine on the seam of the block ironed hottest
- a fray at one bias edge of the patch handled most
- a starch flake caught in the flannel nap under one block

**Context props** (all outside the task envelope).

- a rotary cutter and a folded ruler hanging on the wall at the right edge, outside the layout
- a pincushion with pins on a shelf below the wall at the bottom-left
- a stack of folded fabric bolts against the wall at the bottom-right corner
- a thread rack with its spools in a colour run on the left wall, beyond the design area

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red hand-dyed cotton patch |
| orange | an orange solid cotton |
| yellow | a saffron solid |
| green | a leaf-green solid |
| cyan | a turquoise solid - quilting-cotton ranges cover the full gamut |
| blue | a cobalt solid |
| magenta | a fuchsia solid |

**Mark carriers.**

- a loop of coloured piping cord pressed onto the flannel around the answer block
- a coloured bias binding strip laid as a closed loop around the answer block

**Fit conditions.**

- OUTSTANDING for pattern continuation and symmetry-style layouts - a design wall exists precisely to test a repeating arrangement with a gap in it
- GOOD for exact polygon predicates if the patches are rotary-cut against a ruler
- NOT for metric predicates unless the wall is square to the camera; state that explicitly
- NOT for occlusion families - overlapping patches would be read as piecing, not occlusion

**Answer risks.**

- T16 - a seam allowance and a fray both change an outline; state that patches are rotary-cut, starched and laid edge-to-edge
- T18 - a mirrored block layout needs achiral patches; avoid directional prints entirely
- T20 - an eye-level view of a vertical wall foreshortens the outer blocks; keep the camera centred and square
- T29 - the empty position must not be the only tidy part of the layout

## SELECT-48 - Sailmaker's loft floor

`sailmaker_loft_floor` · **from directly above** · `shape-selection`, `odd-one-out`, `annotation-marking`

**Activity.** A sail loft mid-job: cut sail panels and insignia patches are laid out on the varnished loft floor in the order they will be taped and sewn.

**Surface.** A varnished pine loft floor laid in long planks with flush joints, sanded and sealed to a satin sheen so cloth slides on it; the varnish gives a long soft reflection of the roof lights and the plank joints read as fine parallel lines. Wear: a dulled, scuffed band down the middle where sails are dragged, and hundreds of tiny awl pricks concentrated near the loft's marking-out end.

**Surround.** A sail loft - a long wall of sailcloth rolls on a rack at the left, a heavy walking-foot machine at the right with its table extension, roof lights running the length of the ceiling, and a hanging row of finished sails in bags beyond.

**Lighting.** Long roof lights directly above with a white wall bounce. Dacron is slightly glossy and translucent; the broad overhead source lays an even sheen across each panel and lets the woven scrim and the taped seams read.

**Object class.** Cut sailcloth panels and insignia patches 200-900 mm - triangular head panels, trapezoidal body panels, a circular reinforcement patch, a class insignia shape and a square corner patch.

**Construction features.**

- a hot-knife cut edge sealed and slightly stiffened, visible as a darker line
- double-sided seam tape holding two panels in overlap, with its release paper half peeled
- a stitched corner patch built in layers, each layer's edge stepped inside the last
- a pressed ring and grommet set into a reinforced corner
- the cloth's woven scrim and warp orientation running at a stated angle in each panel

**Materials.** Woven Dacron is semi-gloss and slightly translucent, so the scrim and any underlying layer show through; laminate panels carry a visible fibre grid. Colour lives in dyed insignia cloth and spinnaker nylon, not in the white sailcloth.

**Use marks.**

- varnish scuffed dull directly under the panel that has been slid most
- a pressed crease in one panel where it was folded over the roll
- a tape adhesive shadow on the floor where a previous panel was stuck down

**Context props** (all outside the task envelope).

- a hot knife in its stand with its lead coiled at the top-left, beyond the panels
- a roll of seam tape standing on end at the right margin
- a sail bag half-stuffed at the bottom-right corner, outside the layout
- a spool rack and a bobbin tray on the machine table at the right edge

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red insignia cloth patch |
| orange | an orange spinnaker nylon panel |
| yellow | a yellow spinnaker panel |
| green | a green insignia patch |
| cyan | a turquoise spinnaker nylon - the full gamut exists in spinnaker cloth |
| blue | a royal-blue spinnaker panel |
| magenta | a magenta spinnaker panel |

**Mark carriers.**

- a loop of coloured seam tape stuck to the floor around the answer panel
- a ring drawn with a coloured sailmaker's marker on the varnish

**Fit conditions.**

- EXCELLENT for exact polygon and straight-edge predicates - a hot-knife cut against a batten is dead straight
- NOT when the plank joints would compete with abstract line structure
- NOT for occlusion families; sailcloth is translucent
- NOT when a tracked element must be white or neutral - white Dacron is untrackable

**Answer risks.**

- T30 - white sailcloth has no hue; tracked elements must be dyed insignia or spinnaker cloth
- T22 - the varnish reflects the roof lights; keep the reflection off the panels or it reads as a second bright object
- T26 - class insignia are letters and numbers by definition; use plain geometric patches only
- T16 - a taped overlap adds an apparent edge; keep tape off the edges the predicate reads

## SELECT-49 - Mosaic conservation slab

`mosaic_conservation_slab` · **from directly above** · `shape-selection`, `odd-one-out`, `region-identification`, `annotation-marking`

**Activity.** A conservation studio: tesserae lifted from a damaged floor mosaic are set out on the stone working slab beside the lacuna they came from, to be matched by shape and body before re-setting.

**Surface.** A honed limestone working slab, pale warm grey with fossil flecks, matte with a chalky bloom of stone dust in its low spots; it bounces a cool diffuse fill and shows a crisp small shadow under every tessera. Wear: a dust-free rectangle where a lifted mosaic usually rests, and a chipped, darker corner where the slab is trolleyed.

**Surround.** A conservation lab - a raking-light lamp on an arm at the left, a wall of shallow drawers with their fronts closed behind, a vacuum hose hooked on the wall at the right, and a lifted mosaic on its stretcher standing at the far end.

**Lighting.** A broad overhead diffuser plus a low raking lamp from the left, switched to show relief. The rake picks out each tessera's cut facet and the bedding mortar's tooth, and the diffuser keeps the glass and stone colours flat and readable.

**Object class.** Mosaic tesserae 12-40 mm - smalti glass cubes, cut marble tesserae, gold-leaf tesserae kept out of tracked roles, and larger shaped opus sectile pieces.

**Construction features.**

- a hand-cut conchoidal fracture face on each smalti cube, never perfectly square
- a slightly domed, pitted top face on the smalti where the molten glass set
- old lime mortar still keyed to the bedding face of the lifted pieces
- a sawn and polished face on the marble tesserae against their riven sides
- an opus sectile piece cut to a shaped template with a ground edge

**Materials.** Smalti is opaque, densely saturated and semi-matte with a pitted surface that scatters rather than mirrors - unusually good for holding a hue. Marble is chalk-matte; the lime mortar residue is pale and neutral. Gold-leaf tesserae are a mirror and must stay untracked.

**Use marks.**

- lime mortar clinging only to the bedding faces, never to the display faces
- a soot shadow on the tesserae lifted from the fire-damaged corner, on one edge
- a fresh bright chip on one marble piece where the lifting chisel went in

**Context props** (all outside the task envelope).

- a hammer and hardie set stood at the top-left, beyond the layout, because cutting is the activity
- a small dish of lime putty with a spatula across it at the right margin
- a soft brush and a bulb blower at the bottom-left corner
- a condition drawing rolled and tied at the top-right, outside the working area

**Colour carriers.**

| hue | carried by |
|---|---|
| red | an opaque red smalti - a classic Venetian colour |
| orange | an orange smalti |
| yellow | a yellow smalti and Siena marble |
| green | a verde smalti and serpentine marble |
| cyan | a turquoise smalti, one of the oldest glass colours there is |
| blue | a cobalt smalti |
| magenta | a magenta-purple smalti |

**Mark carriers.**

- a loop of coloured conservation tape laid on the slab around the answer tessera
- a ring of coloured chalk drawn on the slab, easily removed and standard studio practice

**Fit conditions.**

- NOT for exact polygon predicates - hand-cut smalti is deliberately irregular; use the sawn opus sectile pieces where the predicate is a shape
- EXCELLENT for colour multiplicity and for a two-region predicate using the lacuna versus the laid-out set
- NOT when objects must be large; a 40 mm tessera needs tight framing
- NOT when gold-leaf or mirrored materials would have to carry a tracked hue

**Answer risks.**

- T16 - hand-cut edges make any outline predicate ambiguous; the trap catalogue names exactly this failure
- T32 - tesserae are small; frame close so each fills the abstract object's footprint
- T29 - the answer tessera must not be the only cleaned one
- T28 - chalk spreads; keep the ring fat or use the tape loop

## SELECT-50 - Bookbinder's sewing frame

`bookbinder_sewing_frame` · **from a low three-quarter angle** · `pattern-continuation`, `odd-one-out`, `annotation-marking`

**Activity.** A bindery mid-sewing: folded sections and their coloured endpapers are stacked in order beside the sewing frame, with one position in the run still to be sewn.

**Surface.** The bed of a hardwood sewing frame, its beech worn to a honeyed satin by decades of thread and paste; the uprights carry threaded keys and the tapes hang taut across the bed. Wear: two polished troughs where the binder's forearms rest, and glue built up in the key threads on one side.

**Surround.** A hand bindery - a standing press with its platen wound up at the left, a wall of hanging bone folders and knives at the right, a lying press under the window beyond, and shelves of bookcloth rolls behind.

**Lighting.** Soft window light from the left with a warm bounce off the beech. Paper and bookcloth are matte; the raking window light shows the folded section's spine curve and the endpaper's grain direction, which is what makes the stack read as paper.

**Object class.** Folded paper sections and bookcloth-covered boards 150-260 mm - gathered signatures, coloured endpaper folios, buckram-covered boards and a headband spool.

**Construction features.**

- a folded section's spine bolt with its sewing stations pierced through
- a board's turned-in bookcloth corner mitred and pasted down
- a section's deckle edge on its fore-edge, distinct from the guillotined ones
- a linen tape running across the spine that the sewing catches
- a woven headband with its core and two-colour bead

**Materials.** Handmade paper is matte with a visible laid grain; buckram has a fine woven tooth and takes a strong dye; both are wholly non-specular. The beech frame is the only satin surface in the frame.

**Use marks.**

- paste shine on the turned-in corner of the board pasted first
- a thumb-darkened fore-edge on the section handled most
- thread-worn grooves in the frame's tape slots

**Context props** (all outside the task envelope).

- a needle stuck in a wax block on the frame's rail at the right, outside the stack
- a paste pot with a brush standing in it at the bottom-left corner
- a bone folder and an awl laid on a cutting surface beyond the frame at the top-left
- a roll of buckram standing on end against the wall at the top-right

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red buckram board |
| orange | an orange endpaper folio |
| yellow | a saffron endpaper |
| green | a green buckram board |
| cyan | a turquoise bookcloth - bookcloth ranges cover the full gamut |
| blue | a navy-to-royal buckram |
| magenta | a magenta endpaper |

**Mark carriers.**

- a loop of coloured linen thread laid around the answer section
- a coloured ribbon marker laid as a closed loop on the frame bed

**Fit conditions.**

- GOOD for pattern continuation - a gathered run with one missing section is a sequence with a gap
- NOT for exact shape predicates unless the sections are guillotined; a deckle edge is irregular by design
- NOT for metric predicates under the oblique camera
- NOT when the ground must be dark or cool

**Answer risks.**

- T26 - a bindery is full of printed pages and titling; specify blank stock and untitled boards
- T20 - the three-quarter view foreshortens a stack; never rank size here
- T16 - a deckle edge cannot carry an outline predicate
- T29 - the gap must not be the only clean position in the run

## SELECT-51 - Lino-cut press platen

`linocut_press_platen` · **from directly above** · `shape-selection`, `odd-one-out`, `annotation-marking`, `pattern-continuation`

**Activity.** A print studio between pulls: cut lino blocks and their inked proof shapes are laid out on the press platen in the order they will be printed.

**Surface.** A cast-iron press platen, matte black with a machined face and a fine ground grain, its edges relieved and slightly oil-darkened; it returns almost no specular, so every inked shape sits as a saturated patch against near-black. Wear: an ink halo built up around the printing area and two bright polished lines where the tympan hinges bear.

**Surround.** A printmaking studio - the press frame's star wheel and rollers at the top of the frame, a glass inking slab with a brayer at the left, a drying rack with pulled proofs at the right, and a rack of blocks standing behind.

**Lighting.** Cool diffused north light plus a low bounce from the pale studio wall. Oil-based relief ink dries to a soft satin that holds a saturated hue; the raking bounce shows every gouge cut in the lino surface.

**Object class.** Cut lino blocks and inked shapes 60-200 mm - hexagonal, pentagonal, triangular and square blocks mounted and unmounted, with rolled-up ink in different colours.

**Construction features.**

- V-gouge and U-gouge cuts with distinct cross-sections in the lino surface
- a mounted block's plywood base with its nail heads and a chamfered edge
- the lino's hessian backing visible at the cut edge of each block
- a registration jig corner sitting on the platen with two stops
- a rolled ink film showing the brayer's leading edge as a faint ridge

**Materials.** Battleship lino is matte and slightly soft; rolled relief ink is satin and opaque with a strong hue; the hessian backing is fibrous and neutral. Everything is non-specular, which makes this one of the safest settings for a colour gate.

**Use marks.**

- ink built up in the gouge shoulders of the block printed most, not on its untouched face
- a rounded, shiny corner on the block that is always lifted from the same point
- a rag-wipe streak of solvent on the platen outside the layout

**Context props** (all outside the task envelope).

- a brayer resting on the glass inking slab at the top-left, outside the platen layout
- a tin of ink with its lid levered off at the right margin
- a set of gouges rolled in a cloth at the bottom-left corner
- a stack of dampened printing paper under a board at the top-right

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a vermilion relief ink |
| orange | an orange ink |
| yellow | a process-yellow ink |
| green | a green ink |
| cyan | a process-cyan ink - the printing trade's own cyan, with a real reason to exist |
| blue | an ultramarine ink |
| magenta | a process-magenta ink |

**Mark carriers.**

- a loop of coloured ink rolled onto the platen around the answer block
- a ring of coloured registration tape stuck to the platen

**Fit conditions.**

- EXCELLENT for exact polygon predicates - a lino block cut against a straightedge is dead straight and stays that way
- OUTSTANDING for full-gamut colour, because process inks exist precisely to span the gamut
- NOT for occlusion or stacking families
- NOT when the ground must be pale; the platen is near-black

**Answer risks.**

- T26 - prints usually carry an image and an edition note; specify plain geometric blocks with no imagery or writing
- T16 - the hessian backing frays at a cut edge; specify guillotined block edges where the outline is the predicate
- T29 - the answer block must not be the only freshly inked one
- T28 - an ink ring on the platen must clear every block's ink colour in that sample

## SELECT-52 - Haberdashery button drawer

`haberdashery_button_drawer` · **from directly above** · `odd-one-out`, `shape-selection`, `pattern-continuation`, `annotation-marking`

**Activity.** A haberdasher restocks the button drawer: loose buttons have been tipped into the velvet-lined compartments and are being matched into sets for a coat order.

**Surface.** The inside of a shallow shop drawer lined with dark olive velvet over card dividers; the pile is totally light-absorbing and holds a soft impression where each button has been pressed in. Wear: the velvet is rubbed thin and shiny at the front edge where the drawer is gripped, and one divider is bowed from over-filling.

**Surround.** A traditional haberdashery - a wall of narrow drawers with brass cup pulls above and below, a counter edge with a brass yard rule inset beyond, a cone rack of threads at the left, and a bolt of cloth standing at the right.

**Lighting.** A warm shop pendant above and a cool daylight spill from the shop window at the left. Casein and galalith buttons are semi-gloss with depth; two sources give each a small crisp highlight and a second soft one, which shows the rim moulding and the shank.

**Object class.** Buttons 15-45 mm - four-hole flat buttons, shank buttons, toggle buttons, a square-cut gallery button and a rimmed blazer button, in casein, galalith, horn and dyed corozo.

**Construction features.**

- a moulded rim with a stepped gallery around the button's face
- two or four thread holes with countersunk mouths and a sewing channel between them
- a moulded shank on the underside with its own drilled eye
- a laminated pearl or corozo layer visible at the drilled hole
- a mould parting line around the button's circumference

**Materials.** Casein and galalith are semi-gloss with an internal depth and a slight marbling; corozo is matte with an ivory grain; the velvet lining returns nothing at all. The result is a very high local contrast between button and ground.

**Use marks.**

- thread remnants still in the holes of the buttons cut off a garment
- a worn, polished rim on the button carried loose in a pocket
- velvet pile crushed into rings where a previous set of buttons sat

**Context props** (all outside the task envelope).

- a brass button gauge lying at the top-left corner of the drawer, outside the compartments
- a card of matched buttons, blank of any printing, standing at the right margin
- a pair of small shears and a thread snip on the counter beyond the drawer
- a cone of thread on its spindle at the top-right of the frame

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red casein button |
| orange | an orange galalith button |
| yellow | a yellow casein button |
| green | a green dyed-corozo button |
| cyan | a turquoise casein button - the 1930s casein palette genuinely includes it |
| blue | a cobalt galalith button |
| magenta | a magenta dyed-corozo button |

**Mark carriers.**

- a loop of coloured buttonhole twist laid on the velvet around the answer button
- a coloured felt washer ring set around the answer button

**Fit conditions.**

- NOT for families needing large objects - 45 mm is the top of this range, so frame tight
- EXCELLENT for colour multiplicity and odd-one-out, with a compartment grid that also supports a region predicate
- GOOD for shape class among round, square and toggle silhouettes
- NOT when the ground must be pale

**Answer risks.**

- T32 - buttons are small; the framing must scale them to the abstract object's footprint
- T22 - a gloss button can carry a hard highlight through the middle of its hue blob; specify a broad soft key
- T26 - blazer buttons carry crests and branding; specify plain unembossed faces
- T29 - the answer button must not be the only unworn one

## SELECT-53 - Tile-setter's screed floor

`tilesetter_screed_floor` · **from directly above** · `shape-selection`, `pattern-continuation`, `odd-one-out`, `annotation-marking`

**Activity.** A tiler mid-lay: hexagonal and square floor tiles are being set into combed adhesive, with the next tiles dry-laid beside the run and one gap left in the pattern.

**Surface.** A cement screed floor freshly combed with adhesive - the notched trowel has left straight parallel ridges in a mid-grey bed, matte, and the ridges catch a fine directional micro-shadow. Wear: a scraped-flat band where the trowel is cleaned off, and a dry, paler area at the edge of the run where the adhesive has started to skin.

**Surround.** A room being tiled - a skirting-free wall with its plaster patched at the top of the frame, a doorway with a dust sheet hung at the left, a mixing bucket and paddle on a drum at the right, and stacks of tile boxes beyond.

**Lighting.** A site lamp bounced off the pale wall plus daylight from the doorway. The glazed tile faces take a soft even sheen; the raking component reads the comb ridges and shows each tile's arris sitting proud of the bed.

**Object class.** Glazed porcelain floor tiles 100-200 mm across flats - hexagons, squares, a pentagonal edge cut, triangles and a rectangular plank tile, dry-laid and bedded.

**Construction features.**

- a pressed tile's unglazed biscuit edge showing the body colour under the glaze
- a slightly proud arris where the glaze wraps the top edge
- moulded grip ribs on the underside that key into the adhesive
- cross-shaped tile spacers standing between laid tiles at each joint
- a diamond-sawn cut edge on the pentagonal piece, cleanly ground

**Materials.** Glazed porcelain is semi-gloss with fired colour variation tile to tile; the biscuit edge is chalk-matte; the adhesive bed is a neutral mid-grey. The mix of gloss face and matte edge gives each tile a two-material read on its own body.

**Use marks.**

- adhesive squeezed up into two joints where the tiles were bedded hardest
- a chipped glaze arris on the tile cut last, on its sawn edge
- dust footprints on the dry screed outside the combed area only

**Context props** (all outside the task envelope).

- a notched trowel standing in the adhesive bucket at the top-left, beyond the run
- a box of cross spacers tipped open at the right margin, outside the laid area
- a rubber mallet and a spirit level laid at the bottom-left corner
- a tile cutter on its rail against the wall at the top-right

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-glazed hexagon |
| orange | a terracotta-orange glaze |
| yellow | a mustard-glazed tile |
| green | a bottle-green glaze |
| cyan | a teal glaze - a standard hex-tile range colour |
| blue | a cobalt-glazed tile |
| magenta | a magenta glaze from a decorative range |

**Mark carriers.**

- a loop of coloured tiler's line laid on the screed around the answer tile
- a ring of coloured grout pigment powder trickled around the answer tile

**Fit conditions.**

- OUTSTANDING for exact polygon predicates - a pressed tile is die-exact and a hexagon is unmistakably a hexagon from directly above
- OUTSTANDING for pattern continuation - a tiled run with one gap is exactly a missing element in a repeating pattern
- NOT when the comb ridges or joint lines would compete with an abstract grid
- NOT for occlusion or stacking families

**Answer risks.**

- T16 - a proud glaze arris slightly rounds each corner; keep it small where a side count or aspect ratio is the predicate
- T23 - a spacer bridging two tiles is fine, but no prop may sit in the gap if the gap is the answer position
- T29 - the gap must not be the only clean part of the run
- T28 - grout pigment spreads as dust; prefer the line loop where spill is tight

## SELECT-54 - Model-boat pond coping

`model_boat_pond_coping` · **from directly above** · `shape-selection`, `odd-one-out`, `annotation-marking`, `pattern-continuation`

**Activity.** A model yacht club's sailing morning: hulls have been lifted out and laid along the pond coping in class order while rigs are swapped between heats.

**Surface.** A granite pond coping, mid-grey with a flame-textured top and a bull-nosed edge, matte with darker damp patches where hulls have dripped; the joints between coping stones read as fine dark lines. Wear: a worn smooth strip along the water edge where boats are lifted in and out, and a green algal line just below the coping's lip.

**Surround.** A municipal boating pond - still water filling the top of the frame beyond the coping, a railing and plane trees along the far bank, a club hut with its shutter up at the left, and a bench with a kit box at the right.

**Lighting.** Bright overcast with a strong bounce off the pond. Marine gloss enamel is shiny: the wide soft source lays one long highlight down each hull and leaves the topside colour fully readable, while the flat light keeps the wet coping from flaring.

**Object class.** Model yacht and launch hulls 450-900 mm long - a round-bilge yacht, a hard-chine launch, a multihull float, a tug hull and a scow, laid on their cradles.

**Construction features.**

- a laid deck with scribed plank lines and a king plank down the centre
- a coaming and cockpit opening with a moulded lip
- a fin keel and rudder on their separate mountings under the yacht hull
- a hard chine line running the length of the launch, distinct from the round-bilge hull
- a bow fender and a rubbing strake along the tug's sheer

**Materials.** Marine gloss enamel over planked or moulded hulls is high-gloss and mirrors the sky along the topsides; the decks are satin varnished; the granite is dark and matte. The gloss is the main hazard: keep the key broad and the hulls facing up.

**Use marks.**

- a scuffed, paint-thin patch along the bilge where the hull is always lifted
- a waterline stain of algae on the two boats sailed longest, at the same height on both
- a chipped bow enamel on the hull that has taken a mark buoy

**Context props** (all outside the task envelope).

- a cradle stack and a boat bag at the top-left, beyond the hulls, because they came out of them
- a spare rig with its sails furled leaning on the railing at the right edge
- a tool roll open on the bench at the bottom-right corner
- a coil of retrieval line hung on a railing post at the top-right

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red-enamelled topside |
| orange | an orange racing hull |
| yellow | a yellow hull |
| green | a green hull |
| cyan | a turquoise hull - ordinary in marine enamel ranges |
| blue | a royal-blue hull |
| magenta | a magenta racing hull |

**Mark carriers.**

- a loop of coloured sail tie or shock cord laid on the coping around the answer hull
- a ring of coloured chalk drawn on the granite around the answer hull

**Fit conditions.**

- EXCELLENT for shape class - hull forms (round bilge, hard chine, multihull, scow) are visibly distinct silhouettes from above
- NOT for metric predicates involving length unless every hull is at the same distance and the camera is truly overhead
- NOT when high gloss would blow a tracked hue; specify satin topsides for tracked hulls
- NOT for families needing more than about six candidates

**Answer risks.**

- T22 - gloss enamel mirrors the sky and can put a bright hole through the middle of a hue blob; broad soft light only
- T21 - a pond invites motion; state the water is outside the working area and the camera is locked off
- T26 - model yachts carry sail numbers; ban every numeral and class insignia
- T29 - the answer hull must not be the only one on a cradle

## SELECT-55 - Surfboard fin rack

`surf_fin_rack` · **from the side at eye level** · `shape-selection`, `odd-one-out`, `annotation-marking`, `pattern-continuation`

**Activity.** A shaping bay at the end of a run: finished fins are slotted into the wall rack in template order so a set can be matched to a board before glassing.

**Surface.** A wall-mounted fin rack of slotted marine ply, sealed with a satin lacquer and dusted with a fine layer of shaping foam; the slots hold each fin upright with its profile square to camera, and the dust reads as a soft bloom in the slot mouths. Wear: two slots worn oversize and chipped where the most-used templates go in and out.

**Surround.** A shaping bay - a blank on its stands under the shaping lights at the left, a wall of templates hung on nails at the right, a bank of planers and screens on a shelf below, and a dust extraction duct overhead.

**Lighting.** The bay's sidelights, long and low along the wall - the shaper's own raking light. It rims each fin's foil, shows the rake and the trailing edge as separate curves, and keeps the resin tints reading as tints rather than as flat colour.

**Object class.** Surfboard fins 110-240 mm - a single-fin template, a thruster side fin, a keel fin, a quad rear and a swept pivot fin, all in tinted resin or dyed composite.

**Construction features.**

- a foiled cross-section, flat on the inside face and convex on the outside
- a laminated fibreglass edge showing the cloth layers stacked through the base
- a moulded tab base with its two screw pockets for the fin box
- a rake curve and a trailing-edge flex tip that differ template to template
- a ground and polished leading edge with a fine radius

**Materials.** Resin-tinted fibreglass is semi-translucent: the colour deepens through the thickness and glows at the trailing edge under a raking light, which is one of the best material responses in this library. The ply rack is satin, the foam dust is matte.

**Use marks.**

- a scuffed, dulled leading edge on the fin that has been surfed
- resin dust packed into the screw pockets of the fins at the rack's end
- a small stress crazing star at one fin base, on its inside face

**Context props** (all outside the task envelope).

- a fin key and a tub of screws on the shelf below the rack at the bottom-right, outside the fins
- a stack of fin templates hanging on nails at the right edge
- a squeegee and a resin cup resting on the shelf at the bottom-left
- a blank on its stands at the left edge of the frame, well beyond the rack

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red resin-tinted fin |
| orange | an amber-orange tint |
| yellow | a yellow tint |
| green | a green tint |
| cyan | a turquoise tint - a stock surf-resin colour with a real cultural reason |
| blue | a deep blue tint |
| magenta | a magenta tint |

**Mark carriers.**

- a loop of coloured surf tape stuck to the rack around the answer fin
- a ring of coloured wax crayon drawn on the rack face around the answer fin's slot

**Fit conditions.**

- EXCELLENT for shape class and outline predicates - a fin's whole identity is its template curve, and they hang square to camera
- NOT for occlusion families; tinted resin transmits
- NOT for metric predicates unless the rack plane is parallel to the sensor - state it
- NOT when the ground must be dark

**Answer risks.**

- T3 - two overlapping tinted fins compute a third colour; keep every fin in its own slot with clear air between
- T16 - a ground leading edge changes the profile slightly; keep grinding off the curve the predicate reads
- T25 - warm shaping lights shift a tint; state a neutral grade for colour-identity families
- T26 - fins carry brand logos; specify unbranded blanks

## SELECT-56 - Chandler's candle dipping frame

`candle_dip_frame` · **from the side at eye level** · `odd-one-out`, `pattern-continuation`, `annotation-marking`, `shape-selection`

**Activity.** A candle workshop between dips: finished tapers hang in pairs from the dipping frame in batch order, cooling before their final trim.

**Surface.** An iron dipping frame with a row of hanging pins at a fixed pitch, the iron blackened and waxed to a dull semi-matte with old wax built into its angles; the pins hold each pair of tapers in a fixed plane. Wear: wax stalactites hardened under the two pins used most, and bright bare iron where the frame is lifted.

**Surround.** A chandlery - a bank of dipping vats with their lids off at the left, a wax melter with a tap and a stone catch-basin below, a rack of drying frames at the right, and whitewashed brick beyond.

**Lighting.** Warm workshop light from above the vats plus a cool window spill from the right. Wax is translucent and subsurface-scattering; the mixed light lets each taper glow slightly at its edges, which is what makes it read as wax rather than as a painted stick.

**Object class.** Hand-dipped tapers 200-300 mm long, 12-20 mm at the base, hanging in wick-joined pairs, plus a few moulded pillars and a beeswax sheet roll.

**Construction features.**

- a tapered profile thickest at the base, built up dip by dip
- visible dip rings - fine horizontal ridges where each layer set
- a wick bridging the pair at the top, with a hardened wax bead on it
- a trimmed flat base cut with a hot knife, showing the layered cross-section
- a moulded pillar's seam line and its poured, slightly sunken top

**Materials.** Wax is translucent with strong subsurface scattering: the colour deepens in the body and brightens at the edges, and a dyed taper reads as a soft glowing column rather than a flat patch. Beeswax is matte, paraffin slightly glossier.

**Use marks.**

- a drip bead hardened at the base of the two tapers dipped last
- a slightly flattened side on the taper that touched the vat rim
- a bloom of pale wax crystal on the surface of the oldest pair

**Context props** (all outside the task envelope).

- a hot knife and a trimming stone on the catch-basin rim at the bottom-left, outside the hanging tapers
- a coil of wick on a spindle at the right edge
- a ladle hooked on the melter's tap at the top-left, beyond the frame
- a crate of trimmed offcut wax at the bottom-right corner

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red dyed taper |
| orange | an orange taper |
| yellow | a natural beeswax taper, whose yellow is the material itself |
| green | a green dyed taper |
| cyan | a turquoise dyed taper - candle dyes cover the gamut |
| blue | a cobalt dyed taper |
| magenta | a magenta taper |

**Mark carriers.**

- a loop of coloured wick cotton tied around the answer taper
- a coloured wax ribbon wound once around the answer taper

**Fit conditions.**

- GOOD for pattern continuation along a hanging run and for colour multiplicity
- NOT for exact polygon predicates - a dipped taper is a soft tapered column
- NOT for metric predicates at eye level; perspective along the frame shrinks the far pairs
- NOT when the objects must lie flat

**Answer risks.**

- T22 - translucent wax lets background colour through at its edges; keep the backdrop neutral
- T21 - hanging tapers swing; state that the frame is still and the camera locked off
- T25 - a warm melter light shifts every dye; state a neutral grade for colour families
- T30 - an undyed paraffin taper is near-white and untrackable

## SELECT-57 - Staff-room cork wall

`cork_wall_pins` · **from the side at eye level** · `region-identification`, `odd-one-out`, `shape-selection`, `annotation-marking`

**Activity.** A sports-club staff wall: coloured felt shapes and map pins have been pushed into the cork inside two taped-off areas while the week's fixtures are worked out.

**Surface.** A pressed cork wall lining, warm tan and mottled with a fine granular micro-shadow, fully matte; two rectangles of coloured tape are stuck onto it forming two distinct areas. Wear: a dense field of old pin holes concentrated where notices always hang, and a darkened, greasy band at hand height.

**Surround.** A club staff room - a coat rail with hanging jackets at the left, a kettle and mugs on a shelf beyond, a doorway with a glazed panel at the right, and a strip of trophy shelf above the cork.

**Lighting.** A ceiling fitting plus daylight from a side window. Felt is wholly matte and pin heads are glossy domes; the mixed light gives each pin a single bright catchlight so pins and felt read as different materials.

**Object class.** Felt shapes and map pins 20-120 mm - die-cut felt discs, triangles, hexagons and squares, plus glossy-domed map pins pushed into the cork.

**Construction features.**

- a die-cut felt edge with a slightly fuzzed, compressed nap
- a needled wool-felt body whose fibres show at the cut edge
- a map pin's moulded dome with a sprue mark at its crown and a necked shaft
- a shadow ring cast on the cork around each pin head
- the taped area's lapped corners where two tape runs cross

**Materials.** Wool felt is the most diffuse material in this library - no highlight at all - while the pin domes are the only glossy points. Cork is warm, matte and busy but low-contrast, so a saturated felt shape separates from it easily.

**Use marks.**

- a pin hole field densest inside the older taped area
- a curled corner on the felt shape that has been pinned and unpinned most
- tape adhesive residue with dust stuck to it along one taped edge

**Context props** (all outside the task envelope).

- a tin of spare pins with its lid off on the shelf below the cork at the bottom-left
- a roll of coloured tape hooked on a nail at the right edge of the cork
- a folded fixture cloth, blank, hanging from the coat rail at the left edge
- a mug and a kettle on the shelf beyond, well outside the taped areas

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red wool-felt shape |
| orange | an orange felt shape and an orange pin dome |
| yellow | a yellow felt shape |
| green | a green felt shape |
| cyan | a turquoise felt - craft felt ranges cover the full gamut |
| blue | a blue felt shape |
| magenta | a magenta felt shape |

**Mark carriers.**

- a loop of coloured wool yarn pinned around the answer shape
- a run of coloured tape stuck around the answer shape

**Fit conditions.**

- EXCELLENT for a two-region predicate, since the taped areas are unambiguous enclosures on a single plane
- GOOD for shape class among die-cut felt outlines
- NOT for metric predicates unless the cork wall is square to the camera
- NOT when pins would be tracked - a 10 mm dome is far too small for the gates

**Answer risks.**

- T26 - a staff wall is made of notices; ban every sheet of paper, letter and numeral
- T32 - map pins are below the minimum trackable size; only the felt shapes may be tracked
- T23 - nothing may cross a tape boundary if region membership is the predicate
- T29 - the two areas must hold comparable numbers of shapes

## SELECT-58 - Culture-dish pair on a drainer

`petri_dish_pair` · **from directly above** · `region-identification`, `odd-one-out`, `annotation-marking`

**Activity.** A teaching laboratory's practical: two dishes of coloured agar have been set on the drainer with dyed paper discs placed on and around them for a diffusion demonstration.

**Surface.** A stainless drainer grid over a dark sink surround - the grid's ribs are bright brushed steel running one way, the recess below is matte dark grey, and a thin film of water lies in the channel. Wear: two circular water ghosts where dishes always stand, and a dulled patch where the grid is scrubbed.

**Surround.** A school laboratory - a gas tap and a sink splashback behind, a rack of dried glassware at the left, a fume hood with its sash down at the right, and a bench of stools beyond.

**Lighting.** Cool even ceiling fittings plus a bounce card at the front to lift the dishes off the dark recess. Agar is transmissive and the dish walls are glass: the diffuse source stops the rims from flaring into hard specular rings that would compete with the coloured discs.

**Object class.** Glass culture dishes 90-140 mm across with poured coloured agar, and dyed filter-paper discs 10-30 mm laid on and beside them.

**Construction features.**

- a moulded glass dish with a rolled rim and a stepped lid seat
- a poured agar layer with a visible meniscus climbing the dish wall
- a filter-paper disc with a die-cut edge and a visibly fibrous surface
- a cast-in bubble trapped at the agar's edge where it was poured
- a dish base with its moulded centring ring visible through the agar

**Materials.** Coloured agar is transmissive and deepens where it is thicker; the glass rim gathers a bright line; the filter discs are matte and take a dye strongly. The dark recess below the grid makes the agar colour read at full saturation.

**Use marks.**

- a water bead on the underside of one dish, seen through the agar
- a swollen, darker rim on the paper disc that has absorbed most dye
- a dried salt ring on the drainer just outside one dish

**Context props** (all outside the task envelope).

- a pair of forceps resting across a small beaker at the top-left, beyond the dishes
- a rack of dried glassware at the left edge, outside the working area
- a wash bottle standing at the bottom-right corner
- a stack of clean dish lids at the top-right, well clear of the working dishes

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red food-dyed agar and red-dyed filter discs |
| orange | an orange-dyed agar |
| yellow | a yellow-dyed agar |
| green | a green-dyed agar |
| cyan | a copper-sulfate-blue solution disc, a textbook cyan with a physical reason |
| blue | a blue-dyed agar |
| magenta | a magenta-dyed disc |

**Mark carriers.**

- a loop of coloured lab tape stuck to the drainer around the answer disc
- a ring of coloured paper strip laid around the answer disc

**Fit conditions.**

- EXCELLENT for a two-region predicate; the dish rims are physical, circular enclosures with a real reason to be there
- NOT for exact shape predicates - everything here is a disc
- NOT for occlusion families; agar and glass both transmit
- NOT when the ground must be pale or matte; the grid is bright and directional

**Answer risks.**

- T22 - the glass rim and wet steel both reflect; a rim highlight can read as a separate blob of the wrong colour
- T26 - lab dishes are always labelled; ban every mark on the glass
- T29 - both dishes must be equally populated so the named region is not obvious
- PROHIBITION 11 - no growth, no cultures, nothing alive in frame; this is a dye-diffusion demonstration

## SELECT-59 - Laundrette net-bag rail

`laundrette_net_bags` · **from the side at eye level** · `odd-one-out`, `pattern-continuation`, `annotation-marking`

**Activity.** A service-wash laundrette: colour-coded net bags hang along the chrome rail in the order their loads will run, with one hook empty where a bag has gone into a machine.

**Surface.** A chrome hanging rail with S-hooks at a fixed pitch, bright and mirror-finished so it carries a continuous specular line, mounted against a white tiled wall with dark grout. Wear: the chrome is dulled and finely scratched at the two hook positions used most, and one wall tile is cracked behind the rail.

**Surround.** A laundrette - a bank of front-loading machines with their doors open along the left, a folding surface under a window beyond, a run of dryers at the right with one drum lit inside, and a soap dispenser on the far wall.

**Lighting.** Cool overhead tubes plus daylight from the street window at the left. Net mesh is semi-transparent and matte; the two sources let the mesh read as mesh - a woven veil with the bag's contents softened behind it - rather than as a flat coloured patch.

**Object class.** Mesh laundry bags 300-500 mm - drawstring nets, zipped delicates bags and a heavy-duty net sack, each hanging from its own hook.

**Construction features.**

- a bound hem around the bag's mouth with a drawstring channel and a cord lock
- a zip with a moulded puller and a stitched end stop on the delicates bags
- a mesh weave in an open square grid, its scale different bag to bag
- a reinforced webbing hanging loop bar-tacked at the bag's top corner
- a stitched base panel of solid fabric where the mesh takes the load

**Materials.** Polyester mesh is matte and semi-transparent: the hue is carried by the threads, so a bag reads as a softened, slightly desaturated colour field - which means a tracked bag must be full, not empty. The chrome rail is the only mirror.

**Use marks.**

- a pulled thread in the mesh of the bag used most, near its base panel
- a broken cord lock replaced with a knot on one drawstring
- detergent residue whitening the base panel of two bags, not all

**Context props** (all outside the task envelope).

- a stack of folded towels on the folding surface beyond the rail at the left, outside the bags
- a wheeled basket parked under the rail at the bottom-right corner
- a soap dispenser on the far wall at the top-right
- a coin cup and a lint brush on a shelf at the bottom-left, clear of the hanging run

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red mesh bag |
| orange | an orange mesh bag |
| yellow | a yellow mesh bag |
| green | a green mesh bag |
| cyan | a turquoise mesh bag - laundry-bag ranges cover the gamut |
| blue | a blue mesh bag |
| magenta | a magenta mesh bag |

**Mark carriers.**

- a loop of coloured tag tape tied around the answer bag's hanging loop and down its body
- a coloured elastic band stretched around the answer bag

**Fit conditions.**

- GOOD for pattern continuation - a hook run with one empty hook is a sequence with a gap
- NOT for shape predicates; a hanging bag has no stable outline
- NOT for metric predicates at eye level along a rail
- NOT when tracked objects must be fully opaque - mesh transmits and desaturates

**Answer risks.**

- T30 - an empty mesh bag is barely saturated; every tracked bag must be full so the mesh reads as a solid colour
- T22 - the chrome rail mirrors the bags; a reflection can read as a duplicate
- T21 - hanging bags swing; state that the rail is still and the camera is locked off
- T26 - laundrette walls carry price lists and machine numbers; ban all of it

## SELECT-60 - Aquarium-shop gravel shelf

`aquarium_gravel_shelf` · **from directly above** · `odd-one-out`, `shape-selection`, `region-identification`, `annotation-marking`

**Activity.** An aquatics shop restocks the dry goods shelf: sample bowls of coloured gravel and moulded ornaments have been set out in two shallow trays-free rows so a customer can match a tank scheme.

**Surface.** A toughened glass display shelf over a dark plinth, its polished edge catching a bright line and its face reflecting a faint ghost of everything on it; wiped clean, with a fine dust film at the back. Wear: two ring ghosts etched by bowls that always stand there, and a chipped arris at the front-left corner.

**Surround.** An aquatics shop - a bank of lit display tanks along the left with their blue-green glow, a run of shelved dry goods behind, a pump display at the right, and the dark aisle beyond.

**Lighting.** Cool shop fittings above plus the aquarium wall's own coloured glow bounced from the left. The tank glow is the hazard: it tints every neutral surface, so any colour-identity family must specify that the tanks are off and a neutral key is used.

**Object class.** Aquascaping dry goods 40-160 mm - coated gravel samples in shallow bowls, moulded resin ornaments of distinct outlines, ceramic caves, a resin amphora and cut acrylic shapes.

**Construction features.**

- a moulded ornament's cast seam running around its widest section
- a ceramic cave's thrown wall thickness visible at the entry aperture
- hand-painted detail lines sitting in the cast recesses of the ornament
- an unglazed foot ring on the ceramic pieces where the glaze was wiped back
- a bowl's rolled rim holding the gravel sample level with a clean top surface

**Materials.** Coated gravel is matte and intensely saturated by design - aquarium substrate is sold on colour; resin ornaments are semi-gloss; glazed ceramic is glossy. Against the dark plinth every sample reads at full strength.

**Use marks.**

- a dulled, handled patch on the ornament that customers pick up most
- gravel grains spilled behind one bowl only, at the back of the shelf
- a chipped glaze on one cave's aperture lip

**Context props** (all outside the task envelope).

- a scoop hooked on the shelf edge at the bottom-left, outside the samples
- a stack of empty sample bowls at the right margin, beyond the layout
- a pump in its box standing at the top-right corner of the shelf
- a lit display tank at the left edge of the frame, well outside the working area

**Colour carriers.**

| hue | carried by |
|---|---|
| red | a red coated gravel sample |
| orange | an orange gravel sample |
| yellow | a yellow gravel sample |
| green | a green gravel sample |
| cyan | a turquoise gravel - one of the commonest aquarium substrate colours |
| blue | a cobalt gravel sample |
| magenta | a magenta gravel sample |

**Mark carriers.**

- a loop of coloured airline tubing laid on the shelf around the answer item
- a ring of coloured gravel poured around the answer item

**Fit conditions.**

- OUTSTANDING for full-gamut colour work - coated aquarium gravel is sold in every hue and needs no justification
- NOT for metric predicates; a glass shelf reflects and the plinth's depth confuses an overhead read
- NOT when the surrounding tank glow cannot be switched off - it tints everything
- GOOD for a two-row region predicate and for shape class among ornament outlines

**Answer risks.**

- T25 - the aquarium wall's blue-green glow is a coloured light source that shifts every measured hue; specify the tanks off or heavily flagged
- T22 - the glass shelf ghosts every object; a reflection can be counted as a duplicate blob
- PROHIBITION 11 - no fish, no livestock in frame; this is the dry-goods shelf
- T26 - aquarium packaging is covered in text; every box must be turned away or plain

