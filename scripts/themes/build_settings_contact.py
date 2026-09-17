"""Build docs/real-omni-v3/research/settings-contact.{md,json} from one source.

The setting library for the "Contact & propagation" mechanic group - toppling-cascade,
projectile-bounce, elastic-collision, rolling-and-stopping, gravity-fall, liquid-level.
The Markdown and the JSON are rendered from the same in-file data, so they cannot drift.
Edit the data below, then re-run:

    python3 scripts/themes/build_settings_contact.py

The script validates before it writes: 60 entries, ids and domain_tags unique, mechanic
classes inside this group only, >= 4 construction features, 2-3 use marks, 3-6 props,
all seven hues addressed, and the banned / capped vocabulary from
docs/real-omni-v3/research/prior-campaign-diagnosis.md.

Companions: docs/real-omni-v3/research/{gates-rulebook,design-character-standard,
real-object-vocabulary,answer-preservation-traps,family-mechanics-map}.md.
"""

# ruff: noqa: E501 - this is a prose data file. Setting descriptions, colour-carrier
# notes and fit conditions are written as single readable strings; hard-wrapping them at
# 100 columns would split sentences across concatenated literals and make the data harder
# to review than the lint is worth. Every other rule in the repo's ruff selection applies.

import json
import re
import sys
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "docs" / "real-omni-v3" / "research"

