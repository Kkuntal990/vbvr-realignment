# Setting library - Optics, colour and appearance

60 natural staging concepts for the mechanic classes **colour-mixing, refraction, reflection, illumination-sequence and appearance-transform**. Written 2026-09-17 against `gates-rulebook.md`, `design-character-standard.md`, `real-object-vocabulary.md`, `answer-preservation-traps.md`, `prior-campaign-diagnosis.md`, `family-mechanics-map.md` and the S01-S30 library in `docs/blender-natural-2500-reference-guide.md`. Machine-readable twin: `settings-optics.json`.

These are settings, not variant specs. A family planner picks one, binds it to that family's five samples, and writes the `real`/`scene`/`ground` strings from the `object_class` + `construction_features` + `materials` + `use_marks` fields (which belong in `elements[].real`) and the `activity` + `surface` + `surround` + `lighting` + `props` fields (which belong in `scene` and `ground`). Nothing here reaches a model except through those strings.

## How this library answers the diagnosed defect

- **Scene diversity is enforced on the scene, not the name.** No two settings share an active object class, a working surface, a surround and an activity. The prior campaign's collapse (79% of scenes a table, desk or board; 86% a studio/workshop/desk archetype; zero outdoor) is answered structurally: see the quota table below.
- **Zero uses of the eight capped head nouns as the primary working surface** (table, desk, board, bench, counter, tray, panel, mat), with one deliberate exception noted in the audit.
- **Every setting names a subtype with proportions, >= 4 construction features, a material response, and 2-3 located use marks** - the four axes the prior campaign scored 0-3 out of 201 on.
- **Every setting names its light source, direction and quality**, which the prior campaign did in 1 plan out of 201.
- **No answer is ever realised as a projection, AR overlay or printed decal.** Where light is the task object (the additive colour settings) it is a physical emitter with a physical fixture, which is a different thing from projecting an annotation.

## Coverage audit

| axis | v3 floor (my 20% share of 300) | settings here |
|---|---|---|
| outdoor | >= 8 | **23** |
| kitchen / food / domestic | >= 6 | **12** |
| sports / game / play | >= 4 | **10** |
| street / vehicle / transport | >= 4 | **11** |
| retail / warehouse / industrial | >= 4 | **13** |

| mechanic class | settings |
|---|---|
| `appearance-transform` | 17 |
| `colour-mixing` | 14 |
| `illumination-sequence` | 16 |
| `reflection` | 14 |
| `refraction` | 10 |

| camera | settings |
|---|---|
| from a low three-quarter angle | 21 |
| from directly above | 13 |
| from the side at eye level | 26 |

**Compliance scan** (run at build time over every field of all 60 settings):

- banned / overused terms from the prior-campaign list: **none**
- capped head nouns used as the PRIMARY working surface: **board (OPTICS-39)** - `rounding board` is a carousel fascia's actual trade name and is the one deliberate use, well inside the cap of two across the 300 stagings.
- material-word caps (cap: any single material word <= 30 of 300 stagings): `ceramic` 2, `glass` 17, `plastic` 5, `stainless` 9, `steel` 28, `timber` 14, `wooden` 6

**Saturated-hue coverage** - how many settings can carry each tracked hue naturally:

| red | orange | yellow | green | cyan | blue | magenta |
|---|---|---|---|---|---|---|
| 53 | 41 | 48 | 47 | 22 | 34 | 23 |

---

## Colour-mixing - additive (emitters)

### OPTICS-01 - Cyclorama colour-wash rehearsal

`theatre_cyclorama_colour_wash` - `colour-mixing`

- **Activity:** A lighting rehearsal in an empty studio theatre: two focusable lanterns are walked along the rig until their coloured washes cross on the plaster cove, and the crossover is judged before the cue is recorded.
- **Camera:** from the side at eye level
- **Surface:** A seamless lime-plaster cyclorama cove - a curved, jointless white sweep running from the stage floor into the back wall, finished dead matte so no seam or skirting reads. Light lands as an unbroken diffuse field with a slow vertical falloff and no specular return at all, so the plaster's own colour stays the neutral of the room. Wear: a scuffed grey band along the bottom 200 mm where flight-case corners drag past, and two shallow filled dents at hand height that show only as a texture change under a raking wash.
- **Surround:** A black-painted studio theatre: scaffold-barrel lighting grid overhead, black serge legs hanging at each side, a raised access ramp stage-left, and a black rear wall that eats spill so the cove is the only bright thing in frame.
- **Lighting:** The two task lanterns are the only sources on the cove, plus one dim blue working lamp high at the rear that never reaches the wash area. Their light is soft-edged and rakes slightly downward, so the plaster tooth and the penumbra structure of each pool both read while the plaster outside the pools stays neutral.
- **Active object:** A circular pool of saturated coloured light thrown by a 2 kW fresnel lantern - 200 mm step lens, pool about 1.2 m across at throw - with the lantern itself visible on its barrel at the edge of frame.
- **Construction features:**
  - a soft graded penumbra ring about 40 mm wide where the fresnel step lens rolls the pool edge off
  - a straight hard-cut chord across one side of the pool where a barn-door flap is flagged in
  - a faintly brighter core with a subtle concentric ripple from the stepped lens rings
  - the lantern's own construction at frame edge: cast yoke with a T-handle, a colour-frame runner with the frame seated in it, a safety bond looped through the barrel
- **Materials:** The plaster is a near-perfect lambertian diffuser, so the colour you see is the light and not a pigment - which is the whole point of an additive staging. The lantern body is satin black powder coat with a heat-bloomed ring at the lens front; the colour frame is bare aluminium and reads neutral against the black rig.
- **Use marks:**
  - heat bloom discolouring the powder coat in a ring immediately around the lantern's lens aperture
  - a rubbed bright patch on the yoke T-handle where it is repeatedly loosened
  - grey drag scuffs along the bottom 200 mm of the cove where cases are wheeled past
- **Context props (all outside the task envelope):**
  - a sandbag flopped over a floor-stand base, upstage-left and well outside the wash area
  - a coiled black cable dressed along the foot of the side wall, running away from the cove rather than across it
  - a steel barrel clamp hanging unused on the grid, above and behind the camera line
  - a closed flight case standing on end against the black rear wall, at least 2 m from the nearer pool
- **Colour carriers:**
  - **red** - a deep-red theatrical filter in the lantern's colour-frame runner
  - **orange** - an amber filter of the kind used for a warm sunset cue
  - **yellow** - a straw filter, the stock warm-daylight correction
  - **green** - a moss-green filter used for foliage cues
  - **cyan** - a steel blue-green filter; the cyan half of a cyclorama wash set is a catalogue item, which makes this one of the few settings that can carry cyan honestly
  - **blue** - a primary-blue filter, the commonest cyclorama colour of all
  - **magenta** - a magenta filter from the same numbered range
- **Do not use when:** ADDITIVE colour only, where the overlap must brighten. Never for a subtractive family - crossed beams physically add and will contradict a subtractive answer. Not for families whose objects must be solid bodies tracked through contact: a light pool has no edge to grip. Not for any family carrying other identity hues, because the washes recolour whatever they touch.
- **Answer-preservation risks:**
  - T2 - the pipeline's mixed patch is copied from the abstract, so the brief must forbid re-deriving the crossover colour from the two filters
  - T25 - the washes are themselves coloured light; every other element must sit outside the spill and the blue working lamp must not reach the cove
  - T29 - neither lantern may be larger, closer or better focused than the other, or the scene picks the answer
  - T30 - a wash on plaster is bright but desaturates at its edges; ask for a deeply saturated pool core so the hue gate finds a blob

### OPTICS-02 - Night pool wall-wash lamps

`night_pool_tiled_wall_wash` - `colour-mixing`

- **Activity:** A pool technician commissions two new submerged colour luminaires after a refit, running each through its colours against the white-tiled end wall to check that the beams overlap where the drawing says they should.
- **Camera:** from the side at eye level
- **Surface:** The white glazed-porcelain end wall of a 25 m outdoor pool seen across still water - 150 mm tiles on a 3 mm grey grout lattice, glossy enough below the waterline to hold a soft vertical smear of each lamp, matte white above it. Wear: a chalky scale band exactly on the waterline, a chipped tile arris beside the recessed return inlet, and darkened grout in the corner where the wall meets the deep-end floor.
- **Surround:** An outdoor municipal lido at night: wet terrazzo deck beyond the coping, a run of chrome handrail, lane-rope reels stacked against the far fence, and a dark treeline carrying no other light.
- **Lighting:** Only the two submerged luminaires are lit; the deck floods are off for the test. Their light travels up through water, so each pool on the tile is ringed by a slow-moving caustic net - which is what tells you the medium is water, and also why anything that must be read cleanly belongs above the waterline.
- **Active object:** A circular pool of saturated coloured light on tile, thrown by a 300 mm flush-mounted submerged pool luminaire set into the wall a metre down.
- **Construction features:**
  - a stainless escutcheon ring with six countersunk fixings, visible as a dark ring under water
  - a moulded prismatic lens face that breaks the source into a fine radial fan, so the pool carries faint spokes
  - a clean straight top cut to the pool where the recessed niche lip crops the beam
  - a slack loop of the lamp's own cord dressed into the niche and clipped, visible through the water beside the fixture
- **Materials:** Glazed porcelain returns a bright specular sheet below the waterline and nothing above it; the water surface lays a moving caustic overlay over everything that never settles. The escutcheon is passivated stainless, neutral grey, and stays neutral because it sits outside the pools.
- **Use marks:**
  - a chalky limescale band along the tile exactly at the waterline
  - a chipped arris on the single tile beside the return inlet where a pole has struck it
  - darkened grout in the deep-end floor-to-wall corner where brushing cannot reach
- **Context props (all outside the task envelope):**
  - a coiled lane rope on its reel standing on the deck well behind the camera line
  - a long-handled leaf skimmer leaning on the boundary fence, clear of the water
  - two moulded rescue boards stacked against the plant-room wall, far from the wash area
  - a closed valve wheel on the exposed return pipework at the deck edge
- **Colour carriers:**
  - **red** - the red channel of an RGB pool luminaire, a standard commissioning colour
  - **orange** - the amber preset used for evening ambience
  - **yellow** - the warm-white-plus-amber preset
  - **green** - the green channel, also a standard preset
  - **cyan** - the aqua preset - the single commonest colour a pool light is ever set to, so cyan here has a reason rather than an excuse
  - **blue** - the deep-blue channel, the default pool colour
  - **magenta** - the magenta channel of the same RGB fixture
- **Do not use when:** Additive only, and only where the task reads above the waterline or on the tile face. Never where objects must sit on a horizontal working surface - there is none. Never for a fine geometric predicate: the caustic net moves and will break an edge-precision answer. Never under a top-down camera.
- **Answer-preservation risks:**
  - T2 - additive medium is correct here, but the mixed patch must still be copied, never re-derived
  - T25 - the water tints everything faintly; nothing carrying an identity hue may sit below the waterline
  - T22 - wet tile reflects each pool as a second bright smear that can read as a duplicate object; keep the tracked pools above the waterline
  - T27 - the caustics move continuously, so a settle check can read motion that is not the task's

### OPTICS-03 - Ice-rink follow-spot crossover

`ice_rink_followspot_crossover` - `colour-mixing`

- **Activity:** Before a skating gala, two follow-spot operators set their colour boomerangs and walk their beams into the centre circle so the crossover lands on the paint line - the standard pre-show spot check.
- **Camera:** from a low three-quarter angle
- **Surface:** Freshly resurfaced rink ice: a slightly milky white sheet with the painted centre circle and hash marks frozen a few millimetres under the top layer, so they read soft-edged rather than as crisp paint. Light lands as a broad low-contrast sheet with a faint wet gloss in the newest pass. Wear: skate crosshatch inside the face-off circle only, a duller matte band along the resurfacer's last lap, and a small snow ridge pushed against the boards.
- **Surround:** A cold, dim arena: dasher boards with acrylic screens above them, tiered seating in shadow, an unlit scoreclock hanging over centre ice, and an open resurfacer gate at the far end.
- **Lighting:** House lights are down to a dim blue-grey; the only bright sources are two follow spots from opposite gantry corners, each throwing a hard-edged beam down through the arena's cold air so a faint shaft is visible along its length.
- **Active object:** A circular pool of saturated coloured light on ice, thrown by a 1.2 kW short-throw follow spot with a 150 mm objective, pool about 1.8 m across at ice level.
- **Construction features:**
  - a hard iris-cut pool edge - a follow spot cuts sharply where a fresnel rolls off, and that difference is the whole read of the fixture
  - a faint four-blade shutter chamfer squaring off one corner of the pool
  - a colour boomerang at the fixture: a stack of hinged filter frames with one swung into the gate
  - the fixture's long finned barrel on a yoke with a counterweight and a tilt-lock handle, visible at the top of frame
- **Materials:** Ice is a weak diffuser over a bright sub-surface, so a coloured pool stays saturated but glows slightly into the ice around it - a soft halo no painted disc would have. The fixture is matte black with heat-blued vents; the gantry rail is galvanised and neutral.
- **Use marks:**
  - skate crosshatch confined to the face-off circle where the last practice ended
  - a duller matte lap line where the resurfacer's final pass overlapped
  - a pushed ridge of snow banked against the dasher-board kickplate
- **Context props (all outside the task envelope):**
  - the resurfacer parked in the open gate at the far end, well outside both pools
  - two goal frames tipped on their sides against the boards in the far corner
  - a coiled hose curled by the resurfacer gate, clear of the ice surface
  - a rolled rink-side hoarding, blank side out, leaning on the boards
- **Colour carriers:**
  - **red** - a red frame in the follow spot's boomerang
  - **orange** - an amber frame, the standard warm gala colour
  - **yellow** - a straw frame
  - **green** - a green frame
  - **cyan** - a pale steel-blue frame; boomerang sets carry one by convention
  - **blue** - a congo-blue frame
  - **magenta** - a magenta frame
- **Do not use when:** Additive colour only, and only where a very large pool is acceptable - a follow spot cannot make a small mark. Never where the answer is a fine outline; the ice halo softens every edge. Never for a family needing an object to rest, roll or topple: nothing stands convincingly on ice at this scale.
- **Answer-preservation risks:**
  - T2 - copy the crossover colour, never re-derive it from the two filters
  - T25 - the beams recolour the ice they cross; no identity-coloured object may sit in a beam path
  - T29 - the two spots must be equally hard, equally bright and equally high, or the scene picks a winner before the reasoning does
  - T32 - a 1.8 m pool is right for the room but may dwarf the abstract disc; check the abstract's radius first

### OPTICS-04 - Headlamp aim-bay screen

`headlamp_aim_bay_screen` - `colour-mixing`, `illumination-sequence`

- **Activity:** A vehicle inspection lane's headlamp aim check: two lamps are run onto the matte aim screen at the end of the bay so the beam patterns and their auxiliary lens colours can be compared against the marked target.
- **Camera:** from the side at eye level
- **Surface:** A matt-white aim screen - stretched canvas on a rolling frame, dead flat and deliberately non-reflective so the beam pattern reads with no hot return; the weave shows only under a raking beam as a very fine regular tooth. Wear: a greyed scuff band along the lower edge where the frame is pushed, a taped repair patch low and off-centre, and the faint permanent ghost of an older target cross that never cleaned off.
- **Surround:** A single-lane vehicle inspection bay: painted concrete floor with a yellow safety line, a pit edge with a folding guard rail, a roller shutter half down at the far end, and a wall-mounted air-hose reel.
- **Lighting:** The bay's overhead fluorescents are switched off for the test, which is standard practice and is exactly why lit and unlit read unambiguously here. A little grey daylight leaks under the roller shutter and lands on the floor, never on the screen.
- **Active object:** A projected headlamp beam pattern on the screen: an elliptical pool about 900 mm across with the asymmetric cut-off of a dipped beam, thrown by a 170 mm projector-type headlamp unit.
- **Construction features:**
  - the dipped beam's asymmetric cut-off, flat on one side and stepped up at 15 degrees on the other, which is what makes it read as a headlamp and not a torch
  - a bright hot spot sitting just below and inboard of the cut-off kink
  - the lamp unit in frame: a clear polycarbonate cover over a stepped reflector bowl, a projector lens ring and a separate indicator chamber
  - a moulded lens flute along the cover's lower edge that fans a thin foreground spill onto the floor
- **Materials:** Canvas is a pure matte diffuser and returns the beam colour honestly; the polycarbonate cover has a faint orange-peel texture and a bright specular ring around the projector lens; the vacuum-metallised reflector bowl behind it reads as neutral silver.
- **Use marks:**
  - a greyed scuff band along the screen's lower edge where the frame is pushed into position
  - a taped repair patch low on the canvas, clear of the target area
  - polish worn through the paint on the frame's push handle
- **Context props (all outside the task envelope):**
  - a wheeled aim-checker head parked against the bay wall behind the camera
  - a coiled air hose on its wall reel, high and well clear of the screen
  - a folding pit guard rail standing stowed at the bay edge
  - a wheel chock lying against the skirting, far from the beam
- **Colour carriers:**
  - **red** - a red rear-lamp lens unit substituted into the fixture for a lens comparison
  - **orange** - an amber indicator lens - the most standard coloured automotive lamp there is
  - **yellow** - a selective-yellow fog lamp lens, still mandated in some markets
  - **green** - a green marker lamp from a commercial-vehicle lamp set
  - **blue** - a blue emergency-beacon lens from the same lamp set
- **Do not use when:** Good for additive comparison of two lamp beams and for lit/unlit sequences. NOT usable where cyan or magenta are needed: automotive lamp colours are legislated and neither exists, which is a hard fit failure rather than a styling choice. Never for a subtractive family, and never where a horizontal working surface is required.
- **Answer-preservation risks:**
  - T15 - the automotive palette belongs to a standards body, not a designer; check the abstract hues before choosing this setting at all
  - T25 - the bay is dark by design, which helps, but the two beams still cross-light each other's edges
  - T29 - both lamp units must be the same type and equally clean, or the scene answers a comparison question
  - T26 - real inspection bays are covered in signage; ban every label, plate and painted legend explicitly

### OPTICS-05 - Shunting-lamp fog test

`shunting_lamp_fog_test` - `colour-mixing`, `illumination-sequence`

- **Activity:** In a fogged-in freight yard before a night shift, two handlamps are checked against the limewashed face of a buffer stop to see how far the coloured aspects carry and where two lamps held together overlap.
- **Camera:** from the side at eye level
- **Surface:** The limewashed timber face of a sleeper-built buffer stop - chalky, absolutely matte white over sawn grain, the wash thinner on the high grain so the timber reads through it in stripes. It gives no highlight at all, which is what makes it a good screen. Wear: rust-stained runs below the two lower bolt heads, a splintered corner at the left end where a wagon has kissed it, and a grey scuff arc at knee height.
- **Surround:** A freight yard at night in fog: ballast underfoot, point rodding running away into the murk, a gantry silhouette barely visible, and a distant yard light diffused to nothing.
- **Lighting:** The fog is the medium: each handlamp throws a visible shaft as well as a pool, and the shafts are what sell the scene. Ambient is a very low grey lift from the distant yard light, so lit reads instantly against unlit.
- **Active object:** A coloured circular pool on the buffer-stop face thrown by a railway handlamp - a 240 mm sheet-steel lantern with a 100 mm lens, pool about 500 mm across at working distance.
- **Construction features:**
  - a rotating four-aspect lens turret with a knurled knob, one aspect indexed to the front
  - a folded sheet-steel body with a riveted side seam and a wire bail handle over the top
  - a hinged access door with a spring catch and a visible hinge pin at the side
  - a ventilated crown with punched louvres that throw a small ring of dots onto the fog above the lantern
- **Materials:** Limewash is the most diffuse surface in this library - it returns pure colour and no highlight whatever. The lantern is japanned black sheet steel gone matte with age; the bail is bright where it is carried; the lens is pressed glass with visible mould flow lines.
- **Use marks:**
  - bright bare metal on the wire bail exactly where a hand grips it
  - rust runs on the limewash directly below the two lower bolt heads
  - a splintered timber corner at the end a wagon has touched
- **Context props (all outside the task envelope):**
  - a point-rodding run crossing the ballast in the near foreground, below and outside the pools
  - a pair of galvanised wagon chocks leaning against the stop block's side, off its lit face
  - a cable trough with its concrete lid pushed askew, a few metres back along the track
  - a disused ballast bin standing in the fog well behind
- **Colour carriers:**
  - **red** - the red aspect of the lantern's lens turret - the most standard railway lamp colour there is
  - **yellow** - the yellow caution aspect on the same turret
  - **green** - the green proceed aspect on the same turret
  - **blue** - a blue not-to-be-moved lamp, a real and mandated railway fitting
- **Do not use when:** Additive light mixing and lamp-state sequences in a dark scene. NOT usable where cyan, magenta or orange are needed - railway lens aspects are red, yellow, green and blue, full stop. Never under a top-down camera, and never for a family needing objects resting on a surface.
- **Answer-preservation risks:**
  - T15 - the railway aspect palette is fixed by signalling rules; do not invent a magenta handlamp
  - T25 - fog scatters colour widely, so the two shafts tint each other along their length; keep every other element out of the beams
  - T29 - the answer aspect must not be the only clean lens
  - T30 - fog desaturates with distance; ask for the lamps close to the face so the pools stay deep

### OPTICS-06 - Polytunnel grow-head trial

`polytunnel_growhead_trial` - `colour-mixing`, `illumination-sequence`

- **Activity:** A propagation trial in a winter polytunnel: two spectrum-tuneable grow heads are aimed at a white reflective ground sheet so the footprint overlap can be checked before the modules go under them.
- **Camera:** from directly above
- **Surface:** A white polythene reflective ground sheet stretched over levelled sand - bright, slightly crinkled matte-white plastic holding shallow creases and a faint sand relief underneath, returning almost all light and no highlight. Wear: a soiled brown tread line where a barrow wheel runs, a grommet pulled oval at the pinned corner nearest the door, and a sand-filled tear taped from below near the tunnel leg.
- **Surround:** A winter polytunnel at dusk: hooped steel frame under a taut polythene skin, a galvanised irrigation line along the ridge, empty propagation racks pushed to one side, and dark garden beyond the end door.
- **Lighting:** Daylight has gone and the two grow heads are the only sources. The polythene skin bounces a very slight even lift back down, so the unlit ground sheet stays a readable white rather than black and a lit-versus-unlit read is still unambiguous.
- **Active object:** A circular footprint of saturated coloured light on the ground sheet, thrown by a 600 mm square LED grow head hung on ratchet hangers about 900 mm above it.
- **Construction features:**
  - a finned extruded aluminium heat sink forming the head's whole back, with visible fin channels
  - a grid of individual lens cups over the diode board, stippling the footprint edge into a faint scalloped ring
  - two ratchet hangers on webbing straps with cam catches, holding the head level
  - a cord grip and strain-relief loop where the supply cable leaves the driver box on top of the head
- **Materials:** Reflective polythene is a strong matte diffuser with a slight sheen at grazing angles; the heat sink is mill-finish aluminium and neutral; the clear silicone lens cups each pick up a bright pinpoint when seen off-axis.
- **Use marks:**
  - a soiled brown tread line across the sheet where a barrow wheel crosses
  - an oval-worn grommet at the pinned corner nearest the door
  - dust and leaf fragments collected in the fold where the sheet meets the tunnel leg
- **Context props (all outside the task envelope):**
  - a stack of empty seed modules pushed against the tunnel hoop at the far side, outside both footprints
  - a coiled soaker hose hanging from a hoop, up and clear of the ground
  - a galvanised watering can standing on the sand path beyond the sheet edge
  - a rolled length of spare ground sheet leaning in the corner
- **Colour carriers:**
  - **red** - the deep-red channel of a horticultural head - the single most-used grow wavelength
  - **orange** - the amber channel used for flowering supplementation
  - **yellow** - the warm-white channel run alone
  - **green** - the green channel, present on full-spectrum heads as working light
  - **cyan** - the cyan channel on a multi-channel spectrum-tuneable head
  - **blue** - the royal-blue channel, the other horticultural staple
  - **magenta** - red and blue channels together, the classic magenta cast of a grow lamp
- **Do not use when:** Additive light and lamp-state families under a top-down camera - the one emitter setting here that works from directly above. Not for families where an object must physically rest and be tracked as a body. Not where the answer depends on a crisp boundary: the lens-cup stipple softens the footprint edge.
- **Answer-preservation risks:**
  - T2 - additive only; never stage a subtractive family under two lamps
  - T25 - a magenta grow cast is the strongest colour contamination in this library; nothing hue-identified may sit under the heads
  - T23 - hangers and cable must be dressed away from the footprints, never over them
  - T30 - reflective polythene is bright; ask for deep channel saturation or the pools wash toward white

### OPTICS-07 - Pier festoon lamp check

`pier_festoon_seawall_check` - `colour-mixing`, `illumination-sequence`