PART1 = [
    {
        "id": "CONTACT-01",
        "name": "Glow-league pin deck",
        "domain_tag": "glow_league_pin_deck",
        "mechanic_classes": ["toppling-cascade", "elastic-collision"],
        "activity": "A bowling house between frames: the pinsetter has just lowered a fresh coloured rack onto the spots and the deck is being checked before the next ball is rolled.",
        "camera": "from a low three-quarter angle",
        "surface": "Lacquered hard-maple pin deck, honey-blond with a faint amber cast under a hard urethane overlay that reads as one broad soft sheen and never a mirror; the ten spots are inlaid as slightly duller matte discs; the boards run away from camera as fine parallel glue seams. Wear: a dulled oil ridge across the deck edge where lane conditioner stops, and a polished traffic band down the centre boards where balls land.",
        "surround": "The pit end of a bowling house - the pinsetter shroud with its heavy rubber curtain standing across the back, the ball-return hood at the left frame edge, the two gutters dropping away either side, and the approach receding into house gloom beyond.",
        "lighting": "Cool ceiling coves above the pit at about 5300 K, raking down the lane from the approach end; the light skims the lacquer so the deck glows evenly with no hotspot, gives each pin one long soft shadow that separates it from its neighbour, and shows the Surlyn coating as a deep semi-gloss against the matte base rings.",
        "object_class": "Regulation tenpin bowling pins from a coloured glow set - 381 mm tall, 121 mm maximum belly diameter, 1.6 kg, bottom-heavy, unmistakable in silhouette at any size.",
        "construction_features": [
            "a moulded base ring that sets the stance and lifts the belly clear of the deck",
            "two turned collar stripes cut into the neck",
            "the hard-maple core seam visible where the Surlyn coating stops short of the base",
            "the pronounced belly-to-neck waist that gives the pin its shoulder",
            "a crowned head with a small flat top face",
        ],
        "materials": "Surlyn coating over hard maple: a deep, faintly rubbery semi-gloss that holds saturation under raking light, against the bare coated base ring which reads matte. Two materials, two light responses, in one object.",
        "use_marks": [
            "a satin-scuffed band across the belly on the strike face only, where balls have hit",
            "a thin gloss ring of transferred lane oil around the base ring and nowhere else",
            "one chipped lacquer nick on a single collar stripe where pins have clashed",
        ],
        "props": [
            "the pinsetter shroud and rubber curtain standing across the back wall, a clear pin-length behind the last pin",
            "the ball-return hood at the left frame edge, entirely outside the deck",
            "a single house ball seated in the return rack at the far left, beyond the gutter",
            "a coiled lane-conditioner hose hung on the pit wall above and behind the shroud",
        ],
        "colour_carriers": {
            "red": "a red Surlyn glow-set pin coat",
            "orange": "an orange glow-set pin coat",
            "yellow": "a yellow glow-set pin coat",
            "green": "a green glow-set pin coat",
            "cyan": "a teal glow-set pin coat (glow houses stock it)",
            "blue": "a blue glow-set pin coat",
            "magenta": "a hot-pink glow-set pin coat",
        },
        "fit_conditions": "Not for a top-down abstract: a pin's fall is only legible from the side or a low three-quarter. Not for a family whose pieces change colour as they fall (O-24's measured tracker failure). Not where the abstract pieces are flat plates - a pin is tall and bottom-heavy, so gap:height re-ranks every gap (T9). Requires a chain whose largest surviving gap still exceeds one pin height after rescaling.",
        "answer_risks": ["T9", "T14", "T17", "T23", "T24", "T29", "T32"],
    },
    {
        "id": "CONTACT-02",
        "name": "Village skittle alley",
        "domain_tag": "village_skittle_alley",
        "mechanic_classes": ["toppling-cascade"],
        "activity": "A pub skittle team setting the pins for the next leg on a summer evening; the sticker-up has just stood the row and stepped away.",
        "camera": "from a low three-quarter angle",
        "surface": "A rolled turf alley strip, mown short and striped by the roller, edged on both long sides by a low weathered chestnut kerb rail let into the ground. Mid-green, wholly diffuse, no specular at all; the stripe direction runs along the alley so the ground reads as a lane rather than a field. Wear: a bare compacted scar where the pins are stood each week, and a shallow worn channel along the kerb rail.",
        "surround": "A pub garden - a clipped beech hedge across the back with a gate in it, trestle seating off to the right well clear of the alley, a ridge-tiled outbuilding roofline beyond the hedge, and unmown rough grass either side of the kerb rails.",
        "lighting": "High thin overcast, neutral and shadow-soft, from overhead and slightly behind camera; it keeps every painted band on the pins at its true hue, puts a faint contact shadow under each base, and avoids the colour cast a low sun would throw across the turf.",
        "object_class": "Turned ash skittle pins, 280 mm tall, 70 mm at the belly, with a flat sawn base - a village-alley pin, fatter and shorter than a tenpin and clearly hand-turned.",
        "construction_features": [
            "a lathe-turned profile with a rounded crown and a distinct neck bead",
            "a painted colour band around the waist, cut cleanly at two turned shoulders",
            "a flat sawn base showing end grain around the painted skirt",
            "visible lathe tool chatter in the turning below the belly",
        ],
        "materials": "Close-grained ash under a thin water-based paint that lets the grain telegraph through; satin, never glossy, so the painted band holds its hue at any angle while the bare base end reads pale and matte.",
        "use_marks": [
            "paint worn back to bare ash on the belly where balls strike, on one side only",
            "green turf staining on the sawn base edge",
            "a small split at the crown of one pin, stopped with a dab of glue",
        ],
        "props": [
            "three wooden skittle balls resting in the rough grass outside the right-hand kerb rail",
            "a canvas pin bag slumped against the hedge behind the back pin",
            "a chalk score slate hanging blank on the outbuilding wall beyond the hedge",
            "a rolled strip of alley matting stood on end against the gatepost at the far left",
        ],
        "colour_carriers": {
            "red": "a vermilion painted waist band",
            "orange": "an orange waist band from the same paint range",
            "yellow": "a chrome-yellow waist band",
            "green": "a grass-green waist band - but see fit_conditions, the turf owns green",
            "cyan": "unsupported in traditional sets; only as a deliberately repainted modern set, say so in the brief",
            "blue": "a cobalt waist band",
            "magenta": "unsupported by trade paint here; use a repainted set or another domain",
        },
        "fit_conditions": "Do not stage a green tracked piece here - the turf owns green and cyan-green (surface hue conflict). Not for a top-down abstract. The turf is soft: a fallen pin beds slightly, so avoid any family that measures a precise fallen-tip position. Outdoors means wind - ban any moving foliage in the motion sentence.",
        "answer_risks": ["T9", "T14", "T17", "T23", "T25", "T29", "T30"],
    },
    {
        "id": "CONTACT-03",
        "name": "Chocolatier's tempering slab",
        "domain_tag": "chocolatier_tempering_slab",
        "mechanic_classes": ["toppling-cascade"],
        "activity": "A patissier has set a run of finished praline batons on the cold slab to check the temper set before boxing, standing them on end so the shell seams can be inspected.",
        "camera": "from the side at eye level",
        "surface": "A honed Carrara marble pastry slab, cool white with grey veining, set into a stainless surround. Honed rather than polished, so it returns a cool diffuse bounce and no reflection; the chipped arris at the near edge shows a faint translucency. Wear: a matte cocoa-butter ghost where the slab is scraped every day, and a chipped corner rounded by years of scraper strikes.",
        "surround": "A patisserie back kitchen - a stainless splashback with a shelf of moulds above it, a deep sink at the far left, a blast-chiller door standing ajar in the back wall, and a wheeled rack of empty trays parked beyond the slab.",
        "lighting": "A tall north window off to the left at about 5600 K, soft and directional; it grazes the batons so the tempered shell shows its satin gloss, the decorative cocoa-butter stroke stays matte against it, and the marble picks up a long soft falloff toward the back of the slab.",
        "object_class": "Filled praline batons, 37 x 16 x 14 mm, stood on end - short, square-shouldered and clearly confectionery rather than a generic block.",
        "construction_features": [
            "a moulded diagonal ridge running the length of the front face",
            "a thin shell seam where the two mould halves closed, visible down both short sides",
            "a flat deliberately finished base foot that lets the baton stand square",
            "one cut sample in the row showing the filling and shell thickness in section",
        ],
        "materials": "Properly tempered couverture: a satin gloss with a tight, slightly waxy specular that breaks at the ridge, over a matte interior filling where the cut face shows. The painted cocoa-butter stroke sits matte on the gloss - two finishes on one body.",
        "use_marks": [
            "a faint fingerprint bloom on one shoulder where a baton was handled",
            "a cocoa-butter dusting collected in the mould seam only",
            "a scraper nick on the base foot of the end baton",
        ],
        "props": [
            "a polycarbonate praline mould laid flat beyond the far end of the row, outside the contact path",
            "a piping bag folded over on itself at the right frame edge",
            "a bench scraper leaning against the stainless splashback behind the slab",
            "a stack of flat pastry boxes on the rack in the background",
        ],
        "colour_carriers": {
            "red": "a coloured cocoa-butter shell tint (crimson is a standard chocolatier colour)",
            "orange": "an orange cocoa-butter shell tint",
            "yellow": "a lemon cocoa-butter shell tint",
            "green": "a pistachio-green cocoa-butter shell tint",
            "cyan": "a turquoise cocoa-butter tint - real in the trade, though unusual on a dark shell",
            "blue": "a cobalt cocoa-butter tint",
            "magenta": "a raspberry cocoa-butter tint, the strongest hue in the range",
        },
        "fit_conditions": "Only for a side-view abstract. The shells are brittle: ban fracture in the motion sentence unless the source contains it (T17). Marble is cold and hard, so a toppled baton slides a little - not for a family that measures an exact fallen position. Never stage on a warm surface; a softened shell deforms and the outline stops being rigid.",
        "answer_risks": ["T9", "T14", "T17", "T23", "T29", "T32"],
    },
    {
        "id": "CONTACT-04",
        "name": "Cold-process soap curing loft",
        "domain_tag": "soap_curing_loft",
        "mechanic_classes": ["toppling-cascade"],
        "activity": "A soapmaker has stood a freshly cut batch on end along a slatted curing shelf so air reaches all six faces during the four-week cure.",
        "camera": "from the side at eye level",
        "surface": "A slatted spruce curing shelf, unfinished and pale, the slats running across the frame with open gaps between them so light falls through; the timber is dry, chalky and completely matte, with soda bloom collected in the saw fuzz. Wear: a pale soap-dust line along each slat where bars have stood before, and a darkened slat end where a hand grips the shelf to pull it out.",
        "surround": "A soapmaker's loft - the underside of a pitched roof with daylight through a rooflight, further loaded curing shelves receding in racks behind, a stack of collapsed shipping cartons against the knee wall, and a coil of jute twine hanging from a rafter nail.",
        "lighting": "A rooflight directly above and slightly forward at about 5400 K, diffuse from the overcast sky; it puts a soft top edge on every bar, lets the soda bloom read as a chalky veil on the cut faces, and leaves the slat gaps as soft dark bands rather than hard lines.",
        "object_class": "Cold-process soap bars cut from a loaf, 90 x 60 x 25 mm, stood on the 90 x 25 face - handmade proportions, slightly out of square.",
        "construction_features": [
            "a wire-cut face with the fine ripple the cutting wire leaves",
            "a bevelled top arris planed by hand after cutting, crisp on one edge and softer on another",
            "an impressed maker's stamp sunk into one large face, unlettered",
            "a flat trimmed base face, deliberately squared so the bar stands",
        ],
        "materials": "Saponified oils: a dense, waxy, wholly matte body with a faint translucency at the thin bevelled arris where light passes a millimetre of soap; the soda bloom on the cut face scatters slightly differently from the planed bevel.",
        "use_marks": [
            "soda bloom concentrated on the wire-cut faces, absent from the planed bevels",
            "a thumb dent in the soft edge of the bar at the end of the row, from handling while green",
            "a faint slat print on the base of each bar where it has sat",
        ],
        "props": [
            "a loaf mould with its silicone liner peeled back, standing on the shelf below and to the left",
            "a soap cutter with its wire slack, hung on the knee wall behind",
            "a bundle of kraft belly bands, unprinted, sitting on the rack behind the row",
            "a pair of stacked curing shelves visible in the background, loaded and out of focus",
        ],
        "colour_carriers": {
            "red": "a madder-toned clay colourant worked through the batch",
            "orange": "an annatto or paprika oleoresin colourant",
            "yellow": "a turmeric or yellow oxide colourant",
            "green": "a French green clay or spirulina colourant",
            "cyan": "an indigo-and-white blend, the honest cold-process cyan",
            "blue": "an ultramarine oxide colourant",
            "magenta": "a madder-root or alkanet magenta, genuinely achievable in soap",
        },
        "fit_conditions": "Soap is soft (T17): only for families where nothing measures an exact contact point or a precise fallen outline. Not for a top-down abstract. The slat gaps are a regular line field - do not use under any family whose abstract contains drawn structure the gate might key on. Bars are matte and hold hue well, but a pale pastel colourant will fail the saturation floor; specify a strong colourant load.",
        "answer_risks": ["T9", "T14", "T17", "T23", "T29", "T30"],
    },
    {
        "id": "CONTACT-05",
        "name": "Bookshop window ledge",
        "domain_tag": "bookshop_window_ledge",
        "mechanic_classes": ["toppling-cascade"],
        "activity": "A bookseller is dressing the front window, standing a run of cloth-bound hardbacks upright along the ledge before the acrylic risers go in behind them.",
        "camera": "from the side at eye level",
        "surface": "A painted timber window ledge, deep enough to stand a book on, finished in a chipped eggshell that reads as a low even sheen; the paint has been built up over many repaints so the arris is soft and the brush direction runs along the ledge. Wear: a scuffed band along the front lip where stock is slid in and out, and a sun-bleached pale patch at the end nearest the glass.",
        "surround": "A small independent bookshop seen from inside - the shop window and its glazing bar filling the background with a soft-focus street beyond, a brass stay bar across the upper glass, shelving retreating into the shop at the left edge, and a folded step stool against the pier at the right.",
        "lighting": "Bright overcast daylight through the window behind the row at about 6000 K, with a white bounce card out of frame returning light onto the spines; the cloth bindings read as a dry matte weave, the head-bands catch a faint sheen, and the backlight keeps the gaps between books as clean dark slots.",
        "object_class": "Cloth-bound hardbacks, 216 x 138 x 32 mm, standing on their tail edges - real book proportions, each with its own block thickness.",
        "construction_features": [
            "a rounded and backed spine with visible joint grooves either side",
            "square-cut boards overhanging the text block on three edges",
            "coloured head-bands showing at the top of the spine",
            "a cut and slightly uneven page block whose leaves read individually at the fore-edge",
        ],
        "materials": "Book cloth over board: a dry matte weave that takes dye deeply and holds it, against the paper block's warmer, softer scatter and the faint sheen of the head-band silk. Three materials, three responses.",
        "use_marks": [
            "bumped corners at the head of the spine on two volumes, where they have been pulled off a shelf",
            "a faint shelf-line of dust along the bottom board edge only",
            "a sun-faded band on the one spine that has faced the glass longest",
        ],
        "props": [
            "two acrylic book risers laid flat behind the row, well clear of the tipping path",
            "a roll of white display gum tape on the ledge at the far right, outside the chain",
            "a wheeled stock trolley just visible in the shop behind, at the left frame edge",
            "a brass window stay bar crossing the glass above the row",
        ],
        "colour_carriers": {
            "red": "a scarlet-dyed book cloth binding",
            "orange": "a saffron book cloth binding",
            "yellow": "a mustard book cloth binding",
            "green": "a bottle-green book cloth binding",
            "cyan": "a duck-egg book cloth - real in the range but the weakest hue here; verify saturation",
            "blue": "a royal-blue book cloth binding",
            "magenta": "a fuchsia book cloth binding",
        },
        "fit_conditions": "Books carry titles - specify blind-stamped or entirely undecorated cloth, no lettering on spines or boards (the contract bans text). Not for a top-down abstract. A book is compliant at the joint (T17) so it does not topple as a perfect rigid body; unsuitable where contact timing is graded. Backlight through glass will silhouette anything dark - keep tracked hues bright.",
        "answer_risks": ["T9", "T14", "T17", "T23", "T26", "T29", "T30"],
    },
    {
        "id": "CONTACT-06",
        "name": "Nail-bar colour tier",
        "domain_tag": "nail_bar_colour_tier",
        "mechanic_classes": ["toppling-cascade"],
        "activity": "A salon technician is restocking the colour tier, standing a new delivery of polish bottles in a row along the front step of the display before they are sorted into the shade order.",
        "camera": "from the side at eye level",
        "surface": "The front step of a clear acrylic display tier, 8 mm thick with a flame-polished front arris that lights up as a bright edge line; the acrylic is faintly scuffed to a satin haze on top from bottles being slid along it, and it stands on a pale terrazzo shelf whose marble chips read as fine pale flecks. Wear: a haze of fine slide-scratches on the step only, and a sticky ring of dried lacquer near one end.",
        "surround": "A small nail salon - a mirrored back panel reflecting a soft daylight window, further filled tiers rising behind the front step, a rolled towel stack on a low unit at the right, and a dust-extractor hood parked against the wall beyond.",
        "lighting": "A broad neutral 5500 K LED soft strip above the tier and slightly in front, diffused through an opal lens; it lights the lacquer columns through the glass so each bottle glows with its own colour, keeps the black caps as clean dark shapes, and deliberately avoids the coloured salon accent lighting that would shift every measured hue.",
        "object_class": "Nail polish bottles, roughly 45 mm tall on a 30 mm square body, standing on the step - a small, heavy, obviously glass object with a lacquered cap.",
        "construction_features": [
            "a faceted or fluted moulded glass body with visible mould seams at two corners",
            "a stepped shoulder where the body necks into the threaded collar",
            "a lacquered cap with a knurled grip band, concealing the brush stem",
            "a visible lacquer meniscus and an internal ring of dried colour inside the shoulder",
        ],
        "materials": "Moulded glass with a dense pigmented lacquer behind it: the glass carries a hard pinpoint specular at every facet while the lacquer column behind reads as a deep saturated body colour, and the cap is a soft semi-gloss that takes no highlight of its own.",
        "use_marks": [
            "a dried lacquer drip down one shoulder, stopping at the body's widest facet",
            "a thumb smudge on the knurled cap band of the bottle at the near end",
            "a chipped flame-polished arris on the acrylic step directly beneath the row",
        ],
        "props": [
            "a shallow dish of cotton pads on the terrazzo shelf to the left, outside the row",
            "a capped bottle of remover standing at the far right edge, beyond the last bottle",
            "a rolled towel stack on the low unit behind",
            "a dust-extractor hood against the back wall, well behind the tier",
        ],
        "colour_carriers": {
            "red": "a classic pillar-box lacquer",
            "orange": "a coral lacquer",
            "yellow": "a lemon creme lacquer",
            "green": "an emerald creme lacquer",
            "cyan": "a turquoise creme lacquer - polish is one of the few consumer goods with a true cyan",
            "blue": "a cobalt creme lacquer",
            "magenta": "a fuchsia creme lacquer, the densest hue in the range",
        },
        "fit_conditions": "Base labels are text - specify unlabelled sample bottles. The bottles are small (45 mm); only use where the abstract pieces are already small in frame or the framing is close (T32). Glass bottles shatter - ban fracture. The mirrored back panel can duplicate a tracked object (T22/T24): specify the mirror as fogged or out of the tipping path.",
        "answer_risks": ["T9", "T14", "T22", "T24", "T26", "T29", "T32"],
    },
    {
        "id": "CONTACT-07",
        "name": "Chiller facing run",
        "domain_tag": "chiller_facing_run",
        "mechanic_classes": ["toppling-cascade"],
        "activity": "A shop assistant is facing up the chilled aisle before opening, standing the yoghurt pots in a single front row along the shelf lip with the gaps in the run still to be closed.",
        "camera": "from the side at eye level",
        "surface": "A stainless chiller shelf with a rolled front lip and a perforated deck, #4 brushed finish running left to right so highlights streak along the brush grain; it is cold enough to carry a faint condensation bloom that kills the specular in patches. Wear: a polished band along the rolled lip where stock is dragged forward, and dulled perforations under the row where spillage has been wiped repeatedly.",
        "surround": "A supermarket chilled aisle - the glazed chiller upright behind with further loaded shelves receding, an air-curtain slot along the top, a roll cage of empty crates parked at the left frame edge in the aisle, and the vinyl aisle floor reflecting a strip of ceiling light at the bottom of frame.",
        "lighting": "Neutral 5000 K chiller strip lighting from the front canopy above and slightly forward; the lids read at their true hue, the foil seals catch a clean specular arc, and the brushed steel deck is deliberately lit from an angle that streaks rather than blows out.",
        "object_class": "Single-serve yoghurt pots, 65 mm rim diameter x 75 mm tall, standing on the shelf - a tapered truncated-cone pot with a lid, instantly readable as chilled dairy.",
        "construction_features": [
            "a tapered moulded wall with a visible draft line and a stacking rib halfway down",
            "a rolled rim flange that the foil seal is welded to",
            "a peel-tab on the foil seal, folded back on one pot",
            "a flat moulded base disc with a central gate mark",
        ],
        "materials": "Injection-moulded polypropylene with a matte-satin skin that holds saturation well, against the mirror-bright aluminium foil seal on top - a hard specular disc sitting on a diffuse body.",
        "use_marks": [
            "a crease in the foil seal of the pot nearest camera, where a thumb pressed it",
            "a condensation bead line along the base of every pot at the shelf contact only",
            "a scuffed stacking rib on one pot, from the crate",
        ],
        "props": [
            "a stack of empty delivery crates in a roll cage at the left, out in the aisle and clear of the shelf",
            "a shelf-edge ticket rail running along the lip, blank and unprinted",
            "further loaded shelves behind and above the row, inside the chiller",
            "an air-curtain slot along the top of the chiller opening",
        ],
        "colour_carriers": {
            "red": "a red-lidded pot from a fruit range",
            "orange": "an orange-lidded pot",
            "yellow": "a yellow-lidded pot",
            "green": "a green-lidded pot",
            "cyan": "a turquoise-lidded pot - dairy ranges do stock it",
            "blue": "a blue-lidded pot",
            "magenta": "a raspberry-magenta lidded pot",
        },
        "fit_conditions": "Printed sleeves and lids are text - specify plain unprinted pots and a blank ticket rail. Pots are light and tall for their base; they scatter rather than fall cleanly, so this is unsuitable where the fallen position is graded. Not for a top-down abstract. Condensation on stainless can read as extra blobs - keep the deck neutral and unsaturated.",
        "answer_risks": ["T9", "T14", "T17", "T24", "T26", "T29", "T32"],
    },
    {
        "id": "CONTACT-08",
        "name": "Lane-closure cone taper",
        "domain_tag": "lane_closure_cone_taper",
        "mechanic_classes": ["toppling-cascade", "elastic-collision"],
        "activity": "A highways crew has just set out the taper for a lane closure; the cones stand in a line along the lane line with the spacing still being adjusted from the back of the van.",
        "camera": "from a low three-quarter angle",
        "surface": "Hot-rolled asphalt carriageway, dark grey-brown with the aggregate showing through a polished traffic band; matte where it is coarse and faintly glossy in the polished wheel tracks, so the light reads as two dull lanes with dry chippings between them. Wear: a bleeding bitumen patch where a trench was reinstated, and the thermoplastic lane line worn to a ghost through the wheel track.",
        "surround": "A suburban dual carriageway - a low kerb and a grass verge on the near side, a lighting column and a steel safety barrier running away into the distance, the crew van parked on the hard shoulder well behind the last cone, and a bridge parapet closing the far background.",
        "lighting": "Bright overcast at about 6200 K, flat and directionless with a faint top bias; the fluorescent cone sleeves read at full saturation without the colour cast that low sun would throw across the asphalt, and each cone keeps a soft grounded shadow that proves it is standing.",
        "object_class": "Road traffic cones, 750 mm tall on a 400 mm square base - the standard highway cone, tall, hollow and heavily weighted at the foot.",
        "construction_features": [
            "a one-piece moulded cone with a square skirted base and a moulded carrying handle at the apex",
            "a retro-reflective sleeve band around the upper cone, stepped proud of the surface",
            "moulded ribs running down the four corners of the skirt",
            "a hollow interior visible at the apex opening",
        ],
        "materials": "Flexible PVC with a chalky matte bloom that holds fluorescent pigment, against the reflective sleeve's glass-bead surface which flares to a much brighter value under any direct light - two very different responses on one body.",
        "use_marks": [
            "tyre-rubber transfer smeared across one face of the skirt only",
            "grit trapped in the moulded corner ribs at the base",
            "a scuffed and slightly delaminated edge on the reflective sleeve of the leading cone",
        ],
        "props": [
            "a stack of nested spare cones on the van tail lift, behind the last cone in the row",
            "a rolled bundle of lane-closure netting on the verge, off the carriageway",
            "a lighting column standing on the verge well outside the taper",
            "a steel safety barrier running along the far side of the lane",
        ],
        "colour_carriers": {
            "red": "a red-sleeved cone (the standard UK/EU highway cone)",
            "orange": "a fluorescent orange cone body",
            "yellow": "a fluorescent yellow-green cone body used on utility works",
            "green": "a green-sleeved cone used to mark a safe lane",
            "cyan": "unsupported - highway livery has no cyan; use another domain if a cyan element is tracked",
            "blue": "a blue-sleeved cone marking a water or potable-service works",
            "magenta": "unsupported - not a highway colour",
        },
        "fit_conditions": "A cone is hollow and weighted: it wobbles, rights itself, and does not transmit a clean impulse to its neighbour. Only use for a short chain or a family where propagation timing is not graded. Retro-reflective bands flare under a hard source - keep the light overcast. No people, no hi-vis worn garments, no van signage (text ban). Cyan and magenta cannot be carried here at all.",
        "answer_risks": ["T9", "T14", "T17", "T23", "T25", "T29"],
    },
    {
        "id": "CONTACT-09",
        "name": "Allotment pot coping",
        "domain_tag": "allotment_pot_coping",
        "mechanic_classes": ["toppling-cascade"],
        "activity": "A plotholder is drying a run of newly washed glazed pots along the top of the brick coping before they go back into the shed for the winter.",
        "camera": "from a low three-quarter angle",
        "surface": "The flat brick-on-edge coping of a garden wall, a single course wide, laid in a soft lime mortar that has weathered back below the brick faces; the bricks are hand-made stocks with a sanded matte face that drinks light, each one slightly different in tone. Wear: moss established only in the mortar joints on the shaded side, and a chipped arris on the coping where pots have been dragged.",
        "surround": "An allotment plot - a timber shed with a felted roof to the left, a runner-bean frame of bamboo canes rising behind the wall, raised beds and a water butt beyond the coping, and rough grass paths between plots receding at the right.",
        "lighting": "Bright overcast at about 6300 K from above and slightly left; it lifts the glaze on every pot to a single soft highlight that follows the curve, keeps the fired clay inside the rims as a warm matte contrast, and leaves the brick reading dry rather than wet.",
        "object_class": "Glazed stoneware plant pots, 150 mm rim diameter x 140 mm tall, standing on the coping - a proper flowerpot taper with a rolled rim and a drain hole.",
        "construction_features": [
            "a rolled thickened rim with a glaze break to a paler line over the edge",
            "an unglazed foot ring showing the raw clay body",
            "a central drain hole with a glaze run stopping short of it",
            "throwing rib marks spiralling up the outside wall",
        ],
        "materials": "Cone-6 stoneware glaze over a dark clay body: the glaze pools darker in the throwing ribs and thins to the clay colour over the rim, so one object shows a glossy pooled hue, a translucent thin edge and a completely matte raw foot.",
        "use_marks": [
            "a tide line of dried limescale inside the rim only, from standing in a water butt",
            "compost staining trapped in the unglazed foot ring",
            "a glaze chip at one rim, exposing a crescent of pale clay",
        ],
        "props": [
            "a galvanised watering can standing on the path below the wall, well outside the row",
            "a stack of nested plastic seed trays against the shed wall at the left",
            "a bundle of bamboo canes leaning on the bean frame behind the coping",
            "a water butt with its lid ajar at the far end of the wall, beyond the last pot",
        ],
        "colour_carriers": {
            "red": "an iron-red stoneware glaze",
            "orange": "a shino or persimmon glaze",
            "yellow": "a titanium-yellow glaze",
            "green": "a copper-green glaze",
            "cyan": "a copper turquoise glaze - a studio staple and a genuine cyan",
            "blue": "a cobalt glaze",
            "magenta": "unsupported at stoneware temperature; use an underglaze-decorated earthenware pot and say so",
        },
        "fit_conditions": "Pots are brittle and round-based: ban fracture, and do not use where a fallen piece's exact resting angle is graded (a pot rolls). Not for a top-down abstract. Glaze is glossy - light it broadly or the hue blob will be eaten by a hotspot. The mortar joints are a regular line field; avoid under families whose abstract carries drawn structure.",
        "answer_risks": ["T9", "T14", "T17", "T23", "T29", "T32"],
    },
    {
        "id": "CONTACT-10",
        "name": "Chandlery dipping rail",
        "domain_tag": "chandlery_dipping_rail",
        "mechanic_classes": ["toppling-cascade"],
        "activity": "A candle maker has cut a batch of dipped tapers off the dipping frame and stood them upright along the cooling rail to set before they are trimmed and paired.",
        "camera": "from the side at eye level",
        "surface": "A waxed steel cooling rail, a flat bar 60 mm wide with a turned-up lip, the steel darkened by decades of wax build-up into a soft mottled bronze that scatters light without any mirror; drips have set along it as low ridges. Wear: a wax-free polished stripe where candles are slid off, and a bright ground nick where the trimming knife lands each time.",
        "surround": "A small chandlery - a row of tall dipping vats set into a bench-height frame behind, a wall of hanging dipping frames, a cooling fan grille high on the back wall, and the double doors to the pouring room standing open at the right.",
        "lighting": "A neutral 5200 K overhead diffuser panel above and slightly behind the rail; wax is translucent, so the backish light glows through the top 10 mm of every taper, shows the dip layers as faint concentric bands at the cut base, and leaves the wicks as crisp dark verticals.",
        "object_class": "Hand-dipped taper candles, 180 mm tall x 20 mm at the base tapering to 14 mm, standing on their trimmed feet - visibly dipped rather than moulded.",
        "construction_features": [
            "concentric dip layers visible as rings in the cut base",
            "a trimmed flat foot, sliced square so the taper stands",
            "a braided cotton wick standing proud of the crown by 8 mm",
            "a slight ovality and a shoulder where the last dip stopped short",
        ],
        "materials": "Dyed paraffin over a beeswax core: a waxy semi-translucent body that transmits light through the thinner crown, a matte surface bloom that scatters, and the wick reading as an entirely absorbing dark thread. Translucency plus bloom is the material story here.",
        "use_marks": [
            "a set drip frozen down one side of a single taper, from the last dip",
            "a thumb print in the soft wax near the base of the end candle",
            "a wax build-up ridge on the rail directly under each standing foot",
        ],
        "props": [
            "a dipping frame hanging on the back wall behind the rail, empty",
            "a tall dipping vat with its lid on, set in the frame beyond the row",
            "a pair of wick scissors laid on the rail lip beyond the last candle",
            "a coil of undipped wick on a spool at the right frame edge",
        ],
        "colour_carriers": {
            "red": "a scarlet wax dye",
            "orange": "an amber wax dye",
            "yellow": "a beeswax-yellow or dyed yellow taper",
            "green": "a bottle-green wax dye",
            "cyan": "a turquoise wax dye - candle dye ranges are full-gamut",
            "blue": "a cobalt wax dye",
            "magenta": "a fuchsia wax dye",
        },
        "fit_conditions": "A taper is slender: it reads only as part of a row, never alone, and at 20 mm it is small at 960 x 640 (T32). Wax is soft and deforms on impact (T17) - unsuitable where a contact point or fallen outline is graded. Translucency means the hue reads brighter at the crown than the base; specify a strong dye load so the whole body clears the saturation floor.",
        "answer_risks": ["T9", "T14", "T17", "T29", "T30", "T32"],
    },
    {
        "id": "CONTACT-11",
        "name": "Trade paint tinting gantry",
        "domain_tag": "paint_tinting_gantry",
        "mechanic_classes": ["toppling-cascade"],
        "activity": "A decorators' merchant is working through a tinting queue; freshly dispensed litre tins stand in a line along the gantry ledge waiting for the shaker, lids pressed on but not yet seamed.",
        "camera": "from the side at eye level",
        "surface": "A powder-coated steel gantry ledge in flat grey, with a turned-down front edge and a row of countersunk fixings; the coating is a true matte that gives no highlight at all, so objects on it read entirely by their own value. Wear: a fan of dried tint spots clustered only under the dispenser nozzle, and a galled bright patch where tins are dragged across the ledge lip.",
        "surround": "A trade paint counter area - the tinting machine's canister head immediately behind the ledge, a wall of stacked base tins receding to the left, the shaker cabinet with its door open at the right, and a roller rack against the far wall.",
        "lighting": "A neutral 5000 K linear fitting above and just in front of the ledge, diffused; it puts one soft band of light across the tin lids, keeps the wet tint rings on the lids readable as glossy discs, and holds the matte grey ledge dark enough that the tins separate cleanly.",
        "object_class": "One-litre paint tins, 100 mm diameter x 125 mm tall, standing on the ledge - a straight-sided lever-lid tin, not a tapered bucket.",
        "construction_features": [
            "a rolled lever-lid ring with a bead the lid snaps into",
            "a seamed body with a visible side lock seam running vertically",
            "a swing handle on two pressed ears, hanging down one side",
            "a recessed base with a stamped ring",
        ],
        "materials": "Tinplate with a matte-white base coat, against the dispensed colour sitting as a glossy wet ring on the lid and a run down the seam - a dry matte body carrying a wet gloss patch, which is exactly where the hue lives.",
        "use_marks": [
            "a single tint run down the side lock seam of one tin only",
            "dried colourant crusted in the lever-lid bead of the tin nearest the dispenser",
            "a dented rim on the tin at the end of the row, from a dropped lid",
        ],
        "props": [
            "the tinting machine canister head immediately behind the ledge and above the row",
            "a stirring paddle standing in a jar at the left, off the ledge",
            "the open shaker cabinet at the right frame edge, beyond the last tin",
            "a stack of unopened base tins on a pallet on the floor behind",
        ],
        "colour_carriers": {
            "red": "a wet ring of red tint on the lid and a run down the seam",
            "orange": "an orange tint ring",
            "yellow": "a yellow-oxide tint ring",
            "green": "a phthalo-green tint ring",
            "cyan": "a phthalo-cyan tint ring - cyan is a primary in every tinting system, so this setting carries it with a genuine reason",
            "blue": "an ultramarine tint ring",
            "magenta": "a quinacridone magenta tint ring - also a system primary",
        },
        "fit_conditions": "Tins carry printed labels - specify plain unprinted base tins with the colour only on the lid. The hue lives on a lid disc seen from the side, so this suits a top-down or high three-quarter abstract better than a pure side view; check that the tracked area clears the minimum blob size. A full litre tin is heavy and does not topple easily - specify empty or part-filled tins in the brief.",
        "answer_risks": ["T9", "T14", "T24", "T26", "T29", "T32"],
    },
    {
        "id": "CONTACT-12",
        "name": "Science prep-room reagent sill",
        "domain_tag": "prep_room_reagent_sill",
        "mechanic_classes": ["toppling-cascade", "liquid-level"],
        "activity": "A school technician is making up solutions for the afternoon's practicals; the freshly filled reagent bottles stand in a line along the prep-room sill with their coded caps loosely on.",
        "camera": "from the side at eye level",
        "surface": "A cast epoxy resin sill in matte charcoal, dished very slightly toward a drip channel at the front; the resin drinks light and only shows a sheen at a grazing angle, so every glass bottle on it reads as a bright object against a dark field. Wear: a ring of etched matte patches where spills have been left to dry, and a polished lip along the drip channel where bottles are slid.",
        "surround": "A school chemistry prep room - a fume-cupboard sash half-raised behind the sill, a wall of stock shelving with unlabelled amber bottles to the left, a wash-up sink with a drying rack at the right, and a pegged apron hook on the door beyond.",
        "lighting": "A neutral 5300 K diffused ceiling panel overhead with a white bounce behind the row; the dyed solutions transmit rather than reflect, so each bottle glows with its own colour through the glass, the meniscus reads as a crisp bright line, and the matte resin sill stays dark enough to separate them all.",
        "object_class": "Borosilicate reagent bottles, 100 mL, 56 mm diameter x 105 mm tall, standing on the sill - thick-walled laboratory glass with a coloured screw cap.",
        "construction_features": [
            "a GL45 threaded neck with a moulded pour ring under the cap",
            "a coloured polypropylene cap with axial knurling",
            "a thick flat base that makes the bottle genuinely stable",
            "a visible meniscus and a bubble train on the inner wall of the filled bottles",
        ],
        "materials": "Borosilicate glass plus dyed aqueous solution: the glass carries hard specular slivers at the shoulder and neck while the solution behind it is a deep transmissive colour that changes value with the column depth, and the cap is a matte-satin solid. Transmission, specular and matte in one object.",
        "use_marks": [
            "an etched matte haze on the base of the oldest bottle, from years of standing on the resin",
            "a dried salt crust in the cap knurling of one bottle only",
            "a chipped pour ring on the bottle at the near end",
        ],
        "props": [
            "a wash bottle standing at the far left of the sill, beyond the row",
            "a drying rack of inverted beakers at the sink behind and to the right",
            "the raised fume-cupboard sash directly behind the row, well clear of it",
            "a stock shelf of unlabelled amber bottles on the wall at the left",
        ],
        "colour_carriers": {
            "red": "a cobalt-thiocyanate or dilute methyl-red solution",
            "orange": "a potassium dichromate or methyl-orange solution",
            "yellow": "a potassium chromate solution",
            "green": "a nickel chloride or fresh chromium(III) solution",
            "cyan": "copper sulfate solution - the textbook cyan, and the single most defensible cyan in the whole vocabulary",
            "blue": "a concentrated copper tetrammine or methylene-blue solution",
            "magenta": "a potassium permanganate solution",
        },
        "fit_conditions": "Moulded graduations and printed labels are text - specify unlabelled bottles with no graduation numerals. The hue lives in the liquid column, so it is lost if a bottle is nearly empty; specify a fill level in the brief. Glass shatters - ban fracture. Reads equally as a liquid-level setting for a joined-vessel family, but the bottles are not joined; do not present a row of separate bottles as communicating vessels.",
        "answer_risks": ["T9", "T11", "T14", "T26", "T29", "T32"],
    },
    {
        "id": "CONTACT-13",
        "name": "Coconut-shy tin rail",
        "domain_tag": "coconut_shy_tin_rail",
        "mechanic_classes": ["toppling-cascade", "projectile-bounce"],
        "activity": "A fairground stallholder is resetting a knock-em-down stall between customers, standing the painted tins back up in a line along the rail at the back of the booth.",
        "camera": "from the side at eye level",
        "surface": "A painted timber rail across the back of the booth, 90 mm deep, finished in a thickly built-up gloss enamel that has been repainted so many times the arris is rounded and the brush marks read as long ripples; it takes a single soft specular band along its length. Wear: a chipped strip along the front lip where tins are knocked off every few minutes, and worn-through paint showing bare timber at the two ends where hands grip.",
        "surround": "A travelling fairground stall - striped canvas awning above and to both sides, a sagging net backdrop behind the rail, a prize shelf of soft toys high on the left, and the lit midway with other stalls out of focus beyond the booth opening.",
        "lighting": "Bright overcast daylight through the open front of the booth at about 6000 K, with a neutral white festoon strip under the awning as fill; the enamel tins hold their hue, the canvas above is deliberately unsaturated so it cannot tint the scene, and each tin keeps a clean contact shadow on the rail.",
        "object_class": "Painted tin cans, 75 mm diameter x 110 mm tall, standing open-end-down on the rail - a plain cylindrical food can repurposed and repainted.",
        "construction_features": [
            "rolled double seams at both ends, standing proud of the body",
            "two rolled beads pressed into the body wall as stiffening rings",
            "a residual side seam running the full height",
            "an open cut end, downward, with the burr visible where the paint has worn",
        ],
        "materials": "Gloss enamel over tinplate: a hard even gloss that flares to white at the beads under any direct light and stays deeply saturated on the flats, with the bare cut end reading as dull unpainted steel.",
        "use_marks": [
            "a dented crown on the top seam of two tins, from repeated ball strikes",
            "paint chipped away to bare tin only around the two rolled beads",
            "a rust bloom starting on the open cut end where the paint never covered",
        ],
        "props": [
            "a wicker basket of cloth balls on a stand to the right, in front of the rail and outside the line of tins",
            "a sagging net backdrop hanging well behind the rail",
            "a prize shelf of unbranded soft toys high on the left wall of the booth",
            "a striped awning valance across the top of frame",
        ],
        "colour_carriers": {
            "red": "a pillar-box enamel tin",
            "orange": "a bright orange enamel tin",
            "yellow": "a chrome-yellow enamel tin",
            "green": "a grass-green enamel tin",
            "cyan": "a turquoise enamel tin - fairground paint ranges are deliberately garish and stock it",
            "blue": "a royal-blue enamel tin",
            "magenta": "a hot-pink enamel tin",
        },
        "fit_conditions": "Fairground stalls are covered in lettering and prize signage - ban all text, numerals and branded toys explicitly. Gloss enamel flares: keep the key broad or the hue blob will be cut in half by a highlight (T30). A tin is light and hollow, so it flies rather than topples cleanly - only for families where the fallen position is not graded. The striped awning must stay desaturated or it will contaminate measured hues.",
        "answer_risks": ["T9", "T14", "T24", "T25", "T26", "T29", "T30"],
    },
    {
        "id": "CONTACT-14",
        "name": "Arcade air-hockey playfield",
        "domain_tag": "arcade_air_hockey_playfield",
        "mechanic_classes": ["projectile-bounce", "elastic-collision"],
        "activity": "A seaside amusement arcade between games: the blower is running, a puck sits on the playfield and the cabinet is waiting for the next coin.",
        "camera": "from directly above",
        "surface": "A high-pressure laminate playfield in a deep flat colour, perforated by a regular field of 1.6 mm air holes and bounded on all four sides by extruded aluminium rails with a hard inner face. The laminate is semi-gloss and slick; the blower keeps a film of air under everything, which is what makes near-frictionless motion honest here. Wear: a matte scuff arc in front of each goal mouth where pucks are slammed, and greyed laminate along the rail feet where hands rest.",
        "surround": "A pier amusement arcade - the cabinet's moulded side rails and coin door filling the frame edges, a change machine and a rank of claw cabinets out of focus behind, carpet with a dark repeating pattern below, and the pier's daylight doorway as a soft bright rectangle far beyond.",
        "lighting": "The cabinet's own neutral 5200 K white canopy strip directly overhead, diffused behind an opal panel; it lights the whole playfield evenly with no hotspot, puts a thin crisp highlight on the puck's top chamfer, and is specified white rather than the arcade's usual coloured wash precisely so measured hues do not move.",
        "object_class": "Air-hockey pucks, 82 mm diameter x 11 mm thick - a low flat disc with a recessed top, moulded in one piece.",
        "construction_features": [
            "a circular recess moulded into the top face with a chamfered lip",
            "a flat lapped underside, deliberately finished so it rides the air film",
            "a rounded rim radius that takes the rail impact",
            "a central sprue mark in the recess",
        ],
        "materials": "Injection-moulded acrylic or polycarbonate: a hard semi-gloss that holds a saturated body colour and reflects the canopy as a single arc on the rim, with the lapped underside reading matte where it shows at the chamfer.",
        "use_marks": [
            "a scuffed band around the rim only, where the puck meets the rails",
            "a scratched halo on the top recess where the mallet sits",
            "one chipped rim radius on a puck kept as a spare",
        ],
        "props": [
            "two mallets parked in their moulded rests at the far corners, off the playing area",
            "the coin door and cash box on the near cabinet side, outside the field",
            "a rank of claw cabinets behind, well beyond the playfield",
            "a change machine against the back wall in the distance",
        ],
        "colour_carriers": {
            "red": "a red moulded puck",
            "orange": "an orange moulded puck",
            "yellow": "a yellow moulded puck",
            "green": "a green moulded puck",
            "cyan": "a translucent turquoise puck - arcade spares come in the full range",
            "blue": "a blue moulded puck",
            "magenta": "a magenta moulded puck",
        },
        "fit_conditions": "The single best staging for a family whose abstract ball keeps constant speed through N wall reflections (T7): the air film makes near-elastic, near-frictionless motion physically honest here. Requires a rectangular bounded arena in the abstract. Do NOT stage a puck family here if the abstract shows the ball slowing. The playfield colour owns its hue - never track a puck of the same hue as the laminate. Goal mouths are openings: only use them if the abstract has an opening in the same place.",
        "answer_risks": ["T7", "T23", "T24", "T29", "T32"],
    },
    {
        "id": "CONTACT-15",
        "name": "Glass-backed racquetball court",
        "domain_tag": "glassback_racquetball_court",
        "mechanic_classes": ["projectile-bounce", "elastic-collision"],
        "activity": "A club court between sessions with the ball left in play position on the floor; the court has just been swept and the tin line repainted.",
        "camera": "from directly above",
        "surface": "A sprung hard-maple court floor, pale honey, finished in a hard court seal that reads as a broad even sheen rather than a mirror; the boards run the length of the court as fine parallel joints, and the painted service and short lines are crisp, matte and slightly proud of the seal. Wear: a dulled seal patch on the service box where feet pivot, and black shoe-sole streaks concentrated along the side wall only.",
        "surround": "A four-wall club court - white rendered side and front walls rising out of frame, the toughened glass back wall with its steel door frame at the bottom of frame, a viewing gallery behind the glass with empty seating, and the ceiling grid of the court lights above.",
        "lighting": "Recessed neutral 5600 K court luminaires in the ceiling grid directly overhead, heavily diffused to remove glare for players; that gives a flat even field with no hotspot anywhere on the floor, exactly what a hue-gated top-down view needs, and one soft contact shadow under the ball.",
        "object_class": "A regulation racquetball, 57 mm diameter - a hollow pressurised rubber sphere with a lively bounce, visibly softer and larger than a squash ball.",
        "construction_features": [
            "a moulded equatorial seam running around the ball",
            "a slightly proud moulded logo-free boss where the gate was trimmed",
            "a matte-textured shell that kills specular",
            "a visible wall thickness at the seam where the two halves met",
        ],
        "materials": "Pressurised butyl rubber with a matte, slightly chalky skin - almost no specular at all, which is why it holds its hue under a flat overhead field better than any gloss sphere would.",
        "use_marks": [
            "a scuffed matte band around the seam where wall contact concentrates",
            "a wall-paint transfer smudge on one side of the ball",
            "a slight flat spot where the ball has rested",
        ],
        "props": [
            "a racquet laid against the side wall at the frame edge, off the floor area the ball crosses",
            "a sports bag on the gallery side of the glass back wall, outside the court entirely",
            "a court broom hooked on the door frame at the bottom of frame",
            "a wall-mounted first-aid box visible in the gallery beyond the glass",
        ],
        "colour_carriers": {
            "red": "a red tournament ball (a stock colour)",
            "orange": "unsupported in racquetball; use the blue, green, purple or red stock balls",
            "yellow": "unsupported - yellow is a squash colour, not racquetball",
            "green": "a green outdoor ball (a stock colour)",
            "cyan": "unsupported; the blue ball is a true blue, not a cyan",
            "blue": "the standard blue indoor ball",
            "magenta": "a purple-magenta ball (a stock colour)",
        },
        "fit_conditions": "The ball is genuinely lively off a hard plaster wall, so a two- or three-bounce family is honest here; a five-bounce family is not, because a real racquetball does lose speed (T7) - state explicitly in the motion sentence that it keeps its speed. Only red, green, blue and purple exist as stock; a family whose abstract carries orange, yellow or cyan cannot use this setting. The painted court lines are drawn structure - avoid under families whose abstract has its own line work.",
        "answer_risks": ["T7", "T23", "T24", "T29", "T30"],
    },
    {
        "id": "CONTACT-16",
        "name": "Municipal rink board pocket",
        "domain_tag": "municipal_rink_boards",
        "mechanic_classes": ["projectile-bounce", "elastic-collision", "rolling-and-stopping"],
        "activity": "A community rink between public sessions: the ice has just been resurfaced and a coach's coloured training pucks have been set out in the corner before a skills drill.",
        "camera": "from directly above",
        "surface": "Freshly resurfaced rink ice - a pale blue-white sheet with the flood water still setting, faintly translucent so the painted lines beneath show through softly; it reads as an almost perfectly diffuse field with one broad soft reflection of the roof lights and a fine resurfacer swirl pattern. Wear: a scored band of skate cuts left along the board kick-plate, and a slightly cloudy patch at the goal crease where the ice is thickest.",
        "surround": "A municipal ice rink - white dasher boards with a yellow kick-plate and acrylic screens rising at the top of frame, a players' bench gate closed in the board line, tiered spectator seating dark beyond the screens, and the roof structure with its lighting rows above.",
        "lighting": "High-bay neutral 5000 K rink lighting in rows directly overhead; the ice returns it as a large soft sheen rather than a specular point, every puck sits in a crisp small contact shadow, and the neutral colour temperature is specified so the blue cast of the ice does not shift a tracked hue past tolerance.",
        "object_class": "Coloured moulded training pucks, 76 mm diameter x 25 mm thick - standard puck proportions with a knurled edge band.",
        "construction_features": [
            "a knurled band of vertical serrations around the full circumference",
            "a shallow recessed top face inside a flat rim land",
            "a bevelled bottom edge that lets the puck slide rather than catch",
            "a moulded gate scar at the centre of the underside",
        ],
        "materials": "Vulcanised or moulded rubber with a matte, slightly dusty finish - the least specular surface in the whole vocabulary, so the hue reads flat and unbroken from directly above even under a big soft source.",
        "use_marks": [
            "ice frost collected in the knurled serrations only",
            "a board-paint transfer smear on one edge of a single puck",
            "a polished flat on the underside of the puck that has been used longest",
        ],
        "props": [
            "a coach's stick lying along the board foot at the frame edge, off the ice the pucks cross",
            "a puck bucket standing beyond the corner, hard against the boards",
            "a closed bench gate in the board line at the top of frame",
            "an orange traffic-style rink cone set well outside the drill area",
        ],
        "colour_carriers": {
            "red": "a red moulded training puck",
            "orange": "an orange training puck (a stock coaching colour)",
            "yellow": "a yellow training puck",
            "green": "a green training puck",
            "cyan": "unsupported in standard coaching sets; use blue",
            "blue": "a blue training puck",
            "magenta": "a pink training puck (stock in youth coaching sets)",
        },
        "fit_conditions": "Ice is the most honest near-frictionless surface available and the boards give a genuine elastic rebound, so this is a first-choice setting for a constant-speed N-bounce family (T7). Painted rink lines show through the ice - avoid under a family whose abstract carries drawn structure. Avoid any tracked object in white or pale blue; the ice owns those values. Never imply a skater or a person.",
        "answer_risks": ["T7", "T23", "T24", "T29", "T30"],
    },
    {
        "id": "CONTACT-17",
        "name": "Drained lido basin",
        "domain_tag": "drained_lido_basin",
        "mechanic_classes": ["projectile-bounce", "rolling-and-stopping"],
        "activity": "A municipal open-air lido is drained for its spring repaint; a rubber ball left behind by the contractors sits on the tiled floor of the shallow end between the masked-off lane markings.",
        "camera": "from directly above",
        "surface": "The tiled floor of a drained lido, 150 mm square glazed pool tiles in a pale cool white with narrow grout joints, the glaze semi-gloss and slightly slippery where damp; the four tiled walls of the shallow end rise as hard vertical faces that give a genuine rebound. Wear: an algae shadow in the grout joints at the deep end only, and a chalky limescale tide line at the old water level on the wall tiles.",
        "surround": "An outdoor lido - a concrete deck with a stepped kerb around the basin, a diving stage and a chrome handrail at the far end, folded loungers stacked against the changing-block wall, and a hedge and open sky beyond the perimeter fence.",
        "lighting": "Bright overcast at about 6400 K straight down from an open sky, with no direct sun; the white tile bounces light back up under the ball so it never silhouettes, the grout lines stay soft rather than graphic, and the neutral sky prevents the colour cast a clear blue sky would put across a white basin.",
        "object_class": "A solid rubber bouncy ball, 45 mm diameter - the vending-machine kind, dense and very lively.",
        "construction_features": [
            "a marbled two-tone swirl moulded right through the body",
            "a faint mould parting line around the equator",
            "a small compressed flat where it has rested",
            "a chalky satin skin rather than a moulded gloss",
        ],
        "materials": "Solid polybutadiene rubber: an almost chalky satin that scatters light evenly, so the hue survives any lighting; the marbled second colour reads as a swirl through the body rather than a surface print.",
        "use_marks": [
            "grout grit picked up in the moulded parting line only",
            "a scuffed matte patch on one side from bouncing off the tile",
            "a faint chalk transfer from the limescale line on the wall",
        ],
        "props": [
            "a paint kettle and a roller on a pole standing on the deck above the basin, outside the pool",
            "a stack of folded loungers against the changing-block wall well beyond the basin",
            "a coiled hose lying on the deck at the top of frame",
            "a chrome handrail and the diving stage at the far end of the basin",
        ],
        "colour_carriers": {
            "red": "a red marbled bouncy ball",
            "orange": "an orange marbled ball",
            "yellow": "a yellow marbled ball",
            "green": "a green marbled ball",
            "cyan": "a turquoise marbled ball - vending sets are full-gamut",
            "blue": "a blue marbled ball",
            "magenta": "a magenta marbled ball",
        },
        "fit_conditions": "Glazed tile and solid rubber together give an honest near-elastic rebound, so an N-bounce family is defensible - but state that the ball keeps its speed (T7). The tile grid is a strong regular line field: do not use under any family whose abstract carries its own grid or drawn structure, and never under a grid-navigation family. A 45 mm ball is small in a big basin; frame the shallow end tightly or the mover falls under the minimum blob size (T32).",
        "answer_risks": ["T7", "T23", "T29", "T30", "T32"],
    },
    {
        "id": "CONTACT-18",
        "name": "Air-caster erecting bay",
        "domain_tag": "air_caster_erecting_bay",
        "mechanic_classes": ["projectile-bounce", "elastic-collision", "rolling-and-stopping"],
        "activity": "A machine shop is moving a machine base across the erecting bay on air casters; the load skate is floating on its air film inside a kerb-railed bay while the compressor line is repositioned.",
        "camera": "from directly above",
        "surface": "A power-floated concrete erecting floor sealed with a thin epoxy coating in a mid grey, ground to a flat sheen that reads as a soft wide highlight; the bay is bounded on all four sides by bolted-down steel kerb rails with a hard vertical inner face. Wear: two dark traffic lanes polished into the epoxy where forklifts run, and a ring of ground-off coating around each kerb-rail bolt.",
        "surround": "A heavy engineering shop - an overhead travelling crane on its runway beams above, a rack of machine pallets and stillages along the far wall, a compressor with a coiled red air line at the bay edge, and roller-shutter doors closed at the end of the shop.",
        "lighting": "Neutral 5000 K high-bay LED panels in a regular grid directly overhead; the epoxy floor returns a broad even sheen with no glare, the anodised skate reads at its full colour with a single soft highlight along its top rail, and the light is specified white rather than the shop's usual warm sodium so hues stay where they were measured.",
        "object_class": "An air-caster load skate, 600 x 600 x 90 mm - a low square platform sitting on four toroidal air bearings, unmistakably industrial handling equipment.",
        "construction_features": [
            "four toroidal air-bearing bags visible under the corners of the deck",
            "a machined manifold block with four hose barbs on one side",
            "a chequer-plate deck with lifting slots cut in two edges",
            "a bolted perimeter frame with countersunk fixings",
        ],
        "materials": "Anodised aluminium deck plate (a hard satin that takes a deep dye colour and holds it), against the black rubberised air bags which are wholly matte, and machined bright steel at the manifold. Three responses in one machine.",
        "use_marks": [
            "anodising worn through to bright metal at the two lifting slots only",
            "swarf and grinding dust caught in the chequer-plate tread",
            "a compressed crease in one air bag where the load sat overnight",
        ],
        "props": [
            "a compressor with a coiled air line standing outside the kerb rail at the left",
            "a stillage of machined castings on the floor beyond the bay",
            "an overhead crane hook hanging well above the bay, out of the plane of motion",
            "a set of levelling wedges in a rack against the bay kerb",
        ],
        "colour_carriers": {
            "red": "a red-anodised deck plate",
            "orange": "an orange-anodised deck plate",
            "yellow": "a gold-anodised deck plate",
            "green": "a green-anodised deck plate",
            "cyan": "a teal-anodised deck plate - anodising is one of the few industrial processes with a stock cyan",
            "blue": "a blue-anodised deck plate",
            "magenta": "a magenta-anodised deck plate",
        },
        "fit_conditions": "Air casters are the industrial reason a heavy object can travel almost without friction, which makes a constant-speed bounce family honest without cartoon physics. The skate is square, not round - only use where the abstract mover is a square or a blocky body, never where it is a disc. Kerb rails give the rebound; the abstract's arena must be rectangular. Ban any visible operator, tow handle or hand.",
        "answer_risks": ["T7", "T12", "T23", "T29", "T32"],
    },
    {
        "id": "CONTACT-19",
        "name": "Carrom club playing bed",
        "domain_tag": "carrom_club_bed",
        "mechanic_classes": ["projectile-bounce", "elastic-collision"],
        "activity": "A neighbourhood carrom club between frames: the bed has just been dusted with boric powder and the striker sits on the baseline while the next player lines up.",
        "camera": "from directly above",
        "surface": "A seasoned plywood carrom bed, 74 cm square, finished with many thin coats of clear lacquer and dusted with a fine white boric powder that is precisely what makes the surface near-frictionless; the lacquer reads as a low satin under the powder, and the printed baseline circles are worn thin. Wear: a powder-free polished patch at each baseline where strikers are placed, and a dark finger-oil stain at the near corner pocket.",
        "surround": "A club room - the timber frame and net pockets of the carrom board at the frame edges, folding stools pushed back beyond the frame, a ceiling fan and a strip window high on the back wall, and a shelf of stacked boards against the side wall.",
        "lighting": "A single neutral 5300 K diffused pendant directly above the centre of the bed; it gives an even wash with a very slight falloff into the corners, catches the boric dust as a faint bloom, and puts one small soft highlight on each disc's chamfer without flaring the lacquer.",
        "object_class": "Carrom men and striker - discs of 31 mm and 41 mm diameter, 7-9 mm thick, turned and lacquered.",
        "construction_features": [
            "a turned chamfer around both faces of every disc",
            "concentric lathe rings visible on the face under the lacquer",
            "a rounded edge band that takes the frame rebound",
            "a slightly thicker, heavier striker with a deeper chamfer",
        ],
        "materials": "Lacquered hardwood: a deep clear lacquer over close grain, glossy enough to show one crisp small highlight on the chamfer but not so glossy that the face colour is lost, and the boric powder leaves a chalky matte veil on the underside.",
        "use_marks": [
            "lacquer worn through to bare wood on the edge band of the two most-used men",
            "boric powder packed into the lathe rings on the underside only",
            "a chipped chamfer on the striker at one point of the rim",
        ],
        "props": [
            "a talc tin standing on the board frame at the near right corner, off the bed",
            "a folding stool pushed back beyond the frame at the bottom of frame",
            "a stack of spare boards leaning against the side wall behind",
            "a net pocket hanging under each corner of the frame",
        ],
        "colour_carriers": {
            "red": "a red-lacquered queen or a dyed set",
            "orange": "an amber-lacquered set - the standard light-side colour",
            "yellow": "a yellow-dyed acrylic set",
            "green": "a green-dyed acrylic set",
            "cyan": "a turquoise acrylic set - acrylic carrom men are sold in the full gamut",
            "blue": "a blue acrylic set",
            "magenta": "a magenta acrylic set",
        },
        "fit_conditions": "Boric powder on lacquer is genuinely low-friction and the timber frame gives a clean elastic rebound, so a multi-bounce family is defensible here - but the discs do slow, so state constant speed in the motion sentence (T7). Only for a square or near-square bounded arena. The four corner pockets are openings: use only where the abstract has an opening in the same place, otherwise specify the pockets netted over. Discs are flat - never use where the abstract mover is a sphere that must roll.",
        "answer_risks": ["T7", "T12", "T23", "T24", "T29"],
    },
    {
        "id": "CONTACT-20",
        "name": "Physics-room air table",
        "domain_tag": "physics_room_air_table",
        "mechanic_classes": ["projectile-bounce", "elastic-collision"],
        "activity": "A school physics room set up for a momentum practical: the blower is on and two coloured pucks sit on the levelled air surface inside its retaining rails, waiting for the class.",
        "camera": "from directly above",
        "surface": "A perforated white melamine air-table surface bounded by four low elastic retaining rails; the melamine is a cool flat white, semi-matte, and the perforation field reads as a fine regular stipple rather than a hard grid. Wear: a greyed halo around the four levelling feet where the surface has been adjusted, and a pencil-line scale worn away along one rail.",
        "surround": "A school physics laboratory - tall stools pushed under the far end, a wall of shallow apparatus drawers, a blower unit on the floor with its hose running up to the surface, a sink and a roller blind half down on the window wall beyond.",
        "lighting": "Neutral 5000 K diffused ceiling luminaires directly overhead; the white surface bounces fill from below so the pucks never silhouette, the light stays even corner to corner, and the roller blind is specified down to remove the directional daylight that would bias one side of the field.",
        "object_class": "Air-table pucks, 60 mm diameter x 15 mm thick, with a central boss - a machined disc with a plenum skirt.",
        "construction_features": [
            "a plenum skirt on the underside with a central air port",
            "a knurled central boss for lifting, standing proud of the top face",
            "a chamfered rim that takes the rail rebound",
            "three moulded spacer pips on the underside so the puck rests level when the air is off",
        ],
        "materials": "Anodised aluminium body with a machined satin top, against a moulded nylon skirt that is matte white - a saturated anodised colour with one soft directional highlight from the machining, and a wholly diffuse skirt below it.",
        "use_marks": [
            "anodising polished bright on the knurled boss only, where pucks are lifted",
            "a scuffed matte band on the chamfered rim where it meets the rails",
            "a scratch across one top face, from being stored under a heavier puck",
        ],
        "props": [
            "a blower unit standing on the floor below with its hose running up to the underside of the surface",
            "a stack of apparatus drawers against the wall behind the surface",
            "a bubble level laid on the floor beside the blower, off the surface",
            "tall stools pushed under the far end of the room",
        ],
        "colour_carriers": {
            "red": "a red-anodised puck",
            "orange": "an orange-anodised puck",
            "yellow": "a gold-anodised puck",
            "green": "a green-anodised puck",
            "cyan": "a teal-anodised puck",
            "blue": "a blue-anodised puck",
            "magenta": "a magenta-anodised puck",
        },
        "fit_conditions": "The most literally near-frictionless staging available and it has a real activity behind it, but it is also the setting closest to reading as an experimental prop - use it sparingly and lean hard on the room detail. The white surface owns white and pale grey; never track a pale object here. Only for a rectangular bounded arena. Ban all printed scales, rulers and numerals on the surface (text ban, and a scale would also leak a measurement).",
        "answer_risks": ["T7", "T23", "T26", "T29", "T30"],
    },
]