- **Activity:** A seafront maintenance crew tests a rebuilt festoon run against the limewashed sea wall at dusk, walking two lamps along the string to see how the colours land and where two overlap.
- **Camera:** from the side at eye level
- **Surface:** A limewashed masonry sea wall - coursed stone under a thick chalky wash, each joint a soft recess rather than a line, with salt bloom low down. Perfectly matte: it takes colour beautifully and gives nothing back. Wear: a green-black algae tide line along the bottom course, a patch of wash flaked off around one iron tie showing the stone beneath, and a rust tear running from a cramp head.
- **Surround:** A promenade at dusk: worn asphalt walkway, a cast-iron railing with a repeating baluster pattern, an open-sided shelter further along, and grey sea and sky beyond the rail.
- **Lighting:** Blue-hour sky gives a soft even ambient clearly cooler than the lamps, so lit lamps read warm and unmistakable against it; the lamps themselves are the only local sources on the wall.
- **Active object:** A coloured pool on the wall thrown by a C9-format lacquered festoon lamp, 60 x 30 mm, hung on a black twin-core festoon lead at 450 mm spacing.
- **Construction features:**
  - a faceted lacquered glass envelope whose facets each throw a slightly different-brightness lobe onto the wall
  - a brass screw base seated into a moulded rubber lampholder with a wire grip
  - a twin-core festoon lead with a moulded strain hook at each holder, sagging into a catenary between them
  - a small drip loop formed in the lead below each holder - the detail that says this is real outdoor wiring
- **Materials:** Limewash is chalk-matte and returns colour with no specular; the lacquered envelope is glossy and catches a hard pinpoint of skylight even unlit; the brass base is dulled and greenish where salt reaches it.
- **Use marks:**
  - salt corrosion greening the brass base of the lamp nearest the sea end
  - a rust tear down the limewash below an iron cramp head
  - algae darkening the bottom course of the wall along the tide line
- **Context props (all outside the task envelope):**
  - a cast-iron railing baluster run crossing the foreground below the wall, outside the lit area
  - a sand-filled fire bucket hooked under the railing further along
  - a coil of spare festoon lead over the shoulder of a closed step ladder leaning at the far end
  - a stone bollard at the promenade edge, well beyond the lamps
- **Colour carriers:**
  - **red** - a red lacquered festoon lamp - full-rainbow strings are the standard product
  - **orange** - an orange lacquered lamp from the same string
  - **yellow** - a yellow lacquered lamp
  - **green** - a green lacquered lamp
  - **cyan** - an aqua lacquered lamp, present in most rainbow festoon sets
  - **blue** - a blue lacquered lamp
  - **magenta** - a pink-magenta lacquered lamp
- **Do not use when:** Additive mixing where the two sources are small and close, and lamp-state sequences along a row - a festoon string literally is a row of lamps. Not for top-down cameras. Not where a large light pool is needed: a festoon lamp's pool is small and soft.
- **Answer-preservation risks:**
  - T2 - copy the overlap colour; do not let the lacquer colours be re-multiplied
  - T25 - blue hour is cool and the lamps are warm; specify a neutral ambient rather than a sunset or every hue shifts
  - T24 - a festoon string carries many lamps of many colours; the brief must name which two are lit and forbid any other lamp of a tracked hue being lit
  - T28 - if the family also needs an answer mark, no festoon lamp may share the mark hue

---

## Colour-mixing - subtractive (opaque pigment)

### OPTICS-08 - Screen-print ink slab spot match

`screenprint_ink_slab_spot_match` - `colour-mixing`

- **Activity:** A printer is matching a spot colour on the ink slab: two base inks are laid out either side of a taped-off mixing rectangle, and a knifed-out drawdown is worked into the rectangle until it reads against the target. Extends S26 with real ink-room construction rather than a generic proofing surface.
- **Camera:** from directly above
- **Surface:** A honed black granite ink slab, roughly 900 x 600 mm and 30 mm thick, set into a low steel stand. Honed, not polished: it drinks light, shows almost no specular, and gives a chalky bloom where dried ink dust has settled - the highest-contrast neutral ground in this whole library. Wear: a shallow hollow worn at the centre where the knife works, a ghost rectangle of cleaner stone where the tape has protected it, and a chipped arris at the near left corner.
- **Surround:** A screen-print ink room: a rack of unlabelled mixing pots on a wall shelf, a washout booth's stainless splashback beyond, a drying rack of blank proof sheets standing against the far wall, and a concrete floor with dried ink spots.
- **Lighting:** A north-facing window high on the left wall gives soft, neutral, directional daylight - the colour-matching standard - with no warm bounce. It rakes just enough to show the knife ridges standing proud of the slab and to separate a matte ink from the honed stone.
- **Active object:** A knifed-out patch of opaque process ink, roughly 180 mm across and a millimetre proud, worked with a 100 mm flexible palette knife.
- **Construction features:**
  - a knife ridge standing proud around the patch where the blade lifted, with the tool's arc still legible in it
  - a feathered drawdown tail at one edge where the ink was pulled thin to judge the colour
  - a taped rectangle of low-tack tape defining the mixing zone, its edges burnished down with a thumbnail
  - a fine stipple across the patch face where the pigment has not fully broken down, visible only at a raking angle
- **Materials:** Opaque process ink has a buttery satin body that holds the knife mark; it is OPAQUE, which is the whole reason this setting exists - nothing here transmits, so no overlap can compute a colour of its own. The granite is chalk-matte; the knife blade is spring steel and bright along its working edge only.
- **Use marks:**
  - a shallow worn hollow at the slab centre where the knife repeatedly bears
  - a cleaner ghost rectangle in the stone where the tape has been protecting it
  - dried ink crust along the knife's ferrule where it is never cleaned
- **Context props (all outside the task envelope):**
  - three lidded ink pots standing in a row along the top edge of the slab, well beyond the taped zone
  - a squeegee stood on its handle against the stand leg, at the frame edge
  - a folded blue lint-free wipe on the corner of the steel stand, clear of the slab face
  - a stack of blank proof sheets on the drying rack behind, outside the working area
- **Colour carriers:**
  - **red** - rubine red base ink, a standard mixing base
  - **orange** - a warm orange base from the same mixing system
  - **yellow** - process yellow base
  - **green** - a green base ink
  - **cyan** - process cyan base - the ink industry is one of the few places cyan is a stock, named material rather than an approximation
  - **blue** - reflex blue base
  - **magenta** - process magenta base, the other half of the same argument
- **Do not use when:** SUBTRACTIVE families only. Never for additive: nothing here emits and a knifed patch cannot brighten. Not for a family where the mixed region must be transmissive or where two coloured bodies must physically overlap - the inks are opaque by requirement, per the transparent-overlap trap. Not usable for a moving-body family: nothing rolls on an ink slab.
- **Answer-preservation risks:**
  - T2 - the generator's mix patch is a copied convention that zeroes a channel; the brief must state the mixed patch colour is copied and that correcting it to a physically plausible ink blend is forbidden
  - T3 - keep every colour body opaque; no transmissive overlap anywhere in frame
  - T25 - north light only; a warm bounce from the pots would move both source hues
  - T26 - ink pots and colour chips carry printing; specify unlabelled pots and no printed chips

### OPTICS-09 - Ghat-step rangoli powders

`ghat_step_rangoli_powders` - `colour-mixing`

- **Activity:** A rangoli is being laid on a riverside temple step at first light: mounds of coloured powder sit either side of a chalk-outlined panel, and a third colour is being poured in to fill it.
- **Camera:** from directly above
- **Surface:** A worn sandstone temple step, a single dressed slab about 1.2 m across with a slightly dished tread from generations of feet. Utterly matte, warm grey-buff, with a fine crystalline sparkle only where the stone has freshly spalled. Wear: a smooth dished hollow along the walking line, a darker damp band at the river edge of the tread, and a chipped nosing at the left end where the slab has lost a corner.
- **Surround:** A river ghat at dawn: further steps dropping away below, a stone parapet with a worn rope-rubbed lip, a moored flat-bottomed boat below the bottom step, and mist on the far bank.
- **Lighting:** Low, warm-neutral first light raking along the step from the river side, grazing hard enough to show the crystalline grain of each powder mound and the fine drift of powder settled around it. The brief must specify the light as neutral daylight, not golden-hour amber, or every hue shifts.
- **Active object:** A poured mound of rangoli pigment powder, 200 to 300 mm across and 15 mm high, laid from the side of the hand.
- **Construction features:**
  - a slightly flattened crown where the mound has been tapped level
  - a soft grain fringe where the outermost particles have run out onto the stone
  - a fine pour trail of dropped powder leading back toward the tin, a few centimetres wide
  - a chalk-snapped outline defining the fill panel, its line broken where the stone is dished
- **Materials:** Rangoli powder is intensely saturated and completely opaque, with a crystalline micro-sparkle under raking light that no paint has - and it cannot transmit, so no overlap can compute its own colour. The stone is matte and porous; the chalk line sits on the surface with a visible granular bead.
- **Use marks:**
  - a dished smooth hollow along the step's walking line
  - a darker damp band across the tread at the river edge
  - a chipped nosing at the left end of the slab
- **Context props (all outside the task envelope):**
  - two lidded powder tins standing on the step above, well clear of the outlined panel
  - a small brass water pot at the parapet edge, off the tread
  - a stiff coir hand-brush laid against the parapet foot, outside the panel
  - a coil of mooring rope on the bottom step, far below the work
- **Colour carriers:**
  - **red** - sindoor-red rangoli powder, the most traditional of all
  - **orange** - marigold-orange powder
  - **yellow** - turmeric-yellow powder
  - **green** - a green powder from the same festival range
  - **cyan** - a peacock blue-green powder, a standard rangoli colour
  - **blue** - an indigo-blue powder
  - **magenta** - a rose-magenta powder
- **Do not use when:** Subtractive colour and any task whose objects are laid, not moved. Never for additive. Never for a family whose answer is a precise geometric outline: a powder edge is granular and will fail a fine predicate. Never where an object must roll, stand or topple.
- **Answer-preservation risks:**
  - T2 - subtractive medium is right, but the mixed panel colour must still be copied from the abstract, not derived from the two powders
  - T28 - powder mounds have soft grain fringes; if this setting also carries an answer mark, the mark must be a dense tight mound rather than a swept stroke, or the spill bar fails
  - T25 - specify neutral daylight; dawn amber would shift every powder hue past the gate tolerance
  - T29 - all mounds must be equally tidy; a neater mound reads as the chosen one

### OPTICS-10 - Cake-decorating gel slab

`cake_decorating_gel_slab` - `colour-mixing`, `appearance-transform`

- **Activity:** A cake decorator is colour-matching royal icing on a chilled marble slab: two tinted batches sit either side of a scraped-out mixing well, and a third is being paddled into it with an offset spatula.
- **Camera:** from directly above
- **Surface:** A honed Carrara marble pastry slab, 600 x 400 x 30 mm, cool white with soft grey veining that is organic enough never to be mistaken for a drawn line. Light reads as a cool, low diffuse bounce with a faint translucency at the chipped arris. Wear: a dulled matte patch at the centre where the scraper works, a slight yellowing in the pores at the front edge where hands rest, and a chipped corner with a sugar-glazed edge.
- **Surround:** A bakery decorating area: a stainless wall shelf of unlabelled squeeze bottles above, a cooling rack of blank shells against the wall, a hanging rail of piping nozzles, and a tiled splashback beyond.
- **Lighting:** A broad neutral LED batten overhead with a diffuser, aimed to give a clean shadowless read - colour work under any warm source would be useless - plus a soft window bounce from the left that shows the satin sheen of set icing against the matte marble.
- **Active object:** A paddled patch of royal icing, 150 mm across and 3 mm thick, worked with a 200 mm offset spatula.
- **Construction features:**
  - a scraped-flat surface carrying the spatula's arc as a shallow ridge and trough
  - a rolled bead at the edge of the patch where the icing has stopped and settled
  - a shallow scraped-out mixing well defined by a scored line in a dusting of icing sugar
  - a peaked pull at one corner where the spatula was lifted, holding its shape because the icing is stiff
- **Materials:** Royal icing is opaque and sets to a satin sheen that dulls as it dries, so the same colour reads slightly differently wet and dry - a genuine material behaviour, not a texture. Marble is cool and matte. The offset spatula is bright stainless only along its used edge.
- **Use marks:**
  - a dulled matte patch at the slab centre where the scraper bears
  - yellowed pores along the front edge of the slab where hands rest
  - dried icing crusted in the crook of the spatula's offset
- **Context props (all outside the task envelope):**
  - three capped gel-colour bottles standing in a row along the top edge of the slab, clear of the mixing well
  - a star-tip nozzle resting on a folded cloth at the back right corner
  - a bench scraper leaning against the splashback behind the slab
  - a cooling rack of plain undecorated shells on the shelf behind, well outside the working area
- **Colour carriers:**
  - **red** - a red gel colour, a staple of every decorating set
  - **orange** - an orange gel colour
  - **yellow** - a lemon-yellow gel colour
  - **green** - a leaf-green gel colour
  - **cyan** - a turquoise gel colour, which is a stock item in food-colour ranges
  - **blue** - a royal-blue gel colour
  - **magenta** - a fuchsia gel colour
- **Do not use when:** Subtractive colour, and appearance transforms where a border of piped icing is added to an object. Never additive. Never where a precise cut edge is the predicate: icing settles and rounds. Never where the task needs a rolling or falling body.
- **Answer-preservation risks:**
  - T2 - gel colours really do mix subtractively, which makes the pull toward re-deriving the patch colour especially strong; state explicitly that the mixed patch is copied
  - T3 - keep the icing opaque; a translucent glaze would compute its own overlap
  - T25 - the batten must be neutral; a warm bakery tungsten would shift every gel hue
  - T16 - if the family also carries a shape predicate, icing edges round off and can break it

### OPTICS-11 - Merchant tinting carousel

`merchant_paint_tinting_carousel` - `colour-mixing`

- **Activity:** A builders' merchant is tinting a base can: two colourant shots have been dosed onto the open lid rim from the carousel, and a stirred sample is drawn into the taped-off area on the spill sheet for comparison before the can goes on the shaker.
- **Camera:** from directly above
- **Surface:** A galvanised steel spill sheet, 800 mm square with a folded 20 mm upstand, laid over the tinting machine's plinth. Mill-spangled zinc, semi-matte, with the spangle pattern catching a lazy broad highlight; drips of old tint have dried into hard-edged islands. Wear: a bright rubbed band where can bases are dragged across it, a dented upstand at the near right corner, and a rust freckle where the galvanising was scratched through.
- **Surround:** A trade paint aisle: racks of plain base cans stacked to head height behind, the tinting machine's dispensing carousel at the left with its nozzle ring, a shaker cabinet with its lid clamped down at the right, and a concrete floor with old drips.
- **Lighting:** Cool, neutral, high-CRI strip lighting overhead - a merchant tints under colour-corrected light for exactly this reason - plus a slight fill bounced off the pale racking, so the drips read as glossy and the zinc as matte.
- **Active object:** A dosed pool of opaque colourant, 120 mm across and 2 mm deep, drawn out into a taped rectangle with a stirring paddle.
- **Construction features:**
  - a stirring paddle's spiral drag mark still legible in the surface of the pool
  - a raised rim where the colourant's surface tension has pulled it up against the tape
  - a low-tack tape rectangle defining the comparison zone, one corner lifted
  - a dried tint island beside the pool from a previous dose, with a hard cracked edge
- **Materials:** Colourant is a dense opaque dispersion with a wet gloss that flattens to satin as it skins over; zinc is spangled and semi-matte. The paddle is unfinished timber and stains with each use.
- **Use marks:**
  - a bright rubbed band across the sheet where can bases are dragged
  - a dented upstand at the near right corner of the spill sheet
  - stained end grain on the stirring paddle where it is always gripped
- **Context props (all outside the task envelope):**
  - two sealed base cans stacked at the top left of the plinth, outside the taped zone
  - the dispensing carousel's nozzle ring at the frame edge, above and behind the sheet
  - a folded rag hooked over the shaker cabinet handle at the right
  - a lid-prising tool lying along the plinth's back edge
- **Colour carriers:**
  - **red** - a red oxide colourant, a standard dispenser canister
  - **orange** - an organic orange colourant
  - **yellow** - a yellow oxide colourant
  - **green** - a phthalo green colourant
  - **cyan** - a phthalo blue-green colourant, which is what a dispenser actually calls its cyan
  - **blue** - an ultramarine colourant
  - **magenta** - a quinacridone magenta colourant
- **Do not use when:** Subtractive colour only. Never additive. Never for a family needing objects with silhouettes: everything here is a poured field. Not appropriate where the surface must be dark - galvanised zinc is mid-grey and a pale mover will not separate from it.
- **Answer-preservation risks:**
  - T2 - a tinting machine is the most physically literal subtractive mixer there is, so the temptation to compute the result is maximal; the copied-patch instruction must be explicit
  - T26 - paint cans and dispensers are covered in printing; specify plain unlabelled cans and a nozzle ring with no legends
  - T15 - zinc is mid-grey; check that every tracked hue has enough Lab distance from it
  - T23 - the carousel nozzle ring must stay above and behind, never over the taped zone

### OPTICS-12 - Lime-render pigment trial wall

`lime_render_pigment_trial_wall` - `colour-mixing`

- **Activity:** A conservation plasterer is trialling pigment on a lime-render sample wall: two floated-on colours sit either side of a bare scored square, and a third is laid into the square with a small trowel so all three can be judged as they carbonate.
- **Camera:** from the side at eye level
- **Surface:** A freshly floated lime-render sample wall, about 1.5 m square, over a scratch coat with the key still visible at the broken edges. Matte, faintly damp-dark in the newest patch, drying to a chalky pale as it carbonates; light rakes across it and shows the float's arcing swirl. Wear: a hairline shrinkage crack running down from the top left corner, a darker damp foot where the wall meets the ground, and a crumbled edge where a sample was cut out and taken away.
- **Surround:** A courtyard behind a conservation workshop: a stack of lime putty tubs against the far wall, a spot board on trestles pushed aside, a hose reel on a bracket, and open sky above.
- **Lighting:** Overcast daylight, soft and completely neutral - the condition a plasterer actually judges colour in, because direct sun burns out a pale render - raking slightly from the left so the float swirls and the pigment's mineral grain both read.
- **Active object:** A floated-on patch of pigmented lime render, roughly 350 mm square and 4 mm thick, laid with a 280 mm finishing trowel.
- **Construction features:**
  - arcing float swirls across the patch face where the trowel has laid it off
  - a feathered edge where the new render runs out onto the older coat, leaving a visible lap line
  - a scored square scratched into the base coat defining the untreated zone, its lines still holding crumbs
  - a slight proud lip at the top edge of the patch where the material has been pressed up against a batten
- **Materials:** Pigmented lime is opaque, mineral, and its colour genuinely shifts as it dries - a real behaviour worth showing as a damp-to-chalky gradient across a patch. The render is matte throughout; the trowel is polished steel and bright only on its face.
- **Use marks:**
  - a hairline shrinkage crack from the top left corner of the wall
  - a darker damp foot where the wall meets the ground
  - a crumbled edge where an earlier sample was cut out
- **Context props (all outside the task envelope):**
  - two lidded pigment tubs standing on the ground below the wall, well outside the patches
  - a spot board on trestles pushed to the far side of the courtyard
  - a hawk leaning face-in against the wall foot, at the far end from the work
  - a hose reel on its wall bracket beyond the sample area
- **Colour carriers:**
  - **red** - red iron oxide, the classic lime-fast pigment
  - **orange** - a raw sienna-orange earth pigment
  - **yellow** - yellow ochre
  - **green** - green earth (terre verte)
  - **blue** - ultramarine, one of very few blues that survive lime
- **Do not use when:** Subtractive, mineral colour work at a wall, seen from eye level. NOT usable where cyan or magenta are needed: lime-fast pigments are earths and mineral blues, and neither hue exists in that palette - a genuine constraint, not a styling preference. Never additive. Never under a top-down camera.
- **Answer-preservation risks:**
  - T15 - the lime-fast palette is chemistry's, not a designer's; check the abstract hues before choosing this setting
  - T2 - the copied-patch rule still applies even though earths really do mix subtractively
  - T30 - earth pigments are muted; saturation may fall under the tracker's floor, so specify strongly pigmented mixes and check the gate tolerance
  - T25 - overcast neutral daylight only; a sunlit wall would both blow out and warm every patch

### OPTICS-13 - Dyehouse skein lay-out

`dyehouse_skein_layout` - `colour-mixing`, `appearance-transform`

- **Activity:** A small dyehouse is building a colour card: two dyed skeins hang either side of an empty hook, and a third skein - just lifted from the vat and pressed out - is being hung on that hook to be judged wet against its neighbours.
- **Camera:** from the side at eye level
- **Surface:** A whitewashed brick drying wall behind a galvanised hanging rail, the brick coursing reading as a soft grid under the wash and the rail throwing a hard line of shadow beneath it. Whitewash is matte and takes the coloured reflected light of the skeins faintly; the rail is spangled zinc. Wear: dye-splash freckles low on the whitewash under the rail, a rust bloom at one rail bracket, and a polished band along the rail's top where hooks slide.
- **Surround:** A dyehouse: a stainless vat with its lid propped open at the left, a wooden press-out frame against the far wall, a duckboard walkway over a wet-sloped floor, and a high window admitting grey daylight.
- **Lighting:** High grey north daylight through the window, soft and neutral, plus a dim overhead batten - dyers judge colour in daylight and the scene has to say so. It rakes the skeins so the twist of each hank and the wet sheen of the newest one both read.
- **Active object:** A dyed wool skein, roughly 500 mm hanging length and 80 mm through, twisted once and hung over a galvanised S-hook.
- **Construction features:**
  - the skein's own twist, folded back on itself so the hank holds together without a tie
  - a contrasting undyed figure-of-eight tie at the head of the skein where it was secured for the vat
  - the S-hook's flattened hammered top where it grips the rail, and its open lower hook
  - a drip line forming at the skein's lowest point, with a wet-dark gradient running up into the yarn
- **Materials:** Wool takes dye deeply and opaquely and its colour reads markedly darker wet than dry - the wet skein at the empty hook is visibly deeper than its dry neighbours, which is a real dyer's problem and good material storytelling. Whitewash is matte; the rail is spangled zinc.
- **Use marks:**
  - dye-splash freckles on the whitewash directly below the rail
  - a rust bloom at the bracket where water runs down
  - a polished band along the rail's top where hooks have slid back and forth
- **Context props (all outside the task envelope):**
  - a wooden press-out frame leaning against the far wall, well clear of the rail
  - a duckboard section of walkway crossing the floor below, outside the hanging line
  - a lidded dye tin standing on the floor at the far end of the wall
  - a coil of undyed tying cotton hanging from a nail at the rail's far end
- **Colour carriers:**
  - **red** - a madder or acid-red dyed skein
  - **orange** - a weld-and-madder orange skein
  - **yellow** - a weld-yellow skein
  - **green** - an indigo-over-weld green skein
  - **cyan** - a turquoise acid-dye skein, a standard commercial shade
  - **blue** - an indigo skein, the archetype
  - **magenta** - a cochineal or acid-magenta skein
- **Do not use when:** Subtractive colour, and appearance transforms along a hung row with an empty hook. Never additive. Not for top-down cameras. Not where an object must sit on a surface or move along one - everything here hangs.
- **Answer-preservation risks:**
  - T2 - keep the mixed or target colour copied; do not let a dye-mixing story invite re-derivation
  - T15 - wet wool reads much darker than dry; if the tracked hue is a light one, specify dry skeins only or the value floor fails
  - T25 - specify neutral north daylight, never a warm dyehouse tungsten
  - T24 - a dyehouse is full of coloured yarn; the brief must confine tracked hues to the named skeins and desaturate everything else

### OPTICS-14 - Glaze-blend kiln shelf

`glaze_blend_kiln_shelf` - `colour-mixing`, `appearance-transform`

- **Activity:** A potter is laying out a glaze blend line before a firing: two dipped test pieces stand either side of an empty chalk-marked position, and a third is set down into it so the run can be read in order.
- **Camera:** from a low three-quarter angle
- **Surface:** A silicon-carbide kiln shelf, 450 x 450 x 16 mm, batt-washed on top - a chalky pale-buff coat over a dark grey body, crazed from many firings, with old glaze runs fused into hard glassy beads at two edges. The wash is dead matte; the fused beads are the only specular on it. Wear: a glossy glaze run welded to the front edge, a flaked crescent where a pot stuck and was chipped free, and greyer wash in the middle where pieces always stand.
- **Surround:** A pottery kiln room: the top-loading kiln with its lid propped at the right, a rack of bisque ware against the wall, a bucket of glaze with a stirring stick standing in it on the floor, and a dusty concrete floor with chalk position lines.
- **Lighting:** A single deep-shaded pendant above and slightly behind, plus daylight from a small high window at the left - a raking combination that reads the pooled glaze at each piece's shoulder and the unglazed foot band as visibly different materials.
- **Active object:** A dipped glaze test piece: a thrown stoneware cylinder 100 mm tall and 50 mm across with a flared lip, dipped to within 10 mm of the foot.
- **Construction features:**
  - a thrown spiral of throwing rings running up the cylinder wall, softened but not hidden by the glaze
  - a hard tide line where the dip stopped, with a bare unglazed foot band below it showing the raw clay body
  - a thickened glaze pool in the groove under the flared lip, visibly darker and glassier than the wall
  - three stilt-point scars on the foot from the previous firing
- **Materials:** Glaze is a glassy skin over an opaque body, and it pools and thins according to the form - a real and legible material behaviour. The batt wash is chalk-matte; the raw foot is dry and slightly toothed.
- **Use marks:**
  - a fused glossy glaze run welded to the shelf's front edge
  - a flaked crescent in the batt wash where a pot stuck and was chipped free
  - greyer, thinner batt wash across the shelf's centre where pieces always stand
- **Context props (all outside the task envelope):**
  - a lidded glaze bucket with a stirring stick standing on the floor beside the shelf stand, outside the shelf
  - three unglazed bisque pieces standing on the wall rack behind, well clear
  - a pair of shelf props stacked at the far corner of the shelf stand, off the shelf face
  - a stiff brush for batt wash lying on the kiln lid at the right
- **Colour carriers:**
  - **red** - an iron-red glaze, a classic reduction result
  - **orange** - a rutile-orange glaze
  - **yellow** - a titanium-yellow glaze
  - **green** - a copper-green glaze
  - **cyan** - a copper-carbonate turquoise, which is genuinely cyan and has a chemical reason to be
  - **blue** - a cobalt-blue glaze, the archetype
- **Do not use when:** Subtractive colour where the colour is carried by a body rather than a poured field, and appearance transforms along a row of standing pieces with an empty position. NOT usable where magenta is needed: magenta is effectively unachievable at stoneware temperature, which is a materials fact rather than a taste. Never additive.
- **Answer-preservation risks:**
  - T2 - glaze chemistry does not blend like paint; keep the mixed result copied from the abstract
  - T15 - glaze colours are muted compared with plastic or ink; verify saturation against the tracker floor before committing
  - T16 - a thrown piece is slightly irregular; do not use this setting where a shape predicate has a thin margin
  - T29 - all test pieces must be equally well thrown and equally well dipped, or the neatest one reads as the answer

---

## Refraction

### OPTICS-15 - Physics-room surface plate optics

`physics_room_surface_plate_optics` - `refraction`, `reflection`

- **Activity:** A physics technician sets up a refraction demonstration before a lesson: a transparent sample block is clamped on a granite surface plate and a beam source is walked round until the beam meets the block's entry face at the angle written on the setup card. Extends S28 with a real measuring-room construction instead of a generic optical table.
- **Camera:** from directly above
- **Surface:** A honed grey granite surface plate, 600 x 400 x 80 mm, on a welded steel stand. Honed matte so it returns almost no specular; a fine chalk-dust film has settled and shows every clamp base as a clean footprint when it is lifted. Wear: four polished bright spots where the clamp feet always sit, a chamfered edge worn smooth at the near left corner, and a faint dark halo at the centre where hands have oiled the stone.
- **Surround:** A school prep room: a wall rack of clamp stands, a grey steel cupboard with its doors shut, a blackout blind pulled down over the window, and a vinyl floor with a chalked storage grid.
- **Lighting:** The room is dimmed with the blind down - standard for optics - so the only bright thing is the beam itself and a low cool fill from a shaded worklamp on the far wall that keeps the plate and clamps readable. Chalk dust in the air makes the beam visible along its whole length without fogging the scene.
- **Active object:** A near-white-cored beam about 3 mm through, thrown by a bench beam source with a 6 mm output aperture, striking the flat entry face of a clamped transparent sample block roughly 100 x 60 x 20 mm.
- **Construction features:**
  - a blazing near-white core to the beam with a narrow coloured fringe, which is how a real beam in dust reads - not a flat coloured stripe
  - the block's holder: a machined V-jaw with a knurled thumbscrew and a cork-faced clamping pad, gripping the block's short edges only so both large faces stay clear
  - a bright entry footprint where the beam strikes the flat face, with a faint partial reflection peeling back off the same face
  - the source's own body: a finned barrel on a post, a focusing collar with a locking grub screw, and a cable exiting through a strain-relief boot
- **Materials:** The sample block is left deliberately unidentified - a transparent rectangular blank whose refractive index is whatever the task states, never named as any particular material. Granite is chalk-matte; the clamp is black-anodised aluminium with bare-metal wear at the jaw; the cork pad is matte tan.
- **Use marks:**
  - four polished bright spots on the plate where the clamp feet always land
  - a bright rubbed ring on the focusing collar where it is turned
  - a compressed dent in the cork clamp pad the exact width of the block
- **Context props (all outside the task envelope):**
  - a spare clamp stand standing on the steel stand's lower shelf, below the plate and out of the beam plane
  - a folded lens tissue packet at the far corner of the plate, at least a hand's width from the block
  - a closed grey cupboard behind, well beyond the working area
  - a coiled supply cable dressed down the stand leg, away from the beam
- **Colour carriers:**
  - **red** - a red beam source - the commonest teaching wavelength there is
  - **green** - a green beam source, the other standard laboratory wavelength
  - **blue** - a blue beam source, now a stock teaching item, which lets an incident ray be blue and a refracted ray red as the diagram requires
- **Do not use when:** Refraction and reflection where the geometry must be exact. NOT usable where orange, yellow, cyan or magenta beams are needed - beam sources come in red, green and blue and nothing else. Never for a family needing bodies that roll or topple. Never stage this scene brightly lit: a beam in a bright room is invisible and the beam gate needs a near-white core.
- **Answer-preservation risks:**
  - T4 - never name the block's material; write it as a transparent blank whose index is exactly the value the prompt states, and ban the identity words outright
  - T5 - name the ENTRY face and state that the source is in air outside the block, or the bend reverses
  - T4 again - no wedge and no curved face; the stated index assumes one planar boundary
  - T30 - the beam must have a near-white core at full brightness; a merely coloured glow will not clear the beam gate's value floor

### OPTICS-16 - Barn louvre sunbeam block

`barn_louvre_sunbeam_block` - `refraction`

- **Activity:** Late-summer chaff hangs in a barn where a single louvre gap throws a hard shaft of sun across the threshing floor; a transparent sample block has been stood on a stone staddle in the shaft to show how the beam bends through it.
- **Camera:** from the side at eye level
- **Surface:** A worn elm threshing floor - wide boards, silvered and dished along the grain, with the joints opened by a century of drying. Light rakes it hard and every raised grain line casts its own hairline shadow. Wear: a polished dark path where the barn door swing sweeps, a splintered board end at the staddle, and chaff collected in the open joints.
- **Surround:** A stone threshing barn: a tall louvre slit in the gable end above, dark roof timbers, a stack of straw bales pushed against the far wall, and a strip of bright yard visible through the part-open door.
- **Lighting:** One narrow hard shaft of sun through the louvre slit, raking down across the floor; chaff dust makes it visible along its whole length. Everything outside the shaft sits in a soft, cool, reflected gloom - the contrast is what makes the beam read, and it is what a beam gate needs.
- **Active object:** A hard-edged sun shaft roughly 60 mm through, striking the flat entry face of a transparent rectangular sample block about 120 x 80 x 25 mm standing on a mushroom-shaped stone staddle.
- **Construction features:**
  - the shaft's own structure: a blazing near-white core with a soft chaff-lit penumbra and a visible cut where the louvre edge crops it
  - the staddle stone's construction: a turned cap over a tapered pillar, with a mortar bed at the floor
  - a bright entry footprint on the block's flat face with a weak partial reflection climbing back up the shaft
  - the block's simple support: two thin timber wedges tapped in beside its base, gripping nothing that covers a face
- **Materials:** The block is an unidentified transparent blank - no material is named anywhere in the brief. Elm is silvered and matte with a strong directional grain; the staddle stone is chalky and slightly lichened on its north side.
- **Use marks:**
  - a polished dark arc where the barn door's swing sweeps the floor
  - a splintered board end immediately beside the staddle
  - lichen only on the shaded north side of the staddle cap
- **Context props (all outside the task envelope):**
  - a stack of two straw bales against the far wall, well outside the shaft
  - a wooden hay rake leaning in the corner beyond the bales
  - a galvanised feed scoop hooked on a nail by the door, clear of the beam
  - a rolled empty sack folded on the floor at the barn's dark side
- **Colour carriers:**
  - **yellow** - the sun shaft's own warm core, which reads as a saturated gold in chaff dust
- **Do not use when:** Refraction where the beam may be a sun shaft rather than a laboratory source. NOT usable where the incident and refracted rays must be two different saturated colours - a sunbeam is one colour and cannot be red on one side of a boundary and blue on the other. Never under a top-down camera. Never where the scene must be brightly and evenly lit.
- **Answer-preservation risks:**
  - T4 - the block must stay unnamed; a barn setting tempts a brief into calling it a window pane or a water trough, both of which would import an index
  - T5 - state that the shaft enters the flat top face from the air above
  - T30 - a warm sun shaft sits near hue 20 to 30 and may collide with straw and timber; check the separation before binding a tracked element to it
  - T29 - do not let the only clean, dusted, lit object be the answer-bearing one

### OPTICS-17 - Stone-saw shed beam line

`stone_saw_shed_beam_line` - `refraction`

- **Activity:** In a monumental mason's sawing shed a cutting line is projected across a sawn slab; a transparent sample blank is clamped in the line's path while the mason checks how far the line displaces where it passes through the blank before committing the cut.
- **Camera:** from a low three-quarter angle
- **Surface:** A sawn limestone slab ledge, 1.6 m long, still carrying the saw's parallel arcing tooling marks and a wet slurry sheen along one edge. Semi-matte with a fine crystalline glitter where it is dry; the wet band is glossy and much darker. Wear: a rounded worn edge where slabs are slid off, a rust stain under a steel dog, and slurry dried to a pale crust in the tooling grooves.
- **Surround:** A stone-sawing shed: the saw's gantry rail above with its blade guard, a rack of upright slabs against the back wall, a settling tank grating in the floor, and stone dust over everything beyond the working strip.
- **Lighting:** Grey daylight through an open roller door at the left, deliberately kept low over the working strip; the shed's stone dust hangs thick enough that the projected line reads as a visible plane in the air. A single caged worklamp on the gantry gives a cool fill that never touches the beam path.
- **Active object:** A projected cutting line about 2 mm through with a blazing near-white core, thrown by a gantry-mounted line projector, meeting the flat entry face of a clamped transparent sample blank about 150 x 100 x 30 mm.
- **Construction features:**
  - the line projector's construction: a cast body on a magnetic base with a detented pivot, a bubble vial on top and a captive-screw battery hatch
  - the blank's clamp: a toolmaker's parallel clamp gripping only the blank's short edges, its two knurled screws visibly at different heights
  - a bright entry footprint where the line meets the flat face, with a thin partial reflection striking back up the dust plane
  - a fan of stone dust settled in a lee on the far side of the blank, showing where the extraction draws
- **Materials:** The blank is an unnamed transparent rectangular sample. Limestone is crystalline, semi-matte and much darker when wet; the clamp is blued steel with bright worn thread crests; the projector body is cast alloy with a chipped paint edge.
- **Use marks:**
  - a rounded worn edge on the slab where finished pieces are slid off
  - a rust stain on the stone directly under a steel dog
  - dried slurry crust filling the saw's tooling grooves at the wet end only
- **Context props (all outside the task envelope):**
  - three upright slabs in a rack against the back wall, far behind the working strip
  - a coiled water hose hanging on the gantry leg, above and clear of the beam plane
  - a steel dog and a wooden wedge lying together at the slab's far end, outside the line
  - a settling-tank grating set into the floor in the foreground, below the beam
- **Colour carriers:**
  - **red** - a red line projector, the standard site tool
  - **green** - a green line projector, the brighter alternative used in daylight
- **Do not use when:** Refraction with a very thin, very bright beam and a genuinely dusty medium. NOT usable where more than two beam hues are needed. Never for a family requiring a clean, dust-free scene or a delicate object. Never where the surface must be dark: limestone is pale and a pale tracked element will not separate from it.
- **Answer-preservation risks:**
  - T4 - do not name the blank; a stone shed invites calling it a slab of something, which imports an index
  - T5 - state which face the line enters and that the projector sits in air outside the blank
  - T30 - a 2 mm line is thin; the pipeline draws beams deterministically, but the brief must still ask for a wide bright core so the end-state beam check can fit it
  - T23 - the hose and gantry must never cross the beam plane

### OPTICS-18 - Lighthouse lamp-room blank

`lighthouse_lamp_room_blank` - `refraction`, `reflection`

- **Activity:** A lighthouse keeper's evening check: with sea fog drifting in through the open gallery door, a transparent sample blank is set in a brass holder in the lamp's beam so the beam's displacement through it can be seen before the optic is rotated.
- **Camera:** from the side at eye level
- **Surface:** A cast-iron lamp-room floor plate, a segmented circular deck with a raised diamond tread and six radial joint lines, painted a deep grey-green that has worn through to bare metal on the diamonds. Light reads as a hard glint on each tread diamond over a matte painted field. Wear: bare polished metal on the tread diamonds along the keeper's circuit, a rust freckle at the drain slot, and paint built up thick in the joint corners.
- **Surround:** A lighthouse lamp room: the curved glazing frames of the lantern with their astragal bars, the open gallery door with fog moving past it, a brass handrail circling the optic pedestal, and the dark sea below beyond the rail.
- **Lighting:** The lamp itself is the only source, and it is very bright; sea fog drifting through the door makes the beam a solid visible shaft. Everything else in the room is silhouette and glint - exactly the contrast a beam needs to be measurable.
- **Active object:** A near-white beam shaft roughly 40 mm through where it leaves the optic, meeting the flat entry face of a transparent rectangular sample blank about 140 x 90 x 30 mm held upright in a brass holder.
- **Construction features:**
  - the brass holder's construction: a weighted base, a slotted upright with a thumbwheel, and two felt-faced jaws gripping the blank's short edges
  - the lantern glazing's astragal bars crossing behind, each one cutting a dark line through the fog-lit beam
  - a bright entry footprint on the blank's flat face with a partial reflection peeling back into the fog
  - the optic pedestal's machined rotation ring and its oil cup, visible at the frame edge
- **Materials:** The blank is unnamed and transparent. Brass is warm, slightly tarnished, and holds a long soft highlight; the painted iron floor is matte with bright worn diamonds; fog turns every light source into a volume rather than a point.
- **Use marks:**
  - bare polished metal on the floor's tread diamonds along the keeper's walking circuit
  - verdigris in the knurling of the holder's thumbwheel where salt air reaches it
  - a rust freckle around the floor drain slot
- **Context props (all outside the task envelope):**
  - a brass oil can standing on the pedestal's lower ring, outside the beam plane
  - a coiled cotton lanyard hanging from the gallery door catch, well behind the blank
  - a folded polishing cloth tucked behind the handrail stanchion at the far side
  - a closed timber locker built into the wall behind the camera line
- **Colour carriers:**
  - **red** - the red sector filter that a real lighthouse optic carries, a mandated navigational colour
  - **yellow** - the lamp's own warm white core, which reads as a deep gold in fog
  - **green** - the green sector filter from the same optic
- **Do not use when:** Refraction and reflection in a dark, volumetric scene. NOT usable where cyan, magenta or blue beams are needed: navigational sector colours are red, green and white. Never under a top-down camera. Never where the scene must be evenly lit or the ground pale.
- **Answer-preservation risks:**
  - T4 - keep the blank unnamed; a lighthouse tempts a brief into calling it a lens or a prism, both of which imply curvature and an index
  - T4 - and no curved or wedged face: the whole point of a lighthouse optic is that it is neither, so the blank must be explicitly a flat-faced rectangular sample
  - T5 - name the entry face and put the lamp in air outside the blank
  - T22 - polished brass and lantern glazing throw secondary reflections that can read as a second beam; keep reflective hardware out of the beam plane

### OPTICS-19 - Smokehouse hearth light shaft

`smokehouse_hearth_light_shaft` - `refraction`

- **Activity:** A smokehouse is being aired between runs; a thin shaft of daylight comes down the flue hatch through the drifting smoke, and a transparent sample blank set on the hearth ledge shows how the shaft displaces where it passes through.
- **Camera:** from the side at eye level
- **Surface:** A firebrick hearth ledge, 900 mm long, laid in a soldier course with thin lime joints - a warm buff brick gone dark and slightly glazed at the fire end, matte and dusty at the cool end. Light lands with no highlight except on the glazed fire end, which returns a dull sheen. Wear: soot blackening graduated along the ledge from one end, a spalled brick face where heat has flaked it, and a smooth dished spot where the smoking rods are always rested.
- **Surround:** A traditional smokehouse: hanging rods above with empty S-hooks, blackened timber walls, a whitewashed rear wall that has gone amber with smoke, and a flue hatch open to a pale sky.
- **Lighting:** One narrow shaft of cool daylight down the open flue hatch, made completely visible by the drifting smoke; everything else is the low warm glow of a dying fire well outside the working area. The contrast is extreme and that is what makes the beam measurable.
- **Active object:** A narrow daylight shaft roughly 50 mm through, meeting the flat entry face of a transparent rectangular sample blank about 130 x 90 x 25 mm standing on the hearth ledge in a folded-steel stand.
- **Construction features:**
  - the folded-steel stand: a single strip bent into a cradle with two tabs that grip only the blank's short edges and a foot that is riveted, not welded
  - the shaft's structure in smoke: a bright core with a turbulent, slowly curling edge, the curl showing the draught
  - a bright entry footprint on the blank's flat face, and a weak partial reflection climbing back into the smoke
  - a soot shadow on the brick behind the blank where the smoke has not been able to settle
- **Materials:** The blank is unnamed and transparent. Firebrick is matte and dusty at one end and heat-glazed at the other - one material reading two ways, which is exactly the contrast the design standard asks for. The steel stand is blued by heat with bright edges where it is handled.
- **Use marks:**
  - soot blackening graduated along the ledge, heaviest at the fire end
  - a spalled brick face where heat has flaked the surface
  - a smooth dished spot where the smoking rods are always rested
- **Context props (all outside the task envelope):**
  - three empty S-hooks hanging on the rod above, well clear of the shaft
  - a long-handled ash rake leaning in the corner at the fire end
  - a stacked pile of oak chips in a lidded pail on the floor beyond the ledge
  - a coil of butcher's twine hung on a nail on the blackened wall behind
- **Colour carriers:**
  - **yellow** - the shaft's own core, which reads as a warm gold once smoke scatters it
- **Do not use when:** Refraction where a single natural shaft is the beam and the medium is smoke. NOT usable where two differently coloured rays are required. Never under a top-down camera. Never for a family whose objects must be pale: this scene is dark, sooty and low-key by construction.
- **Answer-preservation risks:**
  - T4 - the blank stays unnamed; a smokehouse tempts calling it a window light or an ice block
  - T5 - state that the shaft enters the top flat face from the air above
  - T25 - warm firelight at the far end will pull any hue toward orange; keep tracked elements out of its reach and specify a cool shaft
  - T30 - this is a dark scene; the brief must ask for a genuinely bright shaft core or the beam gate's value floor fails

### OPTICS-20 - Scenic dock haze rig

`scenic_dock_haze_rig` - `refraction`, `reflection`

- **Activity:** On a scenic dock behind a stage, a lighting programmer tests a narrow-beam fixture through a transparent scenic blank clamped in a boom arm, checking how far the beam displaces before the effect is plotted into the show.
- **Camera:** from a low three-quarter angle
- **Surface:** A painted stage deck - tongued-and-grooved boards under many coats of matte black scenic paint, the joints reading as fine dark lines and the paint chalked to a dead flat finish. It absorbs light almost completely, which is why a beam over it reads so strongly. Wear: a scuffed grey wear path along the wing crossover, gaffer-tape residue ghosts in two parallel lines, and a screw head standing slightly proud where the deck has dried.
- **Surround:** A scenic dock: a black-painted brick wall, a scenery flat leaning face-in against it, a rolled black cloth on a shelf bracket, and the dark opening into the wing beyond.
- **Lighting:** A haze layer holds in the still air; the test fixture is the only source and its narrow beam cuts a hard visible cone through the haze. A dim blue backstage running light on the far wall keeps the deck barely readable and never touches the beam.
- **Active object:** A narrow-beam shaft about 25 mm through with a near-white core, thrown by a profile fixture with a 100 mm objective, striking the flat entry face of a transparent scenic blank about 200 x 140 x 30 mm clamped in a boom arm.
- **Construction features:**
  - the profile fixture's four shutter blades, one run in just far enough to square one side of the beam
  - the boom arm's construction: a half-coupler clamped to a vertical barrel, a spigot, and a felt-faced saddle holding the blank's short edges
  - a bright entry footprint on the blank's flat face with a partial reflection fanning back up into the haze
  - a safety bond looped from the fixture yoke round the barrel, hanging slack
- **Materials:** The blank is an unnamed transparent scenic sample. Matte scenic black is the most absorbent surface in this library; the boom hardware is dulled aluminium with bright thread crests; haze softens every edge in the room except the beam.
- **Use marks:**
  - a scuffed grey wear path across the deck along the wing crossover
  - two parallel gaffer-tape residue ghosts where a cable run used to be
  - bright bare metal on the half-coupler's tommy bar where it is tightened
- **Context props (all outside the task envelope):**
  - a scenery flat leaning face-in against the brick wall, well behind the beam
  - a sandbag over the boom base, below and outside the beam plane
  - a coiled black cable hung on a wall hook at the far side of the dock
  - a rolled black cloth on a shelf bracket high on the rear wall
- **Colour carriers:**
  - **red** - a red filter in the profile's colour runner
  - **orange** - an amber filter
  - **yellow** - a straw filter
  - **green** - a green filter
  - **cyan** - a steel blue-green filter from a standard theatrical range
  - **blue** - a primary-blue filter
  - **magenta** - a magenta filter
- **Do not use when:** Refraction and reflection where the beam must be able to take ANY hue - the only setting in this group with the full gamut, because theatrical filters span it. Never where the deck must be pale. Never under a top-down camera. Not for a family needing a bright, everyday-lit scene.
- **Answer-preservation risks:**
  - T4 - the blank stays unnamed; theatre vocabulary is full of index-bearing words and every one is banned here
  - T5 - name the entry face and keep the fixture in air outside the blank
  - T25 - a filtered beam is coloured light: nothing else that carries an identity hue may sit in the cone
  - T30 - a deep filter cuts output hard; ask for a bright core or the beam gate's value floor fails

### OPTICS-21 - Grain-store hopper dust beam

`grain_store_hopper_dust_beam` - `refraction`

- **Activity:** During an intake, grain dust hangs in a store and a work light's narrow beam cuts across the hopper lip; a transparent sample blank has been wedged on the lip in the beam so the displacement can be seen while the auger runs.
- **Camera:** from a low three-quarter angle
- **Surface:** A galvanised steel hopper lip - a folded 150 mm flange with a rolled safety edge, dulled by grain abrasion to a soft pewter and polished bright along the wear line where grain pours over it. Light reads as a long anisotropic streak along the fold and a hard glint on the rolled edge. Wear: a mirror-bright band exactly on the pour line, a dent where a shovel has struck the flange, and grain dust packed into the corner of the fold.
- **Surround:** A farm grain store: a corrugated steel wall, the auger's tube running up at an angle behind, a heap of grain sloping away below the hopper, and daylight through an open intake door at the far end.
- **Lighting:** A single caged work light on a wall bracket throws a narrow hard beam across the hopper lip; grain dust makes it a solid shaft. Daylight from the intake door is the only ambient and it falls well beyond the working area, so the beam stays the brightest thing in frame.
- **Active object:** A narrow work-light beam about 30 mm through with a near-white core, meeting the flat entry face of a transparent rectangular sample blank about 120 x 80 x 25 mm wedged upright on the hopper lip.
- **Construction features:**
  - the work light's wire cage with its hooked hanger and the moulded lamp holder behind it, throwing a grid of cage shadows into the dust
  - the blank's simple mounting: two hardwood wedges tapped against its short edges on the flange, touching neither large face
  - a bright entry footprint on the flat face and a partial reflection scattering back into the dust
  - a clean streak through the settled dust on the flange where the blank was slid into position
- **Materials:** The blank is unnamed and transparent. Galvanising is spangled and semi-matte except on the pour line, which is genuinely mirror-bright - two behaviours from one material. The wedges are dry hardwood with raised grain.
- **Use marks:**
  - a mirror-bright band along the flange exactly where grain pours over it
  - a shovel dent in the flange near the corner
  - grain dust packed hard into the corner of the fold
- **Context props (all outside the task envelope):**
  - a wide aluminium grain shovel leaning against the hopper leg, below and clear of the beam
  - a lidded sample tin standing on the floor beside the heap
  - a coiled extension lead hung on a wall bracket behind the light
  - a closed intake hatch cover propped against the corrugated wall at the far end
- **Colour carriers:**
  - **red** - a red-filtered inspection lamp used for night work in a dusty store
  - **yellow** - the work light's warm core, which reads as a strong gold in grain dust
- **Do not use when:** Refraction where the surface is metal and the medium is heavy dust. NOT usable where the tracked elements must sit on a broad horizontal surface: a hopper lip is a narrow ledge. NOT usable where more than two beam hues are needed. Never under a top-down camera.
- **Answer-preservation risks:**
  - T4 - the blank stays unnamed; a farm setting tempts a brief into naming a window or a water trough
  - T5 - state the entry face and that the lamp is in air outside the blank
  - T22 - the mirror-bright pour line will reflect the beam and can read as a second ray; keep the beam plane off it
  - T30 - galvanised steel is bright and neutral; a pale tracked element will not separate from it

### OPTICS-22 - Forge anvil-face beam

`forge_anvil_face_beam` - `refraction`, `reflection`