PART2 = [
    {
        "id": "CONTACT-21",
        "name": "Snooker club bed",
        "domain_tag": "snooker_club_bed",
        "mechanic_classes": ["elastic-collision", "rolling-and-stopping"],
        "activity": "A members' snooker club in the afternoon: a coach has set a cue ball and two unnumbered object balls for a cannon drill, with the rest of the set still in the triangle at the far end.",
        "camera": "from directly above",
        "surface": "The bed of a full-size snooker table - worsted wool cloth stretched over slate, in tournament blue rather than the usual green, wholly diffuse with the nap reading as a soft directional band down the table; the cushion rubber runs as a firm chamfered edge inside the timber rail. Wear: a burnished nap track along the baulk line where the cue ball is placed, and a chalk-dust shadow concentrated in the two baulk pockets' jaws.",
        "surround": "A club room - the timber table rail and its pocket plates filling the frame edges, a cue rack on the wall beyond the baulk end, a scoreboard with its markers removed on the far wall, and the low ceiling shade's diffuser edge visible at the top of frame.",
        "lighting": "The table's own long shaded pendant directly above, at a neutral 5200 K behind a deep opal diffuser; it lights the bed evenly corner to corner with no hotspot, gives each ball one small crisp highlight at the crown, and the shade skirt keeps stray light off the surround so the cloth reads as an even colour field.",
        "object_class": "Snooker balls, 52.5 mm diameter - the one sphere in the vocabulary with nothing printed on it at all.",
        "construction_features": [
            "a perfectly unmarked polished sphere with no numeral, stripe or band",
            "a single cue-tip chalk kiss mark on the contact face",
            "a faint polishing swirl left by the ball cleaner",
            "a slightly softer gloss than a pool ball, from phenolic rather than cast resin",
        ],
        "materials": "Phenolic resin: a deep hard gloss that returns one tight specular crown plus a soft bounce from the cloth underneath, so the body colour stays readable everywhere except that single highlight.",
        "use_marks": [
            "a chalk kiss concentrated on one face of the cue ball only",
            "a hairline scuff ring around the equator of the most-used object ball, from cushion contact",
            "a dulled patch on the cloth at the baulk spot where balls are re-spotted",
        ],
        "props": [
            "a triangle with the remaining balls racked at the far end of the bed, well outside the drill area",
            "a cue laid along the rail at the bottom of frame, off the cloth",
            "a chalk cube sitting on the rail at the right, outside the playing area",
            "a rest hooked under the table rail at the far left",
        ],
        "colour_carriers": {
            "red": "the snooker red (fifteen of them exist, so specify exactly one is in play)",
            "orange": "unsupported - snooker has no orange ball; use croquet or bocce",
            "yellow": "the snooker yellow",
            "green": "the snooker green",
            "cyan": "unsupported - there is no cyan ball in any cue sport",
            "blue": "the snooker blue",
            "magenta": "the snooker pink",
        },
        "fit_conditions": "Worsted cloth is high-friction: a ball slows visibly and stops. That makes this an honest setting for a roll-and-stop family and a DISHONEST one for a constant-speed N-bounce family (T7) - never use it for O-15-class samples. There are fifteen reds in a set: if red is a tracked hue, state that every other red is removed from the table (T24). The cloth owns blue here and green on a conventional table; pick the cloth colour against the tracked hues. Pockets are openings - only use where the abstract has one.",
        "answer_risks": ["T7", "T23", "T24", "T29", "T32"],
    },
    {
        "id": "CONTACT-22",
        "name": "Shell-court bocce terrace",
        "domain_tag": "shell_court_bocce_terrace",
        "mechanic_classes": ["elastic-collision", "rolling-and-stopping"],
        "activity": "An Italian social club's outdoor court in the early evening: a player has just rolled and the balls are being read for distance before the next end.",
        "camera": "from a low three-quarter angle",
        "surface": "A crushed oyster-shell and stone-dust court, pale grey-buff, raked flat and rolled hard; it is completely matte and slightly sparkling where a shell fragment catches the light, with a fine tilth on top that records every ball track as a shallow groove. The court is bounded by railway-sleeper kerbs on both sides. Wear: a compacted raking scar along the foul line, and a deeper rolled trough down the centre line where every ball travels.",
        "surround": "A club terrace - a pergola of vine-covered timber along one side casting a broken shade beyond the court, a low rendered wall with the club's shuttered serving hatch behind it, a rank of folded chairs stacked at the far end, and a lit street beyond the boundary hedge.",
        "lighting": "Bright overcast from an open sky at about 6200 K, deliberately not the low warm sun a terrace usually gets, so the resin balls hold their measured hue; the flat light raises the shell texture into a fine even sparkle and leaves one soft contact shadow under each ball.",
        "object_class": "Bocce balls, 107 mm competition diameter - large, heavy, deeply glossed resin spheres with an incised identifying pattern.",
        "construction_features": [
            "an incised band of grooved lines or dots around the equator that identifies the set",
            "a moulded pole mark at each end of the axis",
            "a slight ovality from years of impact",
            "a chipped arris along one incision line",
        ],
        "materials": "Phenolic or epoxy resin with a deep glossy shell: one bright specular crown, with the incised lines catching a second row of tiny highlights and holding shell dust as a pale line - the incisions are what make the ball read as a bocce ball and not a generic sphere.",
        "use_marks": [
            "shell dust packed into the incised scoring lines only",
            "a scuffed matte kiss where two balls have repeatedly struck",
            "a chipped gloss at one pole, from being dropped on the kerb",
        ],
        "props": [
            "a ball bag with its drawstring open, sitting on the sleeper kerb outside the court",
            "a measuring cord on a reel hooked over the kerb at the near end",
            "a stack of folded chairs against the rendered wall at the far end, well beyond the play area",
            "a rake leaning on the pergola post outside the kerb line",
        ],
        "colour_carriers": {
            "red": "a red competition set",
            "orange": "an orange competition set",
            "yellow": "unsupported in a two-colour set unless the pallino is yellow - say which",
            "green": "a green competition set",
            "cyan": "unsupported - bocce sets are traded in red/green or blue/orange",
            "blue": "a blue competition set",
            "magenta": "unsupported",
        },
        "fit_conditions": "Shell dust is high-friction and the balls stop quickly - honest for a roll-and-stop or a single collision, wrong for a constant-speed bounce family (T7). Bocce sets are two-colour: a family needing three or more tracked hues cannot use this setting. Ball tracks are recorded in the tilth, which can leak the route (T29) - specify a freshly raked court. Not for a top-down abstract with hard rectangular walls; the kerbs are soft sleepers, not rails.",
        "answer_risks": ["T7", "T12", "T22", "T29", "T30"],
    },
    {
        "id": "CONTACT-23",
        "name": "Croquet lawn hoop line",
        "domain_tag": "croquet_lawn_hoop_line",
        "mechanic_classes": ["elastic-collision", "rolling-and-stopping"],
        "activity": "A country-house lawn set up for a match: the hoops have just been positioned and the balls are placed at the start line while the peg is being checked.",
        "camera": "from a low three-quarter angle",
        "surface": "A closely mown croquet lawn, cut to 5 mm and rolled, striped by the mower into alternating light and dark bands that run across the frame; the grass is wholly diffuse with a faint sheen along the lay of each stripe, and the surface is firm enough that a ball tracks true. Wear: a worn bare crescent in front of each hoop where feet pivot, and a slightly yellowed patch where the roller has stood.",
        "surround": "A walled garden - a clipped yew hedge along the far boundary with a gate arch in it, a herbaceous border running beside the lawn, a gravel path and the corner of a stone terrace at the near right, and open sky above the hedge line.",
        "lighting": "Bright overcast at about 6300 K, flat and shadow-soft from above; the painted balls hold their true hue with no colour cast from the surrounding foliage, the mower stripes stay legible without becoming graphic, and each ball sits in one soft contact shadow that proves it is on the ground.",
        "object_class": "Regulation croquet balls, 92 mm diameter, 16 oz - large, matte-satin painted spheres with a milled equatorial band.",
        "construction_features": [
            "a milled or knurled band around the equator for grip",
            "a painted colour layer over a dense composite core, chipped at the poles",
            "a visible core seam where the shell halves meet, under the paint",
            "a matte-satin finish rather than a gloss",
        ],
        "materials": "Painted composite over a solid core: a matte-satin skin that returns a broad soft highlight rather than a point, which is why a croquet ball holds its hue better under outdoor light than any gloss sphere - and the milled band takes the paint slightly thinner so it reads as a paler ring.",
        "use_marks": [
            "paint chipped to the core at the poles only, where mallet strikes land",
            "grass stain trapped in the milled band",
            "a scuffed dull crescent on one ball where it has been roqueted repeatedly",
        ],
        "props": [
            "a mallet leaning on the hedge beyond the far hoop, outside the line of play",
            "a corner flag standing at the lawn boundary well clear of the balls",
            "a hoop-setting mallet and a spare hoop lying on the gravel path at the right edge",
            "a wicker ball basket on the terrace step, off the lawn",
        ],
        "colour_carriers": {
            "red": "the primary-set red ball",
            "orange": "the secondary-set orange ball",
            "yellow": "the primary-set yellow ball",
            "green": "the secondary-set green ball",
            "cyan": "unsupported - there is no cyan croquet ball; use dyed manufactured goods instead",
            "blue": "the primary-set blue ball",
            "magenta": "the secondary-set pink ball",
        },
        "fit_conditions": "Grass is high-friction: honest for roll-and-stop and for a single roquet collision, wrong for a constant-speed bounce family. The hoops are apertures - only place a hoop where the abstract has one, and never across the route as decoration (T23). The lawn owns green; do not track a green ball on it. Mower stripes are a regular line field - avoid under abstracts carrying drawn structure. Not for a top-down abstract with hard walls; a lawn has no rails.",
        "answer_risks": ["T7", "T12", "T23", "T29", "T30"],
    },
    {
        "id": "CONTACT-24",
        "name": "Schoolyard marbles ring",
        "domain_tag": "schoolyard_marbles_ring",
        "mechanic_classes": ["elastic-collision", "rolling-and-stopping"],
        "activity": "A break-time game of Ringer in a school playground: a chalk circle has been drawn on the packed clay and the marbles are set in the cross before the first shot.",
        "camera": "from directly above",
        "surface": "A patch of packed clay and fine grit at the edge of a playground, swept smooth with the side of a shoe; it is warm buff-grey, completely matte, with the grit catching a faint sparkle at a grazing angle and a chalk ring drawn around the playing area. Wear: a polished dish in the clay where the ring is drawn every day, and a fan of shoe scuffs outside the ring on the shooting side.",
        "surround": "A primary school playground - painted court lines on the tarmac beyond the clay patch, a chain-link fence with a hedge behind it, a bike shelter roof at the far left, and the school building's brickwork and windows filling the distance.",
        "lighting": "High thin overcast at about 6300 K straight down; the glass marbles glow from internal scatter rather than a surface highlight, the clay stays soft and matte, and the flat light removes the hard shadows that would swallow a 25 mm sphere at this scale.",
        "object_class": "Glass shooter marbles, 25 mm diameter - the large size, chosen so the sphere reads at video resolution.",
        "construction_features": [
            "an internal cat's-eye vane or twisted ribbon of colour suspended inside the glass",
            "a faint pontil or mould seam across the equator",
            "surface pits and frosted scuffs from play",
            "a tight specular pinpoint with a caustic pool of the same colour on the clay below",
        ],
        "materials": "Soda-lime glass with an internal colour vane: the sphere transmits, so it carries a bright caustic of its own hue on the ground under it - which is both the most beautiful material behaviour in this vocabulary and the biggest gate hazard, since a caustic is a second blob of the tracked hue.",
        "use_marks": [
            "frosted scuff patches on the two faces that have been struck most",
            "clay dust settled into the mould seam only",
            "a chipped flake on the shooter, from a hard knuckle-down strike",
        ],
        "props": [
            "a drawstring marble bag lying open on the tarmac outside the chalk ring",
            "a stick of playground chalk on the clay at the frame edge, well outside the ring",
            "a chain-link fence and hedge running across the background",
            "the corner of a bike shelter roof at the far left",
        ],
        "colour_carriers": {
            "red": "a red-vaned shooter",
            "orange": "an orange-vaned shooter",
            "yellow": "a yellow-vaned shooter",
            "green": "a green-vaned shooter",
            "cyan": "an aqua-vaned shooter - marbles are the cheapest full-gamut sphere and aqua is standard",
            "blue": "a cobalt-vaned shooter",
            "magenta": "a magenta-vaned shooter",
        },
        "fit_conditions": "The caustic under a glass marble is a real second blob of the tracked hue and can be counted as an extra object at the end (T24) - specify flat overcast light with no direct sun, or move to an opaque sphere. 25 mm is the minimum that reads at 960 x 640 (T32); never use the 16 mm size. The chalk ring is drawn structure - do not use under an abstract that already has its own drawn boundary. Clay is high-friction: roll-and-stop only.",
        "answer_risks": ["T7", "T22", "T24", "T29", "T32"],
    },
    {
        "id": "CONTACT-25",
        "name": "Community curling sheet",
        "domain_tag": "community_curling_sheet",
        "mechanic_classes": ["elastic-collision", "rolling-and-stopping", "projectile-bounce"],
        "activity": "A community rink's curling night between ends: the pebbler has just passed, stones sit in the house, and the ice is being read before the next takeout.",
        "camera": "from directly above",
        "surface": "Pebbled curling ice - a freshly pebbled sheet whose surface is a field of fine frozen droplets that scatter light into a soft even bloom, with the painted house rings and centre line showing through the ice as soft-edged colour bands. Wear: a scored track down the centre of the sheet where stones have run, and a matte scuffed patch at the hack where feet push off.",
        "surround": "A curling rink - the side boards and their kick-plates at the frame edges, a scoreboard with its numbers removed high on the end wall, brooms racked against the boards, and the low ceiling with its rows of cool luminaires above.",
        "lighting": "Cool 5000 K high-bay luminaires in rows directly overhead; pebbled ice bounces the light into a broad soft field with no glare, the coloured stone handles read at full saturation against the white sheet, and the neutral temperature is specified so the ice's own blue cast does not shift a tracked hue.",
        "object_class": "Curling stones, 290 mm diameter granite bodies with moulded plastic handles - but the tracked identity is the HANDLE, not the granite.",
        "construction_features": [
            "a concave running band on the underside that the stone actually rides on",
            "a striking band cut around the circumference at the widest point",
            "a central bolt through the stone into the handle boss",
            "a moulded handle with a finger grip, a gooseneck stem and a flat top land",
        ],
        "materials": "Polished Ailsa Craig granite - a dense speckled stone with a low waxy sheen and no saturation at all - carrying a moulded polypropylene handle that is a solid saturated matte colour. The colour lives entirely in the handle, which is the whole point of the setting.",
        "use_marks": [
            "a bright polished ring on the striking band only, where stones collide",
            "ice frost collected in the gooseneck of the handle",
            "a scratched top land on the handle of the stone used most",
        ],
        "props": [
            "two brooms racked head-up against the side boards, off the sheet",
            "a stone left in the hack area at the far end, outside the drill",
            "a stopwatch on a cord hanging from the board rail",
            "a stack of slider grippers on the boards beyond the sheet",
        ],
        "colour_carriers": {
            "red": "the standard red handle set",
            "orange": "unsupported in match play; club sets do exist - say so explicitly if used",
            "yellow": "the standard yellow handle set",
            "green": "a club-set green handle",
            "cyan": "unsupported",
            "blue": "a club-set blue handle",
            "magenta": "unsupported",
        },
        "fit_conditions": "The granite body is grey and UNMEASURABLE (T30): only ever track the handle, and check the handle's on-screen area clears the minimum blob size before using this setting at all. Match play has only two handle colours; a family needing three or more tracked hues must use a club set and say so. Pebbled ice slows a stone by design - honest for roll-and-stop and a takeout collision, wrong for constant-speed bounce. The house rings are drawn structure.",
        "answer_risks": ["T7", "T23", "T29", "T30", "T32"],
    },
    {
        "id": "CONTACT-26",
        "name": "Gravity roller accumulation lane",
        "domain_tag": "gravity_roller_accumulation_lane",
        "mechanic_classes": ["elastic-collision", "rolling-and-stopping"],
        "activity": "A distribution centre's pick face: totes released one at a time down a gravity roller lane run into the accumulation stop at the pack end and nudge the tote in front of them.",
        "camera": "from a low three-quarter angle",
        "surface": "A gravity roller conveyor - galvanised steel rollers on 75 mm pitch turning in a painted channel frame, set to a shallow fall; the rollers are bright where boxes ride them and dull grey at the ends, so the surface reads as a row of hard cylindrical highlights with dark gaps between. Wear: a polished band across the centre of every roller where tote feet ride, and rust bloom only on the two end rollers nearest the wash-down point.",
        "surround": "A distribution-centre pack area - pallet racking rising behind the lane with wrapped pallets on the lower beams, a strapped roll cage parked in the aisle, a floor-marked pedestrian lane in yellow along the base of the racking, and the shutter of a loading dock closed in the far wall.",
        "lighting": "Neutral 5000 K high-bay LED overhead and slightly behind, plus a soft bounce from the pale rack uprights; the moulded totes read at true hue, the galvanised rollers streak rather than flare, and the light is specified white rather than the warm sodium these buildings often have, so hues stay where they were measured.",
        "object_class": "Stackable plastic distribution totes, 600 x 400 x 220 mm - the standard Euro-footprint tote, ribbed and handled.",
        "construction_features": [
            "moulded side ribs running vertically down every wall",
            "two integral hand slots moulded through the short ends",
            "a stacking lip around the top rim and matching feet underneath",
            "a moulded drainage slot pattern in the base",
        ],
        "materials": "Injection-moulded HDPE with a matte-satin skin and a faint moulding flow pattern; it holds saturation strongly and returns no specular point at all, which makes it one of the most gate-friendly tracked materials available at large scale.",
        "use_marks": [
            "abrasion polish on the base feet only, where they ride the rollers",
            "a scuffed corner on the leading tote from repeated stop-block impacts",
            "a strapping cut across one side rib",
        ],
        "props": [
            "a strapped roll cage parked in the aisle behind the lane",
            "wrapped pallets on the lower rack beams beyond the conveyor",
            "a scanner cradle mounted on the rack upright at the frame edge, off the lane",
            "a yellow floor-marked pedestrian lane along the base of the racking",
        ],
        "colour_carriers": {
            "red": "a red moulded tote",
            "orange": "an orange moulded tote",
            "yellow": "a yellow moulded tote",
            "green": "a green moulded tote",
            "cyan": "unsupported in most tote ranges; specify a custom teal moulding or use blue",
            "blue": "a blue moulded tote - the commonest colour in the trade",
            "magenta": "unsupported; totes are not moulded in magenta",
        },
        "fit_conditions": "A tote is square and slides on rollers - never use where the abstract mover is a sphere that must roll (T12), and never where it must turn a corner a roller lane cannot make (T13). The rollers are a hard regular line field; avoid under abstracts carrying their own drawn structure. Labels and barcodes are text - specify blank unlabelled totes. Floor lane markings must stay outside the task envelope.",
        "answer_risks": ["T12", "T13", "T23", "T26", "T29"],
    },
    {
        "id": "CONTACT-27",
        "name": "Hump-shunting model yard",
        "domain_tag": "hump_shunting_model_yard",
        "mechanic_classes": ["elastic-collision", "rolling-and-stopping"],
        "activity": "A model railway club testing a newly built hump yard: wagons are released one at a time over the hump, coast down the grade and buffer up against the cut already standing in the siding.",
        "camera": "from a low three-quarter angle",
        "surface": "Ballasted model trackwork on a timber baseboard - crushed granite ballast glued between the sleepers, the rail head polished bright by running while the web and foot are a dark oxide; the ballast is matte and finely granular, so the two bright rail lines are the only specular in frame. Wear: a bright polished rail head only on the running line, and ballast displaced into a low shoulder along the outside of the curve.",
        "surround": "A club layout room - further sidings fanning away behind the hump, a scenic backdrop of low hills painted on hardboard at the far edge, a control panel with its cover closed mounted on the baseboard fascia, and the room's shelving stacked with stock boxes beyond.",
        "lighting": "A neutral 5000 K LED strip in a diffuser above the baseboard, angled from the front so it clears the backdrop; wagon liveries read at their true hue, the polished rail head shows as two clean bright lines, and there is no coloured layout lighting anywhere in the scene.",
        "object_class": "HO-scale open wagons, roughly 110 mm over headstocks on a 16.5 mm gauge - a four-wheel open mineral wagon with a plain single-colour body.",
        "construction_features": [
            "moulded side and end stanchions standing proud of the body planking",
            "a separately applied buffer at each corner of the headstock",
            "axleboxes and leaf springs moulded onto the solebar",
            "a coupling pocket under each headstock with the coupler visible",
        ],
        "materials": "ABS shell over a die-cast underframe: a flat livery colour with a slightly chalky matte finish that holds hue, set against the blackened metal of the wheels and the bright turned rims where they contact the rail - three values in one small object.",
        "use_marks": [
            "paint polished to a sheen on the buffer heads only, from repeated buffering",
            "ballast dust collected in the solebar spring detail",
            "a chipped corner on one stanchion where the wagon has been handled",
        ],
        "props": [
            "a shunting pole and a rerailer sitting on the baseboard fascia at the near edge, off the track",
            "a stack of stock boxes on the shelving behind the layout",
            "a closed control panel mounted on the fascia at the left, outside the yard",
            "a painted hardboard backdrop of low hills at the far edge of the baseboard",
        ],
        "colour_carriers": {
            "red": "a bauxite-to-red wagon livery",
            "orange": "an engineers' orange livery",
            "yellow": "a departmental yellow livery",
            "green": "a private-owner green livery",
            "cyan": "unsupported in prototype liveries; a custom-painted club wagon only, and say so",
            "blue": "a blue private-owner livery",
            "magenta": "unsupported in prototype liveries",
        },
        "fit_conditions": "Wagons run on rails: the route is fixed and cannot deviate, so only use where the abstract's path already follows a smooth fixed line (T13). Running numbers and reporting marks are text - specify unlettered plain-livery wagons. At HO scale a wagon is small; frame tightly or the mover drops below the minimum blob size (T32). The two rails are a strong parallel line field.",
        "answer_risks": ["T12", "T13", "T23", "T26", "T29", "T32"],
    },
    {
        "id": "CONTACT-28",
        "name": "Lake-park bumper boats",
        "domain_tag": "lake_park_bumper_boats",
        "mechanic_classes": ["elastic-collision", "rolling-and-stopping"],
        "activity": "A lake park's bumper-boat pen at opening time: the boats have been pushed out from the jetty and drift on the pen before the first riders, nudging each other on the swell.",
        "camera": "from directly above",
        "surface": "The water surface of a shallow boating pen - dark green-brown lake water, faintly turbid so it reads as a soft absorbing field rather than a mirror, with a fine wind ripple breaking any reflection into short bright dashes. Wear: a pale algal ring on the pen's floating boom at the waterline, and a scum line of pollen collected along the leeward side of the pen.",
        "surround": "A public lake park - a timber jetty and its handrail along one side of the pen, a floating boom of plastic buoys marking the pen boundary, willows and reed beds along the far bank, and a boathouse with its doors open in the middle distance.",
        "lighting": "Bright overcast at about 6400 K from an open sky; the flat light stops the water from mirroring the sky as a hard bright plate, keeps the moulded hulls at full saturation, and leaves each boat sitting in a soft dark water-shadow that separates it from the surface.",
        "object_class": "Moulded polyethylene bumper boats, roughly 1.6 m long with a full-perimeter fender ring - a one-piece rotomoulded tub, not a scale model.",
        "construction_features": [
            "a full-perimeter inflatable or moulded fender ring standing proud of the hull",
            "a moulded seat well with a drain slot in the footwell",
            "a rear motor pod with a grille over the intake",
            "moulded grab handles recessed into both quarters",
        ],
        "materials": "Rotomoulded polyethylene: a thick matte-satin shell whose colour goes all the way through, with the fender ring in a contrasting matte rubber and a wet gloss band at the waterline - the wet band is the only specular on the object.",
        "use_marks": [
            "rubber transfer marks smeared around the fender ring only, where boats have struck",
            "an algal green tide line along the hull at the waterline",
            "a scuffed grab handle on the boat nearest the jetty",
        ],
        "props": [
            "a timber jetty with a handrail running along the left edge of the pen, outside the water the boats cross",
            "a line of floating boom buoys marking the far pen boundary",
            "a stack of buoyancy aids on the jetty decking at the top of frame",
            "a boathouse with open doors in the middle distance beyond the pen",
        ],
        "colour_carriers": {
            "red": "a red rotomoulded hull",
            "orange": "an orange rotomoulded hull",
            "yellow": "a yellow rotomoulded hull",
            "green": "unsupported here in practice - the lake water owns green; use another hue",
            "cyan": "a turquoise rotomoulded hull",
            "blue": "a blue rotomoulded hull",
            "magenta": "a magenta rotomoulded hull",
        },
        "fit_conditions": "Water is high-drag: a bumper boat rebounds softly and stops quickly - honest for a single collision and a drift-to-rest, wrong for a constant-speed N-bounce family (T7). The pen boundary is a floating boom, not a rigid wall; do not use where the abstract needs hard specular-angle reflections off straight rails. Water reflects and the reflection can be counted as a second object of the tracked hue (T22) - specify a ripple-broken, non-mirroring surface. Never imply a rider.",
        "answer_risks": ["T7", "T22", "T24", "T29", "T30"],
    },
    {
        "id": "CONTACT-29",
        "name": "Ship's deck shuffleboard court",
        "domain_tag": "ship_deck_shuffleboard",
        "mechanic_classes": ["rolling-and-stopping", "elastic-collision"],
        "activity": "A passenger ship's promenade deck in the morning: the crew has chalked the scoring triangle and set out the discs for the day's deck games before anyone is up.",
        "camera": "from directly above",
        "surface": "A composite promenade deck laid as long caulked planks running fore and aft, weathered to a pale silvery grey, with the shuffleboard triangle and baselines painted on in a thin matte white; the deck is dry, wholly diffuse and slightly grippy except along the polished lanes where discs travel. Wear: a bleached, polished track down each play lane where discs slide, and black caulk squeezed proud at two seams near the rail.",
        "surround": "An open promenade deck - a white-painted steel bulwark with a varnished teak cap rail along one side, lifebuoy stations on the bulkhead beyond the court, deck chairs folded and stacked against the deckhouse, and open sea and sky past the rail.",
        "lighting": "Bright overcast at sea at about 6500 K, with the pale deck bouncing fill up under everything; the moulded discs hold their colour exactly, the painted court lines stay soft-edged, and the deliberate absence of direct sun removes both the hard shadow and the warm cast a low sun at sea would add.",
        "object_class": "Deck shuffleboard discs, 152 mm diameter x 25 mm thick - a heavy moulded disc with a bevelled edge, pushed with a cue.",
        "construction_features": [
            "a bevelled top edge that steps down to a flat land",
            "a recessed top face with a moulded grip pattern",
            "a flat lapped underside that has been worn smooth by the deck",
            "a moulded rim band that takes the cue impact",
        ],
        "materials": "Moulded high-density plastic with a semi-matte skin that holds saturation, against the polished lapped underside which shows as a bright ring at the bevel; the disc reads as one clean colour field from directly above.",
        "use_marks": [
            "a polished mirror-smooth band on the underside only, from deck travel",
            "cue scuffs concentrated on one quadrant of the rim band",
            "salt bloom in the moulded grip pattern of the disc left out overnight",
        ],
        "props": [
            "two cues hung on a bulkhead rack beyond the baseline, off the court",
            "a stack of folded deck chairs against the deckhouse well outside the court",
            "a lifebuoy station on the bulkhead beyond the far baseline",
            "a varnished teak cap rail and the sea beyond, at the frame edge",
        ],
        "colour_carriers": {
            "red": "a red moulded disc (one of the two standard sets)",
            "orange": "an orange disc from a modern set",
            "yellow": "a yellow disc from a modern set",
            "green": "a green disc from a modern set",
            "cyan": "unsupported in traditional sets; a modern moulded set only",
            "blue": "a blue moulded disc (the second standard set)",
            "magenta": "unsupported in traditional sets",
        },
        "fit_conditions": "A deck court has no rails: use only for roll-and-stop and disc-on-disc collision, never for a wall-reflection family. The deck planks and the painted triangle are two separate line fields - do not use under an abstract with its own drawn structure. Discs are flat and slide; never use where the abstract mover must roll (T12). Specify a still ship: any deck motion is a camera move (T21).",
        "answer_risks": ["T12", "T21", "T23", "T29"],
    },
    {
        "id": "CONTACT-30",
        "name": "Toy-shop marble-run wall",
        "domain_tag": "toyshop_marble_run_wall",
        "mechanic_classes": ["rolling-and-stopping"],
        "activity": "A toy shop's demonstration wall: a beech marble run has been rebuilt for the week and a marble is being dropped through it to check every chute catches before the shop opens.",
        "camera": "from directly above",
        "surface": "A wall-mounted beech marble-run track - oiled beech chutes with a routed half-round groove, mounted on brass standoffs so they float clear of the backing; the beech is satin with a strong ray fleck and the groove is burnished bright where marbles run. Wear: a polished groove bottom on every chute and nowhere else, and a dented chute lip where marbles land after each drop.",
        "surround": "An independent toy shop - shelving of boxed wooden toys receding behind the run, a shop window throwing daylight from the left, a low display plinth of open-play toys below the wall, and the counter's end panel at the right frame edge.",
        "lighting": "Cool 5300 K shop track lighting angled along the wall from above, plus soft daylight from the window at the left; the raking light picks out the routed groove as a bright line, gives the glass marble a caustic that follows it, and keeps the beech reading as warm satin rather than glare.",
        "object_class": "A 30 mm painted beech marble-run ball plus the run's own chutes and catch cup - the ball is turned, painted and clearly wooden, not glass.",
        "construction_features": [
            "visible end grain under a thin lacquer on the turned ball",
            "a sanded facet where the ball was held in the lathe",
            "brass standoffs and countersunk screws holding each chute to the wall",
            "a turned catch cup with a rebated lip at the end of the run",
        ],
        "materials": "Turned beech under water-based paint and a thin lacquer: a warm satin sheen with grain telegraphing through the colour, against the oiled beech chutes which are lighter and more directional, and small bright brass fittings - three woody responses plus metal.",
        "use_marks": [
            "paint worn to bare beech at the ball's poles where it lands hardest",
            "a burnished bright stripe along the groove bottom of each chute only",
            "a small dent in the entry lip of the second chute where the ball drops in",
        ],
        "props": [
            "a boxed construction set standing on the shelf behind and above the run",
            "a low display plinth of open-play toys below the wall, outside the run",
            "a kick stool tucked against the counter end panel at the right",
            "a shop window throwing daylight from the left, beyond the display",
        ],
        "colour_carriers": {
            "red": "a red-painted beech run ball",
            "orange": "an orange-painted ball",
            "yellow": "a yellow-painted ball",
            "green": "a green-painted ball",
            "cyan": "a turquoise-painted ball - children's marble-run sets are painted in a full rainbow",
            "blue": "a blue-painted ball",
            "magenta": "a magenta-painted ball",
        },
        "fit_conditions": "A wall run is vertical: only use where the abstract's route descends. The ball rolls, so it necessarily spins - never use for a family that forbids rotation (T12). The chute chain must be re-cut to the abstract's own route, and a chute cannot make a corner tighter than its own groove radius (T13). Painted wood is matte and gate-friendly, but the beech owns orange and yellow - do not track those hues here.",
        "answer_risks": ["T12", "T13", "T14", "T23", "T29"],
    },
    {
        "id": "CONTACT-31",
        "name": "Orchard grading roller chutes",
        "domain_tag": "orchard_grading_roller_chutes",
        "mechanic_classes": ["rolling-and-stopping"],
        "activity": "A fruit packhouse during harvest: graded fruit is released onto the stainless roller chutes and rolls down the curved run into the padded collection bin at the end.",
        "camera": "from directly above",
        "surface": "A stainless steel roller chute - polished round bars on close pitch curving through a shallow S, with food-grade white plastic guide strips along both edges; the bars carry a hard anisotropic streak highlight along their length and the gaps between them read as dark lines. Wear: a dulled matte band across the crown of each bar where fruit rides, and a scratched guide strip on the outside of the curve only.",
        "surround": "A fruit packhouse - a grading line with its rotating cup conveyor behind, stacked ventilated field crates along the wall, a hose reel and a wash-down drain in the floor beyond the chute, and a chill-store door with its plastic strip curtain at the far end.",
        "lighting": "Neutral 5000 K IP-rated food-hall luminaires overhead in a line; the stainless streaks rather than flares, fruit skin shows its natural gloss and wax bloom, and the light is deliberately white rather than the warm tone a packhouse sometimes uses so the fruit hue reads true.",
        "object_class": "Orchard fruit at grading size - an apple of 75 mm diameter with a stalk socket and a calyx, or a citrus of 70 mm with a pored rind. Round enough to roll, specific enough to name.",
        "construction_features": [
            "a recessed stalk socket with the stalk still attached, bent to one side",
            "a calyx depression at the opposite pole with dried sepals",
            "a natural lenticel speckle across the shoulder",
            "a slight asymmetry so the fruit does not roll perfectly straight",
        ],
        "materials": "Fruit skin: a waxy semi-gloss that returns a soft broad highlight and a faint bloom where it has been handled, over a denser matte cheek - and the wax bloom is the one thing that stops the fruit reading as a plastic sphere.",
        "use_marks": [
            "a bruise shadow on one cheek only, where the fruit met the bin lip",
            "a scuffed bloom band around the equator where it has ridden the rollers",
            "a dried sap bead at the stalk socket",
        ],
        "props": [
            "a stack of ventilated field crates against the wall behind the chute",
            "a padded collection bin standing at the end of the run, below the last chute",
            "a coiled wash-down hose on a reel mounted on the wall beyond the line",
            "a plastic strip curtain over the chill-store door in the far background",
        ],
        "colour_carriers": {
            "red": "a red-skinned apple or a blood orange",
            "orange": "an orange or a mandarin",
            "yellow": "a lemon or a yellow-skinned apple",
            "green": "a green apple or a lime",
            "cyan": "unsupported - there is no cyan fruit, and this is the clearest case in the whole vocabulary where a natural-materials domain simply cannot carry a hue",
            "blue": "unsupported in whole fruit at this size",
            "magenta": "a dragon fruit or a magenta-skinned plum, at the edge of plausibility",
        },
        "fit_conditions": "Grown goods carry only the hues nature gave them: a family whose abstract tracks cyan or blue cannot use this setting at all - that is the rule, not a preference. Fruit is compliant and bruises (T17): unusable where a contact outline is graded. The rollers set the route and it cannot deviate (T13). Fruit rolls, so it spins - never use where rotation is forbidden (T12).",
        "answer_risks": ["T12", "T13", "T15", "T17", "T29", "T30"],
    },
    {
        "id": "CONTACT-32",
        "name": "Seaside crazy-golf banked hole",
        "domain_tag": "seaside_crazy_golf_hole",
        "mechanic_classes": ["rolling-and-stopping", "projectile-bounce"],
        "activity": "A seafront crazy-golf course opening up for the day: a ball has been dropped on the tee mat of a banked dog-leg hole to check the run after the overnight rain has dried off.",
        "camera": "from directly above",
        "surface": "A painted concrete crazy-golf hole - a screeded concrete fairway painted in a flat outdoor green, bounded by low rendered kerb walls capped in a contrasting colour, with a felted tee patch at one end and a lined cup at the other. The paint is matte and slightly gritty; the kerb caps are gloss and chipped. Wear: paint worn to bare concrete along the racing line around the inside of the bank, and a chipped kerb cap exactly where balls strike hardest.",
        "surround": "A seafront crazy-golf course - further holes and their kerb walls receding, a painted timber fence and a promenade railing beyond, a shuttered kiosk with a folded parasol at the far side, and the sea horizon closing the background.",
        "lighting": "Bright overcast at about 6500 K from an open coastal sky; the flat light keeps the matte paint even, avoids the hard shadow a kerb wall would cast in sun, and holds the ball's hue exactly - specified deliberately over the golden-hour seafront look, which would tint every measured colour.",
        "object_class": "A crazy-golf ball, 42.7 mm diameter - a solid two-piece ball with a moulded seam, not a dimpled tour ball.",
        "construction_features": [
            "a moulded seam ring around the equator",
            "a shallow dimple pattern that breaks the specular into a stippled sheen",
            "a flattened resting facet worn on one pole",
            "a painted surface chipped through to the core at the seam",
        ],
        "materials": "Ionomer cover over a solid core: a semi-gloss that the dimples break into many small highlights instead of one big one, which is why a dimpled ball holds hue better outdoors than a smooth gloss sphere.",
        "use_marks": [
            "paint chipped to the white core along the seam ring only",
            "a grey concrete scuff on one hemisphere from the kerb walls",
            "sand grains caught in the dimples on the underside",
        ],
        "props": [
            "a putter leaning against the kerb wall outside the hole, beyond the fairway",
            "a scorecard clip and pencil holder on the fence post at the frame edge, blank",
            "a shuttered kiosk with a folded parasol at the far side of the course",
            "a promenade railing and the sea horizon in the background",
        ],
        "colour_carriers": {
            "red": "a red course ball",
            "orange": "an orange course ball",
            "yellow": "a yellow course ball",
            "green": "unsupported here - the painted fairway owns green",
            "cyan": "unsupported in golf-ball stock; use another setting",
            "blue": "a blue course ball",
            "magenta": "a pink course ball (optic pink is stock)",
        },
        "fit_conditions": "Painted concrete kerbs give a genuine hard rebound, but the fairway is high-friction: the ball slows and stops, which is honest for roll-and-stop and wrong for constant-speed bouncing (T7). The painted fairway owns green. The cup is an aperture: place it only where the abstract's route ends. The kerb layout must be re-cut to the abstract's own route rather than reused from a real hole (T13).",
        "answer_risks": ["T7", "T13", "T23", "T29", "T30"],
    },
    {
        "id": "CONTACT-33",
        "name": "Scout-hall derby ramp",
        "domain_tag": "scout_hall_derby_ramp",
        "mechanic_classes": ["rolling-and-stopping", "gravity-fall"],
        "activity": "A scout group's pinewood derby night: cars are released from the starting gate at the top of the ramp, run down the curved transition and coast to rest against the padded stop at the end of the run-out.",
        "camera": "from a low three-quarter angle",
        "surface": "A varnished pine derby ramp - a long routed centre-guide track over a curved transition into a flat run-out, finished in a hard clear varnish that reads as a single long soft highlight down the track with the routed guide slot as a dark line. Wear: a burnished stripe either side of the guide slot where wheels run, and a dented transition lip where cars land after a hard start.",
        "surround": "A scout hall - a sprung hall floor with faded painted court lines beyond the ramp trestles, stacked plastic chairs against the wall, a wall bar and a folded table-tennis frame in the corner, and high hall windows with wired glass above.",
        "lighting": "Neutral 5000 K hall luminaires high overhead with a soft bounce off the pale hall floor; the painted car bodies read at their true hue, the varnished track shows one long even highlight rather than a glare band, and the high windows are specified with blinds down so no directional daylight biases one end of the ramp.",
        "object_class": "Pinewood derby cars, 178 mm long x 44 mm wide - a carved and painted block on four nail axles, under the standard 142 g weight limit.",
        "construction_features": [
            "carved and sanded body sides with a visible parting line where the block was shaped",
            "four bare-steel nail axles with the wheels running free on them",
            "lead or tungsten ballast let into a routed pocket in the underside",
            "a cut-down nose that clears the starting-gate pin",
        ],
        "materials": "Painted pine with a rattle-can gloss over sanding sealer: a hard even gloss on the body that carries the hue, against matte moulded plastic wheels and bright bare steel axles - a home-made object whose materials do not match, which is exactly what makes it read as real.",
        "use_marks": [
            "paint chipped at the nose only, from starting-gate contact",
            "graphite blackening around each axle head and nowhere else",
            "a sanding scratch that shows through the gloss on one body side",
        ],
        "props": [
            "a starting gate with its release lever at the top of the ramp, above the run",
            "a padded stop block at the end of the run-out, beyond the finish",
            "a tin of graphite and a small scale standing on the trestle at the frame edge, off the track",
            "stacked plastic chairs against the hall wall behind the ramp",
        ],
        "colour_carriers": {
            "red": "a red rattle-can body",
            "orange": "an orange rattle-can body",
            "yellow": "a yellow rattle-can body",
            "green": "a green rattle-can body",
            "cyan": "a turquoise rattle-can body - hobby paint ranges carry it",
            "blue": "a blue rattle-can body",
            "magenta": "a magenta rattle-can body",
        },
        "fit_conditions": "The car is guided by a routed slot: the route is fixed, so use only where the abstract's path is a single smooth descending line (T13). The car is a block on wheels, not a sphere - never use where the abstract mover must roll as a ball. Racing numbers and decals are text; specify a plain painted body. Gloss paint flares under a hard key - keep the hall lighting broad and diffuse.",
        "answer_risks": ["T12", "T13", "T23", "T26", "T29"],
    },
    {
        "id": "CONTACT-34",
        "name": "Egg-rolling slope",
        "domain_tag": "egg_rolling_slope",
        "mechanic_classes": ["rolling-and-stopping", "gravity-fall"],
        "activity": "An Easter Monday egg-rolling on a public bank: dyed hard-boiled eggs are released from the crest and roll down the mown slope until each one comes to rest in the long grass at the bottom.",
        "camera": "from a low three-quarter angle",
        "surface": "A mown grass bank - close-cut turf over an uneven earth slope with the mowing lines running diagonally across the fall; the grass is wholly diffuse with a faint sheen along the lay, and the ground undulates enough that an egg's path wanders. Wear: two bare earth scars where feet climb the bank every year, and a flattened band of lodged grass along the bottom where eggs collect.",
        "surround": "A public park bank - mature limes and a bandstand roof on the flat ground above the crest, a tarmac path with a bench-lined edge curving along the foot of the slope, railings and a road beyond, and open overcast sky.",
        "lighting": "Bright overcast spring daylight at about 6300 K, flat with a faint top bias; the dye colours on the shells read at their true hue with no green cast bounced up from the turf, the shells keep a soft eggshell sheen rather than a hard highlight, and each egg has one soft contact shadow in the grass.",
        "object_class": "Dyed hard-boiled hen eggs, 57 x 44 mm - a real egg, prolate and asymmetric, which is why it rolls in a curve rather than straight.",
        "construction_features": [
            "the prolate asymmetric form with a blunt and a pointed pole",
            "a visible shell pore texture under the dye",
            "a hairline crack running from the blunt pole where one egg has been knocked",
            "a wax-resist pattern left undyed on one egg",
        ],
        "materials": "Calcite shell under a food dye: a matte-to-eggshell sheen that scatters more than it reflects, with the dye sitting slightly unevenly so the colour is deeper in the pores - a natural surface that carries a manufactured hue.",
        "use_marks": [
            "grass stain along the equator band that has contacted the ground",
            "a chipped shell flake at the pointed pole of the egg that has rolled furthest",
            "dye pooled darker in the shell pores at the blunt end only",
        ],
        "props": [
            "a wicker basket lying on its side at the crest, behind the release point",
            "a folded picnic blanket on the flat ground above the slope",
            "a park bench at the foot of the bank, beside the path and clear of the run-out",
            "a bandstand roof and mature limes on the skyline above the crest",
        ],
        "colour_carriers": {
            "red": "a cochineal or beetroot dye bath",
            "orange": "an onion-skin or annatto dye bath",
            "yellow": "a turmeric dye bath",
            "green": "unsupported here - the turf owns green",
            "cyan": "a red-cabbage dye at alkaline pH, which genuinely goes turquoise",
            "blue": "a red-cabbage or butterfly-pea dye bath",
            "magenta": "a red-cabbage dye at acid pH, or a beetroot bath",
        },
        "fit_conditions": "An egg is prolate and wobbles: its path curves and its rest point is not repeatable, so this suits a family whose abstract path is already a gentle curve and whose rest point tolerance is loose. Never for a constant-speed bounce family. The shell is brittle - ban fracture unless the source has it. The turf owns green. Not for a top-down abstract with hard walls. No people anywhere in frame.",
        "answer_risks": ["T7", "T12", "T14", "T17", "T29", "T30"],
    },
    {
        "id": "CONTACT-35",
        "name": "Vibratory bowl feeder spiral",
        "domain_tag": "vibratory_bowl_feeder_spiral",
        "mechanic_classes": ["rolling-and-stopping"],
        "activity": "An assembly cell being set up: coloured caps are climbing the vibratory bowl's spiral track, passing the orientation tooling and running out along the linear track to the escapement at the end.",
        "camera": "from directly above",
        "surface": "The polished spiral track of a stainless vibratory bowl feeder - a helical ledge rising around the inside of a shallow cone, coated in a matte polyurethane liner that gives the parts grip while the bowl rim and outer shell stay bright brushed steel. Wear: a burnished channel worn along the inside of the spiral where every part travels, and liner scuffs only at the orientation cut-out.",
        "surround": "An assembly cell - the feeder's cast base and its control unit beside it, a linear track running out to an escapement and a pick point, a guarded cell fence of clear polycarbonate panels beyond, and a rack of parts bins against the wall behind.",
        "lighting": "Neutral 5000 K LED task lighting on an arm above the bowl plus diffuse cell ambient; the polyurethane liner absorbs light so the coloured caps stand out cleanly against it, the brushed steel rim streaks rather than flares, and no coloured machine status lamp is allowed in frame.",
        "object_class": "Moulded closure caps, 28 mm diameter x 16 mm tall, running rim-down on the track - a threaded bottle closure, ribbed and tamper-banded.",
        "construction_features": [
            "vertical knurled grip ribs around the full skirt",
            "an internal thread start visible at the open end",
            "a tamper-evident band still bridged to the skirt by moulded ties",
            "a flat top disc with a moulded sealing ring on the inside",
        ],
        "materials": "Injection-moulded polypropylene with a matte-satin skin that holds saturation and refuses a specular point; the tamper band is slightly glossier where the mould was polished, giving one subtle material step within a single part.",
        "use_marks": [
            "abrasion polish on the knurled ribs only, from the track",
            "a scuffed tamper band on the caps that have recirculated most",
            "a fine dust line collected in the internal thread start",
        ],
        "props": [
            "a parts bin of unfed caps sitting on the floor beside the feeder base, outside the bowl",
            "a control unit with a blank enclosure on the feeder pedestal",
            "a rack of labelled-free parts bins against the wall behind the cell",
            "a clear polycarbonate cell guard panel at the frame edge",
        ],
        "colour_carriers": {
            "red": "a red moulded closure",
            "orange": "an orange moulded closure",
            "yellow": "a yellow moulded closure",
            "green": "a green moulded closure",
            "cyan": "a turquoise moulded closure - closure ranges are dyed across the full gamut",
            "blue": "a blue moulded closure",
            "magenta": "a magenta moulded closure",
        },
        "fit_conditions": "A 28 mm cap is small (T32): only use where the abstract mover is already a small fraction of frame, or frame the bowl tightly. The spiral is a fixed route with a fixed direction; use only where the abstract path is a smooth ascending or descending curve (T13). A bowl feeder normally runs many identical parts - state that exactly one part is on the track if the family tracks a single mover (T24). No machine status lamps, which would add coloured light (T25).",
        "answer_risks": ["T13", "T24", "T25", "T29", "T32"],
    },
    {
        "id": "CONTACT-36",
        "name": "Nursery floor train loop",
        "domain_tag": "nursery_floor_train_loop",
        "mechanic_classes": ["rolling-and-stopping"],
        "activity": "A nursery playroom after tidy-up: a wooden train loop has been laid out on the floor for the morning and an engine has been set rolling round the curve to the buffer stop at the end of the branch.",
        "camera": "from directly above",
        "surface": "A sealed cork playroom floor in a warm mottled tan, entirely matte with a fine granular micro-shadow, carrying the beech train track laid across it - grooved track sections with visible peg-and-socket joints and slightly worn groove walls. Wear: a darkened traffic path worn into the cork sealant across the room, and dented track pegs at the two joints that are taken apart most.",
        "surround": "A nursery playroom - low open shelving of labelled-free baskets along the wall, a padded reading corner with floor cushions in the far corner, a window with a half-drawn roller blind, and a radiator with a guard along the skirting beyond the loop.",
        "lighting": "Neutral 5200 K diffused ceiling fittings with soft daylight from the blind-covered window; the light is flat enough that the painted engine holds its colour from any angle, the beech track reads as warm satin, and the cork floor stays dark enough that everything on it separates cleanly.",
        "object_class": "A magnetic wooden toy train engine, 110 x 40 x 50 mm, running on 40 mm grooved track - turned wheels, a peg chimney, a painted body.",
        "construction_features": [
            "a magnetic coupler disc set into each end beam",
            "turned wooden wheels on steel axles, standing proud of the body sides",
            "a peg chimney and a dowel handrail glued into drilled sockets",
            "a bare-wood chamfer around the painted body edges",
        ],
        "materials": "Beech under water-based paint: a satin finish with the grain telegraphing through the colour, against bare chamfered beech at the arrises and small bright steel axle ends - the chamfer is what stops it reading as a plastic toy.",
        "use_marks": [
            "paint worn to bare beech on the body chamfers only, from being knocked about",
            "a polished groove in the wheel treads where they ride the track",
            "a chipped peg chimney on the engine that has been played with longest",
        ],
        "props": [
            "a basket of spare track sections on the shelf behind the loop, off the floor area",
            "a padded reading corner with floor cushions in the far corner",
            "a buffer stop sitting at the end of the branch, beyond the run",
            "a radiator with a guard along the skirting at the frame edge",
        ],
        "colour_carriers": {
            "red": "a red-painted engine body",
            "orange": "an orange-painted engine body",
            "yellow": "a yellow-painted engine body",
            "green": "a green-painted engine body",
            "cyan": "a turquoise-painted engine - toy ranges are painted across the full rainbow",
            "blue": "a blue-painted engine body",
            "magenta": "a magenta-painted engine body",
        },
        "fit_conditions": "The engine runs in a groove: the route is completely fixed, so only use where the abstract's route is already a smooth continuous curve (T13). The cork floor owns orange and tan - do not track an orange mover here. A grooved track is a strong line field; avoid under abstracts with their own drawn structure. Ban children, hands and any person entirely.",
        "answer_risks": ["T12", "T13", "T23", "T29", "T30"],
    },
    {
        "id": "CONTACT-37",
        "name": "Baggage transfer chute",
        "domain_tag": "baggage_transfer_chute",
        "mechanic_classes": ["rolling-and-stopping", "gravity-fall"],
        "activity": "An airport baggage hall behind the scenes: a case released from the feed belt slides down the curved stainless chute and comes to rest against the end stop where it waits to be loaded into a container.",
        "camera": "from a low three-quarter angle",
        "surface": "A curved stainless steel baggage chute - a wide spiral slide of brushed #4 sheet with rolled edges and a welded seam running down the middle, the brush grain following the curve so highlights streak along the fall line. Wear: a polished mirror band down the centre of the slide where every bag travels, with the brushed texture surviving only at the edges, and grey rubber transfer at the end stop.",
        "surround": "An airport baggage hall - the feed conveyor and its pinch rollers above the chute head, a container dolly parked beyond the end stop, cage trolleys and a wrapping station along the far wall, and painted floor lanes with a closed roller shutter in the distance.",
        "lighting": "Neutral 5000 K high-bay lighting with a strong bounce from the pale hall walls; the stainless streaks along the brush grain rather than blowing out, the bag's fabric reads as a true matte colour, and the neutral temperature is specified against the warm lighting these halls often carry.",
        "object_class": "A soft-sided cabin case, 550 x 400 x 230 mm, with four spinner wheels - obviously luggage, with handles, zips and a telescopic grip.",
        "construction_features": [
            "four spinner wheel housings riveted to the base corners",
            "a telescopic pull handle sunk into a moulded channel on the back",
            "a zip pull and a full-perimeter zip with a protective flap over it",
            "webbing grab handles stitched and bar-tacked at the top and side",
        ],
        "materials": "Woven ballistic nylon with a slight sheen along the weave, against moulded corner bumpers in matte plastic, bright zip teeth and rubber wheel tyres - four materials, and the weave sheen is what proves it is fabric rather than a painted box.",
        "use_marks": [
            "scuffed corner bumpers only, blackened where they have hit belts",
            "a frayed webbing handle at the stitched bar tack",
            "a rubber transfer smear along one side face where it has ridden the chute",
        ],
        "props": [
            "a container dolly parked well beyond the chute's end stop",
            "cage trolleys stacked against the far wall of the hall",
            "the feed conveyor and its pinch rollers above the chute head",
            "a painted floor lane marking running across the hall behind the chute",
        ],
        "colour_carriers": {
            "red": "a red ballistic-nylon shell",
            "orange": "an orange shell",
            "yellow": "a yellow shell",
            "green": "a green shell",
            "cyan": "a teal shell - luggage ranges are dyed across the full gamut",
            "blue": "a navy-to-royal blue shell",
            "magenta": "a magenta shell",
        },
        "fit_conditions": "A case slides and does not roll: never use where the abstract mover must roll as a sphere (T12). The chute is a fixed curved route (T13). Airline tags and brand logos are text - specify a plain untagged case. A soft case deforms on impact (T17): unusable where a contact outline is graded. Not a colour-identity family's friend if the hall's own coloured floor lanes fall inside the frame - keep them out of the task envelope.",
        "answer_risks": ["T12", "T13", "T17", "T23", "T26", "T29"],
    },
    {
        "id": "CONTACT-38",
        "name": "Sports-hall boccia ramp",
        "domain_tag": "sports_hall_boccia_ramp",
        "mechanic_classes": ["rolling-and-stopping", "elastic-collision"],
        "activity": "A club boccia session: a ramp has been set on the throwing line and a ball has been released down it onto the court, rolling out toward the jack and stopping short of it.",
        "camera": "from directly above",
        "surface": "A sprung sports-hall floor in sealed beech, pale and honey-toned, overlaid with several sets of painted court lines in different colours from the hall's other sports; the seal reads as a broad even sheen with the board joints as fine parallel lines. Wear: a dulled seal patch at the throwing line where ramps are set every week, and black shoe-sole streaks concentrated near the sideline only.",
        "surround": "A multi-sport hall - wall bars and a folded basketball backboard on the end wall, a stack of gym mats and a ball cage against the side wall, a closed equipment store door, and high clerestory windows with blinds down above.",
        "lighting": "Neutral 5000 K hall luminaires high overhead behind diffusers, with the clerestory blinds down so daylight cannot bias one side; the leather balls hold their dyed colour with a soft sheen rather than a highlight, and the sealed floor returns a wide even bounce that keeps the balls from silhouetting.",
        "object_class": "Boccia balls, 275 g and roughly 90 mm diameter - stitched leather-cased balls filled with granules, soft and matte, plus a sectional aluminium ramp.",
        "construction_features": [
            "a stitched panel seam running around the full circumference of the ball",
            "a granule fill that lets the ball deform very slightly where it rests",
            "a ramp of sectional anodised aluminium channel on a folding tripod",
            "a moulded release lip at the ramp foot",
        ],
        "materials": "Soft-dyed leather or synthetic casing with a wholly matte, slightly napped surface - no specular at all, which is why boccia balls are among the most hue-stable tracked objects available - against the ramp's satin anodised channel.",
        "use_marks": [
            "nap worn smooth on the panel that rests downward most often",
            "a floor-polish transfer sheen along the stitched seam only",
            "a compressed flat where the ball has been stored under others",
        ],
        "props": [
            "a folding ramp tripod standing on the throwing line behind the release point",
            "a ball bag open on the floor beyond the sideline, well outside the court",
            "a stack of gym mats against the side wall behind the court",
            "a closed equipment store door in the end wall",
        ],
        "colour_carriers": {
            "red": "the standard red boccia set",
            "orange": "unsupported in match sets; a training ball only",
            "yellow": "unsupported in match sets; the jack is white",
            "green": "unsupported in match sets",
            "cyan": "unsupported",
            "blue": "the standard blue boccia set",
            "magenta": "unsupported",
        },
        "fit_conditions": "Match boccia has only two ball colours plus a white jack: a family needing three or more tracked hues cannot use this setting, and the white jack is UNMEASURABLE (T30) so it can only ever be scenery or a static prop. A filled leather ball is soft and stops fast - roll-and-stop only. The hall's overlaid court lines are a dense multi-coloured line field: keep them well outside the task envelope or choose a plainer hall.",
        "answer_risks": ["T7", "T17", "T23", "T29", "T30"],
    },
    {
        "id": "CONTACT-39",
        "name": "Water-meadow irrigation leat",
        "domain_tag": "water_meadow_irrigation_leat",
        "mechanic_classes": ["rolling-and-stopping", "liquid-level"],
        "activity": "A water meadow being flooded: the sluice has been lifted and a float dropped into the leat travels the curved channel down to the hatch at the far end, where it fetches up against the grating.",
        "camera": "from directly above",
        "surface": "A stone-lined irrigation leat - a shallow channel of set flint and lime mortar, its floor greened with fine weed and its water running clear enough to show every stone; the water surface is a soft moving field that breaks any reflection into travelling bright slivers. Wear: a scoured pale stripe along the outside of each bend where the current runs fastest, and a silt bank built up on the inside of the curve.",
        "surround": "A managed water meadow - cropped grass either side of the leat with a timber sluice frame and its lifted paddle upstream, pollarded willows along the far bank, a low bridge of sleepers crossing downstream, and hedgerow and open sky beyond.",
        "lighting": "Bright overcast at about 6400 K from an open sky; the flat light stops the water surface from mirroring a hard bright sky plate, keeps the float's moulded colour at full saturation, and prevents the warm cast that a low sun over a meadow would put on everything measured.",
        "object_class": "A moulded polyethylene marker float, 120 mm diameter, with a moulded lug - the sort used to trace a channel, not a fishing bobber.",
        "construction_features": [
            "a moulded equatorial seam where the two halves were welded",
            "a raised moulded lug with a drilled eye for a line",
            "a ribbed band around the equator for grip",
            "a flat moulded base that sets its waterline",
        ],
        "materials": "Rotomoulded polyethylene: a thick matte-satin shell whose colour runs through the material, with a wet gloss band exactly at the waterline - the wet band is the only specular and it moves with the float, which is a real and recognisable behaviour.",
        "use_marks": [
            "a green algal tide line at the waterline only",
            "silt caught in the ribbed equator band",
            "a scuffed lug where a line has been tied and untied",
        ],
        "props": [
            "a timber sluice frame with its paddle raised, upstream of the release point",
            "a sleeper bridge crossing the leat downstream, beyond the hatch",
            "a hay rake leaning on the sluice frame, on the bank and clear of the water",
            "pollarded willows along the far bank",
        ],
        "colour_carriers": {
            "red": "a red rotomoulded float",
            "orange": "an orange rotomoulded float - the commonest survey colour",
            "yellow": "a yellow rotomoulded float",
            "green": "unsupported here - the weed and the meadow own green",
            "cyan": "a turquoise moulded float; possible but say it is a custom colour",
            "blue": "a blue moulded float, the potable-water service colour",
            "magenta": "a magenta moulded float; custom only",
        },
        "fit_conditions": "Moving water is a moving background: everything in the frame except the float is animating, which violates the static-prop rule and inflates the change measure (T23/P11). Use only where the family tolerates a live water surface, and state in the motion sentence that only the float's position changes. The water reflects (T22). A float drifts rather than rolls; never use where rotation is the discriminator. The channel owns green.",
        "answer_risks": ["T12", "T13", "T22", "T23", "T29", "T30"],
    },
    {
        "id": "CONTACT-40",
        "name": "Cordial-works bottling curve",
        "domain_tag": "cordial_works_bottling_curve",
        "mechanic_classes": ["rolling-and-stopping", "elastic-collision"],
        "activity": "A small cordial works running a bottling shift: filled bottles carried on the chain conveyor round the curved guide rail run up against the stop gate before the labeller and hold there in a line.",
        "camera": "from directly above",
        "surface": "A stainless tabletop chain conveyor - interlocking acetal chain plates in a pale cream running through a curved stainless guide-rail track, the chain matte from wear and the rails polished bright by constant bottle contact. Wear: a polished mirror stripe along the inside face of the outer guide rail only, and syrup residue dried into the chain plate hinges near the filler.",
        "surround": "A small-batch bottling room - the rotary filler with its drip tray behind, a capper head over the line, stacked shrink-wrapped bottle packs on a pallet along the wall, a wash-down hose reel and a floor gully beyond the conveyor.",
        "lighting": "Neutral 5000 K IP-rated food-room luminaires directly overhead; the filled bottles transmit rather than reflect, so each glows with the colour of its cordial, the stainless rails read as thin bright lines, and the white light is specified so the cordial hue is measured, not tinted.",
        "object_class": "Glass cordial bottles, 500 mL, 70 mm diameter x 230 mm tall, standing on the chain - a straight-sided flint bottle with a swing stopper.",
        "construction_features": [
            "a swing stopper with a wire bail and a ceramic plug seated in the neck",
            "a moulded shoulder step where the body necks in",
            "a punt and a moulded base ring that the chain drives against",
            "a visible mould seam running up both sides to the neck ring",
        ],
        "materials": "Flint glass filled with dyed cordial: the glass carries hard specular slivers at the shoulder and seams while the liquid behind it is a deep transmissive colour whose value changes with the column depth, and the ceramic stopper plug is matte white against it.",
        "use_marks": [
            "a scuffed frosted band around the body at the height of the guide rail only",
            "a dried syrup bead under the swing-stopper wire",
            "a chipped base ring on the lead bottle, from stop-gate impacts",
        ],
        "props": [
            "a rotary filler with its drip tray standing behind the conveyor, upstream of the curve",
            "a pallet of shrink-wrapped empty bottles against the wall beyond the line",
            "a wash-down hose reel on the wall at the frame edge",
            "a floor gully with its grating below and beyond the conveyor",
        ],
        "colour_carriers": {
            "red": "a raspberry or hibiscus cordial",
            "orange": "an orange or sea-buckthorn cordial",
            "yellow": "a lemon cordial",
            "green": "a lime or mint cordial",
            "cyan": "a butterfly-pea cordial at neutral pH - a genuine cyan drink with a real reason to be that colour",
            "blue": "a butterfly-pea cordial at alkaline pH, or a blue curacao-style syrup",
            "magenta": "a butterfly-pea cordial acidified with lemon, which turns true magenta",
        },
        "fit_conditions": "Bottles are upright cylinders carried by a chain: they translate without rotating, so this suits a family that forbids spin and is wrong where the mover must roll (T12). The conveyor route is fixed (T13). Printed labels are text - specify unlabelled bottles, which the activity supports since they are pre-labeller. Glass shatters: ban fracture. The stop gate is where motion ends; place it only where the abstract's route ends.",
        "answer_risks": ["T12", "T13", "T14", "T26", "T29"],
    },
]