- **Activity:** Between heats in a blacksmith's shop, coal smoke hangs low and a work lamp's beam cuts across the anvil face; a transparent sample blank stood on the face in the beam shows the displacement while the fire settles.
- **Camera:** from a low three-quarter angle
- **Surface:** A cast-steel anvil face, 400 x 110 mm, work-hardened to a soft mirror in the middle and dulled toward the edges, with the hardy hole and pritchel hole as two dark apertures at one end. Light reads as a long soft mirror smear down the centre and matte toward the chamfered edges. Wear: a polished elliptical sweet spot dead centre, a rounded chamfer on the near edge from years of drawing out, and a scattering of fine hammer dings crowded toward the horn end.
- **Surround:** A blacksmith's shop: a brick forge with its hood at the left, a slack tub on the floor, a wall rack of tongs hanging by their reins, and a coal heap in the shadow beyond.
- **Lighting:** A shaded work lamp with a narrow snoot throws a hard beam across the anvil face; coal smoke makes it visible. The forge's own glow is the only ambient and it sits well to the left, deliberately outside the working area so it cannot warm the tracked colours.
- **Active object:** A narrow lamp beam about 25 mm through with a near-white core, meeting the flat entry face of a transparent rectangular sample blank about 110 x 70 x 25 mm standing on the anvil face.
- **Construction features:**
  - the work lamp's rolled-steel snoot with an internal baffle ring that cuts the beam cleanly
  - the blank's mounting: a forged staple driven into a hardwood block, with its two legs holding the blank's short edges only
  - a bright entry footprint on the flat face, with a partial reflection skating off the anvil's mirror-polished sweet spot
  - the anvil's own construction visible around it: a step between face and horn, a chamfered near edge, and the hardy and pritchel holes
- **Materials:** The blank is unnamed and transparent. Cast steel goes from mirror at the centre to matte at the edges in a single continuous surface - a hard-won material gradient, not a texture map. The hardwood block is scorched dark on one face only.
- **Use marks:**
  - a polished elliptical sweet spot dead centre on the anvil face
  - a rounded chamfer on the near edge where drawing out is always done
  - fine hammer dings crowded toward the horn end and absent at the heel
- **Context props (all outside the task envelope):**
  - a pair of tongs hanging by their reins on the wall rack behind, clear of the beam
  - a slack tub standing on the floor at the anvil's far side
  - a wire brush lying on the forge hearth ledge to the left, outside the working area
  - a coal scuttle in shadow beyond the forge
- **Colour carriers:**
  - **red** - a red-filtered inspection lamp, a standard shop fitting for night work
  - **yellow** - the work lamp's warm core through smoke
- **Do not use when:** Refraction and reflection where a genuinely mirror-finish surface is available. NOT usable where the tracked colours must be cool: everything here leans warm and the forge glow is hard to exclude entirely. NOT usable where more than two beam hues are needed. Never under a top-down camera.
- **Answer-preservation risks:**
  - T4 - the blank stays unnamed; a forge setting tempts naming a quench medium or a window blank
  - T22 - the anvil's mirror sweet spot will duplicate the beam as a reflection; the brief must place the beam plane so the reflection is not mistaken for the answer ray
  - T25 - the forge glow is a strong warm source; state that it is well outside the working area and that the beam is neutral
  - T6 - if this setting is used for REFLECTION, use the mirror-polished sweet spot and never the matte edge, which would scatter instead

### OPTICS-23 - Mountain-hut sill at dawn

`mountain_hut_sill_dawn` - `refraction`

- **Activity:** At an alpine hut, first sun comes flat through the shutter gap while valley mist still sits against the window; a transparent sample blank has been stood on the deep stone sill in the light so a warden can show a group how the beam bends.
- **Camera:** from the side at eye level
- **Surface:** A deep granite window sill, 900 x 300 mm, flame-textured on top with a bull-nosed front edge; grey with black mica flecks that pick up pinpoints at a raking angle, otherwise matte. Wear: a smooth polished band along the front edge where elbows rest, a pale ring where a wet pot has etched the stone, and moss growing in the outer corner joint.
- **Surround:** An alpine hut: rough-plastered walls, a shuttered window with its hinges and hook, a heavy timber lintel, a row of boot pegs on the far wall, and mist-filled valley beyond the glazing.
- **Lighting:** Low flat first sun through the gap between the shutter and the frame, cutting a single hard bar across the sill; mist drifting against the outside of the glazing makes the bar visible before it lands. The rest of the hut is in cool shadow.
- **Active object:** A flat sun bar about 45 mm through, meeting the flat entry face of a transparent rectangular sample blank about 130 x 90 x 25 mm standing in a folded-tin cradle on the sill.
- **Construction features:**
  - the folded-tin cradle: a single sheet bent into two upstands with a seamed base and a hanging tab, touching only the blank's short edges
  - the shutter gap that forms the bar, with the shutter's own hook-and-eye catch visible above it
  - a bright entry footprint on the blank's flat face with a partial reflection thrown back onto the plaster
  - a mist-dew film on the outside of the glazing, drawn into runnels where the bar warms it
- **Materials:** The blank is unnamed and transparent. Flame-textured granite is matte with mica pinpoints; tin is dull with bright fold crests; the dew film on the glazing scatters the bar just enough to make it visible.
- **Use marks:**
  - a polished band along the sill's front edge where elbows rest
  - a pale etched ring on the stone where a wet pot has stood
  - moss in the outer corner joint of the sill
- **Context props (all outside the task envelope):**
  - a lidded enamel jug standing at the far end of the sill, well clear of the blank
  - a rolled woollen blanket on a shelf below the sill, outside the light bar
  - a row of boot pegs on the far wall with one folded cloth hung on it
  - a shuttered lantern hanging from a nail beside the lintel
- **Colour carriers:**
  - **orange** - the same bar earlier in the sunrise, when it reads orange - the one honest way this scene carries orange
  - **yellow** - the dawn sun bar's own core, gold where the mist scatters it
- **Do not use when:** Refraction with a natural bar of light on a narrow ledge. NOT usable for two-colour ray diagrams. NOT usable where a broad working surface is needed. Never under a top-down camera. Never where the ambient must be neutral: this scene's light is warm by definition, so any family with colour-identified objects should go elsewhere.
- **Answer-preservation risks:**
  - T4 - the blank stays unnamed; a window setting is the strongest temptation to name a pane and import an index
  - T5 - state that the bar enters the blank's flat face from the air outside
  - T25 - dawn light is warm and will move every measured hue; this setting is only safe when the only tracked colours are the beams themselves
  - T32 - a 130 mm blank on a 900 mm sill is small in frame; check the abstract's block size before choosing this

### OPTICS-24 - Fish-market ice canopy beam

`fish_market_ice_canopy_beam` - `refraction`

- **Activity:** Dawn at a covered quayside fish market: sun comes in low under the canopy through the sea haze, and a transparent sample blank set into the crushed ice shows how the beam displaces as the ice is levelled for the morning display.
- **Camera:** from a low three-quarter angle
- **Surface:** A bed of crushed ice on a stainless display slope, freshly raked into parallel ridges that catch the low sun as a row of bright lines with blue-shadowed valleys between them; meltwater darkens the lowest channel. Wear: a collapsed hollow where a crate has been lifted out, a gritty grey line at the drain channel, and a smoothed track where the rake is drawn.
- **Surround:** A quayside fish market under a steel canopy: stacked empty crates against a pillar, a hose coiled on a wall reel, the open quay and moored boats visible beyond the canopy edge, and wet cobbles underfoot.
- **Lighting:** Low sun under the canopy edge, coming in almost horizontally through sea haze so the beam is visible in the air before it reaches the ice; the canopy's shadow keeps everything above the ice line dark, which is what makes the beam read.
- **Active object:** A low sun beam about 60 mm through, meeting the flat entry face of a transparent rectangular sample blank about 150 x 100 x 30 mm pressed upright into the ice bed.
- **Construction features:**
  - the blank's seating: a melted socket in the ice exactly its footprint, with a meltwater collar around it
  - the rake's parallel ridge structure in the ice, each ridge catching its own bright line
  - a bright entry footprint on the blank's flat face, with a partial reflection scattering forward into the haze
  - a drain channel running down the stainless slope beneath the ice, visible where the ice has thinned
- **Materials:** The blank is unnamed and transparent - note in particular that the ICE around it is not the refracting medium and the brief must say so. Crushed ice is a strong scatterer with a blue core shadow; stainless below it is brushed and anisotropic.
- **Use marks:**
  - a collapsed hollow in the ice where a crate has been lifted out
  - a gritty grey line along the drain channel where the ice never fully clears
  - a smoothed track across the bed where the rake is drawn
- **Context props (all outside the task envelope):**
  - a stack of empty crates against the canopy pillar, well outside the ice bed
  - an ice rake leaning against the pillar beside them
  - a coiled hose on its wall reel high on the back wall
  - a moored boat's bow visible beyond the canopy edge, far in the background
- **Colour carriers:**
  - **orange** - the low sun's own core through sea haze, genuinely orange at that elevation
  - **yellow** - the same beam a few minutes later, once the sun has climbed
- **Do not use when:** Refraction outdoors where the medium is haze and the surface is ice. NOT usable for two-colour ray diagrams. NOT usable where the surface must stay static: ice settles and drips, which a settle check may read as motion. Never under a top-down camera.
- **Answer-preservation risks:**
  - T4 - two index traps at once: the blank must stay unnamed AND the brief must state that the surrounding ice is not the refracting medium
  - T5 - state the entry face and that the sun is in air outside the blank
  - T27 - melting ice moves throughout the clip; keep the clip short and keep the tracked elements off the ice surface
  - T25 - dawn light is strongly warm; only use this setting when the beams are the only tracked colours

---

## Reflection

### OPTICS-25 - Dance-studio mirror wall plot

`dance_studio_mirror_wall_plot` - `reflection`

- **Activity:** A lighting plot for a studio showing: a narrow beam is being bounced off the studio's full-height mirror wall onto the opposite corner, and the angle is being walked until the reflected beam lands on the marked spot.
- **Camera:** from the side at eye level
- **Surface:** A sprung maple studio floor - narrow strip-laid boards under a satin lacquer, honey-pale with the strip joints reading as fine parallel lines. Light rolls along the grain as a soft continuous sheen rather than a hard highlight. Wear: a duller matte oval worn through the lacquer at the centre where turns are practised, rosin dust collected along the barre wall joint, and two dark heel scuffs near the mirror foot.
- **Surround:** A dance studio: a full-height flat mirror wall with a horizontal barre bracketed across it, a stack of folded gym mats against the end wall, a piano pushed into the far corner with its lid closed, and high windows blacked out for the plot.
- **Lighting:** The windows are blacked out and the house fluorescents are off, so the test beam is the only bright source; a thin theatrical haze layer makes both the incident and the reflected leg visible in the air. A dim cool worklight in the corridor doorway keeps the floor readable.
- **Active object:** A near-white-cored beam about 20 mm through from a narrow-beam profile on a floor stand, striking a flat silvered studio mirror 2.4 m tall in a plain aluminium channel frame.
- **Construction features:**
  - the mirror's aluminium bottom channel with its two visible setting blocks and a 3 mm shadow gap to the floor
  - a vertical butt joint between two mirror sheets, a hairline dark line that tells you the wall is glass and not paint
  - the barre's construction: a turned rail in cast brackets with dome-head fixings, standing clear of the mirror face
  - a bright, sharply defined footprint where the beam hits the mirror, plus a much fainter secondary spot from the front-surface reflection
- **Materials:** A silvered mirror is a true specular reflector, which is the whole requirement here - a matte or brushed surface would scatter and the reflected ray would not exist. Lacquered maple is satin and directional; the frame channel is mill-finish aluminium and neutral.
- **Use marks:**
  - a matte oval worn through the floor lacquer at the practice centre
  - rosin dust collected in the joint where the floor meets the barre wall
  - two dark heel scuffs on the floor immediately at the mirror foot
- **Context props (all outside the task envelope):**
  - a stack of folded gym mats against the end wall, well outside both beam legs
  - a closed upright piano in the far corner with its lid down
  - a coiled cable dressed along the skirting away from the beam plane
  - a floor-stand sandbag at the fixture's base, below the beam
- **Colour carriers:**
  - **red** - a red filter in the profile's colour runner
  - **orange** - an amber filter
  - **yellow** - a straw filter
  - **green** - a green filter
  - **cyan** - a steel blue-green filter
  - **blue** - a primary-blue filter
  - **magenta** - a magenta filter
- **Do not use when:** Reflection off a genuinely flat, genuinely specular plane, with the full filter gamut available. Never for refraction - there is no transmitting body here. Never under a top-down camera. Not for a family whose objects must rest on the floor in the beam plane.
- **Answer-preservation risks:**
  - T6 - the reflector must be a real silvered mirror; any brushed, painted or satin substitute scatters and destroys the reflected ray
  - T5 - state which side the incident beam arrives from; a mirror reverses handedness and a mirrored scene can flip the answer's sense
  - T22 - the mirror also reflects the whole room, including the fixture; the brief must keep the fixture out of its own reflection and forbid a second visible beam
  - T25 - a filtered beam is coloured light; nothing else hue-identified may sit in either leg

### OPTICS-26 - Heliostat field aiming check

`heliostat_field_aiming_check` - `reflection`

- **Activity:** A morning aiming check at a small solar field: one flat heliostat facet is being driven a few degrees at a time so its reflected beam walks across the target plate on the tower, and the landing point is being logged before the rest of the field is released.
- **Camera:** from a low three-quarter angle
- **Surface:** A compacted desert gravel apron under the mirror rows - sun-bleached tan aggregate rolled flat, with a fine pale dust film that records every tyre track. Matte with a hard micro-glitter where quartz chips catch the sun; the mirror row lays a crisp shadow band across it. Wear: two parallel service-vehicle tracks compacted darker than the surround, a scuffed circle where the drive pedestal is serviced, and drifted dust banked against the pedestal foot.
- **Surround:** A small heliostat field: rows of mirror frames on drive pedestals stretching away, a lattice receiver tower in the middle distance with its target plate, a low perimeter fence, and bare hills on the horizon.
- **Lighting:** Direct low-elevation sun is the beam source; morning dust in the air makes the reflected leg faintly visible as a bright column. The sky is clear and the ambient is neutral daylight - which matters, because everything else in frame is uncoloured.
- **Active object:** A reflected solar beam about 1.5 m across, thrown by a flat heliostat facet roughly 1.2 x 1.2 m carried in a welded steel frame on a two-axis drive pedestal.
- **Construction features:**
  - the facet frame's welded back structure: two channel-section ribs and four adjustment lugs with lock nuts, visible from the low angle
  - the drive pedestal's construction: a slewing ring with a grease nipple, a linear actuator with a rubber boot, and a cable gland at the base
  - a bright, hard-edged landing patch on the tower's target plate with a clean penumbra
  - a hairline silicone bead around the facet's edge where it is bonded into its frame
- **Materials:** A back-silvered solar mirror is a true specular reflector and reads as a sheet of sky rather than as an object - which is exactly the give-away that the brief needs to describe, because a matte panel could not throw a beam at all. Gravel is matte; galvanised steel is spangled.
- **Use marks:**
  - two darker compacted service-vehicle tracks running between the rows
  - a scuffed circle in the gravel where the drive pedestal is serviced
  - dust drifted and banked against one side of the pedestal foot
- **Context props (all outside the task envelope):**
  - a low perimeter fence running across the background beyond the rows
  - a closed junction box on the pedestal's back side, out of the beam path
  - a wheel-rutted service track leading away at the frame edge
  - a squat concrete anchor block beside the next pedestal along
- **Colour carriers:**
  - **yellow** - the reflected solar beam itself, which reads as a hot gold column in morning dust
- **Do not use when:** Reflection at large scale, outdoors, under real sun. NOT usable where the beam must be saturated red, green, blue, cyan or magenta - sunlight is the only source here and it is warm white. Never for refraction. Never where a small, intimate object scale is wanted.
- **Answer-preservation risks:**
  - T6 - a solar mirror is genuinely specular; do not substitute a painted or brushed panel, which would scatter
  - T5 - state the sun's side and the facet's normal explicitly; a two-axis drive makes the incident direction ambiguous otherwise
  - T21 - the camera must not move; every position answer here is in image coordinates and a drifting camera destroys it
  - T32 - this scene is tens of metres across; a family whose abstract objects are small discs will look wrong at this scale

### OPTICS-27 - Observatory mirror-cell alignment

`observatory_mirror_cell_alignment` - `reflection`

- **Activity:** A night's collimation check in a small observatory: a narrow beam is sent down the tube onto a flat auxiliary mirror in its cell, and the return leg is walked onto the alignment target while the dome slit stands open.
- **Camera:** from a low three-quarter angle
- **Surface:** A painted steel dome floor - a segmented deck of plate with countersunk fixings and a repeating anti-slip grit coating, painted a dark grey that has polished to a sheen along the observer's path. Light lands as a broad dull sheen on the worn path and is swallowed by the grit elsewhere. Wear: a polished path arcing from the door to the eyepiece position, a chipped paint crescent at one plate joint, and a ring of grit worn smooth beneath the pier.
- **Surround:** A small observatory dome: the open slit showing a band of night sky, the telescope tube on its equatorial pier, a counterweight shaft at the low side, a cable drape running to a control alcove, and a red-filtered dome light on the wall.
- **Lighting:** Night. The dome's own red-filtered working light gives just enough ambient to read the deck; the alignment beam is the only bright source and the cold night air carries enough haze from the open slit to make both legs faintly visible.
- **Active object:** A near-white-cored alignment beam about 5 mm through, striking a 150 mm flat auxiliary mirror held in a three-point cell at the tube's lower end.
- **Construction features:**
  - the mirror cell's three adjustment screws with lock nuts on a triangular back plate, the classic collimation hardware
  - three retaining clips with cork pads holding the mirror's rim without stressing it
  - a bright sharp footprint where the beam meets the flat mirror, plus a fainter ghost from the cover glass in front of it
  - the tube's own construction around it: a rolled seam, a dew shield lip and a focuser drawtube with a knurled lock
- **Materials:** An aluminised flat is a true specular reflector with a very slightly cooler return than a silvered one - a real optical difference worth naming. The tube is satin-painted steel; the cork pads are matte tan; the deck grit is dead matte.
- **Use marks:**
  - a polished path arcing across the deck from the door to the eyepiece position
  - bright thread crests on the cell's three adjustment screws where they are always turned
  - a chipped paint crescent at one deck plate joint
- **Context props (all outside the task envelope):**
  - a counterweight on its shaft at the low side of the pier, well outside both beam legs
  - a cable drape running from the pier to the wall alcove, dressed low and away
  - a closed timber eyepiece box on a wall shelf behind the camera line
  - a folded dust cover hanging over the alcove rail
- **Colour carriers:**
  - **red** - a red alignment beam, the standard collimation source
  - **green** - a green alignment beam, used when the return must be seen at distance
- **Do not use when:** Reflection where precision is the whole point and the scene can be dark. NOT usable where more than two beam hues are needed. NOT usable where the tracked objects must be pale or brightly lit. Never for refraction - there is no transmitting body, and a brief must not invent one.
- **Answer-preservation risks:**
  - T6 - the flat must be an aluminised optical flat, not a decorative mirror, or the return scatters
  - T5 - name which side the incident beam arrives from and keep the source in air outside the cell
  - T25 - the dome's red working light is a coloured source; the brief must keep it off every tracked element or specify a neutral one
  - T30 - a dark scene needs an explicitly bright beam core, or the beam gate's value floor fails

### OPTICS-28 - Fabrication-shop splashback bounce

`fabrication_shop_splashback_bounce` - `reflection`

- **Activity:** A sheet-metal shop is proving a new polished splashback before it goes out: a line projector is bounced off the finished sheet onto a marking wall so the flatness and the reflected angle can both be checked in one pass.
- **Camera:** from the side at eye level
- **Surface:** A power-floated concrete shop floor, warm grey with a slight polish sheen in the traffic lanes and old oil ghosts soaked into the slab. Light reads as a broad soft sheen along the lanes and nothing elsewhere. Wear: two polished lanes where the pallet truck runs, a spall at a construction joint patched with grey filler, and swarf ground into the surface along the guillotine line.
- **Surround:** A fabrication shop: a guillotine with its backgauge at the left, a rack of steel sheet standing on edge behind, a folded pallet truck against the wall, and a roller shutter with a strip of daylight under it at the far end.
- **Lighting:** The shop's high-bay lamps are switched off over the test area and the shutter is down, leaving a cool grey ambient; airborne grinding dust makes the projected line and its bounce read clearly. The only bright thing in frame is the line itself.
- **Active object:** A near-white-cored projected line about 2 mm through striking a mirror-polished stainless sheet 1 m x 500 mm standing vertically in a sheet rack.
- **Construction features:**
  - the sheet's bright-annealed mirror face, with the rack's two nylon-faced supports visible at its lower edge
  - a folded 20 mm return edge along the sheet's top, breaking the mirror line where it turns
  - a bright hard footprint where the line meets the mirror face, and a second reflected line travelling away at the equal angle
  - the projector's magnetic base clamped to a steel upright, with its detented pivot and bubble vial
- **Materials:** A bright-annealed stainless mirror is a genuine specular reflector and shows the whole shop in it, which is what a brush finish could never do - the brief should say so, because a brushed sheet would scatter the line into a streak and lose the answer. Concrete is matte; the rack supports are white nylon.
- **Use marks:**
  - two polished lanes in the concrete where the pallet truck always runs
  - swarf ground into the slab along the guillotine line only
  - a nylon support compressed flat where the sheets always land
- **Context props (all outside the task envelope):**
  - a rack of steel sheets standing on edge behind, well outside the beam plane
  - a folded pallet truck parked against the wall at the far end
  - a lidded swarf bin beside the guillotine, off the beam path
  - a coiled air line hung high on a wall bracket
- **Colour carriers:**
  - **red** - a red line projector, the standard shop tool
  - **green** - a green line projector used where the line must carry across a bright shop
- **Do not use when:** Reflection off a large flat mirror surface in an industrial scene. NOT usable where more than two beam hues are needed. Not for refraction. Not where the ground must be dark: power-floated concrete is mid-grey and a mid-value tracked element will not separate from it.
- **Answer-preservation risks:**
  - T6 - specify a bright-annealed mirror finish explicitly; a brushed or satin stainless sheet scatters and there is no reflected ray
  - T5 - name the incident side; the equal-angle answer flips if the sheet's normal is read the other way
  - T22 - the mirror reflects the projector and the rack; the brief must forbid any second bright line appearing in the reflection
  - T23 - the sheet rack and air line must stay out of both beam legs

### OPTICS-29 - Museum periscope well mirror

`museum_periscope_well_mirror` - `reflection`

- **Activity:** A museum boat's periscope is being serviced before opening: a narrow beam is sent down the well onto the lower flat mirror so the return path can be checked against the eyepiece mark while the head is locked.
- **Camera:** from a low three-quarter angle
- **Surface:** A riveted steel deck plate in a submarine control space - a chequer-plate tread pattern over riveted seams, painted a hard grey that has worn bright on every raised diamond along the walking line. Light glints hard on each worn diamond over a matte painted field. Wear: bright bare metal on the tread diamonds beneath the periscope well, a rust weep at a rivet head, and paint built thick in the plate's corner welds.
- **Surround:** A preserved submarine's control room: a bulkhead of valve handwheels behind, an overhead run of lagged pipework, a folded canvas seat clipped to the frame, and a dim passage through the bulkhead door.
- **Lighting:** Low warm-neutral museum lighting from concealed strips at deck edge, deliberately dim; the service beam is far brighter than anything else, and a thin haze from the space's dehumidifier makes both legs faintly visible.
- **Active object:** A near-white-cored service beam about 6 mm through, striking a 120 mm flat mirror mounted at 45 degrees in the periscope's lower prism housing.
- **Construction features:**
  - the housing's bolted cover ring with a captive gasket and eight fasteners, one backed off for access
  - the mirror's kinematic mount: a slotted plate with two dowels and a spring plunger holding it against them
  - a bright, hard footprint where the beam meets the flat mirror, with a faint secondary ghost off the cover window
  - the well's own structure: a machined guide collar with a grease groove and a scored wear band from the tube
- **Materials:** A front-surface mirror in an instrument gives a single hard reflection with no ghost image, unlike a domestic mirror - a difference worth naming. Painted steel is matte with bright worn tread; brass fittings are warm and slightly tarnished.
- **Use marks:**
  - bright bare metal on the tread diamonds directly beneath the periscope well
  - a rust weep running from one rivet head down the painted plate
  - a scored wear band around the well's guide collar where the tube slides
- **Context props (all outside the task envelope):**
  - a bulkhead of valve handwheels behind, well outside the beam legs
  - a folded canvas seat clipped up against the frame at the far side
  - a lagged pipe run overhead and behind the camera line
  - a closed tool roll lying on the deck beyond the well
- **Colour carriers:**
  - **red** - a red service beam
  - **green** - a green service beam used when the return must be seen the length of the boat
- **Do not use when:** Reflection in a tight, dark, mechanical interior. NOT usable where more than two beam hues are needed, and NOT usable where a broad open working surface is required - this space is cramped by construction. Never for refraction.
- **Answer-preservation risks:**
  - T6 - specify a front-surface instrument mirror; a domestic mirror gives a double image and the second one can be mistaken for the answer ray
  - T5 - a 45-degree mount makes the incident side ambiguous; the brief must name it
  - T22 - polished brass and painted steel throw secondary glints that read as extra bright blobs; keep them out of the beam plane
  - T26 - a preserved boat is covered in plates and legends; ban every one explicitly

### OPTICS-30 - Lane-closure sighting mirror

`lane_closure_sighting_mirror` - `reflection`

- **Activity:** A night road crew is setting out a taper: a survey beam is bounced off a flat sighting mirror on a tripod so the line can be carried round the closed lane's bend without walking into live traffic.
- **Camera:** from a low three-quarter angle
- **Surface:** Worn asphalt carriageway, coarse-aggregate and mid-grey, with a white edge line partly polished away and a darker fuel-stained patch near the kerb. Wet from an earlier shower, it turns the road into a weak mirror in the traffic lanes and stays matte in the untrafficked strip. Wear: polished aggregate in the two wheel tracks, a patched trench across the lane with a raised lip, and grit banked along the kerb channel.
- **Surround:** A closed motorway lane at night: a run of cones tapering away, a kerb and grass verge to the left, a gantry silhouette ahead, and the glow of traffic passing in the open lanes beyond the cone line.
- **Lighting:** Night, no street lighting on this section; a low amber beacon on the works vehicle throws a slow sweep well behind the working area, and fine drizzle in the air makes both beam legs read. The survey beam is by far the brightest thing in frame.
- **Active object:** A near-white-cored survey beam about 4 mm through, striking a 200 x 150 mm flat first-surface sighting mirror on a survey tripod head.
- **Construction features:**
  - the tripod head's construction: a levelling base with three footscrews, a circular bubble and a centring clamp
  - the mirror's frame: a folded stainless surround with a hinged prop leg and a knurled tilt lock
  - a bright hard footprint where the beam meets the mirror face, with the reflected leg leaving at the equal angle into the drizzle
  - the tripod legs' sliding clamps with wing nuts, one leg extended further than the others on the road camber
- **Materials:** A first-surface survey mirror reflects once and cleanly; wet asphalt reflects too, but diffusely and only at grazing angles, which is a useful contrast for the brief to name. The tripod is anodised aluminium with bare-metal wear on the clamp jaws.
- **Use marks:**
  - polished aggregate in the two wheel tracks and nowhere else
  - bright bare metal on the tripod's clamp jaws where they always grip
  - grit banked along the kerb channel where the sweeper cannot reach
- **Context props (all outside the task envelope):**
  - a run of traffic cones tapering away along the lane, well outside both beam legs
  - a works vehicle parked on the hard shoulder far behind, with its beacon low in frame
  - a folded warning stand leaning against the kerb beyond the tripod
  - a coiled tape measure hooked on a tripod leg, below the beam plane
- **Colour carriers:**
  - **red** - a red survey beam
  - **orange** - the works beacon's amber, present in the scene but deliberately kept out of the beam legs
  - **green** - a green survey beam, preferred at night for visibility
- **Do not use when:** Reflection outdoors at night with a real reason for a mirror to exist. NOT usable where cyan, magenta, yellow or blue beams are needed. Never under a top-down camera. Not for a family whose objects must sit on a level surface: a carriageway has camber.
- **Answer-preservation risks:**
  - T6 - the mirror must be first-surface and flat; a convex traffic mirror would change every angle and is the obvious wrong choice this setting invites
  - T5 - state the incident side; the reflected leg's sense is the whole answer
  - T25 - the amber beacon is a strong coloured source; the brief must keep its sweep behind the working area and out of the beam legs
  - T22 - wet asphalt reflects the beam as a smeared second line at grazing angles; keep the beam plane high enough to avoid it

### OPTICS-31 - Ski-patrol heliograph signal

`ski_patrol_heliograph_signal` - `reflection`

- **Activity:** A patrol drill above the treeline: a flat signalling mirror on a stake is being aimed so its reflected flash lands on the hut's target board across the bowl, and the aim is walked until the flash sits on the mark.
- **Camera:** from a low three-quarter angle
- **Surface:** Wind-packed snow on an exposed shoulder - a hard, faintly rippled crust with sastrugi ridges running across the wind line, blue in the shadow troughs and blinding on the crests. Light reads as a broad white sheet with hard-edged ridge shadows and a fine sparkle where crystals catch. Wear: a boot-packed platform trodden flat around the stake, a ski-edge cut where a turn was made, and a wind scoop hollowed on the lee side of a rock.
- **Surround:** An alpine bowl above the treeline: a rock outcrop at the left, a marker pole line dropping away, the patrol hut small on the far ridge, and a hard blue sky with no cloud.
- **Lighting:** Hard direct high-altitude sun, neutral and intense, with a strong blue-shadow fill bounced off the snow. Ice crystals suspended in the air make the reflected flash visible for a short distance from the mirror.
- **Active object:** A reflected sun flash, a bright patch roughly 400 mm across at distance, thrown by a 100 x 75 mm flat signalling mirror clipped to a marker stake.
- **Construction features:**
  - the mirror's construction: a laminated flat plate with a central sighting aperture and a lanyard hole with a knotted cord through it
  - the stake clip: a sprung steel clamp with a rubber liner gripping the pole, with a wing screw
  - a bright hard landing patch on the hut's target board with a crisp penumbra
  - the marker stake's own detail: a spiral-wound fibreglass shaft with a moulded top cap and a wind-frayed flag tie
- **Materials:** A laminated signalling mirror is a genuine specular reflector; snow is the opposite, a near-perfect diffuser, and having both in one frame is the clearest possible demonstration of why a matte surface cannot throw a ray. The stake is matt fibreglass; the clamp liner is black rubber.
- **Use marks:**
  - a boot-packed platform trodden flat in the snow around the stake
  - a ski-edge cut in the crust where a turn was made beside the stake
  - a wind scoop hollowed on the lee side of the rock outcrop
- **Context props (all outside the task envelope):**
  - a rock outcrop at the left of frame, well outside the flash path
  - a line of marker poles dropping away down the bowl behind
  - a folded rescue sled staked flat on the snow far to one side
  - a coil of spare cord looped on the stake below the mirror clip
- **Colour carriers:**
  - **yellow** - the reflected sun flash itself, which reads as a hot gold spot against snow
- **Do not use when:** Reflection outdoors in the brightest possible scene. NOT usable where the beam must be a saturated hue other than the sun's own warm white. Never for refraction. Never for a family whose objects must be pale: snow is the brightest ground in this library and a pale element will disappear into it.
- **Answer-preservation risks:**
  - T6 - the mirror is specular and the snow is not; the brief must say the flash comes off the mirror only
  - T5 - state the sun's side and the mirror's normal or the reflected direction is undetermined
  - T30 - against snow, a light-valued tracked element has almost no separation; use dark or strongly saturated elements only
  - T22 - snow crystals throw a halo around the flash that can read as a larger blob than the answer patch

### OPTICS-32 - Field-kitchen aiming mirror

`field_kitchen_aiming_mirror` - `reflection`

- **Activity:** A demonstration solar cooker is being aimed at a village field kitchen: a flat hand mirror on a spike is used to walk a sun patch across the pot stand so the cooker's aim can be set before the pot goes on.
- **Camera:** from a low three-quarter angle
- **Surface:** A swept earth compound floor - fine dry clay-dust beaten hard by use, ochre-brown and completely matte, holding the arc marks of the morning's sweeping. Light lands with no highlight and a very soft shadow edge. Wear: a hard polished ring where the pot stand always sits, a swept fan pattern radiating from the doorway, and ash trodden pale into the surface near the hearth.
- **Surround:** An open compound beside a cookhouse: a mud-plastered wall with a low doorway, a woven reed screen on one side, a water pot on a stand in the shade, and open scrub beyond the compound edge.
- **Lighting:** Hard mid-morning sun, neutral and high, with a strong warm bounce from the earth floor that the brief must acknowledge; dust raised by sweeping makes the reflected patch's path faintly visible for a short distance.
- **Active object:** A reflected sun patch roughly 250 mm across, thrown by a 200 x 150 mm flat aiming mirror clipped to a driven wooden spike beside the cooker.
- **Construction features:**
  - the mirror's construction: a flat plate in a simple folded tin surround with a hooked hanger and a punched lanyard hole
  - the spike's cleft top, wedged to grip the mirror's surround and bound with a turn of wire
  - a bright, sharply bounded sun patch on the pot stand's ring, brighter than the sunlit floor around it
  - the pot stand's own construction: three forged legs riveted to a ring, with one leg set on a flat stone to level it
- **Materials:** A flat tin-framed mirror is a real specular reflector; beaten earth is a total diffuser, so the patch reads as a distinctly brighter disc rather than as a colour change. The forged stand is dark and scaled; the tin surround is dull with bright fold crests.
- **Use marks:**
  - a hard polished ring in the earth where the pot stand always sits
  - a swept fan pattern radiating from the doorway and stopping at the hearth
  - ash trodden pale into the floor immediately around the hearth stones
- **Context props (all outside the task envelope):**
  - a water pot on a low stand in the wall's shade, well outside the patch path
  - a woven reed screen standing at the compound's far side
  - a bundle of kindling stacked against the mud wall beyond the hearth
  - a lidded enamel pot resting on a flat stone beside the doorway
- **Colour carriers:**
  - **yellow** - the reflected sun patch, read as a warm gold disc against ochre earth
- **Do not use when:** Reflection in a warm, domestic, outdoor setting. NOT usable where a saturated non-solar beam hue is needed. NOT usable where a cool or neutral ambient is required: an earth floor bounces strongly warm. Never for refraction.
- **Answer-preservation risks:**
  - T6 - the aiming mirror must be FLAT; a parabolic cooker dish is curved and would change every angle, and it is the obvious wrong thing to reach for here
  - T5 - name the sun's side and the mirror's normal
  - T25 - the ochre bounce warms everything; only use this setting when the beams are the only tracked colours
  - T29 - do not let the pot stand be the only clean, swept, brightly lit object in frame

### OPTICS-33 - Platform-end driver's mirror

`platform_end_drivers_mirror` - `reflection`

- **Activity:** A depot is re-aiming a driver's mirror at a curved platform end: a beam is bounced off the flat mirror onto a target chalked on the platform face, and the mount is adjusted until the reflection lands on the mark.
- **Camera:** from the side at eye level
- **Surface:** A cast-concrete platform coping with a tactile studded edge strip and a worn yellow line set back from it - pale grey aggregate concrete, matte, with the studs polished smooth on their crowns. Light picks out each stud crown as a small hard glint over an otherwise flat field. Wear: polished stud crowns along the boarding zone only, a chipped coping arris where a step has struck it, and a dark rain-shadow stripe under the canopy edge.
- **Surround:** A quiet depot platform end: a canopy on cast columns behind, a running-in board bracket with its board removed, a buffer stop at the platform end, and stabled stock on the adjacent road.
- **Lighting:** Grey overcast daylight under the canopy, soft and neutral, with the platform end open to the sky; light drizzle in the air makes the two beam legs faintly readable without fogging the scene.
- **Active object:** A near-white-cored beam about 5 mm through, striking a 300 x 200 mm flat driver's mirror on a tubular platform-end mount.
- **Construction features:**
  - the mount's construction: a galvanised tube post with a bolted saddle clamp, a ball joint and a lock nut
  - the mirror's frame: a pressed steel surround with a drainage slot in the bottom edge and a hinged hood over the top
  - a bright hard footprint where the beam meets the flat face, with the reflected leg leaving at the equal angle toward the coping
  - a chalked cross target on the platform face, drawn freehand with a broken line where the concrete is pitted
- **Materials:** A flat driver's mirror is specular and gives one clean image; concrete is a total diffuser. The galvanised post is spangled; the hood's underside carries a dark soot film from passing stock.
- **Use marks:**
  - polished stud crowns along the boarding zone only
  - a chipped coping arris where a step has struck it
  - soot filming the underside of the mirror hood where stock passes
- **Context props (all outside the task envelope):**
  - a buffer stop at the platform end, well beyond the beam legs
  - a canopy column standing behind the mount, out of both legs
  - an empty running-in board bracket high on the canopy, with no board in it
  - a stack of two rail-clip crates against the back wall, far from the target
- **Colour carriers:**
  - **red** - a red alignment beam
  - **green** - a green alignment beam, chosen for daylight visibility
- **Do not use when:** Reflection outdoors in a transport scene under flat daylight. NOT usable where more than two beam hues are needed. Not for refraction. Not for a family that needs a dark scene: this one is deliberately grey and even.
- **Answer-preservation risks:**
  - T6 - the mirror must be flat; a real platform mirror is sometimes convex, and a convex one changes every angle
  - T5 - state the incident side explicitly
  - T26 - a station is full of lettering: the running-in board must be absent, and every sign, number and legend banned
  - T22 - wet concrete and the stabled stock's glazing throw secondary glints; keep them out of the beam plane

### OPTICS-34 - Tidal rock-pool still mirror

`tidal_rock_pool_still_mirror` - `reflection`

- **Activity:** A dawn survey on a rock shore: with the pool dead calm at slack water, a narrow survey beam is bounced off the water surface onto a chalked mark on the cliff so the shot can be carried without crossing the pool.
- **Camera:** from a low three-quarter angle
- **Surface:** A wet riven slate ledge around a still rock pool - cleft slate with irregular facets, blue-grey with rust banding, mirror-wet at the pool edge and drying matte higher up. Light returns hard specular patches from the wet facets and nothing from the dry ones. Wear: a barnacle band exactly at the tide line, a smooth scoured channel where the ebb always drains, and weed collected in one deep crevice.
- **Surround:** A rock shore at dawn: a low cliff face behind with a chalked survey mark, a scatter of boulders, the sea flat calm beyond the ledge, and a pale unbroken sky.
- **Lighting:** Low pre-sunrise light from a clear sky, cool and even, with no direct sun yet - which is what keeps the pool glassy and the ledge readable at once. Sea haze makes the beam legs faintly visible.
- **Active object:** A near-white-cored survey beam about 4 mm through, striking the flat still surface of a rock pool roughly 1.5 m across, which is acting as the mirror.
- **Construction features:**
  - the pool's surface as an optical element: dead flat, holding an inverted image of the cliff, broken only at the rim where weed touches it
  - a visible surface footprint where the beam strikes, with a much weaker refracted leg continuing down into the pool - the giveaway that this mirror is a water surface
  - the survey staff's construction at the frame edge: a sectioned pole with a locking collar and a rubber foot wedged in a crevice
  - a barnacle band around the pool rim marking the tide line exactly
- **Materials:** A still water surface is a genuine specular reflector, but a partial one - some light goes through, and the brief must name that second weak leg or it will look like an error. Wet slate is specular in patches; dry slate is matte.
- **Use marks:**
  - a barnacle band exactly at the tide line around the pool rim
  - a smooth scoured channel in the slate where the ebb always drains
  - weed collected in one deep crevice and nowhere else
- **Context props (all outside the task envelope):**
  - a survey staff wedged in a crevice at the ledge's far side, outside both beam legs
  - a scatter of rounded boulders beyond the pool, in the background band
  - a coiled length of marker line looped over a rock spur at the far end
  - a closed sample pot standing in a dry hollow well away from the pool
- **Colour carriers:**
  - **red** - a red survey beam
  - **green** - a green survey beam
- **Do not use when:** Reflection off a natural mirror, outdoors, in a genuinely wild setting - the least manufactured scene in this group. NOT usable where the reflector must be total: a water surface transmits part of the beam. NOT usable when the wind is part of the story; the pool must be dead calm. Never under a top-down camera.
- **Answer-preservation risks:**
  - T6 - a water surface reflects specularly only while it is still; any ripple scatters the ray, so the brief must state dead-calm slack water
  - T5 - a water surface both reflects and refracts; the brief must name which leg is the answer and keep the weak transmitted leg out of the tracked hue
  - T22 - the pool mirrors the whole cliff, so anything bright placed behind the camera will appear in the water as a second object
  - T27 - tide and drip keep the surface changing; keep the clip short and the elements off the water

---

## Illumination-sequence

### OPTICS-35 - Ghat-step diya row

`ghat_step_diya_row` - `illumination-sequence`

- **Activity:** A festival evening on a river ghat: a row of clay oil lamps has been set along one step and is being lit in a pattern, so at any moment some are burning and some still stand cold.
- **Camera:** from a low three-quarter angle
- **Surface:** A dressed sandstone ghat step, warm buff and utterly matte, its tread dished along the walking line and a shallow water channel cut at one end. Light rakes it hard from the lamps themselves, so each lamp sits in its own pool of warm bounce with dark stone between. Wear: a dished hollow worn along the centre of the tread, a rounded nosing where feet have broken the arris, and old wax and oil stains sunk darker into the stone at the regular lamp positions.
- **Surround:** A river ghat at dusk: further steps dropping to the water below, a stone parapet with a rope-rubbed lip, the dark river beyond, and temple wall and eaves rising behind.
- **Lighting:** Last blue light from the sky, clearly cooler than the flames, plus the lamps themselves. The contrast between a cold clay lamp in blue shade and a burning one with a gold flame and a warm bounce on the stone is what makes lit-versus-unlit unmistakable.
- **Active object:** A terracotta diya - a pinched open oil lamp about 70 mm across and 25 mm deep - with a cotton wick lying in the pinched lip, one per position along the step.
- **Construction features:**
  - a pinched spout at the rim where the wick rests, formed by the potter's fingers and slightly asymmetric on every lamp
  - a thrown foot ring on the underside, wider on some lamps than others
  - a shallow oil well with a visible meniscus and a floating wick tip
  - a soot collar blackening the rim only at the spout, absent on the unlit lamps - the single clearest lit/unlit tell
- **Materials:** Low-fired terracotta is porous, matte and warm, and it darkens visibly where oil has soaked into the rim - a real material behaviour. The flame is a genuine emitter with a bright core and a dark wick shadow beneath it. UNLIT appearance: the same lamp, oil-filled, wick pale and unsooted, sitting in cool blue shade.
- **Use marks:**
  - a soot collar at the spout of the lamps that have been lit before
  - oil darkening soaked into the stone at the regular lamp positions
  - a rounded nosing where the step's arris has been broken by feet
- **Context props (all outside the task envelope):**
  - a lidded oil tin standing on the step above, well behind the lamp row
  - a small brass water pot at the parapet foot, off the tread
  - a bundle of spare wicks tied with thread, resting on the step above
  - a moored flat-bottomed boat far below at the water's edge
- **Colour carriers:**
  - **red** - the glowing wick ember visible when a lamp has just been snuffed
  - **orange** - the flame's own body, which is a deep orange at the base of the wick
  - **yellow** - the flame's hot upper core and the gold bounce it throws on the terracotta - the natural home for an abstract lit-lamp hue around 24 to 36
- **Do not use when:** Lamp-state sequences along a row where the lamps may be flames. NOT usable where the lit colour must be green, cyan, blue or magenta - a flame is warm and nothing else. Never in a bright scene: a lit diya in daylight is indistinguishable from an unlit one. Not for a family whose objects must move.
- **Answer-preservation risks:**
  - T15 - the lit hue is a flame's, so only the warm end of the gamut exists here; check the abstract's lamp hue first
  - T25 - the flames themselves are strong coloured sources that warm the stone around them; nothing else hue-identified may sit near the row
  - T29 - the unlit lamps must be as clean and as well made as the lit ones, and the soot collar must NOT correlate with which lamps the rule selects
  - T27 - a real flame flickers continuously, which a settle check can read as motion; specify still air

### OPTICS-36 - Dressing-room globe run

`dressing_room_globe_lamp_run` - `illumination-sequence`

- **Activity:** An electrician is testing a rebuilt dressing-room lamp run before a get-in, switching individual globes so the row can be checked one position at a time.
- **Camera:** from the side at eye level
- **Surface:** A painted timber lamp surround - a flat 120 mm-wide bead-edged frame in many coats of cream gloss, the mouldings softened by repainting and every lamp holder set into a drilled seat. Gloss paint returns a long soft highlight along each moulding. Wear: a yellowed halo of scorched paint around the hottest holder seats, a chipped bead edge at the corner where the frame is knocked, and finger grime darkening the paint below each holder.
- **Surround:** A theatre dressing room: a mirror set within the lamp surround, a rail of empty hangers on the far wall, a folded screen in the corner, and a closed door with a hook and a hanging cloth.
- **Lighting:** The room's own overhead light is off for the test - which is precisely why lit reads unambiguously - leaving a dim cool spill from the corridor under the door. Each lit globe is then the only local source and throws a clear warm pool onto the cream frame.
- **Active object:** A clear-envelope tungsten globe lamp, 60 mm diameter with a 45 mm neck, screwed into a porcelain holder at 200 mm centres along the surround.
- **Construction features:**
  - a visible coiled filament suspended on two support wires inside the clear envelope, which is what makes lit and unlit read from across a room
  - a glass pip on the envelope's crown where it was sealed off
  - a ribbed porcelain holder with two brass terminal screws visible at its base
  - a shallow drilled seat in the frame for each holder, with a thin bead of old paint pushed up around it
- **Materials:** Clear glass plus a tungsten filament is the most legible emitter in this library: unlit it is a transparent shell with a grey coil, lit it is a blinding point with a warm halo. Cream gloss paint is specular along the mouldings; porcelain is matte white. UNLIT appearance: a clear envelope with a dull grey filament and no halo.
- **Use marks:**
  - yellowed scorched paint in a halo around the holder seats that run hottest
  - finger grime darkening the paint directly below each holder
  - a chipped bead edge at the frame corner that gets knocked
- **Context props (all outside the task envelope):**
  - a rail of empty wooden hangers on the far wall, well clear of the lamp run
  - a folded three-panel screen standing in the corner
  - a closed cardboard lamp carton on the floor below the surround, outside the row
  - a cloth hanging on the door hook behind the camera line
- **Colour carriers:**
  - **red** - a red lacquered globe substituted into one holder, a real theatrical fitting
  - **orange** - a dimmed globe, which runs visibly oranger as the filament cools
  - **yellow** - the tungsten filament's own warm gold, the archetypal lit-lamp hue
  - **green** - a green lacquered globe from the same range
  - **blue** - a blue lacquered globe from the same range
- **Do not use when:** Lamp-state sequences along a straight, evenly spaced row seen from eye level - the closest natural analogue in this library to an abstract row of lamps. Never in a bright scene. Not for top-down cameras. Not for any family whose objects must move or rest on a surface.
- **Answer-preservation risks:**
  - T15 - lacquered globes exist across much of the gamut but cyan and magenta are unusual; check the abstract's hue before committing
  - T29 - every holder must be equally clean and every globe the same type, or the scene tells you which lamps matter
  - T25 - a lit tungsten globe warms the cream paint around it; keep any other identity-coloured element off the surround
  - T22 - the mirror inside the surround will show the whole row again; the brief must crop or angle it so the reflected lamps cannot be counted as extra objects

### OPTICS-37 - Runway lead-in light bar

`runway_lead_in_light_bar` - `illumination-sequence`

- **Activity:** A night maintenance check at a small airfield: a lead-in bar's fittings are being switched individually from the pit so a technician can see which units in the row are firing.
- **Camera:** from a low three-quarter angle
- **Surface:** Grooved runway-end asphalt with painted threshold bars - dark aggregate with transverse saw-cut grooving that catches each lamp as a row of short bright dashes, and thick thermoplastic paint standing slightly proud. Wear: rubber deposit smeared darker on the touchdown side, a paint edge peeled back where a snowplough has caught it, and grass seeded into a crack at the shoulder.
- **Surround:** A small airfield at night: unlit grass shoulder either side, a wind sock on its mast in silhouette, a low fence line beyond, and the dark shape of a hangar far down the field.
- **Lighting:** Full dark with no ambient except a faint sky glow on the horizon; the lamps are the only sources. A slight ground mist makes each lit fitting throw a visible short cone, which is what separates a lit unit from an unlit one at a glance.
- **Active object:** An elevated frangible runway light fitting about 350 mm tall with a 120 mm cylindrical lens ring, set in a row at 3 m centres on the threshold bar.
- **Construction features:**
  - a die-cast body with circumferential cooling ribs, the ribs catching the neighbouring lamp's light even when this one is dark
  - a frangible coupling at the base, a visibly narrower waisted section designed to shear
  - a cylindrical lens ring that emits all round, so a lit unit glows as a band and not as a spot
  - a base can set flush in the pavement with four visible bolt heads and a sealant fillet around it
- **Materials:** Die-cast aluminium is matte and pale grey; the lens ring is moulded and prismatic, dark and glassy when unlit, an even saturated band when lit. UNLIT appearance: a grey ribbed body with a dark glassy ring, catching only the reflected light of its neighbours.
- **Use marks:**
  - rubber deposit smeared across the asphalt on the touchdown side of the bar only
  - a peeled paint edge where a snowplough blade has caught the thermoplastic
  - grass seeded into an open crack at the pavement shoulder
- **Context props (all outside the task envelope):**
  - a wind sock on its mast in silhouette at the field edge, far behind the row
  - an open pit cover with its lifting key laid beside it, well off the bar
  - a low fence line running across the background
  - a hangar shape far down the field, in the distant background band
- **Colour carriers:**
  - **red** - runway-end lamps, which are red by international rule
  - **yellow** - the warm-white lead-in fittings, which read gold in ground mist
  - **green** - threshold lamps, green by the same rule
  - **blue** - taxiway edge lamps, mandated blue - the strongest reason for a blue lamp anywhere in this library