PART3 = [
    {
        "id": "CONTACT-41",
        "name": "Fairground high-striker tower",
        "domain_tag": "fairground_high_striker",
        "mechanic_classes": ["gravity-fall"],
        "activity": "A travelling fair setting up: the high striker has been rigged and the puck is being sent up the guide tower on a test strike to check the slide runs free before the stall opens.",
        "camera": "from the side at eye level",
        "surface": "The painted steel guide tower itself - a pair of parallel angle rails bolted to a timber mast, the paint built up over many seasons into a thick chipped gloss with the rails polished bright where the puck slides. The base plate is a dished steel pad bedded on scaffold boards. Wear: bare bright steel showing on both rail faces along the puck's travel only, and paint chipped away around the base plate's bolt holes.",
        "surround": "A fairground ground being built - a generator trailer and coiled cable runs behind the mast, a half-erected waltzer with its cars stacked, guy ropes and ballast blocks anchoring the tower, and a field boundary hedge with open sky beyond.",
        "lighting": "Bright overcast at about 6300 K from an open sky, flat and directionless; the painted puck holds its hue at every height as it climbs, the polished rails read as two thin bright lines rather than a flare, and the overcast is specified against the warm evening light a fair usually gets, which would tint the tracked colour.",
        "object_class": "A high-striker puck, 200 mm across and 60 mm thick, running between two guide rails - a heavy cast slider with guide lugs, not a free-flying body.",
        "construction_features": [
            "two machined guide lugs that straddle the rails, one on each side",
            "a heavy cast body with a webbed back and a flat strike face",
            "a lifting eye cast into the top for retrieval",
            "a rubber bumper bonded to the underside where it lands on the base plate",
        ],
        "materials": "Cast iron under a thick enamel: a hard gloss on the flats that flares at the arrises, with the machined guide lugs showing bare bright metal and the bonded rubber bumper wholly matte - three responses and the colour lives on the enamel flat.",
        "use_marks": [
            "enamel worn through to bare metal on the two guide lugs only",
            "a compressed and split rubber bumper on the landing face",
            "a bright hammered dish in the enamel at the centre of the strike face",
        ],
        "props": [
            "a generator trailer with coiled cable runs standing well behind the mast",
            "ballast blocks and guy ropes anchoring the tower base, outside the puck's path",
            "a half-erected waltzer with its cars stacked in the middle distance",
            "a stack of scaffold boards leaning on the hedge beyond the ground",
        ],
        "colour_carriers": {
            "red": "a red enamelled puck face",
            "orange": "an orange enamelled puck face",
            "yellow": "a chrome-yellow enamelled puck face",
            "green": "a green enamelled puck face",
            "cyan": "a turquoise enamelled puck - fairground paint is deliberately garish and stocks it",
            "blue": "a royal-blue enamelled puck face",
            "magenta": "a hot-pink enamelled puck face",
        },
        "fit_conditions": "The single best staging for a non-Earth-gravity sample (T8): the puck runs between guide rails, so its rise-and-fall is visibly a MECHANISM rather than free fall, and a viewer cannot compute 9.81 from it. Do not add human-scale cues - no figures, no doorways, no familiar vehicles - or the scene re-imposes Earth gravity. Only for a portrait, side-on abstract with a clear vertical axis. Fairground signage is text: ban it explicitly.",
        "answer_risks": ["T8", "T25", "T26", "T27", "T29", "T32"],
    },
    {
        "id": "CONTACT-42",
        "name": "Theatre fly-tower counterweight line",
        "domain_tag": "theatre_fly_counterweight",
        "mechanic_classes": ["gravity-fall"],
        "activity": "A theatre get-out: a flying crew is bringing a bar in, and a loaded counterweight cradle travels down its guide wires past the fly floor to the pit at the bottom of the tower.",
        "camera": "from the side at eye level",
        "surface": "The steel guide wires and the painted wall of the fly tower - twin taut wires running the full height in front of black-painted blockwork, with a ladder of loading-gallery grilles crossing behind them. The blockwork is a dead matte black that returns almost nothing; the wires are thin bright verticals. Wear: rust bloom on the wire at the two points where the cradle rests most often, and paint scuffed to grey on the blockwork where cradles have swung.",
        "surround": "A theatre fly tower - the loading gallery with its stacked brick weights above, rows of hemp and wire lines running up into the grid, a pin rail with cleated lines at the fly floor, and the back of a flown cloth just visible at the frame edge.",
        "lighting": "Neutral 5000 K working lights on the fly floor, hard and directional from one side; against the dead black blockwork the cradle's painted face is the only saturated thing in frame, which is exactly the contrast a hue-gated element wants, and the black surround means no colour is bounced back onto it.",
        "object_class": "A counterweight cradle, 1.6 m tall on a 250 mm wide carriage, running on two guide wires - a slotted steel frame loaded with stage weights.",
        "construction_features": [
            "two guide shoes at top and bottom that capture the wires",
            "a slotted top plate where the lift lines are shackled",
            "a stack of cast stage weights slotted onto the spreader bar",
            "a machined spreader bar with a retaining pin through the top weight",
        ],
        "materials": "Painted steel frame and bare cast-iron weights: the frame's enamel carries the hue with a soft satin, the weights are a wholly matte dark casting, and the guide shoes are polished bright by travel - the colour sits on the frame only and nowhere else.",
        "use_marks": [
            "enamel worn to bare bright steel on the two guide shoes only",
            "rope rosin and hand grime concentrated on the top plate where the cradle is steadied",
            "a bent retaining pin in the top weight",
        ],
        "props": [
            "a pin rail with cleated lines running along the fly floor beside the tower, out of the cradle's path",
            "a stack of spare stage weights on the loading gallery above",
            "a rolled cloth in a bag leaning against the tower wall at the base, clear of the pit",
            "a coiled hemp line hanging on a cleat at the frame edge",
        ],
        "colour_carriers": {
            "red": "a red-enamelled cradle frame",
            "orange": "an orange-enamelled cradle frame",
            "yellow": "a safety-yellow cradle frame - the commonest real colour",
            "green": "a green-enamelled cradle frame",
            "cyan": "unsupported in theatre kit; specify a repainted house frame if needed",
            "blue": "a blue-enamelled cradle frame",
            "magenta": "unsupported",
        },
        "fit_conditions": "A counterweighted cradle descends under a rope-and-pulley law, not free fall, which makes it honest for a non-Earth-gravity sample (T8). Never light this scene with a coloured theatre lantern - the whole point of the black surround is that the cradle's hue is the only measured colour (T25). Only for a portrait, side-on abstract. The stack of vertical lines behind is a dense line field; keep the cradle's path clear of it.",
        "answer_risks": ["T8", "T23", "T25", "T29", "T30"],
    },
    {
        "id": "CONTACT-43",
        "name": "Science-centre density column",
        "domain_tag": "science_centre_density_column",
        "mechanic_classes": ["gravity-fall", "liquid-level"],
        "activity": "A science centre resetting a hands-on exhibit before opening: a bead is dropped into the tall glycerol column and sinks slowly down past the depth marks to the catch basket at the bottom.",
        "camera": "from the side at eye level",
        "surface": "A tall acrylic column, 1.8 m x 100 mm bore, filled with clear glycerol and mounted in a painted steel stand; the acrylic wall carries two long vertical specular slivers from the room lighting and the glycerol inside is optically clear with a faint gold cast. Wear: a fine scratch haze on the front face at handling height only, and a dried glycerol drip crust on the stand's base plate.",
        "surround": "A science-centre gallery - further hands-on exhibits with their own stands receding, a low seating block along the wall, a soffit of track lighting overhead, and a stairwell balustrade and gallery windows in the background.",
        "lighting": "Neutral 5100 K gallery track lighting from above and slightly to one side, with a white bounce panel behind the column; the backlight makes the bead a clean silhouette-free coloured body inside the fluid, the column wall keeps only two narrow specular lines, and no coloured accent lighting is permitted anywhere near it.",
        "object_class": "A dense moulded bead, 25 mm diameter, sinking through glycerol - a solid sphere with a through-hole, chosen so its terminal velocity is visibly slow.",
        "construction_features": [
            "a moulded through-hole running the full diameter",
            "a faint mould parting line around the equator",
            "a flattened sprue land beside the hole mouth",
            "a satin-textured surface that carries a thin fluid film",
        ],
        "materials": "Moulded acetal or nylon: a matte-satin sphere that holds a saturated dye colour, wetted by glycerol so it carries a thin bright film and a train of tiny bubbles behind it - the bubble train is the material detail that proves the fluid is viscous.",
        "use_marks": [
            "a scuff on the bead's equator from repeated contact with the catch basket",
            "glycerol film clinging in the through-hole",
            "a clouded patch on the column's inner wall at the fill line only",
        ],
        "props": [
            "a catch basket on its lift cord at the very bottom of the column, below the travel",
            "a low seating block along the gallery wall behind the stand",
            "a further exhibit stand out of focus at the frame edge",
            "a stairwell balustrade in the background",
        ],
        "colour_carriers": {
            "red": "a red-dyed moulded bead",
            "orange": "an orange-dyed bead",
            "yellow": "a yellow-dyed bead",
            "green": "a green-dyed bead",
            "cyan": "a turquoise-dyed bead - engineering plastics are dyed across the full gamut",
            "blue": "a blue-dyed bead",
            "magenta": "a magenta-dyed bead",
        },
        "fit_conditions": "Viscous descent is visibly not free fall, so this is safe for a non-Earth-gravity sample (T8) - and it is the only setting here that is equally usable as a liquid-level scene. Do NOT add printed depth numerals or a scale (text ban, and a scale leaks the measurement). The acrylic wall refracts: a bead near the wall shifts apparent position, so keep it centred. Only for a portrait, side-on abstract.",
        "answer_risks": ["T8", "T20", "T26", "T27", "T29", "T32"],
    },
    {
        "id": "CONTACT-44",
        "name": "Sash-window weight box",
        "domain_tag": "sash_window_weight_box",
        "mechanic_classes": ["gravity-fall"],
        "activity": "A joiner restoring a Georgian sash: the pocket cover is out, the parting bead lifted, and a re-corded weight is being lowered down the box to check it runs clear of the pulley and the sill.",
        "camera": "from the side at eye level",
        "surface": "The inside of an opened sash weight box - lime-plastered brick and a lath back, chalky and wholly matte with old paint runs down the box lining and cobwebbed dust in the corners; the weight travels in front of it on a cord over a brass pulley. Wear: a polished vertical rub line on the lining where the weight has swung for two centuries, and a worn groove in the brass pulley wheel.",
        "surround": "A restoration room stripped back to plaster - a stepladder and dust sheets over the floor beyond the reveal, the removed sash leaning against the opposite wall, chisels and a cord reel laid on the window board, and the street visible as a bright soft rectangle through the open opening.",
        "lighting": "Cool daylight at about 6200 K raking in through the open window opening from one side; it skims the plaster into a chalky relief, catches the brass pulley as a single warm point, and leaves the box interior dark enough that a painted weight collar reads as the only saturated thing in the shot.",
        "object_class": "A cast-iron sash weight, 340 mm long x 45 mm diameter, on a sash cord - a slim cylindrical casting with an eye at the top.",
        "construction_features": [
            "a cast eye at the top with the cord knotted through it",
            "a foundry parting line running the full length of the cylinder",
            "a stamped weight ring cast into the shoulder, unlettered",
            "a painted identification collar banded around the middle",
        ],
        "materials": "Bare cast iron - dark, matte, faintly rusted and completely unsaturated - carrying a painted collar band that is the only hue on the object. This is the setting's defining constraint and its defining detail.",
        "use_marks": [
            "a polished bright band on the casting where it rubs the box lining",
            "cord fibre and rosin worn into the cast eye only",
            "flaking paint at one edge of the identification collar",
        ],
        "props": [
            "a cord reel and a pair of chisels laid on the window board below the opening, outside the box",
            "the removed sash leaning against the opposite wall",
            "a stepladder standing beyond the reveal with dust sheets at its feet",
            "the pocket cover propped against the architrave at the frame edge",
        ],
        "colour_carriers": {
            "red": "a red-painted identification collar",
            "orange": "an orange-painted collar",
            "yellow": "a yellow-painted collar",
            "green": "a green-painted collar",
            "cyan": "a turquoise-painted collar - a restorer's own coding, so say it is hand-painted",
            "blue": "a blue-painted collar",
            "magenta": "unsupported by any plausible trade paint here",
        },
        "fit_conditions": "The weight is corded over a pulley: its descent is a mechanism, not free fall, which is what makes it safe for a non-Earth-gravity sample (T8). The iron body is UNMEASURABLE (T30) - only the painted collar carries hue, so check the collar's on-screen area clears the minimum blob size before choosing this setting. Only for a portrait, side-on abstract with a narrow vertical envelope. No hands, no joiner, no tools inside the box.",
        "answer_risks": ["T8", "T27", "T29", "T30", "T32"],
    },
    {
        "id": "CONTACT-45",
        "name": "Piling-rig drop hammer",
        "domain_tag": "piling_rig_drop_hammer",
        "mechanic_classes": ["gravity-fall"],
        "activity": "A city-centre foundation site: a drop hammer is being winched up the leader of a piling rig and released onto the pile head, one blow at a time, while the set is measured between strikes.",
        "camera": "from the side at eye level",
        "surface": "The rig's leader - a lattice steel mast with guide rails down its front face, painted in a works livery that is chipped back to red oxide at every joint; the hammer rides between the rails and the whole mast reads as an open lattice of matte painted members with bright steel showing at the rail faces. Wear: bare bright rail faces along the hammer's travel only, and a mud splatter band across the lower 2 m of the mast.",
        "surround": "A piling site - a sheet-piled excavation with muddy water in the bottom, a spoil heap and a tracked excavator parked beyond, hoarding panels along the site boundary, and city rooftops and cranes on the skyline.",
        "lighting": "Overcast site daylight at about 6400 K from a high open sky; the flat light keeps the livery colour at full saturation on a dark wet day, gives the lattice members legible edges without hard shadow, and avoids the warm cast of a low sun that would shift the measured hue on a painted mast.",
        "object_class": "A drop hammer, 1.2 m tall x 600 mm square, running between the leader rails - a heavy slab casting with guide shoes and a lifting bail.",
        "construction_features": [
            "four machined guide shoes that capture the leader rails",
            "a forged lifting bail at the top with a shackle through it",
            "a replaceable striking block bolted into a recess in the base",
            "cast lifting webs down both flanks of the body",
        ],
        "materials": "Cast steel under a works enamel with a matte-chalky weathered finish, against the guide shoes' bare polished steel and a black rubber dolly under the striking block - and the chalked, weathered enamel is what keeps the hue readable outdoors rather than flaring.",
        "use_marks": [
            "enamel worn to bright steel on the four guide shoes only",
            "a mushroomed and burred edge on the striking block",
            "dried grey pile-grout splash concentrated on the base flanks",
        ],
        "props": [
            "a tracked excavator parked beyond the excavation, well outside the mast",
            "a spoil heap and a stack of cut pile offcuts on the site floor",
            "hoarding panels running along the site boundary behind the rig",
            "a concrete washout skip at the frame edge",
        ],
        "colour_carriers": {
            "red": "a red plant livery",
            "orange": "an orange plant livery - the commonest real colour on piling kit",
            "yellow": "a safety-yellow plant livery",
            "green": "a green plant livery",
            "cyan": "unsupported in plant liveries",
            "blue": "a blue plant livery",
            "magenta": "unsupported in plant liveries",
        },
        "fit_conditions": "This is an Earth-gravity scene by construction - the whole site is full of scale cues - so use it ONLY where the sample's stated g is 9.8 (T8). Never for O-62's 6.8 or 8.3 samples. No people, no plant operators, no hi-vis. Site signage and plant decals are text. The mast lattice is a dense line field behind the mover; keep the hammer's travel clear of a member that would occlude it (P7).",
        "answer_risks": ["T8", "T23", "T26", "T27", "T29"],
    },
    {
        "id": "CONTACT-46",
        "name": "Climbing-gym haul line",
        "domain_tag": "climbing_gym_haul_line",
        "mechanic_classes": ["gravity-fall"],
        "activity": "A climbing gym at route-setting time: a haul bag of holds is being let down from the top of a lead wall on a braked descender, running clear of the wall face all the way to the mats.",
        "camera": "from the side at eye level",
        "surface": "The resin-panelled climbing wall face - large textured fibreglass panels in an unsaturated sand tone, screwed on a steel frame with a regular field of T-nut holes; the resin has a coarse grit finish that scatters light completely and takes chalk into every hollow. Wear: chalk built up thickest around the T-nuts on the used lines only, and rubber shoe transfer smeared on the panel edges at foot height.",
        "surround": "An indoor climbing gym - a lead wall with its overhang and a run of bolted-on holds above, crash mats butted along the floor at the base, a rope bag and a coiled lead line on the mats beyond, and the roof structure with its lighting rows overhead.",
        "lighting": "Neutral 5000 K high-bay LEDs from the roof structure, broad and even; the sand-toned wall panels stay deliberately desaturated so the haul bag is the only saturated body in frame, the grit finish shows as a fine even sparkle, and there is no coloured gym accent lighting anywhere in shot.",
        "object_class": "A haul bag, 700 mm tall x 350 mm diameter, on a braked descender - a stiff-walled cylindrical bag with a rolled closure.",
        "construction_features": [
            "a rolled top closure with two compression straps and buckles",
            "a reinforced base disc stitched and bar-tacked around the perimeter",
            "two haul loops of webbing sewn to the top rim",
            "internal stiffening battens visible as vertical ridges in the wall",
        ],
        "materials": "Coated PVC-laminated fabric with a matte-satin skin that holds a strong dyed colour, with the webbing loops slightly glossier and the stitched bar tacks sitting proud - a fabric object whose stiffness reads through the material.",
        "use_marks": [
            "abraded coating on the base disc rim only, from being dragged",
            "chalk ghosting inside the rolled closure",
            "a scuffed haul loop where the carabiner has run",
        ],
        "props": [
            "crash mats butted along the floor at the base of the wall, below the travel",
            "a rope bag and a coiled lead line lying on the mats beyond the landing point",
            "a rack of unbolted holds in a crate at the wall foot, outside the drop line",
            "a bolted-on route of holds on the wall above, well clear of the bag's path",
        ],
        "colour_carriers": {
            "red": "a red coated-fabric haul bag",
            "orange": "an orange haul bag",
            "yellow": "a yellow haul bag",
            "green": "a green haul bag",
            "cyan": "a teal haul bag - climbing kit is dyed across the full gamut",
            "blue": "a blue haul bag",
            "magenta": "a magenta haul bag",
        },
        "fit_conditions": "A braked descender gives a controlled, visibly non-free-fall rate, which suits a non-Earth-gravity sample (T8) - but the wall's T-nut field is a human-scale cue, so for a strongly non-Earth g prefer a plainer panel. The climbing holds are saturated objects: if any shares the bag's hue they become extra blobs of a tracked colour (T24) - specify the route stripped or in a contrasting hue. No climbers, no hands, ever.",
        "answer_risks": ["T8", "T23", "T24", "T27", "T29"],
    },
    {
        "id": "CONTACT-47",
        "name": "Fish-quay davit hoist",
        "domain_tag": "fish_quay_davit_hoist",
        "mechanic_classes": ["gravity-fall"],
        "activity": "A working fish quay at first light: an empty coloured tote is being lowered on the davit from the quay edge down to a boat's deck, paying out on the winch while the skipper waits below.",
        "camera": "from the side at eye level",
        "surface": "The quay face - stacked granite blocks with deep raked joints, greened with weed below the tide line and pale and dry above it, studded with rusted iron mooring rings; the stone is wholly matte and the wet band at the bottom carries a dark sheen. Wear: a rope-worn groove in the granite arris at the quay edge exactly where the davit line runs, and rust staining bleeding downward from every iron fixing.",
        "surround": "A harbour quay - a davit post and its winch drum at the quay edge, bollards and coiled mooring warps along the top, stacked fish boxes and an ice machine chute behind, and the harbour water with moored boats and a breakwater beyond.",
        "lighting": "Flat overcast coastal daylight at about 6500 K with a strong bounce off the water below; the tote's moulded colour holds exactly against the grey granite, the wet stone reads as a dark band without a mirror, and the overcast is specified against a low dawn sun, which would put a warm cast across every measured hue.",
        "object_class": "A fish tote, 660 x 440 x 280 mm, on a davit sling - a rotomoulded insulated box with moulded handholds.",
        "construction_features": [
            "moulded handholds recessed into all four walls",
            "a stacking lip around the rim with matching feet beneath",
            "a moulded drain boss at one end of the base",
            "reinforcing ribs moulded diagonally across the base",
        ],
        "materials": "Rotomoulded polyethylene with a thick matte-satin skin whose colour goes right through; wet from the wash-down it carries a broad soft sheen rather than a highlight, and the ice-scoured base reads whiter than the walls.",
        "use_marks": [
            "ice-scour whitening on the base ribs only",
            "a scuffed and greyed stacking lip where totes grind together",
            "fish-scale glitter caught in one moulded handhold",
        ],
        "props": [
            "a davit post and its winch drum standing at the quay edge above the travel",
            "a stack of empty totes on the quay behind the davit, clear of the drop line",
            "coiled mooring warps and a bollard along the quay top",
            "moored boats and a breakwater in the harbour beyond",
        ],
        "colour_carriers": {
            "red": "a red rotomoulded tote",
            "orange": "an orange rotomoulded tote",
            "yellow": "a yellow rotomoulded tote - the commonest on a real quay",
            "green": "a green rotomoulded tote",
            "cyan": "unsupported in fish-box ranges; specify a custom teal moulding if needed",
            "blue": "a blue rotomoulded tote",
            "magenta": "unsupported",
        },
        "fit_conditions": "A winched davit descent is a mechanism, not free fall, so it suits a non-Earth-gravity sample (T8) - but the boat and quay are strong human-scale cues, so prefer a tight crop of the quay face for a strongly non-Earth g. Water below reflects and can duplicate a tracked colour (T22). No skipper, no crew, no hands. Harbour boats carry names and registration numbers: keep them out of frame or unreadable (T26).",
        "answer_risks": ["T8", "T22", "T26", "T27", "T29"],
    },
    {
        "id": "CONTACT-48",
        "name": "Hotel pantry dumbwaiter shaft",
        "domain_tag": "hotel_pantry_dumbwaiter",
        "mechanic_classes": ["gravity-fall"],
        "activity": "A hotel service pantry between sittings: the dumbwaiter car is being sent down the shaft with a stack of service ware, travelling past the intermediate landing to the kitchen below.",
        "camera": "from the side at eye level",
        "surface": "The inside face of the dumbwaiter shaft - painted brickwork with two steel guide channels running the full height, the paint a flat institutional cream that has yellowed and been repainted over the channel fixings. The channels are polished bright where the car's shoes run. Wear: bright bare steel on both channel faces along the car's travel, and a scuffed paint halo around the landing sill where trays are loaded.",
        "surround": "A hotel service pantry - a stainless hot cupboard and a plate-warming rack against the wall beside the shaft opening, a rack of clean service ware on a trolley, a roller shutter down over the pass, and a service corridor with a swing door beyond.",
        "lighting": "Neutral 5000 K pantry strip lighting outside the shaft plus a small shaft lamp; the light falls off sharply into the shaft so the car emerges from shadow, the painted car panel carries the only hue in a scene of cream paint and stainless, and no warm service lighting is allowed to reach the measured object.",
        "object_class": "A dumbwaiter car, 600 x 600 x 700 mm, running in guide channels - a fabricated box with a shelf, a rolled edge and a coloured back panel.",
        "construction_features": [
            "four guide shoes running in the channels, two per side",
            "a rolled front lip on the car floor so trays cannot slide out",
            "a mid shelf on angle-cleat supports inside the car",
            "a lifting bail welded to the top frame with the suspension rope shackled to it",
        ],
        "materials": "Powder-coated steel with a hard matte-satin finish that holds a saturated colour, against stainless shelf surfaces which streak and a rope of bright galvanised wire - the powder coat is the hue, and it is the only non-neutral thing in shot.",
        "use_marks": [
            "powder coat worn through to primer on the rolled front lip only, where trays are dragged",
            "polished bright guide shoes",
            "a dent in the rear panel where a trolley has been pushed in too hard",
        ],
        "props": [
            "a plate-warming rack and a hot cupboard against the pantry wall beside the shaft",
            "a trolley of clean service ware standing in the pantry, outside the shaft opening",
            "a roller shutter down over the pass in the background",
            "a service corridor swing door at the frame edge",
        ],
        "colour_carriers": {
            "red": "a red powder-coated car panel",
            "orange": "an orange powder-coated panel",
            "yellow": "a yellow powder-coated panel",
            "green": "a green powder-coated panel",
            "cyan": "a teal powder-coated panel - RAL powder ranges include a true teal",
            "blue": "a blue powder-coated panel",
            "magenta": "a magenta powder-coated panel from the RAL range",
        },
        "fit_conditions": "A roped car in guide channels is a mechanism, not free fall (T8-safe). The shaft is a narrow vertical slot: only for a portrait abstract whose motion is a single vertical line. Stainless in the pantry reflects coloured objects as smeared streaks that can confuse a hue blob (T24) - keep the stainless out of the shaft frame. No staff, no hands. Crockery carries maker's marks; specify plain undecorated ware.",
        "answer_risks": ["T8", "T22", "T24", "T27", "T29", "T32"],
    },
    {
        "id": "CONTACT-49",
        "name": "Canal staircase lock chambers",
        "domain_tag": "canal_staircase_locks",
        "mechanic_classes": ["liquid-level"],
        "activity": "A volunteer lock keeper working a staircase flight: the connecting paddles have been drawn and the joined chambers are levelling against each other before the next gate can be opened.",
        "camera": "from the side at eye level",
        "surface": "The water surfaces in a flight of joined lock chambers, seen against dressed stone chamber walls - dark green-brown canal water, turbid and non-mirroring, with a clear tide-marked band of wet stone above each falling level and a crisp line where each surface meets the wall. Wear: a green algal band at the long-term water line on every chamber wall, and a scoured pale scar below each ground paddle where the flow lands.",
        "surround": "A canal staircase - mitred timber gates with balance beams above each chamber, brick lock cottages and a footbridge beyond the top gate, a towpath with bollards and a windlass left on the beam, and hedgerow and open sky behind.",
        "lighting": "Flat overcast at about 6400 K; the diffuse sky keeps the water surfaces from mirroring a hard bright plate, so the level line against the stone stays the most legible thing in frame, and each chamber's wet band reads as a clean dark edge rather than a glare.",
        "object_class": "The lock chambers themselves as communicating vessels - dressed-stone chambers roughly 22 m x 4.3 m joined below the gates, with the levels as the tracked quantity.",
        "construction_features": [
            "dressed stone coursing with raked joints running level, giving a natural reference for the surface line",
            "ground paddle culverts breaking the wall face below the water",
            "mitred timber gates with vertical strapping and a balance beam",
            "iron ladder rungs set into a recess in the chamber wall",
        ],
        "materials": "Wet dressed stone above the water line - dark, saturated with moisture and matte - against dry stone above it that is pale and chalky, and the turbid water itself which absorbs rather than reflects. The wet/dry boundary IS the measurement, so the material contrast is the task.",
        "use_marks": [
            "an algal band exactly at the long-term water line and nowhere else",
            "a scoured pale patch below each ground paddle where the inflow lands",
            "rope-worn grooves in the stone coping at the bollard positions",
        ],
        "props": [
            "a windlass left standing on a balance beam above the chamber, well clear of the water",
            "a coil of rope on a towpath bollard beside the flight",
            "a lock cottage with its door shut on the bank beyond the top gate",
            "a footbridge crossing above the head of the flight",
        ],
        "colour_carriers": {
            "red": "a red-painted gate balance beam end, or a red life-ring station on the coping",
            "orange": "an orange-painted lifebuoy on the towpath post",
            "yellow": "a yellow-painted paddle gear housing",
            "green": "unsupported for a tracked element - the water and the bank own green",
            "cyan": "unsupported in a canal setting",
            "blue": "a blue-painted paddle gear or a blue-liveried boat beyond the gate",
            "magenta": "unsupported",
        },
        "fit_conditions": "A genuine communicating-vessel system at architectural scale, with a real reason to exist - but the chambers have very different cross-sections from each other, and the equilibrium level of joined vessels is the AREA-WEIGHTED mean (T11). Use only where all chambers in the abstract are the same width, or state equal chamber sizes in the brief. The water is not coloured: this cannot serve a family whose liquid must carry a tracked hue. Moving water is a moving background (T23).",
        "answer_risks": ["T11", "T22", "T23", "T29", "T30"],
    },
    {
        "id": "CONTACT-50",
        "name": "Brewery sight-glass bank",
        "domain_tag": "brewery_sight_glass_bank",
        "mechanic_classes": ["liquid-level"],
        "activity": "A small brewery balancing its liquor tanks before a brew: the cross-connection valves have been opened and the sight glasses on the bank of tanks are settling to a common level.",
        "camera": "from the side at eye level",
        "surface": "A bank of stainless tanks with external sight glasses - polished 304 shells with a mirror-bright weld-polished finish, each carrying a vertical borosilicate sight tube in stainless end fittings; the tank shells throw long soft vertical reflections while each sight tube reads as a narrow bright column with a crisp meniscus. Wear: a dulled hand-polish band around every valve handle, and limescale bloom at the bottom fitting of each sight glass.",
        "surround": "A microbrewery - a mash tun with its manway open beyond the tanks, a hose station with cam-lock couplings on the wall, stacked kegs on a pallet along the far side, a floor gully with a grating, and a roller shutter to the yard in the background.",
        "lighting": "Neutral 5000 K IP-rated luminaires overhead plus a white bounce panel behind the sight glasses; backlighting the tubes is what makes each liquid column glow and each meniscus read as a hard bright line, while the polished tanks are lit obliquely so they streak rather than mirror.",
        "object_class": "External sight-glass columns, 20 mm bore x 900 mm, in stainless end blocks - joined at the bottom to their tanks and to each other by a cross-connection header.",
        "construction_features": [
            "stainless end blocks with union nuts clamping each glass tube",
            "a protective guard rod running alongside each tube",
            "an isolation cock at the foot of every glass",
            "a common cross-connection header running along the tank feet",
        ],
        "materials": "Borosilicate glass over a dyed or naturally coloured liquor: the glass adds two thin specular slivers, the liquid behind it transmits so the column is a deep saturated band, and the stainless fittings are bright and neutral. Transmission is where the hue lives, and it is stable because the bore is constant.",
        "use_marks": [
            "limescale bloom at the bottom fitting of the glass on the hardest-water tank only",
            "a hand-polished bright band on the isolation cock handles",
            "a hop-resin stain ring at the fill line of one column",
        ],
        "props": [
            "a mash tun with its manway open standing beyond the tank bank",
            "a hose station with cam-lock couplings mounted on the wall to the side",
            "stacked kegs on a pallet along the far wall, clear of the tanks",
            "a floor gully with a grating running in front of the tank feet",
        ],
        "colour_carriers": {
            "red": "a red-dyed cleaning solution or a fruit-beer liquor",
            "orange": "an amber-to-orange wort column",
            "yellow": "a pale lager wort column",
            "green": "a green caustic-indicator solution used in CIP",
            "cyan": "a cyan-dyed CIP tracer - a real practice, and the honest cyan here",
            "blue": "a blue-dyed sanitiser column",
            "magenta": "a magenta-dyed acid-cleaner column (phenolphthalein-tinted CIP)",
        },
        "fit_conditions": "The single most faithful communicating-vessel staging available: all sight glasses share one bore, which is exactly what T11 requires for the abstract's mean-of-heights answer to hold. State explicitly that every tube is the same internal diameter and at least 8 mm bore so capillarity is negligible. Moulded graduations and tank labels are text - ban them. Polished stainless mirrors the coloured columns and can produce a duplicate blob (T22/T24): specify a brushed rather than mirror shell.",
        "answer_risks": ["T11", "T22", "T24", "T26", "T29"],
    },
    {
        "id": "CONTACT-51",
        "name": "Polytunnel nutrient manifold",
        "domain_tag": "polytunnel_nutrient_manifold",
        "mechanic_classes": ["liquid-level"],
        "activity": "A market-garden polytunnel mid-morning: the dosing pumps are off and the nutrient reservoirs joined by their bottom manifold are settling to a common level before the next irrigation cycle.",
        "camera": "from the side at eye level",
        "surface": "A row of translucent polypropylene reservoir columns standing on a galvanised stand, joined at the foot by a common PVC manifold with a union at each column; the column walls are milky and diffuse so the liquid inside glows rather than glints, and the galvanised stand carries a dull spangled finish. Wear: an algal green film on the sunlit side of each column only, and mineral scale crusted at each manifold union.",
        "surround": "A working polytunnel - staged beds of seedlings in trays running away down the tunnel, the polythene skin and hoops overhead throwing a soft diffused light, a hose reel and a watering lance hung on a hoop, and the tunnel door open to the field at the far end.",
        "lighting": "Diffused daylight through the polythene skin at about 6100 K - the tunnel itself is a giant softbox; every column is lit evenly from all sides so the liquid colour reads the same at the top and bottom of each, and there is no direct sun to throw a hot line down a column wall.",
        "object_class": "Translucent nutrient reservoir columns, 100 mm bore x 800 mm tall, in a row of five - identical bores joined at the foot, which is what makes them true communicating vessels.",
        "construction_features": [
            "a moulded top collar with a vented screw cap on each column",
            "a bottom union fitting into the shared manifold, with a union nut at each",
            "moulded stiffening ribs at the third points of each column",
            "a bracket at mid-height clamping every column to the galvanised stand",
        ],
        "materials": "Translucent polypropylene over a dyed nutrient solution: the wall diffuses so the column reads as a soft glowing band of colour with a slightly soft meniscus rather than a hard one - a different and more forgiving material behaviour than clear glass.",
        "use_marks": [
            "an algal green film on the sun-facing side of the two end columns only",
            "mineral scale crusted around each manifold union",
            "a UV-yellowed patch on the cap of the column nearest the tunnel door",
        ],
        "props": [
            "staged trays of seedlings on benching running away down the tunnel behind the columns",
            "a hose reel and a watering lance hung on a tunnel hoop to one side",
            "a stack of empty module trays leaning against the stand's far end",
            "the open tunnel door and the field beyond, in the far background",
        ],
        "colour_carriers": {
            "red": "an iron-chelate nutrient solution, genuinely deep red",
            "orange": "a micronutrient blend that sits orange",
            "yellow": "a sulphur-rich feed solution",
            "green": "unsupported for a tracked element - the tunnel is full of foliage",
            "cyan": "a copper-based fungicide solution, a real cyan with a real reason",
            "blue": "a blue-dyed tracer feed, a standard horticultural practice",
            "magenta": "a permanganate sterilising solution",
        },
        "fit_conditions": "All five columns share one bore and one manifold, which satisfies T11's equal-cross-section requirement directly - state it in the brief. The bore is 100 mm so capillarity is negligible. Translucent walls soften the meniscus: if the family grades the level line to a few pixels, prefer clear glass instead. The tunnel is full of green foliage - never track a green element here (T15/T24).",
        "answer_risks": ["T11", "T15", "T23", "T24", "T29"],
    },
    {
        "id": "CONTACT-52",
        "name": "Linked garden water butts",
        "domain_tag": "linked_garden_water_butts",
        "mechanic_classes": ["liquid-level"],
        "activity": "A back-garden rainwater store after a downpour: three butts linked by bottom connector kits are equalising, and the gardener is checking the levels through their sight strips before drawing off.",
        "camera": "from the side at eye level",
        "surface": "A row of moulded water butts on a paved terrace - a slab of riven sandstone paving under galvanised butt stands, the paving cleft-faced and matte with moss in the joints; each butt carries a clear vertical sight strip let into its wall, backlit by daylight so the level inside reads as a bright column. Wear: a green algal ring on the paving under each overflow, and a lime bloom at the tap boss of the end butt.",
        "surround": "A small back garden - a brick house wall with a downpipe and a rain diverter feeding the first butt, a shed with its door ajar beyond, raised beds with canes and a compost bin along the fence, and a neighbouring roofline over the boundary.",
        "lighting": "Bright overcast at about 6400 K from open sky; the flat light backlights every sight strip so the water column is legible without a mirror, keeps the moulded butt colour at full saturation, and deliberately avoids the low sun that would put a hard bright band down each butt wall.",
        "object_class": "Moulded water butts, 350 mm diameter x 900 mm tall, standing on galvanised stands and joined by bottom connector kits - a domestic rainwater store, not laboratory apparatus.",
        "construction_features": [
            "a moulded lid with a child-safe catch on each butt",
            "a brass tap in a moulded boss near the foot",
            "a clear sight strip let into a moulded recess up the wall",
            "a bottom connector kit with a flexible hose and two bulkhead fittings joining each pair",
        ],
        "materials": "UV-stabilised moulded polyethylene with a matte-satin skin that holds a strong colour, against the clear polycarbonate sight strip which transmits, and a brass tap that reads as a single warm metallic point.",
        "use_marks": [
            "an algal ring on the paving under each overflow spout only",
            "a lime bloom at the brass tap boss of the end butt",
            "a UV-chalked band on the south-facing side of the butt nearest the wall",
        ],
        "props": [
            "a watering can standing on the paving beside the end butt, outside the row",
            "a rain diverter on the house downpipe above and behind the first butt",
            "a compost bin and a bundle of canes against the fence beyond the butts",
            "a shed with its door ajar in the background",
        ],
        "colour_carriers": {
            "red": "a terracotta-red moulded butt",
            "orange": "an orange-moulded butt (unusual but available)",
            "yellow": "unsupported in domestic butt ranges",
            "green": "a green-moulded butt - the commonest colour, but it clashes with the garden",
            "cyan": "unsupported; use the sight-strip water dyed instead, and say so",
            "blue": "a blue-moulded butt (a rainwater-harvesting standard)",
            "magenta": "unsupported",
        },
        "fit_conditions": "Three identical butts joined at the bottom are a genuine communicating-vessel set with a household reason to exist, and they share a bore (T11) - state it. The tracked quantity is a level inside a narrow sight strip: check the strip's on-screen width clears the minimum blob size before choosing this setting (T32). Rainwater is colourless; if the family needs a coloured liquid, dye it and say why (a leak-trace dye is the honest story).",
        "answer_risks": ["T11", "T23", "T29", "T30", "T32"],
    },
    {
        "id": "CONTACT-53",
        "name": "Juice-bar dispenser row",
        "domain_tag": "juice_bar_dispenser_row",
        "mechanic_classes": ["liquid-level"],
        "activity": "A market juice bar opening up: the chilled dispensers have been filled from the morning's pressing and the levels are being evened out between the linked bowls before the first customers.",
        "camera": "from the side at eye level",
        "surface": "A row of polycarbonate chilled dispenser bowls on a stainless chilled serve-over - each bowl a clear faceted vessel with an internal auger, standing on a brushed stainless deck that streaks along its grain; the bowls are cold enough to carry a condensation veil on the outside that softens the whole vessel. Wear: a fine scratch haze on the bowl faces at handling height, and a sticky sugar ring on the deck under the tap of the busiest bowl.",
        "surround": "A covered market hall - neighbouring stalls with crates of produce along the aisle, the hall's iron roof trusses and rooflights above, a chalkboard with its face scrubbed blank on the stall's upright, and shoppers' movement blurred out in the far aisle.",
        "lighting": "Neutral 5200 K stall lighting on a bar above the dispensers with daylight from the market rooflights behind; the juice columns are backlit so each glows with its own colour, the condensation veil diffuses the specular so the polycarbonate does not flare, and no warm stall lighting is permitted, which would tint the juice.",
        "object_class": "Chilled juice dispensers, 12 L, 250 mm square x 600 mm tall, in a row of four - a faceted clear bowl with an auger, a lid and a front tap.",
        "construction_features": [
            "an internal spiral auger visible through the front face",
            "a moulded lid with a hinged filler flap",
            "a push-tap with a drip lip moulded into the bowl front",
            "a base module with a cooling grille and four levelling feet",
        ],
        "materials": "Clear polycarbonate over a pulpy juice: the vessel transmits so the column is a deep saturated body with a cloudy, slightly uneven surface line rather than a hard meniscus, and the condensation veil outside turns every specular into a soft glow.",
        "use_marks": [
            "a sugar ring dried on the deck under the tap of the busiest bowl only",
            "a scratch haze on the two faces that are wiped every day",
            "pulp settled as a band at the auger foot of the bowl filled first",
        ],
        "props": [
            "a crate of whole fruit standing on the deck beside the row, outside the dispensers",
            "a stack of clean cups upturned on a rack at the frame edge",
            "neighbouring market stalls with produce crates along the aisle behind",
            "the hall's iron roof trusses and rooflights overhead",
        ],
        "colour_carriers": {
            "red": "a beetroot or blood-orange juice",
            "orange": "a fresh orange or carrot juice",
            "yellow": "a pineapple or lemonade",
            "green": "a celery-and-apple green juice",
            "cyan": "a butterfly-pea infusion - the honest cyan drink, with a real reason to be that colour",
            "blue": "a butterfly-pea infusion at alkaline pH, or a blue spirulina blend",
            "magenta": "a hibiscus or acidified butterfly-pea juice",
        },
        "fit_conditions": "Four separate dispensers are NOT communicating vessels - if the family requires joined vessels, specify a linked manifold under the deck and say so in the brief, otherwise use this only for a comparative-level or buoyancy family. All four bowls must share the same square section for the mean-of-heights answer to hold (T11). Pulpy juice has no crisp meniscus: unsuitable where the level line is graded to a few pixels. Branded cups and chalkboards are text.",
        "answer_risks": ["T11", "T24", "T26", "T29", "T32"],
    },
    {
        "id": "CONTACT-54",
        "name": "Stationers' ink filling station",
        "domain_tag": "stationers_ink_filling_station",
        "mechanic_classes": ["liquid-level"],
        "activity": "A fountain-pen shop's refill service: a row of decanting cylinders joined at the base by a levelling rail is being topped from the stock bottles so each stands at the same working height for the day.",
        "camera": "from the side at eye level",
        "surface": "A dark slate shelf running behind the service position, honed so it is near-black with chalk ghosting and almost no specular; the joined glass cylinders stand in a machined brass rail along it, and against that dark ground every ink column reads as a pure block of transmitted colour. Wear: an etched matte ring under each cylinder where ink has been spilt and wiped, and a polished lip on the slate front edge where sleeves rest.",
        "surround": "A small stationers' shop - shallow drawers of nibs and a wall of unlabelled stock bottles behind the shelf, a glazed display case of pens at the side, a shop window throwing daylight from the left, and a stepped shelf of boxed paper above.",
        "lighting": "Neutral 5300 K shop lighting from above with a bright white bounce card behind the cylinders; backlighting is essential here - it is what makes a saturated ink column read as its true hue instead of a black slab - and the near-black slate guarantees no bounced colour contaminates anything.",
        "object_class": "Glass decanting cylinders, 30 mm bore x 200 mm tall, in a row of five joined at the foot by a brass levelling rail - shop apparatus, not lab glassware.",
        "construction_features": [
            "a ground glass foot seated in a machined brass collar",
            "a fire-polished rim with a small pouring lip",
            "a brass levelling rail with a union at every cylinder foot",
            "a hinged brass dust cover over each rim",
        ],
        "materials": "Borosilicate glass over saturated dye ink: the glass carries two hard vertical specular slivers, the ink behind transmits as a deep block of colour that goes almost opaque at depth, and the brass fittings read as warm metallic points. The near-black slate underneath means nothing else in frame is saturated at all.",
        "use_marks": [
            "a dried ink meniscus crust on the rim of the cylinder used most",
            "an etched matte ring on the slate under one cylinder only",
            "tarnish on the brass collar of the cylinder at the wet end of the rail",
        ],
        "props": [
            "a nib tray with its lid closed on the shelf beyond the last cylinder",
            "a rack of unlabelled stock bottles on the wall behind the row",
            "a glazed pen display case at the side, outside the shelf",
            "a blotting pad and a folded cloth at the frame edge, clear of the cylinders",
        ],
        "colour_carriers": {
            "red": "a scarlet fountain-pen ink",
            "orange": "an orange ink",
            "yellow": "a yellow ink",
            "green": "a bottle-green ink",
            "cyan": "a turquoise ink - fountain-pen inks are the one consumer product with a full, deeply saturated cyan range",
            "blue": "a royal-blue ink",
            "magenta": "a magenta ink",
        },
        "fit_conditions": "The single strongest full-gamut liquid-level setting in this library: fountain-pen ink genuinely exists in all seven hues at high saturation, and the black slate ground guarantees hue separation. All five cylinders share one 30 mm bore, satisfying T11 - state it, and note 30 mm is wide enough that capillary rise is negligible. Ink is opaque at depth: keep the columns shallow enough that the level line reads. Bottle labels are text.",
        "answer_risks": ["T11", "T24", "T26", "T29"],
    },
    {
        "id": "CONTACT-55",
        "name": "Milking parlour recorder jars",
        "domain_tag": "milking_parlour_recorder_jars",
        "mechanic_classes": ["liquid-level"],
        "activity": "A dairy parlour being washed down after milking: the glass recorder jars along the pit are joined to the wash line and filling with rinse to the same level before the circulation cycle starts.",
        "camera": "from the side at eye level",
        "surface": "A row of glass recorder jars hung on a stainless rail above the parlour pit wall - clear cylindrical jars in stainless cradles, each joined to the common wash manifold at the foot; the jars are wet inside so the liquid surface is soft, and the tiled pit wall behind them is a pale matte ceramic with dark grout. Wear: a milkstone haze on the inside of the jar at the working level, and a worn bright band on the stainless rail where jars are lifted off.",
        "surround": "A herringbone milking parlour - clusters hanging on their jetters along the rail, the pit with its stepped concrete floor and a hose curled on it, a feed hopper and its drop tubes above the stalls, and the collecting yard gate beyond the parlour end.",
        "lighting": "Neutral 5000 K parlour luminaires overhead with a white bounce from the tiled wall; back-and-side light makes each jar's rinse column read as a clear band with a hard surface line, the stainless cradles streak rather than flare, and the tiled wall keeps the ground unsaturated behind everything measured.",
        "object_class": "Glass milk recorder jars, 30 L, 250 mm bore x 700 mm tall, in a row of five - heavy moulded glass in stainless cradles, each on a common bottom manifold.",
        "construction_features": [
            "a stainless top dome clamped to the jar with a swing bolt",
            "a moulded reinforcing bead around the jar's mid-height",
            "a stainless cradle with a lifting handle on each jar",
            "a bottom outlet valve joined into the common wash manifold",
        ],
        "materials": "Thick moulded glass over water: the glass wall thickness shows as a green edge at the rim, the surface line inside reads hard, and the stainless top dome and cradle are bright and neutral. The wet interior film is what makes the vessel read as used rather than new.",
        "use_marks": [
            "a milkstone haze ring inside each jar at the usual working level and nowhere else",
            "a bright worn band on the cradle handle of the jar lifted most",
            "a perished rubber seal at the outlet of the end jar",
        ],
        "props": [
            "milking clusters hanging on their jetters along the rail behind the jars",
            "a hose curled on the pit floor below the row, outside the vessels",
            "a feed hopper with its drop tubes above the stalls beyond",
            "the collecting yard gate closed at the far end of the parlour",
        ],
        "colour_carriers": {
            "red": "a red-dyed teat-dip or a red-dyed CIP tracer in the jars",
            "orange": "an iodine teat-dip solution",
            "yellow": "a yellow-dyed detergent solution",
            "green": "a green-dyed peracetic rinse",
            "cyan": "a cyan-dyed alkaline detergent - dairy CIP chemicals are genuinely dyed for identification",
            "blue": "a blue-dyed sanitiser, the commonest real dairy chemical colour",
            "magenta": "a magenta-dyed acid descaler",
        },
        "fit_conditions": "Dairy CIP chemicals are dyed by convention, which gives every hue a real reason - that is the value of this setting. All jars share one bore (T11): state it. No animals may appear: a parlour with cows in it breaks the no-living-subject rule and the cows would move. The tiled wall's grout is a regular line field; keep it out of the task envelope. Jars are large; check the level line's on-screen thickness.",
        "answer_risks": ["T11", "T23", "T24", "T29", "T32"],
    },
    {
        "id": "CONTACT-56",
        "name": "Seed-potato brine grading tanks",
        "domain_tag": "seed_potato_brine_tanks",
        "mechanic_classes": ["liquid-level"],
        "activity": "A farm grading shed at the end of harvest: two open brine tanks of different salinity stand side by side and sample tubers are dropped into each to read their specific gravity by how high they float.",
        "camera": "from the side at eye level",
        "surface": "Two galvanised open tanks standing on a concrete yard apron, the steel spangled and dull with a rolled top edge; the brine inside is faintly cloudy so it reads as a soft translucent body, and the concrete under them is wet-darkened in two pools. Wear: a white salt crust along the rolled rim of the stronger tank only, and rust weeping from two rivets low on the weaker tank.",
        "surround": "A farm grading yard - a grading shed with its roller door open showing a sorting line inside, stacked ventilated potato boxes on a pallet, a tractor with a trailer parked beyond the tanks, and a hedge and open field behind the yard.",
        "lighting": "Flat overcast at about 6400 K from an open farm sky; the diffuse light stops the brine surfaces mirroring the sky as bright plates, so both waterlines read as clean dark edges at the same time, which is exactly what a two-tank comparison needs.",
        "object_class": "Two identical dyed test cubes, 80 mm on a side, dropped one into each tank - moulded solid blocks with a known density, plus the tanks themselves.",
        "construction_features": [
            "a moulded lifting eye set into the top face of each cube",
            "chamfered arrises on all twelve edges so the cube sits cleanly",
            "a drilled and plugged ballast pocket in one face that sets the density",
            "a moulded grid texture on the base face",
        ],
        "materials": "Moulded closed-cell polymer with a matte skin that holds a strong dye colour, wetted at the waterline so a bright band follows the surface exactly - that wet band IS the measurement, so its crispness is the material requirement.",
        "use_marks": [
            "a salt bloom crusted on the cube's above-water faces after drying",
            "a scuffed lifting eye where the retrieval hook has worn it",
            "a stained band at the long-term waterline on the cube used every season",
        ],
        "props": [
            "a hydrometer in its trial jar standing on a crate beside the tanks, outside both",
            "a sack of salt with its top folded over, on the apron behind the tanks",
            "stacked ventilated potato boxes on a pallet beyond the tanks",
            "a tractor and trailer parked at the far side of the yard",
        ],
        "colour_carriers": {
            "red": "unsupported for the CUBES if the family's answer mark is a red outline - keep red free",
            "orange": "an orange-dyed test cube",
            "yellow": "a yellow-dyed test cube, matching the abstract's yellow cubes directly",
            "green": "a green-dyed test cube",
            "cyan": "a turquoise-dyed test cube",
            "blue": "a blue-dyed test cube",
            "magenta": "a magenta-dyed test cube",
        },
        "fit_conditions": "Built for the buoyancy family: two tanks, two brine strengths, one identical object in each. T10 governs the numbers - specify the cube density between 0.4 and 0.8 of the WEAKER brine and make the two brines differ by at least 20%, then check the waterline difference is at least 8 px at output size. Both cubes must be the SAME object, not a cork here and a block there. If the answer is a red outline mark, nothing else in frame may be red (T28).",
        "answer_risks": ["T10", "T22", "T24", "T28", "T29", "T32"],
    },
    {
        "id": "CONTACT-57",
        "name": "Homebrew trial-jar stand",
        "domain_tag": "homebrew_trial_jar_stand",
        "mechanic_classes": ["liquid-level"],
        "activity": "A kitchen brew day: two trial jars of wort from different boils stand side by side on the sill and the same float is dropped into each to compare how high it rides.",
        "camera": "from the side at eye level",
        "surface": "A honed black granite kitchen sill, near-black with silver mica pinpoints and almost no specular, dusted with a chalky bloom where flour has settled; the two glass trial jars stand on it in a wire stand and the dark stone makes every transmitted colour in the jars read at full strength. Wear: a pale etched ring under one jar where an acidic wort was spilt, and a chipped arris at the sill's front edge by the hob.",
        "surround": "A domestic kitchen mid-brew - a stockpot on the hob with its lid tilted, a fermenter with an airlock standing on the floor beyond, a rack of clean bottles upturned on a drainer, a window over the sink with the blind half up, and open shelving of jars above.",
        "lighting": "Neutral 5400 K daylight through the kitchen window behind the jars with a white bounce from the opposite wall; the backlight is what turns each wort column into a glowing band of colour and gives both menisci a crisp bright line, while the black granite guarantees nothing is bounced back up.",
        "object_class": "Two identical borosilicate trial jars, 40 mm bore x 320 mm tall, in a wire stand, with a moulded float in each - homebrew kit, not laboratory glass.",
        "construction_features": [
            "a heavy moulded glass base foot, flared so the jar cannot tip",
            "a fire-polished rim with a small pouring lip",
            "a wire stand with sprung collars gripping both jars at mid-height",
            "a moulded float with a weighted bulb and a slim stem",
        ],
        "materials": "Borosilicate glass over cloudy wort: the glass adds two thin verticals of specular, the wort transmits as a warm saturated band that goes darker with depth, and the float's matte moulded stem reads as a crisp bright line against it.",
        "use_marks": [
            "a dried wort ring on the inside of one jar at last brew's fill line",
            "a hop-resin stain on the float's bulb only",
            "a chipped pour lip on the jar used most",
        ],
        "props": [
            "a stockpot with its lid tilted on the hob behind the sill",
            "a fermenter with an airlock standing on the floor beyond, out of frame's task area",
            "a rack of upturned clean bottles on the drainer at the frame edge",
            "open shelving of storage jars above and behind the sill",
        ],
        "colour_carriers": {
            "red": "unsupported for the FLOATS if the answer mark is a red outline - keep red free",
            "orange": "an amber-to-orange wort column",
            "yellow": "a pale wort column, or a yellow-moulded float",
            "green": "a green-moulded float",
            "cyan": "a turquoise-moulded float - homebrew plastics are dyed across the range",
            "blue": "a blue-moulded float",
            "magenta": "a magenta-moulded float",
        },
        "fit_conditions": "A genuine two-vessel density comparison with a domestic reason to exist. T10 governs: pick the float density between 0.4 and 0.8 of the lighter wort and make the two worts differ by at least 20% in gravity, then check the ride-height difference is at least 8 px at output size. Both jars must share one bore and both floats must be the same object. Cloudy wort blurs the waterline - specify a clear-run wort. No hands, no brewer.",
        "answer_risks": ["T10", "T11", "T24", "T28", "T29", "T32"],
    },
    {
        "id": "CONTACT-58",
        "name": "Aquarium-shop conditioning tanks",
        "domain_tag": "aquarium_shop_conditioning_tanks",
        "mechanic_classes": ["liquid-level"],
        "activity": "An aquatics shop preparing stock tanks: two glass tanks, one fresh and one made up to marine salinity, are being checked with identical float blocks before the shop opens.",
        "camera": "from the side at eye level",
        "surface": "Two bare glass conditioning tanks standing side by side on a painted steel rack, each filled to within 50 mm of the rim; the glass carries a hard bright vertical at each silicone-sealed corner, the water is optically clear with a faint surface ripple from a return, and the rack's paint is a flat matte grey. Wear: a calcium tide line at the old fill height inside the fresh tank, and a scratched patch on the front glass where a magnet cleaner has run.",
        "surround": "An aquatics shop's back room - a bank of empty display tanks on racking behind, a sump and its return pump under the rack, coiled airline on a hook, a dosing shelf of unlabelled bottles, and a strip-curtained doorway to the shop floor.",
        "lighting": "Neutral 5300 K overhead tank lighting on a bar above both tanks, plus a white panel behind them; the even backlight means both waterlines and both float depths read at exactly the same brightness, which is the whole requirement of a two-tank comparison, and there is no blue actinic lighting anywhere in frame.",
        "object_class": "Two identical moulded float blocks, 70 mm cubes, one in each tank - test blocks with a set density, dropped to compare how deep they sit.",
        "construction_features": [
            "a moulded suspension eye on the top face of each block",
            "chamfered arrises so the block floats square rather than cocked",
            "a sealed ballast cavity with a moulded plug in one face",
            "a fine moulded texture on the base face that shows the wetted line clearly",
        ],
        "materials": "Closed-cell moulded polymer with a matte skin that holds dye colour and does not wick; the wetted portion darkens slightly and carries a bright surface-tension line exactly at the waterline - the contrast between wet and dry on the same block is the measurement.",
        "use_marks": [
            "a darkened wetted band on the block that has floated longest",
            "a scuffed suspension eye from the retrieval hook",
            "salt creep crusted on the top face of the marine-tank block only",
        ],
        "props": [
            "a refractometer in its case standing on the dosing shelf beside the rack, outside both tanks",
            "a bank of empty display tanks on racking behind the pair",
            "coiled airline hung on a hook at the frame edge",
            "a sump and return pump under the rack, below the tanks",
        ],
        "colour_carriers": {
            "red": "unsupported for the BLOCKS where the answer mark is a red outline - keep red free",
            "orange": "an orange-dyed float block",
            "yellow": "a yellow-dyed float block, matching the abstract's yellow cubes",
            "green": "a green-dyed float block",
            "cyan": "a turquoise-dyed float block",
            "blue": "a blue-dyed float block",
            "magenta": "a magenta-dyed float block",
        },
        "fit_conditions": "Freshwater at 1.000 and marine at 1.026 differ by only 2.6% - far under T10's 20% requirement, so a real fresh-vs-marine pair CANNOT carry this task. Use a brine or glycerol second tank instead and say so in the brief, then check the waterline difference is at least 8 px. No fish and no livestock of any kind: living subjects move and are banned. Clear water mirrors the tank lights; keep the surface ripple soft so the waterline stays single.",
        "answer_risks": ["T10", "T22", "T24", "T28", "T29", "T32"],
    },
    {
        "id": "CONTACT-59",
        "name": "Sugar-shack evaporator gauges",
        "domain_tag": "sugar_shack_evaporator_gauges",
        "mechanic_classes": ["liquid-level"],
        "activity": "A maple sugar shack during the run: the sap levels in the joined evaporator pans are being read off the external sight gauges before the float box is adjusted for the next draw.",
        "camera": "from the side at eye level",
        "surface": "A line of external sight gauges on the side of a tinned-steel evaporator - vertical glass tubes in cast bronze end blocks, mounted on a riveted pan wall whose tinning has gone a mottled straw under decades of heat; the pan wall is matte and softly mottled, and each gauge tube reads as a narrow bright column against it. Wear: a scorched dark bloom on the pan wall directly above the firebox only, and sugar sand crusted at the base of each gauge.",
        "surround": "A maple sugar shack - the arch and firebox with its door shut below the pans, a raised cupola with its vents open letting steam out overhead, stacked cordwood along the back wall, a sap storage tank on a stand outside a window, and snowy woodland visible through the open door.",
        "lighting": "Cool daylight at about 6200 K flooding in through the open shack door and the cupola vents, with the steam softening it into a broad diffusion; the sap columns are backlit so they glow amber, the bronze fittings take a single warm point, and the shack's own firelight is deliberately kept out of frame so it cannot tint the measurement.",
        "object_class": "External sight gauges, 16 mm bore x 300 mm, in cast bronze blocks - joined to the pan sections and to each other, so the columns move together.",
        "construction_features": [
            "cast bronze end blocks with union nuts clamping each tube",
            "a bronze isolation cock at the foot of every gauge",
            "a protective guard bar in front of each tube",
            "riveted seams in the tinned pan wall running behind the gauge line",
        ],
        "materials": "Borosilicate glass over hot sap: the sap transmits as a warm amber column that darkens as it concentrates, the glass carries two hard verticals, and the cast bronze is a soft warm metal against mottled straw tinning - the tinning's heat mottling is the detail that says this pan has boiled for thirty seasons.",
        "use_marks": [
            "sugar sand crusted at the foot of the gauge on the finishing pan only",
            "a scorched dark bloom on the pan wall directly over the firebox",
            "a polished bright band on the isolation cock handles",
        ],
        "props": [
            "a hydrometer cup hanging on a nail beside the gauge line, off the pan",
            "stacked cordwood along the back wall behind the arch",
            "a sap storage tank on a stand outside the shack window",
            "a draw-off valve and a filter press standing beyond the last pan",
        ],
        "colour_carriers": {
            "red": "unsupported in a sap line; use a dyed cleaning solution and say so",
            "orange": "a concentrated sap column, genuinely deep amber-orange",
            "yellow": "an early-run sap column, pale gold",
            "green": "unsupported",
            "cyan": "unsupported in this setting - the liquid is sap and sap is not cyan",
            "blue": "unsupported",
            "magenta": "unsupported",
        },
        "fit_conditions": "The narrowest gamut in this library: sap is amber, full stop, so a family tracking three or more distinct hues cannot use this setting. The gauge bore is 16 mm - at the edge of where capillarity starts to matter (T11 wants 8 mm or more, so it just clears), but state that all gauges share one bore. Steam is a moving background (T23): specify a lull between boils with the cupola drawing clear. Tubes are narrow; check the column's on-screen width.",
        "answer_risks": ["T11", "T15", "T23", "T29", "T30", "T32"],
    },
    {
        "id": "CONTACT-60",
        "name": "Pressroom ink fountain reservoirs",
        "domain_tag": "pressroom_ink_fountain_reservoirs",
        "mechanic_classes": ["liquid-level"],
        "activity": "A litho pressroom making ready: the circulating ink reservoirs at each unit are joined to their fountains and are settling to a common working level before the first sheets run.",
        "camera": "from the side at eye level",
        "surface": "A row of clear reservoir bottles standing in a machined steel cradle along the press frame, each joined to its fountain by a bottom feed line; the press frame is a flat machine grey enamel that gives no highlight, so each ink column is the only saturated thing in its part of the frame. Wear: dried ink skins crusted at the neck of each bottle, and a polished bright arc on the frame where the ink knife sweeps.",
        "surround": "A sheetfed litho pressroom - the press units receding with their cylinders and grippers visible, a pile of paper on a pallet truck beyond, a plate rack against the wall, a console with its screens off, and roof lights high above the shop.",
        "lighting": "Neutral 5000 K pressroom lighting - deliberately specified as colour-matching D50-adjacent white, which is what a real pressroom uses so ink colour can be judged - with a white bounce behind the reservoir row; the ink columns read at exactly their true hue, which here is not decoration but the reason the room is lit that way at all.",
        "object_class": "Clear ink circulation reservoirs, 80 mm bore x 300 mm tall, in a row of four - moulded bottles in steel cradles, joined to their fountains at the foot.",
        "construction_features": [
            "a moulded neck with a vented screw cap on each reservoir",
            "a bottom bulkhead fitting into the feed line, with a union at each bottle",
            "a machined steel cradle with a sprung retaining clip",
            "moulded handling ribs down two sides of each bottle",
        ],
        "materials": "Clear moulded polymer over process ink: ink is opaque and dense, so the column reads as a hard block of pure colour with a sharp top surface rather than a transmitted glow, and the bottle wall carries two thin verticals of specular. This is the one liquid in the library that is opaque, and that makes the level line the crispest of all.",
        "use_marks": [
            "a dried ink skin crusted at the neck of the cyan reservoir only",
            "a polished bright arc on the frame where the ink knife sweeps",
            "a smeared handling rib on the bottle changed most often",
        ],
        "props": [
            "an ink knife and a spatula resting in a holder on the frame beyond the last reservoir",
            "a plate rack standing against the wall behind the units",
            "a pallet truck with a pile of paper on it beyond the press",
            "a console with its screens off at the far end of the press line",
        ],
        "colour_carriers": {
            "red": "a rubine or warm red process ink",
            "orange": "an orange spot-colour ink",
            "yellow": "process yellow - a true primary with an industrial reason to exist",
            "green": "a green spot-colour ink",
            "cyan": "process cyan - the most defensible cyan in the entire vocabulary, because the whole industry is built on it",
            "blue": "a reflex blue spot ink",
            "magenta": "process magenta - equally defensible, and the only industrial magenta primary",
        },
        "fit_conditions": "The only setting in this library where cyan AND magenta are industry primaries rather than special orders, which makes it the first choice for any liquid family whose abstract carries those hues. All reservoirs share one bore (T11) - state it. Ink is opaque: a family that needs to see a body settle INSIDE the liquid cannot use this setting, only a level family can. Press consoles and plate edges carry text; keep them out of frame.",
        "answer_risks": ["T11", "T24", "T26", "T29", "T32"],
    },
]