- **Do not use when:** Lamp-state sequences outdoors in full dark along a long, regular row. NOT usable where orange, cyan or magenta lamps are needed - aerodrome lighting colours are fixed by international rule. Never in daylight. Not for a family whose objects must be handled or moved.
- **Answer-preservation risks:**
  - T15 - aerodrome lamp colours are mandated and position-bound; do not reassign them, and check the abstract's hue first
  - T26 - airfields are covered in painted designators and signage; ban every character, number and sign explicitly
  - T25 - ground mist spreads each lamp's colour into the air around it, so two adjacent lamps of different colours will tint each other
  - T32 - a 3 m lamp spacing is a very wide scene; confirm the abstract's row spacing scales to it

### OPTICS-38 - Quay-wall leading lights

`quay_wall_leading_lights` - `illumination-sequence`

- **Activity:** A harbour authority is testing a rebuilt row of quay-wall lights at dusk, energising them one position at a time so a boat in the channel can confirm which units are visible from the approach.
- **Camera:** from the side at eye level
- **Surface:** A granite quay wall in coursed masonry with a rubbing strip of hardwood bolted along it, the stone pale grey and matte and the strip dark with tar. Light from each fitting throws a hard bracket shadow up the stone. Wear: a green-black weed band at the tide line, rust tears running from every bolt head, and the rubbing strip crushed and splintered where the boats come alongside.
- **Surround:** A working harbour at dusk: the channel water below, mooring rings set into the wall, a ladder recessed into the masonry, fishing boats rafted up beyond, and hills darkening across the water.
- **Lighting:** Late dusk with a cool even sky; the fittings are the only warm sources and each throws a clear pool and a hard shadow onto the stone. The colour contrast between cool sky and warm fitting is what makes lit unmistakable.
- **Active object:** A cast bulkhead light with a 200 mm domed lens in a caged bracket, mounted at 2 m centres along the wall.
- **Construction features:**
  - a hinged wire guard cage over the lens with a knurled catch, which throws a bar shadow across the lit pool
  - a cast body with a screwed-on back plate and two bolt bosses standing off the stone on packing washers
  - a glass dome with a moulded fluting that breaks the source into a ring of lobes on the masonry
  - a rubber cable gland at the base with a drip loop of armoured cable below it
- **Materials:** Cast aluminium gone chalky with salt; the glass dome is glassy dark when unlit, evenly bright when lit. Granite is matte. UNLIT appearance: a dark dome inside a bright cage, catching only skylight.
- **Use marks:**
  - salt bloom whitening the cast body on the seaward side only
  - rust tears running from every bolt head down the stone
  - the hardwood rubbing strip crushed and splintered at the berthing positions
- **Context props (all outside the task envelope):**
  - a mooring ring set into the wall between two fittings, below the lamp line
  - a recessed ladder in the masonry at the far end of the wall
  - a coil of mooring rope on the quay edge above, out of the lit band
  - rafted fishing boats in the background beyond the wall
- **Colour carriers:**
  - **red** - a port-hand sector lens, red by navigational rule
  - **yellow** - the warm-white bulkhead fittings, which read gold against a dusk sky
  - **green** - a starboard-hand sector lens, green by the same rule
- **Do not use when:** Lamp-state sequences outdoors at dusk along a wall. NOT usable where orange, cyan, blue or magenta lamps are needed - navigational lamp colours are red, green and white. Never under a top-down camera. Not for a family with objects that must rest on a horizontal surface.
- **Answer-preservation risks:**
  - T15 - navigational colours are mandated; do not invent a magenta harbour light
  - T25 - a dusk sky is cool and the lamps warm; specify the sky as neutral or every measured hue shifts
  - T22 - still harbour water below will mirror the whole row, producing a second set of lamps; crop the water out or the count is wrong
  - T29 - all fittings must be equally corroded; a shinier fitting reads as the selected one

### OPTICS-39 - Carousel rounding-board lamps

`carousel_rounding_board_lamps` - `illumination-sequence`

- **Activity:** An engineer is testing the lamp circuits on a restored carousel before opening: with the ride stopped, individual lamps along the rounding board are switched so each position can be checked.
- **Camera:** from a low three-quarter angle
- **Surface:** A painted and gilded rounding board - a curved timber fascia in cream and deep green enamel with raised gesso scrollwork and water-gilded highlights, each lamp seated in a turned timber boss. Enamel is high gloss and mirrors the lamps; gilding throws a warm broken sheen. Wear: gilding rubbed through to the red bole on the scroll crests, a crazed enamel network in the most sun-exposed section, and a chipped boss where a lamp has been over-tightened.
- **Surround:** A fairground at dusk: the carousel's centre pole and mirrored panels behind, wooden horses standing on their poles, a low picket rail around the ride, and a grass field with a closed booth beyond.
- **Lighting:** Dusk with the fairground's other rides dark; the carousel's own lamps are the only sources, throwing hard little pools onto the gesso relief and raking across the gilding so the scrollwork reads.
- **Active object:** A clear round festoon lamp about 45 mm in diameter in a turned timber boss, set at 180 mm centres along the curve of the rounding board.
- **Construction features:**
  - a turned timber boss with a beaded collar around each lamp, so the lamp sits proud of the fascia
  - raised gesso scrollwork between the lamps, catching each lit lamp on its crest
  - a brass lampholder with a visible screw thread and two terminal tails disappearing into a drilled hole
  - the fascia's curvature, which makes the row read as an arc rather than a straight line - the detail that says carousel
- **Materials:** High-gloss enamel over gesso relief gives a surface with both mirror and matte behaviour at once; water gilding is a broken warm sheen, not a chrome mirror. UNLIT appearance: a clear glass ball with a dull filament, reflecting the dusk sky.
- **Use marks:**
  - gilding rubbed through to the red bole on the crests of the scrollwork
  - a crazed enamel network in the section that faces the afternoon sun
  - a chipped timber boss where a lamp has been over-tightened
- **Context props (all outside the task envelope):**
  - two carved horses standing on their poles behind the board, well inside the ride
  - a mirrored centre panel visible between them, angled away from the lamp row
  - a low picket rail running across the foreground below the board
  - a closed timber booth in the field beyond the ride
- **Colour carriers:**
  - **red** - a red lacquered festoon lamp, standard fairground stock
  - **orange** - a dimmed circuit running visibly oranger
  - **yellow** - the clear festoon lamps' warm tungsten gold
  - **green** - a green lacquered lamp from the same set
  - **cyan** - an aqua lacquered lamp, present in full-rainbow fairground strings
  - **blue** - a blue lacquered lamp
  - **magenta** - a pink lacquered lamp
- **Do not use when:** Lamp-state sequences along a curved row where the full lamp gamut is available. Never in daylight. Not under a top-down camera. Not for any family requiring a straight, evenly spaced row in image coordinates: the fascia curves, and a curve can break a positional rule.
- **Answer-preservation risks:**
  - T15 - lacquered fairground lamps do span the gamut, which makes this one of the few illumination settings that can carry cyan and magenta
  - T22 - the carousel's mirrored panels duplicate every lamp; the brief must angle them away or the lamp count is wrong
  - T29 - the gilding wear must not be heavier at the lamps the rule selects
  - T26 - fairground fascias are traditionally lettered; ban all lettering and scroll ornament that resembles characters

### OPTICS-40 - Chapel votive candle rack

`chapel_votive_candle_rack` - `illumination-sequence`

- **Activity:** A verger is preparing a side chapel before a service: votive lights in their coloured glass cups are being lit along the rack in a set pattern, leaving the rest cold.
- **Camera:** from the side at eye level
- **Surface:** A wrought-iron votive rack with a pierced sheet-iron drip shelf, blackened and matte, each cup standing in a shallow pressed dish. The iron returns almost nothing; every highlight in frame belongs to glass or flame. Wear: wax built into hard pale drifts in the corners of the drip shelf, a rust bloom where wax has been scraped down to bare metal, and a polished bar on the front rail where hands rest.
- **Surround:** A stone side chapel: a plastered wall with a recessed niche behind, a worn flagstone floor, a timber prayer rail, and a leaded window admitting the last cool daylight.
- **Lighting:** Last cool daylight through the leaded window, plus the flames. The colour contrast is stark - a cold unlit glass cup against a burning one that fills its own glass with saturated light - which is exactly the unambiguous lit/unlit read this class needs.
- **Active object:** A votive light in a coloured glass cup, 70 mm tall by 60 mm across, standing in a pressed iron dish on the rack, one per position.
- **Construction features:**
  - a moulded glass cup with a slightly uneven hand-finished wall and a thickened base ring
  - a pooled wax disc inside with a black wick stub standing in it
  - a soot bloom on the upper inside wall of the cups that have burned before
  - a pressed dish seat with a raised lip that holds each cup upright and catches its drips
- **Materials:** Coloured glass around a flame is a genuine emitter-plus-filter: the cup goes from a dark, almost black object when cold to a solid saturated lantern when lit, which no painted object can imitate. Blackened iron is dead matte; the stone floor is chalky. UNLIT appearance: a dark glass cup with a pale wax disc and an unsooted wick.
- **Use marks:**
  - hard pale wax drifts built into the corners of the drip shelf
  - a rust bloom where wax has been scraped down to bare metal
  - a polished bar along the front rail where hands rest
- **Context props (all outside the task envelope):**
  - a lidded taper box standing on the flagstones beside the rack, outside the cup row
  - a timber prayer rail in the foreground, below the lamp line
  - a shallow niche in the plaster behind, empty
  - a folded cloth over the rack's end upright, clear of the cups
- **Colour carriers:**
  - **red** - a ruby votive glass, the most traditional colour of all
  - **orange** - an amber votive glass
  - **yellow** - a straw-gold votive glass
  - **green** - an emerald votive glass
  - **cyan** - a turquoise votive glass, a stock devotional-glass colour
  - **blue** - a cobalt votive glass
  - **magenta** - a rose votive glass
- **Do not use when:** Lamp-state sequences where the lit colour must span the full gamut - the coloured glass carries the hue, so this is one of the few illumination settings that can serve a cyan or magenta family. Never in a bright scene. Not for top-down cameras.
- **Answer-preservation risks:**
  - T15 - the hue lives in the glass, not the flame, so it is stable and legible; but a cold cup reads very dark and may fall under the tracker's value floor
  - T25 - the flames warm the plaster behind; keep other identity-coloured elements off the wall
  - T27 - flames flicker; specify still air or a settle check may read motion
  - T29 - all cups must be equally sooted; soot must not mark out the rule-selected positions

### OPTICS-41 - Trench-guard road lamps

`trench_guard_road_lamps` - `illumination-sequence`

- **Activity:** A street gang is closing down for the night: battery danger lamps are being clipped along the trench barrier and switched on in turn, so at any moment part of the run is lit and part is not.
- **Camera:** from a low three-quarter angle
- **Surface:** A footway of concrete flags beside an open trench, mid-grey and matte with worn arrises and a sand-bedded joint pattern; the trench edge is cut clean through the flags and spoil is boarded back. Each lit lamp throws a hard shadow of the barrier feet across the flags. Wear: a polished path along the pedestrian line, a cracked flag lifted slightly proud at the trench edge, and dried mud tracked out from the excavation in a fan.
- **Surround:** A suburban street at dusk: parked cars at the kerb beyond the barrier, a hedge and garden wall behind the footway, a lamp column standing dark, and house frontages in shadow.
- **Lighting:** Dusk with the street lighting not yet on - which is exactly why the gang is checking the lamps - so the danger lamps are the brightest things in frame. A cool even sky gives enough ambient to read the flags and the barrier without washing out the lamps.
- **Active object:** A battery road-danger lamp, a 180 mm moulded lens dome on a 150 mm base, clipped to the top rail of a plastic barrier at roughly 1 m centres.
- **Construction features:**
  - a moulded prismatic lens dome with vertical flutes, which fans the source into a ring of bright lobes when lit
  - a spring clip on the base that grips the barrier's top rail, with a visible moulded hinge
  - a hinged battery hatch with a captive latch and a perished rubber gasket
  - a recessed rocker switch in the base, sitting proud on the lamps that are on
- **Materials:** The lens dome is dark amber and glassy when unlit, a solid glowing dome when lit - a very clear binary. The barrier is matte moulded plastic; the flags are matte concrete. UNLIT appearance: a dull amber dome with visible internal flutes and no glow.
- **Use marks:**
  - mud splashed up the barrier feet only on the trench side
  - a perished, cracked gasket on the battery hatch of the oldest lamp
  - dried mud tracked out from the excavation in a fan across the flags
- **Context props (all outside the task envelope):**
  - a stack of spare barrier sections leaning against the garden wall, behind the run
  - a lidded tool bucket standing on the flags beyond the last lamp
  - a coil of hazard tape on the barrier's end upright, off the lamp line
  - a dark street lamp column standing at the kerb beyond
- **Colour carriers:**
  - **red** - a red lamp used to close the end of a run, a real and standard variation
  - **orange** - the amber lens of a road-danger lamp, which is what the standard specifies
  - **yellow** - a warmer amber lens on an older fitting in the same run
- **Do not use when:** Lamp-state sequences outdoors in a street setting with a straight, evenly spaced row. NOT usable where green, cyan, blue or magenta lamps are needed - road-danger lamp colours are amber and red. Never in full daylight.
- **Answer-preservation risks:**
  - T15 - the amber/red palette is regulatory; check the abstract's lamp hue before choosing this setting
  - T26 - streets are full of signage and plates; ban every sign, number plate and painted legend explicitly, including on the parked cars
  - T24 - parked cars carry amber indicators and red rear lamps of the same hue as the task lamps; the brief must specify them dark and distant
  - T29 - all lamps must be equally weathered; the newest-looking lamp must not be the answer

### OPTICS-42 - Lamp-room charging rack

`colliery_lamp_room_charging_rack` - `illumination-sequence`

- **Activity:** End of shift in a lamp room: cap lamps are being returned to the charging rack, and the ones that have taken charge are switched on briefly along the row to prove them before the next shift draws them.
- **Camera:** from the side at eye level
- **Surface:** A galvanised steel charging rack face with punched lamp seats in a straight row, each seat with two spring contacts, backed by a run of trunking. Spangled zinc, semi-matte, with the seats polished bright by repeated insertion. Wear: mirror-bright rings around each seat where lamp bodies rub, a scorched brown patch on the trunking below one seat, and grime packed into the punch burrs on the underside.
- **Surround:** A pit lamp room: a brick-lined wall painted cream to shoulder height, a wire-mesh cage door standing open, a row of empty coat pegs on the back wall, and a stone-flagged floor with a drain channel.
- **Lighting:** A single deep-shaded pendant over the aisle, well above and behind the rack, giving a cool pool that leaves the seats in shade. A lit cap lamp is far brighter than the ambient, so the binary reads instantly.
- **Active object:** A miner's cap lamp - a 100 mm reflector head with a hard glass lens on a 250 mm battery body - seated in the rack at 150 mm centres.
- **Construction features:**
  - a polished dished reflector behind the lens, visible as a bright bowl even when the lamp is off
  - a screw-clamped lens ring with a compressed rubber sealing gasket standing slightly proud
  - an armoured coiled cord from the head down into the battery body, with a strain-relief boot
  - a moulded battery body with a keyed lug that only fits its seat one way, and two brass contact studs on its base
- **Materials:** Glass-and-reflector lamps read as a bright bowl when off and a blinding disc when on; galvanised zinc is spangled and semi-matte; the moulded battery bodies are matte and scuffed. UNLIT appearance: a dark lens over a bright dished reflector, seated square in its socket.
- **Use marks:**
  - mirror-bright rings around each rack seat where the lamp bodies rub
  - a scorched brown patch on the trunking below the seat that runs hottest
  - coal dust ingrained in the moulding seams of the battery bodies and nowhere else
- **Context props (all outside the task envelope):**
  - a row of empty coat pegs on the back wall, above and behind the rack
  - a wire-mesh cage door standing open at the aisle end
  - a lidded parts bin on the floor beneath the rack, below the lamp line
  - a drain channel running across the flagstones in the foreground
- **Colour carriers:**
  - **red** - a red-lensed lamp kept for rear marking, a real variant in the same rack
  - **yellow** - the cap lamps' warm white beam, which reads gold in the dusty air of a lamp room
  - **green** - a green-lensed inspection lamp, the other stock variant
- **Do not use when:** Lamp-state sequences along a straight industrial row seen from eye level. NOT usable where orange, cyan, blue or magenta lamps are needed. Not for top-down cameras. Not for families needing an open working surface.
- **Answer-preservation risks:**
  - T15 - the lit colour is essentially white-gold; check the abstract's hue and reject this setting if it needs a cool colour
  - T30 - the unlit lamps are dark and only weakly saturated; the brief must keep the rack bright enough that unlit seats still read as objects
  - T26 - lamp rooms are covered in numbers and check tallies; ban all of them
  - T22 - a polished reflector catches the neighbouring lamp and can look lit; specify reflectors angled slightly down

### OPTICS-43 - Cinema aisle step lights

`cinema_aisle_step_lights` - `illumination-sequence`

- **Activity:** A projectionist is testing the aisle lighting circuits between showings, switching step lights one riser at a time so the run can be checked from the back of the auditorium.
- **Camera:** from a low three-quarter angle
- **Surface:** A carpeted auditorium aisle with cast-metal step nosings - a dark patterned wool carpet that kills every highlight, and brass nosings worn bright along their crowns. Light from each step fitting lays a soft fan on the tread below it and a hard glint along the nosing. Wear: the carpet pile crushed flat and paler in the centre of each tread, brass nosings polished bright on the crown and dark in the flutes, and a frayed carpet edge at the riser corner.
- **Surround:** A cinema auditorium: rows of tip-up seats in shadow either side, a curtained proscenium down at the far end, a wall of acoustic fabric panels, and an exit doorway with a dark curtain.
- **Lighting:** House lights down; only the step fittings are on. Each throws a small downward fan that lights its own tread and nothing else, which is precisely the design intent and precisely what makes this row unambiguous.
- **Active object:** A recessed step light - a 90 mm square bezel with a louvred face - set into the riser at every second step along the aisle.
- **Construction features:**
  - a louvred face of three horizontal blades that hides the lamp and throws the light downward only
  - a spring-clip bezel that sits slightly proud of the riser fabric with a hairline shadow gap around it
  - a shallow recess box behind, visible as a dark rebate at the bezel edge
  - the step nosing's own construction: a cast-brass channel with fluting and two countersunk screws per tread
- **Materials:** Louvred fittings emit a fan and never a visible source, so lit reads as a lit TREAD rather than a bright dot - a genuinely different signature from every other lamp in this group. Carpet is a total diffuser; brass is polished on the crowns only. UNLIT appearance: a dark louvred rectangle in the riser with a faint bezel highlight.
- **Use marks:**
  - carpet pile crushed flat and paler along the centre of each tread
  - brass nosings polished bright on the crown and dark in the flutes
  - a frayed carpet edge at one riser corner where a heel has caught it
- **Context props (all outside the task envelope):**
  - rows of tip-up seats in shadow either side of the aisle, outside the lit fans
  - a dark exit curtain hanging at the top of the aisle behind the camera line
  - an acoustic fabric wall panel run beyond the seats
  - a closed maintenance hatch in the riser at the aisle foot, well below the row
- **Colour carriers:**
  - **red** - a red-lensed exit-adjacent fitting, a real and standard variation in the same run
  - **orange** - a dimmed circuit reading visibly oranger
  - **yellow** - the warm-white step lamps, the standard auditorium colour
  - **green** - a green-lensed fitting used near an emergency route
- **Do not use when:** Lamp-state sequences where each lit unit marks a POSITION rather than showing a source - useful when the abstract's lamp blob is a lit patch rather than a bright point. NOT usable where cyan, blue or magenta lamps are needed. Never in a lit room. Not under a top-down camera.
- **Answer-preservation risks:**
  - T15 - the lit patch is a warm pool on carpet, which is a lower-saturation blob than a bare lamp; verify it clears the tracker floor
  - T30 - a dark carpet plus a soft fan is the weakest lit/unlit contrast in this group; specify a light-toned tread or a brighter fitting
  - T26 - cinemas carry exit lettering; ban every illuminated sign and character
  - T29 - carpet wear must not be heavier at the rule-selected steps

### OPTICS-44 - Substation pilot-lamp run

`substation_pilot_lamp_run` - `illumination-sequence`

- **Activity:** A commissioning engineer is proving indication on a rebuilt switchgear cubicle: pilot lamps along the front are being driven one at a time so each position can be confirmed lit. Extends S24 with real switchgear construction instead of a generic electronics setup.
- **Camera:** from the side at eye level
- **Surface:** The front plate of a switchgear cubicle - folded 2 mm steel in a semi-matte light-grey powder coat, with a row of 22 mm punched lamp cutouts on a straight centre line and a folded return edge each side. The coating returns a broad soft sheen and shows every fingerprint at a grazing angle. Wear: a dulled halo around each lamp bezel where a spanner has been used, a scuffed strip along the bottom return where the door is kicked shut, and paint chipped to bare metal at one hinge.
- **Surround:** A substation relay room: cable trunking running overhead, a second cubicle alongside with its door shut, a rubber insulating runner on the floor in front, and a blank whitewashed wall behind.
- **Lighting:** A cool, even ceiling batten above and slightly behind gives a neutral fill that reads the powder coat without bleaching it; lit lamps sit well above that ambient. The brief must keep the batten neutral, because everything here is judged by colour.
- **Active object:** A panel-mount LED pilot lamp - 22 mm panel cutout, 29 mm domed lens, 45 mm body - fitted in a straight row at 40 mm centres.
- **Construction features:**
  - a chromed bezel ring clamping the lamp into the cutout, with two flats for a spanner
  - a domed prismatic lens that scatters the diode into an even disc rather than a point
  - a rear body with screw terminals and a snap-in lamp block, visible where the door stands open
  - a halo that washes the bezel and the surrounding grey plate when the lamp is lit, absent when it is not
- **Materials:** A domed prismatic lens is a small but very saturated emitter - a 20 px lit lens still reads as its colour where a 20 px painted disc would not. Powder coat is semi-matte; chrome bezels are the only specular in frame. UNLIT appearance: a dark, slightly translucent dome with a visible internal diffuser and a bright bezel ring.
- **Use marks:**
  - a dulled halo in the powder coat around each bezel where a spanner has been used
  - a scuffed strip along the bottom return edge where the door is kicked shut
  - paint chipped to bare metal at one hinge knuckle
- **Context props (all outside the task envelope):**
  - a second cubicle standing alongside with its door shut, outside the lamp row
  - a rubber insulating runner laid on the floor in front, below the lamp line
  - a cable trunking run crossing the wall above and behind
  - a closed terminal cover hanging on its chain at the cubicle's far end
- **Colour carriers:**
  - **red** - a red pilot lamp, which the standard assigns to a hazard state
  - **orange** - an amber lamp, assigned to an abnormal state
  - **yellow** - a yellow lamp from the same abnormal-state group
  - **green** - a green lamp, assigned to a normal state
  - **blue** - a blue lamp, assigned to a mandatory action - four hues with a documented reason, which is rare
- **Do not use when:** Lamp-state sequences along a short, precisely spaced, straight row - the tightest and most regular row in this group, and the closest match to an abstract lamp strip. NOT usable where cyan or magenta lamps are needed: the indication standard has neither. Not for top-down cameras.
- **Answer-preservation risks:**
  - T15 - indication colours carry meaning by standard; using a colour against its meaning makes the scene incoherent even when the gate passes
  - T26 - real switchgear has a legend plate beside every lamp; the brief must remove all of them, which is the single biggest risk of this setting
  - T29 - lamp positions must not be distinguished by anything but their lit state
  - T25 - a neutral batten is mandatory; a warm relay-room lamp would move every lens hue

### OPTICS-45 - Campsite lantern rail

`campsite_lantern_rail` - `illumination-sequence`

- **Activity:** Dusk at a campsite pitch: pressure lanterns hung along the awning rail are being pumped and lit one at a time, so part of the row burns while the rest still hangs cold.
- **Camera:** from the side at eye level
- **Surface:** A galvanised awning rail with hooks at even spacing, run above a folding aluminium worktop covered in a waxed cotton cloth; the rail is spangled zinc, the cloth is olive and semi-sheened along its creases. Each lit lantern throws a hard hook shadow along the rail and a warm pool on the cloth. Wear: a polished band along the rail's underside where hooks slide, a wax-dulled crease where the cloth is always folded, and a coffee ring darkened into the waxed surface at one end.
- **Surround:** A campsite at dusk: a pitched tent with its porch guyed open, guy lines running to pegs, a hedge boundary behind, and other dark pitches beyond.
- **Lighting:** Last blue light from a clear sky, cool and even, against the lanterns' hard warm glare. The colour contrast plus the mantle's brightness make lit and unlit unmistakable at any distance.
- **Active object:** A pressure paraffin lantern, 300 mm tall by 150 mm across, hung by its wire bail from a rail hook at 350 mm centres.
- **Construction features:**
  - a wire bail handle over a vented cap with punched louvres, throwing a ring of light spots upward
  - a glass globe inside a wire mesh guard, whose bars cut hard shadows across the pool below
  - a fuel tank base with a knurled valve knob and a pump plunger at the side, the plunger drawn out on the lanterns just lit
  - a woven mantle inside the globe, papery and grey when cold and blindingly white when burning
- **Materials:** A mantle is the brightest small emitter in this library and its cold state is unmistakably different - grey and fragile against a white glare. Galvanised zinc is spangled; waxed cotton is semi-sheened along the creases only. UNLIT appearance: a grey papery mantle inside a clear globe, with the pump plunger pushed home.
- **Use marks:**
  - a polished band along the rail's underside where the hooks slide
  - soot darkening the vented cap only on the lanterns that have burned
  - a wax-dulled crease where the cloth is always folded back
- **Context props (all outside the task envelope):**
  - a lidded fuel bottle standing on the ground beneath the rail, well below the lantern line
  - a folded camp chair leaning against the tent porch pole
  - a guy line running out to its peg across the foreground, below the row
  - a closed cool box on the grass at the far end of the pitch
- **Colour carriers:**
  - **red** - a red-enamelled lantern body from the same tradition
  - **orange** - a lantern running low on pressure, which burns visibly oranger
  - **yellow** - the mantle's own light, a hot gold-white that reads as a strong warm hue against blue dusk
  - **green** - a green-enamelled lantern body, the traditional finish - a body colour, not a lit colour
- **Do not use when:** Lamp-state sequences outdoors at dusk along a hung row. NOT usable where the LIT colour must be anything but warm: the mantle is white-gold and no filter is involved. Never in daylight. Not under a top-down camera.
- **Answer-preservation risks:**
  - T15 - distinguish body colour from lit colour carefully: a green lantern still burns gold, and a hue-keyed bind will follow the light, not the paint
  - T30 - a burning mantle is extremely bright and may blow past the saturation the tracker needs; specify a visible warm envelope rather than a white blow-out
  - T25 - the lanterns wash the waxed cloth warm; keep other identity-coloured elements off it
  - T27 - a mantle flickers slightly and the lanterns swing on their hooks; specify still air and rigid hanging

### OPTICS-46 - Porch-step lantern row

`porch_step_lantern_row` - `illumination-sequence`

- **Activity:** An autumn evening on a house porch: carved gourd lanterns set along the steps are being lit in turn, so some glow from inside while the others stand dark.
- **Camera:** from a low three-quarter angle
- **Surface:** Weathered bluestone porch steps - three treads of sawn stone gone pale and slightly sugary with frost damage, matte with a fine crystalline glitter at the broken edges. Each lit lantern throws a warm pool and a hard cut shadow along the tread. Wear: a dished hollow worn in the centre of the top tread, a spalled front arris on the middle step, and moss established in the joint at the shaded end.
- **Surround:** A house porch in autumn: a painted timber front door with a brass knocker behind, a boot scraper set in the stone, fallen leaves drifted against the bottom step, and a dark garden path beyond.
- **Lighting:** Full dusk with the porch light deliberately switched off so the lanterns can be judged; a very low cool ambient from the sky keeps the stone readable. Each lit gourd becomes a self-contained glowing object, which is the clearest possible lit/unlit signal.
- **Active object:** A carved gourd lantern, roughly 220 mm across and 200 mm tall, with a cut lid and a candle inside, set at even spacing along a tread.
- **Construction features:**
  - a cut lid with a notched key so it seats back in one orientation only, its cut edge already drying and curling
  - carved apertures with bevelled inner edges, so the flesh glows along each cut where it is thinnest
  - a ribbed shell with the stalk still attached and slightly off-centre
  - a scraped-thin panel on one flank where light passes through the flesh without any aperture at all
- **Materials:** A carved gourd is a translucent shell around an emitter, so lighting it changes the whole object rather than adding a bright dot - an unmistakable binary. Bluestone is matte and crystalline; the door paint is semi-gloss. UNLIT appearance: an opaque orange shell with dark apertures and a visible dry cut edge.
- **Use marks:**
  - the cut lid edge dried and curled on the lanterns carved first
  - a scorch mark on the inside of the lid above the candle in the lanterns that have burned
  - moss established in the step joint at the shaded end only
- **Context props (all outside the task envelope):**
  - a cast-iron boot scraper set into the stone beside the bottom step, off the lantern line
  - a drift of fallen leaves banked against the bottom riser
  - a closed timber log basket standing beside the door, behind the row
  - a brass door knocker on the painted door above and behind
- **Colour carriers:**
  - **red** - a deeper-fleshed gourd variety, which glows red rather than orange
  - **orange** - the gourd's own flesh, which is genuinely orange and glows orange when lit - the most natural orange lamp in this library
  - **yellow** - the candle flame seen directly through a cut aperture
- **Do not use when:** Lamp-state sequences outdoors where the lamp body itself changes state. NOT usable where the lit colour must be cool or where a precise, evenly spaced row is required: gourds are irregular and cannot be spaced to the pixel. Never in daylight.
- **Answer-preservation risks:**
  - T15 - the lit hue is a narrow warm band; check the abstract's lamp hue first
  - T16 - gourds are irregular, so this setting must never be used where a shape predicate also runs
  - T27 - candle flames flicker and gourds sag as they dry; specify still air and a short clip
  - T29 - the carving must be equally elaborate on every lantern, or the best-carved one reads as the answer

---

## Appearance-transform

### OPTICS-47 - Bakery cooling-rack border run

`bakery_cooling_rack_border_run` - `appearance-transform`

- **Activity:** A decorator is working along a cooling rack: the first two shells in the run already carry a piped border, the rest are plain, and the next position in the line is empty waiting for the shell that is about to be set down and bordered the same way.
- **Camera:** from directly above
- **Surface:** A tinned-steel cooling rack, 600 x 400 mm, a welded grid of 4 mm wires on 25 mm centres over a parchment-lined slope. The wires each carry their own hard highlight, so the rack reads as a regular bright lattice with dark gaps - a strong, purposeful structure rather than a drawn grid. Wear: tin worn through to grey steel along the two wires that always take the weight, a bent wire at the corner where the rack has been dropped, and caramel baked hard into one weld.
- **Surround:** A bakery decorating area: a rack trolley of empty trays behind, a hanging rail of piping nozzles, a tiled splashback, and a stainless sink run beyond.
- **Lighting:** A broad neutral LED batten overhead with a diffuser, aimed to give a clean shadowless read for colour work, plus a soft window bounce from the left that rakes just enough to lift the piped bead off the shell and show its star-tip ridge.
- **Active object:** A round shortbread shell, 60 mm across and 8 mm thick, cutter-cut with a clean profile, set one per position along the rack.
- **Construction features:**
  - a crisp cutter-cut edge with a slight vertical sidewall, deliberately not hand-torn, so the outline stays exact
  - a docking-pin pattern of small holes across the face, the same on every shell
  - a browned rim band where the edge caught more heat than the centre
  - the border itself as construction: a piped royal-icing bead running the full circumference, with a star-tip ridge along it and a thicker start blob where the bag was set down
- **Materials:** Shortbread is matte and slightly open-textured; royal icing sets to a satin that dulls as it dries, so a freshly piped border reads shinier than one piped ten minutes ago - a real material tell. Tinned steel is bright and hard-highlighted.
- **Use marks:**
  - tin worn through to grey steel along the two rack wires that always take the weight
  - caramel baked hard into one weld of the rack
  - a bent rack wire at the corner where it has been dropped
- **Context props (all outside the task envelope):**
  - a filled piping bag lying across the parchment beside the rack, outside the shell row
  - a star nozzle resting on a folded cloth at the rack's far corner
  - a rack trolley of empty trays standing behind, well outside the working area
  - a bench scraper leaning against the splashback
- **Colour carriers:**
  - **red** - a red gel-coloured icing border
  - **orange** - an orange gel border
  - **yellow** - a lemon gel border
  - **green** - a leaf-green gel border
  - **cyan** - a turquoise gel border, a stock food-colour shade
  - **blue** - a royal-blue gel border
  - **magenta** - a fuchsia gel border
- **Do not use when:** Border-adding and fill-versus-outline transforms, where 'has a border' must be a real construction feature. Supports scale transforms only weakly - shortbread comes in one size per cutter. Not for vertical-shift transforms: everything lies flat. Not for a family whose objects must move.
- **Answer-preservation risks:**
  - T28 - a piped bead is the densest, hardest-edged marker available and is the right choice when this setting also carries an answer mark; a dusted or brushed alternative would fail the spill bar
  - T16 - use cutter-cut shells only; a hand-shaped biscuit spreads in the oven and can break a shape predicate
  - T29 - the bordered shells must be no neater, no browner and no better placed than the plain ones
  - T25 - the batten must be neutral; a warm bakery tungsten would shift every gel hue past tolerance

### OPTICS-48 - Enamelling kiln-shelf wire run

`enamelling_kiln_shelf_wire_run` - `appearance-transform`

- **Activity:** An enameller is preparing a firing: along the kiln shelf, the first pieces already have their cloisonne wire laid round the edge, the rest are bare, and one position is empty waiting for the next blank to be wired the same way.
- **Camera:** from directly above
- **Surface:** A kiln shelf of rigid ceramic fibreboard with a fired kiln-wash crust, chalky white-buff and dead matte, crazed into a fine map of cracks from many firings and stained rust-brown in two patches where scale has dropped. Wear: a deeper wash groove where a trivet always sits, a broken corner with the fibre exposed, and glassy beads of fused enamel welded to one edge.
- **Surround:** An enamelling studio: a small front-loading kiln with its door ajar at the right, a rack of blanks on edge behind, a rolled sheet of wire on a spool, and a stone wall with a high window.
- **Lighting:** Cool, neutral, directional daylight from the high window at the left, raking across the shelf so the standing wire throws a hairline shadow onto the enamel face and the difference between a wired and an unwired piece reads instantly.
- **Active object:** A round copper enamelling blank, 55 mm across and 1 mm thick, counter-enamelled on the reverse and stood flat on the shelf, one per position.
- **Construction features:**
  - a rolled, deburred edge on the copper blank with a fine tool arc still visible at one point
  - a fired enamel face with a slightly domed surface and a visible orange-peel texture at a raking angle
  - the border itself as construction: a fine flattened cloisonne wire bent to the circumference, standing perhaps 1 mm proud and butt-joined at one point with a visible seam
  - three small stilt marks on the reverse edge where the piece stood in the last firing
- **Materials:** Fired enamel is a glassy layer over metal and reads quite differently from the raw copper rim - two co-present materials with genuinely different light response. The cloisonne wire is bright fine silver and catches a hard line where the enamel is soft and glassy. Kiln wash is chalk matte.
- **Use marks:**
  - a deeper groove in the kiln wash where the trivet always sits
  - glassy fused enamel beads welded to one shelf edge
  - firescale darkening on the copper rim of the pieces already fired once
- **Context props (all outside the task envelope):**
  - a spool of flattened wire standing on the shelf's far corner, beyond the piece row
  - a pair of fine tweezers lying on a folded cloth outside the row
  - a rack of blanks standing on edge behind the shelf
  - a lidded jar of sifted enamel on the wall shelf beyond
- **Colour carriers:**
  - **red** - an opaque red enamel, a standard studio colour
  - **orange** - an opaque orange enamel
  - **yellow** - an opaque yellow enamel
  - **green** - a transparent green enamel over silver foil
  - **cyan** - a turquoise enamel, one of the classic copper-oxide colours
  - **blue** - a cobalt enamel
  - **magenta** - a rose enamel, produced with gold and genuinely magenta
- **Do not use when:** Border-adding transforms where the border must be a physical rim, and fill-versus-outline transforms. Supports colour transforms well - enamel spans the gamut. Not for vertical-shift or scale transforms: blanks come flat and in one size per run.
- **Answer-preservation risks:**
  - T3 - transparent enamels over foil will physically compute an overlap colour if two are laid over each other; keep every colour region separate and opaque
  - T16 - the wire border thickens the visible outline by a millimetre; do not use this setting where a shape predicate's margin is thin
  - T29 - the wired and unwired pieces must be equally well fired; a cleaner enamel on the bordered ones gives the answer away
  - T32 - a 55 mm blank is small; specify a close framing or use the larger 80 mm blanks

### OPTICS-49 - Framer's corner-sample rail

`framer_corner_sample_rail` - `appearance-transform`

- **Activity:** A picture framer is making up a display run: mitred corner samples hang on a rail in order, some with a gilded slip set into the rebate and some bare, and one hook stands empty for the sample being made up now.
- **Camera:** from the side at eye level
- **Surface:** A limewashed brick studio wall with a hardwood hanging rail bolted across it, the brick coursing a soft grid under the wash and the rail throwing a hard shadow line beneath. Matte throughout, so the gilding on the samples is the only specular in frame. Wear: a line of small dark hook marks where samples have hung and been moved, a chipped brick arris below the rail's left bracket, and dust settled on the rail's top face except where samples have sat.
- **Surround:** A picture framer's workshop: a mitre saw with its blade guard down at the far end, lengths of moulding standing in a vertical rack, a roll of brown paper on a bracket, and a high north window.
- **Lighting:** Soft, neutral north daylight from a high window, raking gently along the wall so each sample's rebate depth reads as a shadow and the gilded slips catch a broken warm sheen that painted wood never would.
- **Active object:** A mitred picture-frame corner sample, roughly 150 mm on each leg with a 40 mm moulding face, hung by a wire loop from a rail hook.
- **Construction features:**
  - an exactly mitred 45-degree joint with a visible underpin slot on the reverse
  - a stepped rebate at the inner edge showing the moulding's true section
  - the border itself as construction: a gilded slip set into the rebate on some samples, standing proud with its own bevel, absent on others
  - a hanging wire loop through two screw eyes, each sample hung at a set height so a shift up or down is readable against the rail
- **Materials:** Water gilding is a broken warm sheen with the red bole showing where it has rubbed - nothing like a gold paint. The moulding faces range from matte painted to satin waxed timber, so two or three material responses sit side by side along the rail. Limewash is chalk matte.
- **Use marks:**
  - small dark hook marks in the limewash where samples have hung and been moved
  - gilding rubbed through to the red bole on the slip's outer bevel of the oldest sample
  - dust settled on the rail's top face except where samples have sat
- **Context props (all outside the task envelope):**
  - lengths of moulding standing in a vertical rack at the far end, beyond the sample run
  - a roll of brown paper on a wall bracket above and behind the rail
  - an underpinner's foot pedal on the floor below, well beneath the row
  - a closed mitre saw with its blade guard down at the end of the wall
- **Colour carriers:**
  - **red** - a red-lacquered moulding face, a standard framing finish
  - **orange** - a burnt-orange stained moulding
  - **yellow** - a yellow-ochre painted moulding
  - **green** - a green-lacquered moulding
  - **blue** - a blue-painted moulding
  - **magenta** - a magenta-lacquered moulding from a contemporary range
- **Do not use when:** Border-adding transforms where the border is a real rebate slip, AND vertical-shift transforms, because each sample hangs at a settable height on the rail - the best shift-capable setting in this group. NOT usable where cyan is needed: framing finishes do not run to it. Not under a top-down camera.
- **Answer-preservation risks:**
  - T15 - check the abstract hues against the framing palette before committing; cyan will fail
  - T20 - an eye-level camera foreshortens the rail; a shift or size answer must be measured in image coordinates, so keep the rail parallel to the frame
  - T29 - the slipped and unslipped samples must be equally finished and equally dusted
  - T26 - framing samples usually carry a stock code sticker; ban every label

### OPTICS-50 - Badge-press blank line

`badge_press_blank_line` - `appearance-transform`

- **Activity:** A small press shop is running a batch: along the feed line, the first blanks have already had their bezel rim rolled on, the rest are still flat-edged, and one nest stands empty for the blank being loaded now.
- **Camera:** from directly above
- **Surface:** A die-cut foam nest strip in charcoal cross-linked foam, 700 mm long, with a row of circular pockets cut on even centres. Completely matte; the cut cell walls read as a fine speckle and each pocket casts a soft even shadow ring. Wear: two pockets compressed permanently oval by repeated loading, a scuffed lead-in chamfer at the strip's feed end, and metal dust collected in the cut cells at one end only.
- **Surround:** A small press shop: the press itself with its guard cage at the right, a stillage of raw blanks behind, a swarf bin on the floor, and painted brick walls with a conduit run.
- **Lighting:** Cool, even overhead LED lighting with a slight directional lift from the left so the rolled bezel rim throws a visible crescent shadow inside its own circle - the detail that distinguishes a bezelled blank from a plain one from directly above.
- **Active object:** A round anodised aluminium badge blank, 45 mm across and 1.2 mm thick, seated one per foam pocket.
- **Construction features:**
  - a punched blank edge with a visible die break on one face and a burnished band on the other
  - the border itself as construction: a rolled bezel rim standing 1 mm proud around the circumference on the finished blanks, catching a crescent highlight, absent on the plain ones
  - a shallow centre dish pressed into the face, visible as a soft gradient across it
  - a small locating notch at one point on the rim, the same on every blank
- **Materials:** Anodised aluminium carries its colour inside the oxide layer, so it reads as metal-with-hue rather than as paint - the dye is translucent and the brushed grain shows through it. Foam is a total diffuser. Two very different responses in one frame.
- **Use marks:**
  - two foam pockets compressed permanently oval by repeated loading
  - metal dust collected in the cut foam cells at the feed end only
  - a burnished arc on the press guard where the strip is slid under it
- **Context props (all outside the task envelope):**
  - a stillage of raw blanks standing behind the strip, well outside the row
  - a lidded swarf bin on the floor beside the press
  - a pair of nylon-tipped tweezers lying on the strip's end tab, outside the pockets
  - a conduit run crossing the brick wall above and behind
- **Colour carriers:**
  - **red** - a red-dyed anodised blank
  - **orange** - an orange-dyed blank
  - **yellow** - a gold-dyed blank
  - **green** - a green-dyed blank
  - **cyan** - a teal-dyed blank - anodising dye ranges include a strong teal, so cyan is honest here
  - **blue** - a blue-dyed blank
  - **magenta** - a magenta-dyed blank
- **Do not use when:** Border-adding transforms with a machined, exactly repeatable rim, under a top-down camera, across the full hue gamut. NOT usable for vertical-shift transforms: everything sits in a pocket. Scale transforms only if the brief specifies several blank diameters, which is plausible but must be stated.
- **Answer-preservation risks:**
  - T16 - a rolled bezel enlarges the visible outline slightly; check any shape predicate's margin against it
  - T26 - badge blanks are made to be printed; the brief must specify entirely unprinted blanks and no engraving
  - T29 - the bezelled and plain blanks must be equally clean and equally seated
  - T32 - a 45 mm blank in a 700 mm strip is small in frame; use the 60 mm size or a tighter crop

### OPTICS-51 - Fly-tying drying rail

`fly_tying_drying_rail` - `appearance-transform`

- **Activity:** Flies are drying after tying: along a foam-topped rail, the first few already have a wire rib wound over the body, the rest are unribbed, and one slot stands empty for the fly still in the vice.
- **Camera:** from the side at eye level
- **Surface:** A dense closed-cell foam rail top, 400 mm long and 40 mm wide, dark grey and utterly matte, with a row of fine slits cut on even centres to take the hook points. It absorbs light completely, which is what lets a 15 mm fly read against it at all. Wear: slits widened and fuzzed at the middle of the rail where it is used most, a varnish drip hardened onto the foam at one end, and a bright compressed line along the front edge where the rail is gripped.
- **Surround:** A tying station beside a river-cabin window: a rotary vice clamped at the left, a rack of thread bobbins hanging on pegs, a fly box standing open on its edge, and the river visible through the window beyond.
- **Lighting:** Cool, neutral daylight through the cabin window at the left, hard enough to rake along the flies so the wire rib's individual turns and the hackle's fibre structure both read - at this object size, raking light is not optional.
- **Active object:** A dry-fly body tied on a size-12 barbless hook, roughly 15 mm overall, standing hook-down in a slit along the rail.
- **Construction features:**
  - a tapered dubbed body wound from the bend forward, thickening toward the thorax
  - the border itself as construction: a fine oval wire rib wound in five even turns over the body on the ribbed flies, standing proud and catching a bright point on each turn, absent on the plain ones
  - a hackle collar of splayed fibres at the head, wound and trapped under a whip finish
  - a varnished thread head, glossy where every other part of the fly is matte
- **Materials:** Dubbing is fibrous and totally matte; the wire rib is bright metal; the varnished head is a small hard gloss - three responses on an object 15 mm long, which is exactly why raking light and a close camera are required. The foam is the darkest ground in this library.
- **Use marks:**
  - slits widened and fuzzed at the middle of the rail where it is used most
  - a hardened varnish drip on the foam at the rail's end
  - a bright compressed line along the rail's front edge where it is gripped
- **Context props (all outside the task envelope):**
  - a rotary vice clamped at the rail's left end, outside the fly row
  - a rack of thread bobbins hanging on pegs on the wall behind
  - an open fly box standing on its edge beyond the rail's far end
  - a coil of tippet on the window sill behind, well clear
- **Colour carriers:**
  - **red** - a red-dyed dubbing body, a standard tying material
  - **orange** - an orange dubbing body
  - **yellow** - a yellow dubbing body
  - **green** - an olive-green dubbing body
  - **cyan** - a kingfisher-blue dyed dubbing, a stock salmon-fly colour
  - **blue** - a royal-blue dubbing body
  - **magenta** - a shocking-pink dubbing, standard in steelhead patterns
- **Do not use when:** Border-adding transforms at small scale where the border is a wound rib. NOT usable unless the camera is close: a 15 mm object will not read at delivered resolution otherwise, and the abstract's object size must justify the crop. Not for scale or shift transforms.
- **Answer-preservation risks:**
  - T32 - this is the smallest object class in the group and is the setting most likely to fail on scale; confirm the abstract's object size before choosing it
  - T30 - dubbing is fibrous and its hue reads softer than a solid surface; verify saturation against the tracker floor
  - T29 - the ribbed and unribbed flies must be tied to the same standard
  - T23 - the vice and bobbin rack must stay well clear of the fly row

### OPTICS-52 - Nursery plug-collar shelf

`nursery_plug_collar_shelf` - `appearance-transform`

- **Activity:** Potting on at a nursery: along the staging, plugs have been stepped up into successively larger collars, the run reads as a size series, and one position stands empty for the plug being lifted now.
- **Camera:** from directly above
- **Surface:** Galvanised mesh staging over a gravel bed, the mesh a regular 25 mm grid of flattened wire that each carries its own bright line, with damp gravel and leaf litter visible through it. Wear: mesh worn through its galvanising to grey steel along the two bars that take the weight, a bent mesh corner lifted where a crate has caught it, and compost crumbs packed into the mesh crossings at one end.
- **Surround:** A plant nursery under a poly roof: a run of staging continuing away, a hose reel on a post, a stack of empty crates against the end wall, and open beds visible beyond the tunnel end.
- **Lighting:** Diffuse overcast daylight through the poly roof, soft and completely neutral, with a slight directional lift that separates each collar's rim from the compost inside it - the detail a size series depends on from above.
- **Active object:** A moulded plant collar - a tapered ring 60 to 140 mm across depending on size, 50 mm deep, with a rolled rim - seated one per staging position.
- **Construction features:**
  - a rolled rim around the collar's top edge, catching a continuous bright line that makes the diameter unambiguous from above
  - four moulded drainage slots around the base, visible as dark notches at the compost line
  - a moulded taper with three stacking ribs on the outside, which is what lets the sizes nest
  - a mould gate nub on the rim at one point, the same on every collar
- **Materials:** Moulded polypropylene is semi-matte with a slight sheen along the rim roll; compost is a dark, crumbly total diffuser; the mesh is spangled zinc with bright wear lines. Three responses in one top-down frame.
- **Use marks:**
  - mesh galvanising worn through to grey steel along the two staging bars that take the weight
  - compost crumbs packed hard into the mesh crossings at the potting end only
  - a rim scuffed white on the collars that have been stacked and unstacked most
- **Context props (all outside the task envelope):**
  - a stack of empty crates against the end wall, well beyond the row
  - a hose reel mounted on a post behind the staging
  - a dibber and a hand trowel laid together on the staging's far end, outside the collar row
  - a lidded compost bin standing on the gravel below the staging
- **Colour carriers:**
  - **red** - a terracotta-red moulded collar, a standard nursery colour
  - **orange** - an orange moulded collar
  - **yellow** - a yellow moulded collar
  - **green** - a green moulded collar, the commonest of all
  - **cyan** - a turquoise moulded collar from a decorative range
  - **blue** - a blue moulded collar
  - **magenta** - a magenta moulded collar from the same decorative range
- **Do not use when:** SCALE transforms above all - a stepped size series is the whole activity here - and border-adding transforms where the rim is the border. Not for vertical-shift transforms. Not for a family needing a dark ground: mesh over gravel is visually busy and a small dark element will vanish into it.
- **Answer-preservation risks:**
  - T20 - a top-down camera on a size series is correct, but any tilt foreshortens the diameters and can reorder the answer; the camera must be square
  - T23 - the mesh is a regular grid; do not use this setting for a family whose abstract has drawn grid structure, because the gate may key on the staging
  - T29 - compost level and plug vigour must not correlate with collar size
  - T15 - green collars are the default and will collide with any green tracked element; pick a non-green collar colour when green is in play

### OPTICS-53 - Milliner's block peg wall

`milliner_block_peg_wall` - `appearance-transform`