SETTINGS = PART1 + PART2 + PART3

MY_CLASSES = {
    "toppling-cascade",
    "projectile-bounce",
    "elastic-collision",
    "rolling-and-stopping",
    "gravity-fall",
    "liquid-level",
}
CAMERAS = {
    "from directly above",
    "from the side at eye level",
    "from a low three-quarter angle",
}
HUES = ["red", "orange", "yellow", "green", "cyan", "blue", "magenta"]
FIELDS = [
    "id",
    "name",
    "domain_tag",
    "mechanic_classes",
    "activity",
    "camera",
    "surface",
    "surround",
    "lighting",
    "object_class",
    "construction_features",
    "materials",
    "use_marks",
    "props",
    "colour_carriers",
    "fit_conditions",
    "answer_risks",
]

BANNED = [
    "drafting",
    "desk lamp",
    "coffee mug",
    "blueprint",
    "metal ruler",
    "yellow pencil",
    "potted plant",
    "cutting mat",
    "craft table",
    "crafting table",
    "craft room",
    "art studio",
    "studio desk",
    "whiteboard",
    "dry-erase board",
    "inspection tray",
    "sorting tray",
    "parts tray",
    "proofing panel",
    "lightbox",
    "light table",
    "tool cabinet",
    "ventilation cabinet",
    "sample rack",
    "showroom",
    "projected",
    "AR overlay",
    "glowing projection",
    "status lighting",
    "printed decal",
]
CAPPED_ONE = [
    "workbench",
    "workshop",
    "laboratory bench",
    "inspection station",
    "packing counter",
    "calibration panel",
    "demonstration plinth",
    "assembly board",
    "test rig",
    "control console",
    "sample lineup",
]
SURFACE_NOUNS = ["table", "desk", "board", "bench", "counter", "tray", "panel", "mat"]

errors = []
warnings = []

# --- structural validation -------------------------------------------------
ids = [s["id"] for s in SETTINGS]
tags = [s["domain_tag"] for s in SETTINGS]
if len(SETTINGS) != 60:
    errors.append(f"expected 60 settings, got {len(SETTINGS)}")
if len(set(ids)) != len(ids):
    errors.append(f"duplicate ids: {[k for k, v in Counter(ids).items() if v > 1]}")
if len(set(tags)) != len(tags):
    errors.append(f"duplicate domain_tags: {[k for k, v in Counter(tags).items() if v > 1]}")

for i, s in enumerate(SETTINGS, 1):
    want = f"CONTACT-{i:02d}"
    if s["id"] != want:
        errors.append(f"{s['id']}: expected id {want} at position {i}")
    for f in FIELDS:
        if f not in s:
            errors.append(f"{s['id']}: missing field {f}")
    bad = set(s["mechanic_classes"]) - MY_CLASSES
    if bad:
        errors.append(f"{s['id']}: classes outside my group: {sorted(bad)}")
    if not s["mechanic_classes"]:
        errors.append(f"{s['id']}: no mechanic_classes")
    if s["camera"] not in CAMERAS:
        errors.append(f"{s['id']}: bad camera {s['camera']!r}")
    if len(s["construction_features"]) < 4:
        errors.append(f"{s['id']}: only {len(s['construction_features'])} construction features")
    if not 2 <= len(s["use_marks"]) <= 3:
        errors.append(f"{s['id']}: {len(s['use_marks'])} use marks (want 2-3)")
    if not 3 <= len(s["props"]) <= 6:
        errors.append(f"{s['id']}: {len(s['props'])} props (want 3-6)")
    missing_hues = [h for h in HUES if h not in s["colour_carriers"]]
    if missing_hues:
        errors.append(f"{s['id']}: colour_carriers missing {missing_hues}")
    if not re.fullmatch(r"[a-z0-9_]+", s["domain_tag"]):
        errors.append(f"{s['id']}: domain_tag not snake_case: {s['domain_tag']}")
    if not s["answer_risks"]:
        errors.append(f"{s['id']}: no answer_risks")