- **Activity:** A milliner is laying out a size run: hat blocks hang on the peg wall in ascending order, and one peg stands empty for the block being taken down to work on.
- **Camera:** from the side at eye level
- **Surface:** A painted softwood peg wall - vertical boarding in a chalky off-white distemper with turned pegs set on even centres, each peg driven into a drilled hole with a visible glue squeeze-out ring. The distemper is completely matte and shows the board joints as fine shadow lines. Wear: a dark polished ring around each peg where blocks rub, a knot bleeding through the paint on one board, and a scuffed band at shoulder height along the whole wall.
- **Surround:** A millinery workroom: a steamer with its hose hooked over a bracket, a rail of ribbon spools, a sewing stand pushed against the far wall, and a tall sash window with the blind half down.
- **Lighting:** Soft, neutral north daylight through the sash window at the left, raking across the wall so each block's carved profile and its grain direction both read, and so the height at which each block hangs is unambiguous.
- **Active object:** A turned and carved hardwood hat block, 140 to 220 mm across depending on size, hanging by a cord loop over its peg.
- **Construction features:**
  - a turned crown with a hand-carved brim transition, the tool facets still legible
  - a laminated construction with two visible glue lines running through the block
  - a drilled cord hole through the crown with a knotted cotton loop in it, which sets the hanging height
  - a flat sawn base with a shallow centre bore from the lathe
- **Materials:** Close-grained hardwood with a hand-waxed finish gives a soft directional sheen that changes with the grain across the laminations - visibly different from a painted or a moulded object. The distemper is chalk matte and the cord loops are matte cotton.
- **Use marks:**
  - a dark polished ring in the distemper around each peg where blocks rub
  - steam-raised grain roughening the crown of the block that is used most
  - a knot bleeding through the paint on one board only
- **Context props (all outside the task envelope):**
  - a steamer with its hose hooked over a wall bracket at the far end, beyond the block run
  - a rail of ribbon spools mounted high on the adjacent wall
  - a sewing stand pushed against the far wall, outside the row
  - a folded length of buckram over the end peg, clear of the block positions
- **Colour carriers:**
  - **red** - a red-stained block, a real workshop practice for marking a size family
  - **orange** - an orange-stained block from the same system
  - **green** - a green-stained block
  - **blue** - a blue-stained block
- **Do not use when:** SCALE transforms and vertical-SHIFT transforms - the cord loop sets the hanging height, so a block can legitimately hang higher or lower. NOT usable where cyan, yellow or magenta are needed: a stained hardwood block cannot carry them without looking painted. Not under a top-down camera.
- **Answer-preservation risks:**
  - T15 - wood stain is a narrow palette and it darkens the timber; a light saturated hue is not achievable here
  - T30 - stained hardwood is low-saturation; verify against the tracker floor before binding a tracked element to a block
  - T20 - measure size and height in image coordinates and keep the wall parallel to the frame
  - T29 - all blocks must be equally waxed and equally worn

### OPTICS-54 - Cheese-store binding shelf

`cheese_store_binding_shelf` - `appearance-transform`

- **Activity:** In a maturing store, truckles are being bound: the first few on the shelf already carry their cloth band round the circumference, the rest are bare, and one space stands empty for the truckle being lifted onto the shelf now.
- **Camera:** from a low three-quarter angle
- **Surface:** An unfinished spruce maturing shelf, 1.2 m long, saw-textured and left bare so it breathes, gone pale grey-white with a bloom of surface mould in the grain. Matte and slightly furred; it holds a soft even shadow under each truckle. Wear: a darker ring at every regular truckle position where fat has soaked in, a raised splinter at the front edge, and brush marks where the shelf is scrubbed between batches.
- **Surround:** A cheese maturing store: further shelves stacked above and below, a stone-vaulted ceiling, a humidity-beaded wall at the back, and a heavy insulated door standing part open.
- **Lighting:** A single shaded lamp above the aisle giving a cool, even, low-level light - a maturing store is deliberately dim - raking just enough that the cloth band's weave and the rind's own crust read as different materials.
- **Active object:** A hard-cheese truckle, 200 mm across and 150 mm tall, standing on its flat face one per shelf position.
- **Construction features:**
  - a natural rind crust with the mould bloom sitting proud of the paste, cracked in a fine map
  - the border itself as construction: a calico band bound round the circumference on the bound truckles, its selvedge edge visible and its weave raised by the fat, absent on the bare ones
  - the imprint of the mould's inner ribbing pressed into the rind on the flat face
  - a cut sample plug hole in one truckle's flank, its edges dry and slightly sunken
- **Materials:** A natural rind is dry, crusted and totally matte; calico is a fine woven matte with a raised weave; the paste at the sample hole is dense and faintly waxy. Three responses on one object, all matte, separated by texture rather than by gloss.
- **Use marks:**
  - a darker fat-soaked ring on the shelf at each regular truckle position
  - a sunken, dried edge at the sample plug hole of the oldest truckle
  - brush marks across the shelf where it is scrubbed between batches
- **Context props (all outside the task envelope):**
  - an iron cheese trier lying on the shelf's far end, outside the truckle row
  - a folded calico roll on the shelf below, beneath the working row
  - a stack of empty moulds against the vault wall at the aisle end
  - an insulated door standing part open at the far end of the store
- **Colour carriers:**
  - **red** - an annatto-coloured paste showing at the sample hole, a real and traditional cheese colour
  - **orange** - a washed rind, which genuinely develops a strong orange bacterial smear
  - **yellow** - the natural paste colour of a grass-fed summer cheese
  - **green** - a herb-and-nettle-wrapped rind, a real regional practice
- **Do not use when:** Border-adding transforms where the border is a bound band, in a food setting with no bright light. NOT usable where cyan, blue or magenta are needed: cheese has none of them and a dyed cheese would look absurd. NOT usable where saturation must be high - this is a low-chroma scene throughout.
- **Answer-preservation risks:**
  - T30 - everything here is low-saturation and dim; this setting will produce UNMEASURABLE clips unless the tracked element is the strongly coloured paste or rind smear
  - T15 - the palette is narrow and natural; check the abstract's hues first and reject early
  - T16 - a natural rind is irregular; never combine this setting with a shape predicate
  - T29 - the bound and unbound truckles must be the same age and the same bloom

### OPTICS-55 - Kitchen sieve hook rail

`kitchen_sieve_hook_rail` - `appearance-transform`

- **Activity:** A kitchen is being reset after service: nested sieves are being hung back on the rail in ascending size, and one hook stands empty for the one still at the sink.
- **Camera:** from the side at eye level
- **Surface:** A brushed stainless hanging rail on standoff brackets against a glazed brick wall, the rail carrying an anisotropic streak highlight along its length and the brick glaze returning a soft broad sheen with the grout lines dark between. Wear: a polished band on the rail's underside where hooks slide, limescale freckling the grout below the rail, and a chipped glaze corner on one brick.
- **Surround:** A professional kitchen: a stainless sink run with its splashback below, a shelf of unlabelled storage tubs above, a pass-through hatch closed at the far end, and a quarry-tiled floor.
- **Lighting:** Cool, even, neutral overhead lighting typical of a working kitchen, with a slight directional lift that separates each sieve's rim band from its mesh and makes the size series legible.
- **Active object:** A tinned-copper drum sieve, 160 to 300 mm across depending on size, hanging by its rim loop from an S-hook on the rail.
- **Construction features:**
  - a rolled rim band of tinned copper around the mesh, standing proud and catching a continuous bright line
  - a woven wire mesh tensioned across the drum, with the weave visible as a fine regular grid and a slight sag at the centre of the largest
  - a riveted hanging loop through the rim band, with two visible rivet heads
  - a seamed overlap in the rim band at one point, the joint line running down across it
- **Materials:** Tinned copper is a soft warm metal that goes from bright on the rim to dark inside the mesh shadow; woven mesh is a half-transparent screen that shows the brick behind it. The contrast between the solid rim and the see-through mesh is what makes each size unmistakable.
- **Use marks:**
  - a polished band along the rail's underside where the hooks slide
  - tinning worn through to bare copper on the rim band at the point where each sieve is always gripped
  - limescale freckling the grout directly below the rail
- **Context props (all outside the task envelope):**
  - a shelf of unlabelled storage tubs above the rail, out of the sieve line
  - a stainless sink run below with its splashback, beneath the row
  - a folded service cloth over the rail's end bracket, clear of the hooks
  - a closed pass-through hatch at the far end of the wall
- **Colour carriers:**
  - **red** - a red silicone-rimmed sieve from a modern set hung in the same run
  - **orange** - an orange silicone-rimmed sieve
  - **green** - a green silicone-rimmed sieve
  - **blue** - a blue silicone-rimmed sieve
- **Do not use when:** SCALE transforms in a food setting, with an empty hook giving the query slot naturally. NOT usable where yellow, cyan or magenta are needed unless the whole run becomes silicone-rimmed, which the brief must then say. Not under a top-down camera. Not for border-adding transforms: a sieve rim is always present.
- **Answer-preservation risks:**
  - T15 - bare tinned copper is unsaturated and will be invisible to the tracker; if a tracked element must be a sieve, it has to be a coloured-rim one
  - T20 - keep the rail parallel to the frame or the size ordering foreshortens
  - T24 - a mesh drum lets the brick behind show through, which can split its blob; specify a solid-rimmed close framing
  - T26 - kitchens carry labelled tubs; specify unlabelled ones

### OPTICS-56 - Bike-shop cassette spindle

`bike_shop_cassette_spindle` - `appearance-transform`

- **Activity:** A mechanic is building a cassette: sprockets are being slid onto the spindle in size order, and one position on the spindle stands empty for the sprocket about to go on.
- **Camera:** from directly above
- **Surface:** A dissipative rubber work surface in dark blue-grey, semi-matte with a fine embossed texture that kills specular, laid over a steel frame. It shows every dropped part clearly and holds a very soft shadow under each sprocket. Wear: a lighter worn oval where the work is always done, a cut through the top layer at one corner showing the buff conductive layer beneath, and chain lube ghosting darker in two spots.
- **Surround:** A bicycle workshop: a repair stand with a frame clamped in it behind, a wall of hanging tools on a pegged rail, a truing stand on a plinth to one side, and a roller door with daylight under it.
- **Lighting:** Cool, even overhead LED lighting plus a directional task lamp from the left, raking enough that each sprocket's tooth profile and its ramp pins read from above - which is how a size series is judged here.
- **Active object:** A hardened steel cassette sprocket, 60 to 130 mm across depending on tooth count, 1.8 mm thick, slid one per position along a splined spindle.
- **Construction features:**
  - a tooth profile with alternating thick and thin teeth, machined to a precise crest
  - internal splines around the bore that key the sprocket to the spindle in one orientation
  - shift ramps and two riveted pins on one face, absent on the other - so the sprockets have a right way up
  - lightening cut-outs in the web of the larger sprockets, which the smallest ones do not have
- **Materials:** Hardened nickel-plated steel gives a hard bright edge highlight on every tooth crest over a duller face, so a sprocket reads as a toothed silhouette even at small size. The rubber surface is a total diffuser. Anodised spacers between sprockets carry the only saturated colour in frame.
- **Use marks:**
  - plating polished off the tooth flanks of the two most-used sprockets only
  - chain lube ghosting darker on the rubber at two regular spots
  - a cut through the rubber's top layer at one corner showing the conductive layer beneath
- **Context props (all outside the task envelope):**
  - a chain whip lying across the surface's far edge, outside the sprocket row
  - a lockring tool standing on its end beside it
  - a repair stand with a frame clamped in it behind, well outside the working area
  - a pegged tool rail on the wall above and behind
- **Colour carriers:**
  - **red** - a red anodised spacer or lockring in the stack
  - **orange** - an orange anodised spacer
  - **green** - a green anodised spacer
  - **cyan** - a teal anodised spacer - anodising covers it
  - **blue** - a blue anodised spacer
  - **magenta** - a magenta anodised spacer
- **Do not use when:** SCALE transforms under a top-down camera, where the size series is genuinely functional. NOT usable where the tracked element must be the steel sprocket itself: bare steel is unsaturated and the tracker cannot see it - only the anodised parts can carry a hue. Not for border-adding or shift transforms.
- **Answer-preservation risks:**
  - T30 - this setting's primary objects are UNSATURATED; it is only viable when the tracked elements are the anodised spacers, and the brief must say so explicitly
  - T20 - keep the camera square: a tilt reorders apparent diameters
  - T26 - sprockets carry stamped tooth counts; the brief must specify unmarked sprockets
  - T29 - wear must not increase with sprocket size in a way that mirrors the answer ordering

### OPTICS-57 - Tiler's foiled-edge run

`tiler_foiled_edge_run` - `appearance-transform`

- **Activity:** A tiler is setting out a decorative run on a mortar bed: the first tiles already carry their foiled edge, the rest are bare, and one bedded space stands empty for the tile being buttered now. Extends S20's glass-edging idea into a real setting-out job rather than an assembly surface.
- **Camera:** from directly above
- **Surface:** A freshly combed mortar bed on a screeded floor - grey adhesive drawn into parallel ribs by a notched trowel, matte and slightly damp so the rib crests read darker than the troughs. Wear: a smeared patch where a tile was lifted and re-bedded, a trowel notch that has skipped over a high spot leaving a flat, and dried adhesive crusted at the bed's edge.
- **Surround:** A room mid-refurbishment: bare plaster walls with sockets boxed out, a stack of tile boxes against the far wall, a bucket of water with a sponge floating in it, and a window with no covering admitting flat daylight.
- **Lighting:** Flat, cool, neutral daylight from a bare window, with just enough directional lean to make the foiled edge stand up as a bright line against the tile face - the detail on which the whole border transform depends.
- **Active object:** A glazed ceramic tile, 150 x 150 x 8 mm, bedded one per position along the combed run.
- **Construction features:**
  - a glazed face with fired colour variation tile to tile and a slightly proud arris
  - the border itself as construction: a burnished copper foil strip wrapped round the four edges of the finished tiles, standing as a fine bright line, absent on the bare ones
  - an unglazed biscuit edge visible on the bare tiles, dry and porous against the glaze
  - the pressed key pattern on the tile's reverse, visible on the one tile standing on edge at the run's end
- **Materials:** Glaze is glassy and returns a broad soft sheen; biscuit is dry and matte; burnished copper foil is a hard warm line. Three materials on one object, distinguished by light response rather than by colour.
- **Use marks:**
  - a smeared patch in the mortar bed where a tile was lifted and re-bedded
  - dried adhesive crusted along the bed's outer edge
  - a burnished streak on the foil of the first tile where it was pressed down with a bone folder
- **Context props (all outside the task envelope):**
  - a stack of tile boxes against the far wall, well outside the bedded run
  - a bucket with a sponge floating in it standing on the screed beyond the bed
  - a notched trowel laid flat on the screed at the run's far end, outside the tile positions
  - a bag of spacers standing closed beside the bucket
- **Colour carriers:**
  - **red** - a red-glazed tile
  - **orange** - a terracotta-orange glazed tile
  - **yellow** - a yellow-glazed tile
  - **green** - a copper-green glazed tile
  - **cyan** - a turquoise glazed tile, a standard ceramic colour with a copper-oxide reason
  - **blue** - a cobalt-glazed tile
- **Do not use when:** Border-adding transforms under a top-down camera where the border is a metal edge. NOT usable where magenta is needed: ceramic glaze does not reach it at these temperatures. Not for scale or shift transforms. Not for a family whose ground must be dark: wet grey mortar is mid-value.
- **Answer-preservation risks:**
  - T16 - the foil adds a visible millimetre to each edge; do not use this setting where a shape predicate's margin is thin
  - T23 - the combed mortar is a regular rib pattern; avoid this setting where the abstract also has drawn linear structure
  - T29 - the foiled and bare tiles must come from the same firing and be equally clean
  - T15 - glazed colours are muted next to plastics; check saturation against the tracker floor

### OPTICS-58 - Farrier's shoe size rack

`farrier_shoe_size_rack` - `appearance-transform`

- **Activity:** A farrier is restocking the van rack at a yard: shoes are being hung back in ascending size, some already turned with toe clips drawn and some still plain, and one peg stands empty for the pair being shaped at the anvil.
- **Camera:** from the side at eye level
- **Surface:** A painted steel van rack face - a welded frame of flat bar in chipped black enamel, with hooks welded on even centres and a drip rail below. Semi-gloss where the enamel survives, bare rusted steel where it does not; each shoe hangs clear of the face and throws a hard shadow onto it. Wear: enamel chipped to bright metal on every hook crown, a rust run below the rack's lowest weld, and a polished bar where shoes are dragged off.
- **Surround:** A stable yard: the open van doors framing the rack, a stone yard surface beyond, a stable door with its top half open across the yard, and a hay net hanging on a wall ring.
- **Lighting:** Flat overcast daylight in the open van doors, cool and even, raking slightly so each shoe's hammered surface texture and the standing toe clip both read against the rack face.
- **Active object:** A forged steel horseshoe, 110 to 150 mm across depending on size, hanging by its toe over a rack hook.
- **Construction features:**
  - a fullered groove running round the branches with punched nail holes seated in it
  - the border-like feature as construction: a drawn toe clip standing perpendicular at the toe of the finished shoes, absent on the plain ones
  - hammered heel ends, one slightly longer than the other on a shoe that has been fitted
  - a rolled toe with a visible taper where the steel has been drawn
- **Materials:** Forged steel carries a dark blue-grey mill scale broken by bright hammer facets - a genuinely two-tone metal that reads as forged rather than cast. The rack enamel is semi-gloss where it survives; rust is matte orange-brown.
- **Use marks:**
  - enamel chipped to bright metal on every hook crown
  - a rust run in the paint below the rack's lowest weld
  - bright polished facets on the shoes that have been fitted, absent on the unworked ones
- **Context props (all outside the task envelope):**
  - a hoof knife and a rasp lying in the van's lower tray, well below the rack
  - a hay net hanging on a wall ring across the yard, far behind
  - a closed anvil stand standing on the yard surface beside the van
  - a stable door with its top half open in the background
- **Colour carriers:**
  - **red** - a red-painted rack frame, a real farrier's-van finish
  - **orange** - the rust on the rack and on an unworked shoe, a genuine but low-saturation orange
  - **blue** - a blue-painted rack frame from the same trade range
- **Do not use when:** Feature-adding transforms (the drawn clip) and SCALE transforms, seen from eye level. NOT usable where the tracked elements must be saturated: forged steel is grey and only the rack paint carries a hue, which is a severe limitation the brief must respect. Not under a top-down camera.
- **Answer-preservation risks:**
  - T30 - forged steel is unsaturated and will come back UNMEASURABLE; this setting only works when the tracked elements are painted rack parts, not the shoes
  - T15 - check the abstract's hues before choosing; this is one of the weakest colour-carrying settings in the group
  - T20 - keep the rack parallel to the frame or the size ordering foreshortens
  - T26 - shoe sizes are stamped into real shoes; the brief must specify unstamped ones

### OPTICS-59 - Bell-tuning padded rail

`bell_tuning_padded_rail` - `appearance-transform`

- **Activity:** A handbell set is being checked after tuning: bells stand along a padded rail in ascending size, some already re-fitted with their leather handle collars and some still bare, and one space stands empty for the bell on the tuning lathe.
- **Camera:** from the side at eye level
- **Surface:** A padded rail top in dark green baize over a timber core, with a rolled front edge and a row of shallow depressions where the bells always stand. Baize is a complete diffuser with a faint nap band running across it; each bell casts a soft, close shadow. Wear: the nap crushed flat and shinier in the standing positions, a bald patch at the rail's most-used end, and a thread pulled at the rolled edge.
- **Surround:** A bell foundry's tuning room: a vertical tuning lathe with its chuck at the right, a rack of leather straps hanging on pegs, stone walls with a high window, and a stack of packing crates in the corner.
- **Lighting:** Cool, neutral daylight from a high window at the left, raking along the rail so each bell's cast surface and the turned tuning bands inside its mouth both read, and so the size progression is unmistakable.
- **Active object:** A cast bronze handbell, 80 to 160 mm at the mouth depending on pitch, standing mouth-down on the baize one per position.
- **Construction features:**
  - a cast shoulder and a flared mouth with a visible thickening at the sound bow
  - turned tuning bands machined inside the mouth, catching light as concentric bright rings
  - the border-like feature as construction: a stitched leather handle collar fitted at the crown of the finished bells, with a visible saddle-stitch line, absent on the bare ones
  - a cast crown boss with a threaded stud through it and a slotted nut, visible on the bare bells
- **Materials:** Cast bronze is a warm metal with a soft broad highlight over a slightly granular cast surface, quite unlike the machined mirror bands inside the mouth - two responses on one object. Leather is matte with a burnished edge; baize is the flattest diffuser in the group.
- **Use marks:**
  - baize nap crushed flat and shinier in the standing positions
  - hand polish on the shoulder of the bells that are played most, with the cast texture still intact lower down
  - a thread pulled at the rail's rolled front edge
- **Context props (all outside the task envelope):**
  - a rack of leather straps hanging on pegs behind, above the rail line
  - a vertical tuning lathe with its chuck visible at the right, beyond the bell row
  - a stack of packing crates in the corner, well outside the row
  - a folded polishing cloth on the rail's end block, clear of the bell positions
- **Colour carriers:**
  - **red** - a red-dyed leather handle collar, a standard bell-set colour code
  - **orange** - an orange-dyed collar from the same set
  - **yellow** - a yellow-dyed collar
  - **green** - a green-dyed collar
  - **blue** - a blue-dyed collar
  - **magenta** - a magenta-dyed collar from a modern set
- **Do not use when:** SCALE transforms and feature-adding transforms, seen from eye level, with a genuinely functional size series. NOT usable where the tracked elements must be the bells themselves: bronze is warm but low-saturation, so only the dyed collars can carry a tracked hue. NOT usable where cyan is needed.
- **Answer-preservation risks:**
  - T30 - bronze is a weak hue carrier; bind tracked elements to the dyed collars and say so
  - T20 - keep the rail parallel to the frame; an eye-level camera on a size series foreshortens badly at the ends
  - T29 - polish must not increase with bell size in a way that mirrors the answer ordering
  - T15 - the collar palette is a dye range and covers most hues, but not cyan; check first

### OPTICS-60 - Packhouse ripening cell run

`packhouse_ripening_cell_run` - `appearance-transform`

- **Activity:** A ripening trial in a packhouse: fruit sits in a moulded cell insert, the first pieces already fully coloured and the rest still at their unripe stage, with one cell empty for the piece being taken for testing.
- **Camera:** from directly above
- **Surface:** A moulded pulp cell insert, 500 x 300 mm, with a row of dished cells on even centres; grey-brown recycled pulp, completely matte, with a coarse fibre texture and a slightly ragged cell rim. It throws a soft even shadow into each cell. Wear: two cells stained darker where fruit has bruised and leaked, a crushed rim at the corner where a crate was stacked on it, and fibre fuzzed up along the handling edge.
- **Surround:** A fruit packhouse: a roller conveyor running away behind, stacked ventilated crates on a pallet against the wall, a hanging strip curtain over a chill-room doorway, and a washed concrete floor.
- **Lighting:** Cool, neutral, high-CRI overhead lighting - a packhouse grades fruit under colour-corrected light for the same reason a printer does - with a slight directional lift so each fruit's bloom and the cell's rim both read.
- **Active object:** A ripening stone fruit, 65 mm across, seated one per cell.
- **Construction features:**
  - a suture line running from stalk cavity to apex, visible on every piece
  - a stalk cavity with a short cut stem, with a slightly different depth on each fruit
  - a waxy bloom over the skin, rubbed away in a patch where the fruit has been handled
  - a distinct blush region on the sun-facing side, sharply bounded against the ground colour - which is the construction feature the colour transform actually acts on
- **Materials:** Fruit skin is semi-matte with a waxy bloom that scatters light softly, and the bloom rubs off in a visible patch - a real material behaviour and a genuine gloss change. Pulp is a total diffuser and takes no highlight at all, which makes it an excellent neutral ground.
- **Use marks:**
  - two cells stained darker where fruit has bruised and leaked
  - a crushed cell rim at the corner where a crate was stacked on the insert
  - a rubbed bloom patch on the fruit that has been handled for testing
- **Context props (all outside the task envelope):**
  - a stack of ventilated crates on a pallet against the wall, well outside the cell run
  - a roller conveyor running away behind the insert
  - a closed sample pot standing on the concrete beyond the insert's edge
  - a hanging strip curtain over the chill-room doorway in the background
- **Colour carriers:**
  - **red** - a fully blushed ripe fruit, genuinely deep red
  - **orange** - the ground colour of a ripening stone fruit
  - **yellow** - the ground colour at an earlier stage
  - **green** - an unripe fruit, which is the natural 'before' state of a colour transform
  - **magenta** - a red-fleshed variety at the cut face, which reads genuinely magenta
- **Do not use when:** COLOUR transforms above all - ripening is the one natural process in this group that changes an object's hue in place without changing anything else. NOT usable where cyan or blue are needed: no fruit is either, which the vocabulary's grown-goods rule already warns about. Not for border-adding or shift transforms.
- **Answer-preservation risks:**
  - T15 - the grown-goods palette has no cyan and no true blue; check the abstract's hues and reject this setting early if either appears
  - T25 - the lighting must be stated as neutral high-CRI; a warm packhouse lamp would move every ripeness hue
  - T29 - the ripe and unripe fruit must be the same size and the same variety, so ripeness is the only difference
  - T16 - fruit is irregular; never combine this setting with a shape predicate