# --- banned / capped vocabulary -------------------------------------------
def blob(s):
    parts = []
    for f in FIELDS:
        v = s.get(f)
        if isinstance(v, str):
            parts.append(v)
        elif isinstance(v, list):
            parts.extend(str(x) for x in v)
        elif isinstance(v, dict):
            parts.extend(str(x) for x in v.values())
    return " ".join(parts).lower()


blobs = {s["id"]: blob(s) for s in SETTINGS}
for term in BANNED:
    hit = [i for i, b in blobs.items() if term in b]
    if hit:
        errors.append(f"BANNED term {term!r} appears in {hit}")
for term in CAPPED_ONE:
    hit = [i for i, b in blobs.items() if term in b]
    if len(hit) > 1:
        errors.append(f"CAP-1 term {term!r} used {len(hit)}x: {hit}")
    elif hit:
        warnings.append(f"CAP-1 term {term!r} used once ({hit[0]}) - counts against the global cap")

# primary-surface head nouns. The cap is on the HEAD noun of the working surface,
# so read only the first clause of `surface`; an incidental later mention (skirting
# boards behind a rink, scaffold boards under a mast) is not a surface choice, and
# those are reported separately as a note.
surface_noun_use = {}
incidental = {}
for n in SURFACE_NOUNS:
    hit = [
        s["id"]
        for s in SETTINGS
        if re.search(rf"\b{n}s?\b", re.split(r"[,;]", s["surface"])[0].lower())
    ]
    surface_noun_use[n] = hit
    if len(hit) > 2:
        errors.append(f"surface head-noun {n!r} used in {len(hit)} surfaces: {hit}")
    later = [
        s["id"]
        for s in SETTINGS
        if s["id"] not in hit and re.search(rf"\b{n}s?\b", s["surface"].lower())
    ]
    if later:
        incidental[n] = later

# material cap: <=6 uses of any single material word out of 60
MATERIALS = ["wood", "wooden", "steel", "glass", "plastic", "concrete", "rubber", "stone"]
mat_counts = {}
for m in MATERIALS:
    mat_counts[m] = sum(1 for s in SETTINGS if m in s["materials"].lower())

# --- quota accounting ------------------------------------------------------
OUTDOOR = {
    "CONTACT-02",
    "CONTACT-08",
    "CONTACT-09",
    "CONTACT-13",
    "CONTACT-17",
    "CONTACT-22",
    "CONTACT-23",
    "CONTACT-24",
    "CONTACT-28",
    "CONTACT-29",
    "CONTACT-32",
    "CONTACT-34",
    "CONTACT-39",
    "CONTACT-41",
    "CONTACT-45",
    "CONTACT-47",
    "CONTACT-49",
    "CONTACT-51",
    "CONTACT-52",
    "CONTACT-56",
    "CONTACT-59",
}
FOOD_DOMESTIC = {
    "CONTACT-03",
    "CONTACT-04",
    "CONTACT-07",
    "CONTACT-10",
    "CONTACT-30",
    "CONTACT-31",
    "CONTACT-34",
    "CONTACT-36",
    "CONTACT-40",
    "CONTACT-44",
    "CONTACT-48",
    "CONTACT-50",
    "CONTACT-52",
    "CONTACT-53",
    "CONTACT-55",
    "CONTACT-57",
    "CONTACT-59",
}
SPORT_PLAY = {
    "CONTACT-01",
    "CONTACT-02",
    "CONTACT-13",
    "CONTACT-14",
    "CONTACT-15",
    "CONTACT-16",
    "CONTACT-17",
    "CONTACT-19",
    "CONTACT-20",
    "CONTACT-21",
    "CONTACT-22",
    "CONTACT-23",
    "CONTACT-24",
    "CONTACT-25",
    "CONTACT-28",
    "CONTACT-29",
    "CONTACT-30",
    "CONTACT-32",
    "CONTACT-33",
    "CONTACT-36",
    "CONTACT-38",
    "CONTACT-41",
    "CONTACT-46",
}
TRANSPORT = {
    "CONTACT-08",
    "CONTACT-27",
    "CONTACT-36",
    "CONTACT-37",
    "CONTACT-47",
    "CONTACT-49",
}
INDUSTRIAL_RETAIL = {
    "CONTACT-05",
    "CONTACT-06",
    "CONTACT-07",
    "CONTACT-11",
    "CONTACT-18",
    "CONTACT-26",
    "CONTACT-31",
    "CONTACT-35",
    "CONTACT-37",
    "CONTACT-40",
    "CONTACT-45",
    "CONTACT-50",
    "CONTACT-53",
    "CONTACT-54",
    "CONTACT-58",
    "CONTACT-60",
}

class_counts = Counter()
for s in SETTINGS:
    for c in s["mechanic_classes"]:
        class_counts[c] += 1
camera_counts = Counter(s["camera"] for s in SETTINGS)
risk_counts = Counter(r for s in SETTINGS for r in s["answer_risks"])

hue_support = {
    h: sum(1 for s in SETTINGS if not s["colour_carriers"][h].lower().startswith("unsupported"))
    for h in HUES
}

report = {
    "n": len(SETTINGS),
    "classes": dict(class_counts),
    "cameras": dict(camera_counts),
    "outdoor": len(OUTDOOR),
    "food_domestic": len(FOOD_DOMESTIC),
    "sport_play": len(SPORT_PLAY),
    "transport": len(TRANSPORT),
    "industrial_retail": len(INDUSTRIAL_RETAIL),
    "surface_head_nouns": {k: len(v) for k, v in surface_noun_use.items()},
    "incidental_surface_noun_mentions": {k: len(v) for k, v in incidental.items()},
    "material_word_counts": mat_counts,
    "hue_support": hue_support,
    "top_risks": risk_counts.most_common(12),
}

if errors:
    print("VALIDATION ERRORS")
    for e in errors:
        print("  -", e)
    sys.exit(1)

for w in warnings:
    print("note:", w)

# --- emit ------------------------------------------------------------------
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "settings-contact.json").write_text(json.dumps(SETTINGS, indent=2, ensure_ascii=True) + "\n")

CLASS_ORDER = [
    ("toppling-cascade", "Toppling cascade"),
    ("projectile-bounce", "Projectile bounce"),
    ("elastic-collision", "Elastic collision"),
    ("rolling-and-stopping", "Rolling and stopping"),
    ("gravity-fall", "Gravity fall"),
    ("liquid-level", "Liquid level"),
]

lines = []
w = lines.append
w("# Setting library - Contact & propagation")
w("")
w("*60 natural staging concepts for the `toppling-cascade`, `projectile-bounce`,")
w("`elastic-collision`, `rolling-and-stopping`, `gravity-fall` and `liquid-level`")
w("mechanic classes. Machine-readable twin: [`settings-contact.json`](settings-contact.json)")
w("- both are generated from one source, so they cannot drift.*")
w("")
w("Written against [`gates-rulebook.md`](gates-rulebook.md),")
w("[`design-character-standard.md`](design-character-standard.md),")
w("[`real-object-vocabulary.md`](real-object-vocabulary.md),")
w("[`answer-preservation-traps.md`](answer-preservation-traps.md),")
w("[`prior-campaign-diagnosis.md`](prior-campaign-diagnosis.md) and")
w("[`family-mechanics-map.md`](family-mechanics-map.md).")
w("")
w("**Nothing here is measured.** A setting is a staging concept, not evidence that a")
w("clip renders, passes a gate or preserves an answer. Every entry's `fit_conditions`")
w("and `answer_risks` are the parts a planner must actually check against the sample.")
w("")
w("## What this library covers")
w("")
w("The real bench families in these six classes are **O-23** and **O-24**")
w("(toppling-cascade), **O-15**, **O-32** and **O-62** (physical-trajectory, split here")
w("into projectile-bounce / elastic-collision / rolling-and-stopping / gravity-fall),")
w("and **O-75** and **G-273** (liquid-level). Six of the seven are In-Domain; only")
w("**O-62** and **G-273** are OOD, so this group buys domain variety and physical")
w("answer types rather than movement on the OOD endpoint. Say so when reporting it.")
w("")
w("## Index")
w("")
w("| id | name | classes | camera | in/out |")
w("|---|---|---|---|---|")
for s in SETTINGS:
    io = "outdoor" if s["id"] in OUTDOOR else "indoor"
    w(f"| `{s['id']}` | {s['name']} | {', '.join(s['mechanic_classes'])} | {s['camera']} | {io} |")
w("")
w("## Coverage against the prior campaign's zero-scoring axes")
w("")
w("The banned/overused list in `prior-campaign-diagnosis.md` sets floors over all 300")
w("v3 stagings; this file is 60 of them, so a proportional share is one fifth of each")
w("floor. Counted here, not claimed:")
w("")
w("| axis | prior campaign | floor over 300 | this file (of 60) |")
w("|---|---|---|---|")
w(f"| outdoor / natural-light scenes | 0 / 201 | >= 40 | **{len(OUTDOOR)}** |")
w(f"| kitchen / food / domestic | 4 / 201 | >= 30 | **{len(FOOD_DOMESTIC)}** |")
w(f"| sports / game / play | 1 / 201 | >= 20 | **{len(SPORT_PLAY)}** |")
w(f"| street / vehicle / transport | 0 / 201 | >= 20 | **{len(TRANSPORT)}** |")
w(f"| retail / warehouse / industrial | 1 / 201 | >= 20 | **{len(INDUSTRIAL_RETAIL)}** |")
w("| object described with a named subtype | 1 / 201 | 300 / 300 | **60 / 60** |")
w("| object with construction features named | 3 / 201 | 300 / 300 | **60 / 60** (>= 4 each) |")
w("| object with use marks named | 3 / 253 | 300 / 300 | **60 / 60** (2-3 sited each) |")
w("| lighting direction named | 1 / 201 | 300 / 300 | **60 / 60** |")
w("")
w("Primary-surface head nouns (the rule that would have blocked 159 of the prior 201")
w("scenes - no more than two of the 300 stagings may share one):")
w("")
w("| noun | settings whose `surface` names it |")
w("|---|---|")
for n in SURFACE_NOUNS:
    hit = surface_noun_use[n]
    w(f"| `{n}` | {len(hit)}{(' - ' + ', '.join(hit)) if hit else ''} |")
w("")
w("Incidental later mentions of a capped noun inside a `surface` description - skirting")
w("boards behind a rink, scaffold boards under a mast, floor boards under a court seal -")
w("are not surface choices and are listed here for completeness, not counted against the")
w(f"cap: {', '.join(f'`{k}` x{len(v)}' for k, v in sorted(incidental.items())) or 'none'}.")
w("")
w("### Materials, counted")
w("")
w("The diagnosis caps any single material word at 30 of 300 stagings - one fifth of that")
w("is 6 of 60 - and requires a finish rather than a bare noun. Occurrences in the")
w("`materials` field:")
w("")
w("| material word | settings |")
w("|---|---|")
for _m in MATERIALS:
    w(f"| `{_m}` | {mat_counts[_m]} |")
w("")
w("`wood` appears in 2 and `wooden` in 0, against 68 of 201 in the prior campaign - the")
w("defect that caused the cap is gone. **`glass` at 11 is over a proportional share and")
w("is declared rather than hidden:** 6 of those 11 are `liquid-level` settings, whose own")
w('staging signature in `family-mechanics-map.md` is *"transparent vessels seen side-on,')
w('a coloured liquid with a crisp meniscus"* - a transparent vessel is the mechanic, not')
w("a default. The remaining `liquid-level` entries deliberately avoid glass (dressed")
w("stone at `CONTACT-49`, translucent polypropylene at `51`, moulded polyethylene at")
w("`52`, polycarbonate at `53`, galvanised steel at `56`, moulded polymer at `60`), and")
w("every glass entry names a specific glass with a specific finish - borosilicate,")
w('soda-lime, flint, moulded, acrylic - never "glass" alone.')
w("")
w("Hue carriage, counted over the 60 settings (how many can carry a saturated tracked")
w("element of each hue with a natural, reasoned carrier):")
w("")
w("| hue | settings that can carry it |")
w("|---|---|")
for h in HUES:
    w(f"| {h} | {hue_support[h]} / 60 |")
w("")
w("Cyan and magenta are the binding constraint, exactly as the vocabulary predicted:")
w("they come from dyed manufactured goods (anodising, moulded polymer, acrylic, glaze,")
w("wax dye, food dye) and from three liquids with an industrial reason to be that")
w("colour - **process cyan and magenta ink** (`CONTACT-60`), **copper sulfate**")
w("(`CONTACT-12`) and **fountain-pen turquoise** (`CONTACT-54`). No grown, quarried or")
w("trade-standard subtype in this file carries cyan, and the entries say so rather than")
w("inventing a cyan apple.")
w("")
w("## Relationship to the S01-S30 library")
w("")
w("`blender-natural-2500-reference-guide.md` supplies a 30-setting library, of which ten")
w("touch these six classes. **Five are carried forward, each re-specified rather than")
w("restated; five are refused, with the reason.** The other 55 settings here are new.")
w("")
w("| S entry | disposition |")
w("|---|---|")
w(
    "| S01 bearing inspection station | **refused.** Its hero object is a steel ball, which has no saturation and is UNMEASURABLE under the gate (T30). The near-frictionless idea survives as `CONTACT-18` (air casters) and `CONTACT-20` (an air table with anodised pucks). |"
)
w(
    "| S02 neighborhood billiards room | **carried as `CONTACT-21`**, shifted from pool to snooker because the snooker ball is the only sphere in the vocabulary with nothing printed on it, and re-specified with the cloth colour chosen against the tracked hues and an explicit T7 warning that worsted cloth cannot serve an N-bounce family. |"
)
w(
    "| S03 orchard packing line | **carried as `CONTACT-31`**, with the fruit given a stalk socket, a calyx, lenticel speckle and a named asymmetry - and with the finding that grown goods have no cyan written into `colour_carriers` as a refusal rather than a gap. |"
)
w(
    "| S04 indoor putting corner | **refused as too close to `CONTACT-32`** (seaside crazy golf), which supplies a harder rebound surface and an outdoor setting the prior campaign scored zero on. |"
)
w(
    "| S05 coin mechanism service bench | **refused.** A coin is unsaturated and the setting is another indoor service bench, the exact archetype the diagnosis banned. |"
)
w(
    "| S06 bookshop display preparation | **carried as `CONTACT-05`**, moved from a display counter to a window ledge so the surround is a street rather than a third indoor counter, with cloth, board, page block and head-band specified as four separate materials. |"
)
w(
    "| S07 ceramic tile workshop | **refused as a workshop** (the diagnosis caps that noun at one use across all 300). The glazed-stoneware material survives outdoors as `CONTACT-09`. |"
)
w(
    "| S08 soapmaker's packing bench | **carried as `CONTACT-04`**, moved off the bench onto a slatted curing shelf in a loft, with the wire-cut face, planed bevel and soda bloom as the construction story. |"
)
w(
    "| S09 confectioner's pastry counter | **carried as `CONTACT-03`**, narrowed to one subtype (Pavoni-proportioned praline batons on a marble tempering slab) because the guide's own rule says five confectionery flavours are not five themes. |"
)
w(
    "| S10 renovation materials staging | **refused as a near-duplicate** of `CONTACT-09` and `CONTACT-11` on activity, and because bare timber offcuts are unsaturated. |"
)
w(
    "| S29 dye laboratory wet bench | **refused as a bench.** Its communicating-vessel idea is delivered five different ways instead: `CONTACT-50` brewery, `CONTACT-51` polytunnel, `CONTACT-54` stationers, `CONTACT-55` dairy parlour, `CONTACT-60` pressroom. |"
)
w("")
w("## The settings")
w("")
for key, title in CLASS_ORDER:
    members = [s for s in SETTINGS if s["mechanic_classes"][0] == key]
    if not members:
        continue
    w(f"### {title}")
    w("")
    for s in members:
        w(f"#### {s['id']} - {s['name']}")
        w("")
        w(f"- **domain_tag:** `{s['domain_tag']}`")
        w(f"- **mechanic classes:** {', '.join(s['mechanic_classes'])}")
        w(f"- **activity:** {s['activity']}")
        w(f"- **camera:** {s['camera']}")
        w(f"- **surface:** {s['surface']}")
        w(f"- **surround:** {s['surround']}")
        w(f"- **lighting:** {s['lighting']}")
        w(f"- **object class:** {s['object_class']}")
        w("- **construction features:**")
        for f in s["construction_features"]:
            w(f"  - {f}")
        w(f"- **materials:** {s['materials']}")
        w("- **use marks:**")
        for u in s["use_marks"]:
            w(f"  - {u}")
        w("- **context props** (all outside the task envelope):")
        for p in s["props"]:
            w(f"  - {p}")
        w("- **colour carriers:**")
        for h in HUES:
            w(f"  - *{h}:* {s['colour_carriers'][h]}")
        w(f"- **fit conditions:** {s['fit_conditions']}")
        w(f"- **answer risks:** {', '.join(s['answer_risks'])}")
        w("")
w("## How to use one")
w("")
w("A setting is the raw material for a variant spec, not a spec. Mapping onto the")
w("contract fields in `gates-rulebook.md` S1.1 - only three strings ever reach an image")
w("model and only two reach the video model:")
w("")
w("| setting field | where it goes |")
w("|---|---|")
w(
    "| `object_class` + `construction_features` + `materials` + `use_marks` | each element's `real` - the ONLY per-object detail channel |"
)
w(
    "| `activity` + `surround` + `props` + `lighting` | `scene` (which is also the only description Omni and the realism judge ever see) |"
)
w(
    "| `surface` | `ground`, opposite a `ground_abstract` that names what the abstract frame actually shows |"
)
w("| `camera` | `camera` |")
w(
    "| `colour_carriers` | which element hues the setting can bind, checked against all five samples' track hues |"
)
w(
    "| `fit_conditions` + `answer_risks` | the reviewer's checklist, and `risks` / `answer_preserved_by` in the spec |"
)
w("")
w("Three rules that outrank anything in an entry:")
w("")
w("1. **Every tracked element must keep a saturated, distinct hue** - the gates key on")
w("   colour, so a neutral material is scenery and never a mover.")
w("2. **No text, digits, hands, people, faces or animals anywhere.** Several entries")
w("   name an object that normally carries lettering (tins, bottles, books, luggage,")
w("   wagons); each says to specify the unlettered version rather than dropping the prop.")
w("3. **Props are motionless and outside the task envelope.** The prop lists above are")
w("   written that way, but a prop's safety is per sample: re-check it against the")
w("   abstract's own motion tube before shipping.")
w("")
w("## Sibling separation")
w("")
w("The design standard's test is whether a reader can name the activities from five")
w("unlabelled first frames. Within each class the entries were separated on four axes")
w("simultaneously - active object class, working surface, room or outdoor surround, and")
w("activity. The three closest pairs in this file, named so a planner does not use them")
w("as siblings for the same family:")
w("")
w("- `CONTACT-22` shell-court bocce / `CONTACT-23` croquet lawn / `CONTACT-24` marbles")
w("  ring are all ball-strikes-ball on level ground. They differ in object (107 mm")
w("  incised resin / 92 mm milled painted composite / 25 mm glass shooter), surface")
w("  (crushed shell / mown turf / packed clay) and surround (club terrace / walled")
w("  garden / school playground) - but do not use more than two of them for one family.")
w("- `CONTACT-33` derby ramp / `CONTACT-36` nursery train loop are both a toy vehicle on")
w("  a fixed track; the first is gravity-driven on a varnished ramp in a hall, the second")
w("  is magnet-coupled beech on a cork playroom floor.")
w("- `CONTACT-56` / `CONTACT-57` / `CONTACT-58` are all two-vessel density comparisons.")
w("  Farm yard versus domestic kitchen versus shop back room, and only `CONTACT-56` and")
w("  `CONTACT-57` clear the T10 density-separation arithmetic without a substitution.")
w("")
w("## The four settings that carry a known hard limit")
w("")
w("- **`CONTACT-25` community curling sheet** - the granite is grey and UNMEASURABLE;")
w("  only the handle carries hue, and match play has just two handle colours.")
w("- **`CONTACT-31` orchard grading roller chutes** - grown goods have no cyan and no")
w("  blue at fruit scale. A family tracking cyan cannot be staged in natural produce at")
w("  all; this is the clearest case in the library of a domain that must be refused.")
w("- **`CONTACT-45` piling-rig drop hammer** - an Earth-gravity scene by construction")
w("  (scale cues everywhere), so it is only legal where the sample's stated g is 9.8.")
w("  O-62's 6.8 and 8.3 samples need `CONTACT-41`, `42`, `43`, `44` or `48` instead.")
w("- **`CONTACT-58` aquarium-shop conditioning tanks** - fresh water and marine water")
w("  differ by 2.6%, far under T10's 20% bar, so the honest pairing needs a brine or")
w("  glycerol second tank and the brief must say so.")
w("")

(OUT / "settings-contact.md").write_text("\n".join(lines) + "\n")

print(json.dumps(report, indent=2))
print("wrote", OUT / "settings-contact.json", "and", OUT / "settings-contact.md")
