"""Build docs/real-omni-v3/research/real-object-vocabulary.{md,json} from one source.

The Markdown and the JSON are rendered from the same in-file data, so they cannot drift.
Edit the data below, then re-run:

    python3 scripts/themes/build_real_object_vocabulary.py

Companion documents: docs/natural-domain-variants-contract.md (element contract, hue rule)
and docs/real-omni-v3/research/vipe-prompt-standard.md (brief clause order).
"""

import json
import os
from collections import Counter

SOURCES = {
    "wpa_balls": (
        "WPA Recommended Equipment Specifications (PDF)",
        "https://wpapool.com/wp-content/uploads/2024/01/RECOMMENDED-EQUIPMENT-SPECIFICATIONS.pdf",
    ),
    "usbc_pins": (
        "USBC Equipment Specifications and Certifications Manual (PDF)",
        "https://bowl.com/getmedia/08ef148d-c0e4-4e00-9e0d-855ba4729ad5/equipment-specs-manual.pdf",
    ),
    "apwa_colour": (
        "APWA Uniform Color Code for temporary marking of underground facilities",
        "https://www.apwa.org/resource/uniform-color-code/",
    ),
    "haccp_boards": (
        "Chopping board colours for food safety (High Speed Training)",
        "https://www.highspeedtraining.co.uk/hub/chopping-board-colours-food-safety/",
    ),
    "iec_indicators": (
        "Pilot light colour coding, IEC 60204-1 / IEC 60073 / NFPA 79",
        "https://industrialmonitordirect.com/blogs/knowledgebase/industrial-pilot-light-color-coding-iec-nfpa-79-standards-reference",
    ),
    "poker_chip": (
        "Casino-grade poker chip engineering specs (39 mm / 3.3 mm / 10 g)",
        "https://pokerfoundry.net/blog/chip-engineering-and-casino-grade-specs/",
    ),
    "croquet": (
        "Croquet ball specifications, Oakley Woods",
        "https://oakleywoods.com/pages/croquet-ball-specifications",
    ),
    "tile_spacer": (
        "Cross-shaped tile spacers, 2/3/5 mm HDPE",
        "https://www.amazon.co.uk/1000pcs-Spacers-2mm-Plastic-Cross-Shaped-Spacers/dp/B08LNCLT1G",
    ),
    "stake_flag": (
        "4 x 5 in marking flag with 21 in wire staff, Survey Supply Inc.",
        "https://surveysupplyinc.com/4-x-5-marking-flag-with-21-inch-wire-staff-white-100-per-bundle/",
    ),
    "hotwheels": (
        "1:64 diecast vs Hot Wheels size comparison",
        "https://mikesdiecast.com/1-64-diecast-cars-vs-hot-wheels-size-comparison-guide/",
    ),
    "faa_l861t": (
        "FAA L-861T LED elevated taxiway edge light (blue, omnidirectional)",
        "https://flightlight.com/products/led-taxiway-edge-light-faa-l-861t/",
    ),
    "thorlabs_prism": (
        "Thorlabs equilateral dispersive prisms, 5-50 mm",
        "https://www.thorlabs.com/equilateral-dispersive-prisms",
    ),
    "nhs_microfibre": (
        "Colour-coded microfibre cloths, 40 x 40 cm, national colour-coding scheme",
        "https://ukcleaningsupplies.co.uk/product/microfibre-cloths/",
    ),
    "macaron": (
        "Sizing French macaron shells (3.5-4 cm standard)",
        "https://www.angelbk.com/macaron-recipes/sizing-french-macaron-shells/",
    ),
    "roscolux": (
        "Roscolux colour filters product description (20 x 24 in sheets)",
        "https://us.rosco.com/sites/default/files/content/resource/2016-09/rosco_roscolux.pdf",
    ),
    "lego_brick": (
        "LEGO 2x4 brick dimensional drawing, Bartneck (PDF)",
        "https://www.bartneck.de/wp-content/uploads/2019/04/lego-2x4-brick-dimensions-measurements-3001.pdf",
    ),
    "jenga": (
        "Jenga block standard dimensions (75 x 25 x 15 mm)",
        "https://ofstandard.com/general/standard-dimensions-of-jenga-block",
    ),
    "bisazza": (
        "Bisazza Vetricolor 20 mm vitreous glass mosaic tile (20 x 20 x 4 mm)",
        "https://agapetile.com/product/bisazza-vetricolor-vtc-20-79-glass-mosaic-tile-20mm-3-4/",
    ),
    "ittf_ball": (
        "ITTF Laws of Table Tennis 2025 (PDF): ball 40 mm / 2.7 g, white or orange, matt",
        "https://cdn.megaspin.net/rules/pdf/2025/ittf-rules-2.pdf",
    ),
    "h5_domino": (
        "H5 domino specifications (24 x 48 x 7.5 mm), via the local design brief",
        "https://www.hevesh5.com/h5dominocreations",
    ),
    "design_brief": (
        "Design preview v2 brief, 16 Blender studies (local design reference)",
        "http://127.0.0.1:8766/design-brief.md",
    ),
    "nespresso": (
        "Nespresso Original capsule dimensions (37 mm top dia.) - low-grade source, verify",
        "https://www.quora.com/What-are-the-dimensions-of-a-Nespresso-capsule",
    ),
}

ALL = "red orange yellow green cyan blue magenta".split()


def s(key, name, dims, src, feats, mats, hues, hue_note, cost, reads, caution, uses):
    """Build one subtype record. `feats` is a semicolon-separated feature list."""
    return {
        "key": key,
        "name": name,
        "dimensions": dims,
        "dimensions_source": src,
        "construction_features": [f.strip() for f in feats.split(";") if f.strip()],
        "materials": mats,
        "saturated_hues": hues,
        "hue_note": hue_note,
        "render_cost": cost,
        "reads_at_960x640": reads,
        "caution": caution,
        "typical_uses": uses,
    }


ROLE_A = (
    "a",
    "flat_tile_card_chip",
    "small flat coloured tile, card or chip",
    ["mover", "static", "trail", "mark"],
    "The workhorse for grid cells, sorting tasks, colour matching and any abstract "
    "'coloured square'. Flat objects hold hue best under a top-down camera because they "
    "have almost no specular roll-off, which is exactly what the hue gate wants.",
    [
        s(
            "casino_poker_chip",
            "casino-grade clay-composite poker chip",
            "39 mm diameter x 3.3 mm thick, 10 g",
            "poker_chip",
            "milled edge-spot inlay in a contrasting colour; dished face with a raised stacking "
            "rim; "
            "fine matte clay tooth that scatters rather than glints; a worn arris on a used chip",
            "clay/ceramic composite, dye-sublimated face",
            ["red", "orange", "yellow", "green", "blue", "magenta"],
            "US denominations fix the palette: white 1, red 5, green 25, black 100, purple 500, "
            "orange/yellow 1000. Tournament chips break the convention and include a light blue.",
            "low",
            True,
            "Denomination numerals are text. Specify 'blank unprinted chips, no numerals or "
            "lettering'.",
            ["sorting", "grid cell", "stack", "counter"],
        ),
        s(
            "vitreous_glass_mosaic_tile",
            "Bisazza-style vitreous glass mosaic tile",
            "20 x 20 x 4 mm (also 10, 12, 15, 25, 50 mm)",
            "bisazza",
            "bevelled top arris that catches a thin rim highlight; ridged reverse cast to key "
            "adhesive; "
            "tiny trapped bubbles and a faint iridescent fleck; slight thickness variation tile to "
            "tile",
            "fired vitreous glass, sometimes with aventurine or gold leaf",
            ALL,
            "The single best full-spectrum flat object: turquoise and aqua are staple mosaic "
            "colours, "
            "so this role's cyan problem is solved here.",
            "low",
            True,
            "A 20 mm tile is small; at 960x640 use the 50 mm size or a tight camera.",
            ["grid cell", "mosaic path", "colour match", "trail marker"],
        ),
        s(
            "montessori_colour_tablet",
            "Montessori colour tablet (third box)",
            "approx. 60 x 35 mm overall, painted panel approx. 35 x 25 mm",
            None,
            "two wooden grip frames flanking the painted centre so fingers never touch the colour; "
            "flat fully matte painted panel; chamfered outer edges; felt or baize backing",
            "beech or maple frame, matte acrylic paint",
            ALL,
            "The third box is 9 hues x 7 shades by design, turquoise included. Built to be an "
            "unambiguous colour reference - a rare object whose whole purpose is carrying one hue.",
            "low",
            True,
            "",
            ["colour match", "sorting", "ordering by shade"],
        ),
        s(
            "celluloid_guitar_pick",
            "celluloid guitar pick, 351 shape",
            "approx. 31 x 26 mm, 0.7-1.0 mm thick",
            None,
            "bevelled playing tip worn slightly asymmetric; moulded grip dimples or a sandblasted "
            "panel; "
            "pearloid swirl caught in the celluloid; a fine mould parting line around the rim",
            "cellulose nitrate or acetal, sometimes pearloid-laminated",
            ALL,
            "Picks are sold in every hue including turquoise and fluorescent green.",
            "low",
            True,
            "Gauge legends are printed text; ask for unprinted picks.",
            ["small flat mover", "scatter set", "sorting"],
        ),
        s(
            "anodised_aluminium_tag",
            "anodised aluminium luggage or key tag",
            "50 x 30 x 1 mm, 4 mm punched hole",
            None,
            "rolled or radiused edge showing the bare metal line; punched hole with a faint "
            "rainbow "
            "halo where the dye pooled; brushed grain visible through the translucent dye; "
            "split-ring wear",
            "anodised 5052 aluminium, dip-dyed",
            ALL,
            "Anodising dye spans the gamut including a strong teal and a magenta; the colour sits "
            "in "
            "the oxide layer so it reads as metal-with-hue, not paint.",
            "low",
            True,
            "Engraved names are text.",
            ["label", "sorting", "flat mover"],
        ),
        s(
            "ceramic_glaze_test_tile",
            "studio glaze test tile",
            "100 x 40 x 6 mm",
            None,
            "hanging hole punched near the top edge; thick glaze pooling into a bead at the lower "
            "edge; "
            "an unglazed foot band showing the raw clay body; visible brush-stroke starts and "
            "stops",
            "stoneware body, cobalt / copper / iron / rutile glazes",
            ["red", "orange", "yellow", "green", "cyan", "blue"],
            "Copper carbonate gives turquoise, cobalt a deep blue, iron a red-brown; magenta is "
            "hard at "
            "stoneware temperature and should be avoided for this subtype.",
            "medium",
            True,
            "Glaze numbers pencilled on the tile are text.",
            ["ordering", "colour match", "grid cell"],
        ),
        s(
            "lego_tile_2x2",
            "smooth interlocking-brick tile, 2 x 2 studs",
            "15.8 x 15.8 x 3.2 mm (a 2x4 brick is 31.8 x 15.8 x 9.6 mm, stud dia. 4.8 mm)",
            "lego_brick",
            "perfectly smooth top with a slight draft taper; underside tube and rib pattern; sharp "
            "moulded arris with a micro-radius; a satin ABS sheen with a mould gate dot",
            "ABS",
            ALL,
            "The palette includes a medium azure that is a convincing cyan; magenta and bright "
            "light "
            "orange cover the rest.",
            "low",
            True,
            "Brand logos on studs are text; a smooth tile avoids them entirely.",
            ["grid cell", "path tile", "stack", "sorting"],
        ),
        s(
            "encaustic_cement_tile",
            "encaustic (hydraulic) cement floor tile",
            "200 x 200 x 16 mm",
            None,
            "a 3 mm hand-poured pigment layer over a grey aggregate body, visible at the edge; "
            "unglazed chalk-matte face; slightly chipped arris from handling; scattered pinholes",
            "pigmented white cement, marble dust",
            ["red", "orange", "yellow", "green", "cyan", "blue"],
            "Classic encaustic palettes run ochre, terracotta, teal, navy, sage. Saturation is "
            "muted "
            "versus plastic - check the hue gate tolerance before using it as a tracked element.",
            "medium",
            True,
            "",
            ["floor grid", "static ground pattern", "large flat cell"],
        ),
        s(
            "bingo_marker_chip",
            "translucent bingo marker chip",
            "19 mm diameter x 1.5 mm",
            None,
            "slight dome to the face; a moulded centre dimple; a translucent body that glows where "
            "light passes; a stacking chamfer on the underside",
            "translucent polystyrene",
            ALL,
            "Sold in mixed packs of six or eight hues including a clear aqua.",
            "low",
            False,
            "19 mm is under the legible-object threshold at 960x640 unless the camera is close.",
            ["counter", "trail marker", "one-at-a-time appearance"],
        ),
        s(
            "draughts_piece",
            "draughts / checkers piece",
            "32 mm diameter x 8 mm",
            None,
            "concentric ring grooves on the crown face; a rolled edge for stacking a king; a "
            "shallow "
            "dome; a satin moulded finish with handling scuffs",
            "moulded plastic or turned hardwood",
            ["red", "orange", "yellow", "green", "blue"],
            "Tournament sets are red and white; club plastic sets come in red, blue, green and "
            "yellow. "
            "Cyan and magenta are unusual - use the mosaic tile instead.",
            "low",
            True,
            "",
            ["grid cell", "stack", "sorting", "counter"],
        ),
        s(
            "mahjong_tile",
            "mahjong tile, coloured back uppermost",
            "20 x 26 x 16 mm",
            None,
            "two-part construction with a coloured melamine back bonded to a cream face, seam "
            "visible "
            "at the edge; carved and painted face; heavily rounded arris; a satin polish from play",
            "melamine over a coloured backing (historically bone over bamboo)",
            ["red", "orange", "yellow", "green", "blue"],
            "The hue lives in the BACK, which is the useful face for us: green, blue, yellow and "
            "red "
            "backs are all standard.",
            "low",
            True,
            "Face characters are text. Specify the tiles face-down, showing only the coloured "
            "back.",
            ["grid cell", "stack", "domino-like topple", "sorting"],
        ),
        s(
            "paint_sample_chip",
            "paint-store colour sample chip",
            "50 x 90 mm card",
            None,
            "flat printed colour field with a white margin and a punched notch; a satin/matte "
            "finish "
            "split down the card; a slight bow from the rack; a die-cut edge",
            "coated card stock",
            ALL,
            "Manufactured to span the entire gamut; the most literal full-hue flat object there "
            "is.",
            "low",
            True,
            "Colour names and codes are printed text. Specify unprinted chips.",
            ["colour match", "ordering", "sorting", "grid"],
        ),
        s(
            "laminate_sample_swatch",
            "laminate / veneer sample swatch on a chain",
            "75 x 100 x 1 mm, 6 mm corner hole",
            None,
            "drilled corner hole with a split ring; a chamfered edge exposing the dark core; a "
            "textured "
            "face with a repeating emboss; a slightly worn corner from the fan",
            "high-pressure laminate over a phenolic core",
            ALL,
            "Decorative laminate ranges include saturated solids across the gamut.",
            "low",
            True,
            "Range codes are text.",
            ["fan layout", "sorting", "colour match"],
        ),
        s(
            "post_it_note",
            "repositionable adhesive note",
            "76 x 76 mm",
            None,
            "adhesive strip along one edge with the free edge curling up; slightly fibrous die-cut "
            "edges; a soft shadow under the lifted corner; matte uncoated paper",
            "uncoated paper with acrylic adhesive",
            ["red", "orange", "yellow", "green", "cyan", "magenta"],
            "The neon range covers most hues; a true saturated blue is rarer than the others.",
            "low",
            True,
            "Anything written on one is text.",
            ["grid cell", "one-at-a-time appearance", "sorting"],
        ),
        s(
            "keycap_blank",
            "blank double-shot keyboard keycap",
            "18 x 18 mm at the base, 11 mm tall, 19.05 mm pitch",
            None,
            "sculpted dished or spherical top; a stem cross on the underside; a slight wall draft; "
            "a "
            "fine matte PBT tooth that resists shine",
            "double-shot PBT or ABS",
            ALL,
            "Artisan and novelty sets cover the full gamut including teal and magenta.",
            "low",
            False,
            "Legends are text; blanks avoid it. Small at 960x640.",
            ["grid cell", "sorting", "one-at-a-time appearance"],
        ),
    ],
)

ROLE_B = (
    "b",
    "rolling_round_object",
    "small round object that rolls",
    ["mover", "vanisher"],
    "The default mover for collision, ramp, path and trajectory families. A sphere keeps "
    "its silhouette under any rotation, which is why the trajectory gate likes it. Watch "
    "specular: a gloss sphere blows a white hotspot that can eat the hue blob under a hard "
    "key light - always ask for a broad soft source.",
    [
        s(
            "pool_ball",
            "regulation pool ball",
            "57.15 mm (2.25 in) diameter, 156-170 g",
            "wpa_balls",
            "high-gloss cast phenolic sphere with a mirror finish; a printed circle and stripe "
            "band; "
            "faint blue chalk smudges near the contact point; a hairline scuff ring from rail "
            "contact",
            "cast phenolic resin",
            ["red", "orange", "yellow", "green", "blue", "magenta"],
            "The WPA solids fix the palette: 1 yellow, 2 blue, 3 red, 4 purple, 5 orange, 6 green, "
            "7 maroon. There is no cyan ball - use a snooker or croquet staging for that hue.",
            "low",
            True,
            "Numbers are text - specify an unnumbered training or practice ball. Gloss hotspots "
            "can "
            "swamp the hue: soft light only.",
            ["collision", "ramp", "trajectory", "pocket / container entry"],
        ),
        s(
            "snooker_ball",
            "snooker ball",
            "52.5 mm diameter",
            None,
            "unmarked polished sphere with no numerals at all; a single cue-tip chalk kiss mark; a "
            "very "
            "slightly softer gloss than a pool ball; a faint polishing swirl",
            "phenolic resin",
            ["red", "yellow", "green", "blue", "magenta"],
            "Colours are red, yellow, green, brown, blue, pink, black. Pink covers magenta; there "
            "is no "
            "cyan and no orange.",
            "low",
            True,
            "The best text-free rolling sphere in the list - nothing is printed on it.",
            ["collision", "trajectory", "sorting by colour"],
        ),
        s(
            "croquet_ball",
            "regulation croquet ball",
            "92 mm (3 5/8 in) diameter, 16 oz",
            "croquet",
            "a milled or knurled band around the equator for grip; a painted primary colour over a "
            "dense "
            "composite core; chipped paint at the poles from mallet strikes; a matte-satin finish",
            "composite resin over a cork or solid core",
            ["red", "orange", "yellow", "green", "blue", "magenta"],
            "Primary set is blue, red, black, yellow; the secondary set adds green, pink, brown, "
            "white. "
            "Large and matte, so it survives compression better than a gloss ball.",
            "low",
            True,
            "",
            ["collision", "trajectory", "path following", "hoop / gate passage"],
        ),
        s(
            "glass_marble",
            "glass playing marble",
            "16 mm standard, 25 mm shooter",
            None,
            "an internal cat's-eye vane or a twisted ribbon of colour; a faint pontil or mould "
            "seam; "
            "surface pits and frosted scuffs from play; a tight specular pinpoint plus a caustic "
            "on the "
            "surface below",
            "soda-lime glass",
            ALL,
            "Marbles are the cheapest full-gamut sphere, aqua and turquoise included.",
            "low",
            False,
            "16 mm is too small at 960x640 unless the camera is close; ask for the 25 mm shooter.",
            ["ramp", "marble run", "collision", "container entry"],
        ),
        s(
            "superball",
            "solid rubber bouncy ball",
            "27, 32 or 45 mm diameter",
            None,
            "a marbled two-tone swirl moulded into the body; a faint mould parting line around the "
            "equator; a satin, almost chalky finish; a compressed flat spot where it rests",
            "polybutadiene rubber",
            ALL,
            "Vending-machine sets cover the full gamut with strong saturation and a matte finish "
            "that "
            "holds hue far better than gloss.",
            "low",
            True,
            "",
            ["bounce", "collision", "ramp", "trajectory"],
        ),
        s(
            "gumball",
            "gumball / panned candy sphere",
            "25.4 mm (1 in) diameter",
            None,
            "a hard panned shell with a faint waxy bloom; a small flat where it rested while "
            "drying; a "
            "glossy but slightly uneven surface; a fine seam of colour variation",
            "sugar shell over gum base",
            ALL,
            "Blue raspberry supplies a convincing cyan-blue; the rest of the gamut is standard.",
            "low",
            True,
            "",
            ["ramp", "dispenser", "collision", "sorting"],
        ),
        s(
            "golf_ball",
            "golf ball",
            "42.67 mm minimum diameter",
            None,
            "a 300-400 dimple pattern that breaks the specular into a stippled sheen; a moulded "
            "seam "
            "ring; a grass or tee scuff; a side stamp",
            "urethane or ionomer cover",
            ["red", "orange", "yellow", "green", "magenta"],
            "Matte optic yellow, orange, green and pink are all stock; blue and cyan are rare.",
            "low",
            True,
            "Side stamps and numbers are text; ask for a blank practice ball.",
            ["putting path", "collision", "hole / container entry"],
        ),
        s(
            "lacrosse_ball",
            "lacrosse ball",
            "62.7-64.7 mm diameter",
            None,
            "solid vulcanised rubber with no seam; a slightly tacky matte surface that kills "
            "specular "
            "completely; a moulded maker's stamp; a dusty bloom after use",
            "vulcanised rubber",
            ["orange", "yellow", "green", "blue"],
            "Stock colours are orange, yellow, white, lime and blue. The matte surface makes it "
            "the most "
            "hue-stable large sphere in this list.",
            "low",
            True,
            "",
            ["collision", "ramp", "trajectory"],
        ),
        s(
            "field_hockey_ball",
            "field hockey ball",
            "approx. 72 mm diameter (71.3-74.8 mm circumference class)",
            None,
            "a dimpled or smooth plastic shell; a fine moulding seam around the equator; pitch "
            "stains in "
            "the dimples; a hard gloss that dulls with use",
            "PVC shell over a cork or resin core",
            ["orange", "yellow", "blue", "magenta"],
            "White, yellow, orange, pink and blue are all sold.",
            "low",
            True,
            "",
            ["trajectory", "collision", "goal entry"],
        ),
        s(
            "bocce_ball",
            "bocce ball",
            "107 mm competition, 90 mm recreational",
            None,
            "an incised scoring band of lines or dots that identifies the set; a deep resin gloss; "
            "a "
            "slight ovality from wear; a chipped edge at the incisions",
            "phenolic or epoxy resin",
            ["red", "orange", "green", "blue"],
            "Sets are two-colour, usually red and green or blue and orange.",
            "low",
            True,
            "",
            ["rolling to a target", "collision", "trajectory"],
        ),
        s(
            "wooden_marble_run_ball",
            "painted beech marble-run ball",
            "30 mm diameter",
            None,
            "visible end grain under a thin lacquer; a sanded facet where it was held; worn paint "
            "at the "
            "poles; a warm satin sheen rather than a mirror",
            "turned beech with water-based paint",
            ALL,
            "Children's marble-run sets are painted in a full rainbow.",
            "low",
            True,
            "",
            ["ramp", "marble run", "container entry"],
        ),
        s(
            "table_tennis_ball",
            "table tennis ball",
            "40 mm +/- 0.5 mm diameter, 2.7 g, matt",
            "ittf_ball",
            "an equatorial moulding seam; a genuinely matt finish specified by the rules; a "
            "maker's and "
            "star print; a very light shell that decelerates visibly in air",
            "ABS plastic",
            ["orange"],
            "The Laws permit white or orange ONLY. A deliberate negative example: if a family "
            "needs five "
            "hues, this subtype cannot serve it.",
            "low",
            True,
            "Brand and star marks are text.",
            ["bounce", "light-object trajectory", "container entry"],
        ),
        s(
            "christmas_bauble",
            "glass Christmas bauble",
            "60-80 mm diameter",
            None,
            "a metal crown cap with a wire hanger loop; a mould seam; a mirror, matte-flock or "
            "glitter "
            "finish; a slightly out-of-round profile in hand-blown stock",
            "thin blown glass or shatterproof plastic, lacquered inside",
            ALL,
            "Sold in every hue including teal and magenta; the matte-flock finish is the hue-safe "
            "one.",
            "low",
            True,
            "The cap breaks a clean roll; only use it where the object mostly translates rather "
            "than rolls.",
            ["collision", "static cluster", "sorting"],
        ),
        s(
            "petanque_boule",
            "steel petanque boule",
            "70.5-80 mm diameter, 650-800 g",
            None,
            "machined groove bands (striations) around the body; a hammered or smooth steel "
            "surface; a "
            "stamped weight ring; rust bloom or a polished wear band",
            "carbon or stainless steel",
            [],
            "DELIBERATE NEGATIVE EXAMPLE. Bare steel has no saturation, so the tracker's object "
            "mask "
            "cannot see it. Any grey, black, white or chrome object is UNMEASURABLE under our "
            "gate.",
            "low",
            True,
            "Never use as a tracked element. Fine as untracked scenery.",
            ["scenery only"],
        ),
    ],
)

ROLE_C = (
    "c",
    "toppling_upright",
    "upright object that topples",
    ["mover", "static"],
    "Chain-reaction, stability and sequencing families. The design brief's hardest-won "
    "lesson applies here: a toppling object needs a genuinely FLAT supporting face and a "
    "believable width:height:depth, or the render reads as an experimental prop rather "
    "than a thing.",
    [
        s(
            "heritage_domino",
            "heritage playing domino, cream face over dark back",
            "48 x 24 x 7.5 mm (competition spec, via the local design brief)",
            "h5_domino",
            "a visible layer seam where the cream face meets the dark back; recessed pips in "
            "correct "
            "one-to-six arrangements; a shallow centre groove; a small brass locating pin",
            "bone or cream resin face laminated to ebonised hardwood",
            [],
            "Cream and black carry no saturation - hue-UNMEASURABLE as a tracked element. Use the "
            "acrylic variant below when the family needs a tracked hue.",
            "medium",
            True,
            "Pips are not text but they are fine detail; they survive at 960x640 only in a tight "
            "framing.",
            ["chain reaction", "sequencing", "stack"],
        ),
        s(
            "acrylic_domino",
            "solid translucent acrylic domino",
            "48 x 24 x 7.5 mm",
            "h5_domino",
            "a solid tinted body that glows where light enters the edge; polished narrow bevels; "
            "deep "
            "opaque pip inlays that stay dark against the tint; fine handling scratches across the "
            "face",
            "cast acrylic with a solvent-bonded pip inlay",
            ALL,
            "Cast acrylic is sold in amber, teal, red, green, blue and magenta - the teal is a "
            "true cyan "
            "and this is the best cyan-capable toppler in the list.",
            "medium",
            True,
            "Keep the tint restrained or transmission washes the pips out.",
            ["chain reaction", "sequencing", "colour sorting"],
        ),
        s(
            "tenpin_bowling_pin",
            "regulation tenpin bowling pin",
            "381 mm (15 in) tall, 121 mm (4.766 in) maximum diameter, 1.6 kg +/- 57 g",
            "usbc_pins",
            "two lacquered collar stripes around the neck; a moulded base ring that sets the "
            "stance; "
            "hard maple body under a plastic coating; a scuffed belly where balls strike",
            "hard maple core with a Surlyn coating",
            ["red", "orange", "yellow", "green", "cyan", "blue", "magenta"],
            "House pins are white with red neck stripes, but glow-bowling houses run fully "
            "coloured pins "
            "across the gamut. Specify the coloured set when hue is tracked.",
            "low",
            True,
            "",
            ["chain reaction", "collision target", "counting what is left standing"],
        ),
        s(
            "jenga_block",
            "hardwood stacking block",
            "75 x 25 x 15 mm",
            "jenga",
            "end grain on the two short faces; a very slightly rounded arris from tumbling; a "
            "satin "
            "sanded face with visible ray fleck; a pencil-thin painted edge on a coloured set",
            "maple or beech",
            ALL,
            "The natural set is bare wood (unsaturated); painted and stained sets cover the gamut. "
            "Say "
            "which one you want.",
            "low",
            True,
            "",
            ["chain reaction", "stack", "removal / stability"],
        ),
        s(
            "staunton_chess_pawn",
            "Staunton club chess pawn",
            "45 mm tall (club set, king 95 mm), base 22 mm",
            None,
            "turned collar rings below a domed finial; a weighted base with a green baize pad; "
            "faint "
            "lathe tool marks in the turning; a polished crown from handling",
            "boxwood and ebonised boxwood, or weighted plastic",
            ["red", "green", "blue"],
            "Wooden sets are natural and ebony (unsaturated). Tournament plastic sets are sold in "
            "red, "
            "green and blue - narrow but real.",
            "medium",
            True,
            "",
            ["chain reaction", "grid occupancy", "sequencing"],
        ),
        s(
            "garden_skittle",
            "turned garden skittle pin",
            "250-300 mm tall, 70 mm at the belly",
            None,
            "a turned hardwood profile with a rounded crown; a painted band around the waist; worn "
            "paint "
            "on the belly where balls hit; a flat sawn base with visible end grain",
            "beech or ash, painted",
            ["red", "orange", "yellow", "green", "blue"],
            "Traditional sets are painted in primaries with a numbered king pin.",
            "low",
            True,
            "Numbered king pins carry text.",
            ["chain reaction", "collision target", "counting"],
        ),
        s(
            "dry_erase_marker",
            "chisel-tip dry-erase marker standing on its cap",
            "135 mm long x 16 mm barrel",
            None,
            "a moulded pocket clip on the cap; a ribbed barrel grip; a colour band at the cap that "
            "declares the ink; a chisel tip visible when uncapped",
            "polypropylene barrel, felt nib",
            ["red", "orange", "green", "blue", "magenta"],
            "Standard four are black, blue, red, green; expanded sets add orange, brown and pink.",
            "low",
            True,
            "Barrel branding is text.",
            ["chain reaction", "upright row", "colour sorting"],
        ),
        s(
            "lab_reagent_bottle",
            "borosilicate reagent bottle with a coloured screw cap",
            "100 mL: 56 mm diameter x 105 mm tall",
            None,
            "a GL45 threaded neck with a moulded pouring ring; a coloured polypropylene cap with "
            "axial "
            "knurling; moulded graduation marks; a flat thick base that makes it genuinely stable",
            "borosilicate 3.3 glass, polypropylene cap",
            ["red", "orange", "yellow", "green", "blue"],
            "The HUE lives in the cap and the liquid, not the glass. Colour-coded cap sets cover "
            "red, "
            "yellow, blue, green and orange; a dyed solution inside supplies anything.",
            "medium",
            True,
            "Moulded graduations and printed labels are text.",
            ["chain reaction", "upright row", "colour sorting", "container"],
        ),
        s(
            "nail_polish_bottle",
            "nail polish bottle",
            "approx. 45 mm tall x 30 mm square body",
            None,
            "a faceted or fluted glass body; a black lacquer cap concealing the brush stem; the "
            "liquid "
            "meniscus and a lacquer ring inside the shoulder; a printed base label",
            "moulded glass, lacquered plastic cap",
            ALL,
            "Polish exists in literally every hue including teal and true magenta, and the pigment "
            "is "
            "dense enough to read at a distance.",
            "medium",
            True,
            "Base labels are text.",
            ["chain reaction", "upright row", "colour sorting"],
        ),
        s(
            "nesting_stacking_cup",
            "moulded nesting stacking cup",
            "70-110 mm rim diameter, 60-100 mm tall",
            None,
            "a rolled rim; a tapered wall with a slight draft; a moulded number or animal on the "
            "base; a "
            "matte inner and a semi-gloss outer",
            "polypropylene",
            ALL,
            "Sold as rainbow sets; cyan is standard in these.",
            "low",
            True,
            "Base numbers are text.",
            ["chain reaction", "stack", "container", "sorting by size"],
        ),
        s(
            "birthday_candle_in_holder",
            "twisted birthday candle in a star holder",
            "candle 60 x 6 mm in a 25 mm plastic holder",
            None,
            "a spiral twist running the length; a waxy surface bloom; a black cotton wick; a "
            "splayed "
            "plastic star base that supplies the flat footprint",
            "paraffin wax, polystyrene holder",
            ALL,
            "Candle packs are full-rainbow.",
            "low",
            False,
            "6 mm is thin; it reads only as part of a row, never alone.",
            ["one-at-a-time lighting", "row", "chain reaction"],
        ),
        s(
            "painted_peg_doll",
            "faceless turned peg doll",
            "65 mm tall x 30 mm at the base",
            None,
            "a turned ball head over a flared skirt; a painted colour band at the body; visible "
            "grain "
            "through a thin paint layer; a flat sanded base",
            "beech, water-based paint",
            ALL,
            "Craft blanks are painted in any hue.",
            "low",
            True,
            "MUST be specified faceless - the contract bans faces.",
            ["chain reaction", "grid occupancy", "sorting"],
        ),
        s(
            "glass_test_tube_in_rack",
            "borosilicate test tube standing in a rack",
            "16 x 150 mm tube",
            None,
            "a rolled rim; a hemispherical base that requires the rack; a coloured liquid column "
            "with a "
            "visible meniscus; a bubble train on the inner wall",
            "borosilicate glass, dyed aqueous solution",
            ALL,
            "The liquid supplies the hue: copper sulfate is a canonical cyan, potassium "
            "permanganate a "
            "magenta, methyl orange an orange.",
            "medium",
            True,
            "",
            ["colour ordering", "one-at-a-time filling", "topple in a rack"],
        ),
    ],
)

ROLE_D = (
    "d",
    "container_vessel",
    "small container or vessel",
    ["static", "mover"],
    "Target and sorting families - the thing a ball ends up in, the bin an item is placed "
    "into. Containers are the one role where an OPEN silhouette matters: the camera has to "
    "see that something went in, so prefer a wide rim under a top-down or high "
    "three-quarter camera.",
    [
        s(
            "enamel_camping_mug",
            "speckled enamel camping mug",
            "300 mL: 80 mm rim diameter x 80 mm tall",
            None,
            "a rolled steel rim finished in a contrasting dark enamel; a welded or riveted handle "
            "loop; "
            "chips through the enamel showing the dark steel underneath; a speckled glaze fleck",
            "vitreous enamel on pressed steel",
            ["red", "orange", "yellow", "green", "cyan", "blue"],
            "The classic palette is red, navy, teal, mint and yellow. Enamel is semi-gloss, so "
            "light it "
            "broadly.",
            "low",
            True,
            "",
            ["target container", "sorting bin", "topple", "carry"],
        ),
        s(
            "espresso_capsule",
            "aluminium espresso capsule",
            "approx. 37 mm top diameter, approx. 29 mm tall (low-grade source - verify)",
            "nespresso",
            "a domed foil lid crimped into a rolled rim; a fluted truncated-cone body; a mirror or "
            "satin "
            "anodised finish that takes the colour; a pierced lid on a used one",
            "anodised or lacquered aluminium",
            ALL,
            "The sleeve palette is one of the widest saturated ranges on any mass-produced object, "
            "turquoise and magenta included. Excellent when a family needs 5+ distinct hues at "
            "once.",
            "low",
            False,
            "37 mm is small - use only in a close framing or as a dense group.",
            ["sorting", "grid cell", "container", "one-at-a-time placement"],
        ),
        s(
            "silicone_cupcake_liner",
            "silicone cupcake liner",
            "70 mm top diameter x 32 mm tall",
            None,
            "a fluted concertina wall that holds its own shape; a flat base disc; a slightly "
            "translucent "
            "lip where the silicone thins; a matte bloom that collects dust",
            "food-grade silicone",
            ALL,
            "Sold as rainbow sets; the matte finish is unusually hue-stable.",
            "low",
            True,
            "",
            ["target container", "sorting bin", "grid of wells"],
        ),
        s(
            "glazed_stoneware_ramekin",
            "thrown stoneware ramekin",
            "90 mm diameter x 45 mm tall",
            None,
            "throwing rib marks spiralling up the wall; a glaze break to a paler line at the rim; "
            "an "
            "unglazed foot ring showing the clay body; glaze pooled darker in the base",
            "stoneware with a cone-6 glaze",
            ["red", "orange", "yellow", "green", "cyan", "blue"],
            "Copper turquoise and cobalt are studio staples; magenta is not achievable at "
            "stoneware "
            "temperature.",
            "medium",
            True,
            "",
            ["target container", "sorting", "static scenery"],
        ),
        s(
            "plastic_measuring_jug",
            "graduated plastic measuring jug",
            "500 mL: 100 mm diameter x 130 mm tall",
            None,
            "a pulled pouring lip; a moulded strap handle with a thumb rest; embossed graduations; "
            "a "
            "flared foot that resists tipping",
            "polypropylene, sometimes translucent",
            ["red", "orange", "green", "cyan", "blue"],
            "Kitchen ranges run a saturated red, a teal and a cobalt; translucent versions "
            "transmit hue.",
            "low",
            True,
            "Graduation numerals are text.",
            ["target container", "pour", "sorting bin"],
        ),
        s(
            "toy_sand_bucket",
            "moulded toy sand bucket",
            "170 mm rim diameter x 150 mm tall",
            None,
            "a moulded rope-pattern band below the rim; a swing handle on two moulded lugs; a "
            "tapered "
            "wall with a flat base; sand scratches dulling the gloss",
            "polypropylene",
            ALL,
            "Beach-toy colour ranges are fully saturated across the gamut.",
            "low",
            True,
            "",
            ["target container", "carry", "topple", "sorting bin"],
        ),
        s(
            "centrifuge_tube_in_rack",
            "15 mL conical centrifuge tube with a colour-coded cap",
            "17 mm diameter x 120 mm, in a 50-place rack",
            None,
            "a conical base requiring the rack; moulded graduations up the wall; a frosted "
            "write-on "
            "panel; a ribbed screw cap in a coded colour",
            "polypropylene",
            ["red", "orange", "yellow", "green", "blue", "magenta"],
            "Cap colour-coding is a real lab convention and comes in six or eight hues.",
            "low",
            False,
            "Small; graduations are text. Use as a dense rack, not a single object.",
            ["sorting", "grid of wells", "one-at-a-time placement"],
        ),
        s(
            "mason_jar",
            "mason jar with a two-piece lid",
            "pint: 82 mm diameter x 130 mm tall",
            None,
            "an embossed shoulder panel; a threaded neck with a separate band and flat lid; a "
            "slightly "
            "wavy hand-feel in the glass wall; a moulded base ring",
            "soda-lime glass, tinplate lid",
            ALL,
            "The jar is clear; the HUE comes from the contents or a powder-coated band. Dyed water "
            "or "
            "coloured beads inside is the reliable route.",
            "low",
            True,
            "Embossed brand names are text.",
            ["target container", "sorting", "colour ordering"],
        ),
        s(
            "melamine_pet_bowl",
            "melamine pet bowl",
            "150 mm rim diameter x 60 mm tall",
            None,
            "a wide non-tip flared base; a rolled lip; a high-gloss melamine face; fine tooth "
            "scratches "
            "inside the well",
            "melamine-formaldehyde",
            ["red", "orange", "yellow", "green", "cyan", "blue"],
            "Sold in saturated solids; teal is common.",
            "low",
            True,
            "",
            ["target container", "sorting bin", "static scenery"],
        ),
        s(
            "demitasse_espresso_cup",
            "porcelain demitasse cup and saucer",
            "cup 60 mm diameter x 55 mm, 70 mL; saucer 120 mm",
            None,
            "a thick porcelain wall that stays warm; a small looped handle; an unglazed foot ring; "
            "fine "
            "crazing in an older glaze",
            "vitrified porcelain",
            ["red", "orange", "yellow", "green", "cyan", "blue"],
            "Cafe ranges are solid-colour glazed; turquoise is standard.",
            "low",
            True,
            "",
            ["target container", "static scenery", "sorting"],
        ),
        s(
            "poster_paint_tub",
            "poster paint tub",
            "600 mL: 80 mm diameter x 140 mm tall",
            None,
            "a snap-on lid with a ring rim; a moulded pour lip under the lid; dried paint runs "
            "down the "
            "outside declaring the contents; a slightly deformed base from stacking",
            "HDPE tub, opaque paint",
            ALL,
            "The paint itself is the hue and classroom ranges are fully saturated.",
            "low",
            True,
            "Printed labels are text; ask for the run-stained tub instead.",
            ["colour source", "sorting", "container", "topple"],
        ),
        s(
            "silicone_ice_cube_tray",
            "flexible ice cube tray",
            "250 x 110 x 30 mm, 14 wells",
            None,
            "a lattice of moulded wells with draft-tapered walls; a rigid rim flange around a "
            "flexible "
            "base; a slight sag when lifted; frost bloom when cold",
            "food-grade silicone or flexible TPE",
            ALL,
            "Full rainbow range.",
            "low",
            True,
            "",
            ["grid of wells", "sorting", "one-at-a-time placement"],
        ),
        s(
            "compartment_sorting_tray",
            "compartment parts / bead sorting tray",
            "280 x 180 x 30 mm, 12-24 compartments",
            None,
            "moulded dividers with radiused internal corners; a hinged clear lid with snap "
            "catches; a "
            "matte interior that kills reflections; a scuffed lid over the most-used bay",
            "polypropylene body, SAN lid",
            ["red", "orange", "yellow", "green", "blue"],
            "Bodies are usually one colour; the CONTENTS carry the hue variety.",
            "low",
            True,
            "",
            ["sorting", "grid of wells", "one-at-a-time placement"],
        ),
    ],
)

ROLE_E = (
    "e",
    "route_following_vehicle",
    "wheeled or tracked vehicle that follows a route",
    ["mover", "exiter"],
    "Path-planning, maze and navigation families. A vehicle is the one role that makes a "
    "route legible without drawing a line: the reason the object is on that path is that "
    "it is a thing that travels. Give it a heading - a vehicle that slides sideways along "
    "a curve destroys the illusion faster than any texture error.",
    [
        s(
            "diecast_164_car",
            "1:64 die-cast toy car",
            "approx. 76 mm (3 in) long; 1:64 stock generally 68-80 mm",
            "hotwheels",
            "a zinc-alloy body with a visible base rivet; a chromed plastic window and interior "
            "insert; "
            "free-spinning plastic wheels on a bare wire axle; a paint chip at the roof edge",
            "zinc alloy body, ABS base, polycarbonate glazing",
            ALL,
            "Die-cast paint covers the entire gamut in high-gloss and in the matte 'flat' finishes "
            "that "
            "hold hue better.",
            "low",
            True,
            "Tampo-printed liveries carry text and race numbers; specify a plain single-colour "
            "body.",
            ["path following", "maze", "route to a target", "collision"],
        ),
        s(
            "ho_scale_locomotive",
            "HO-scale (1:87) diesel locomotive",
            "four-axle diesel approx. 180 mm over couplers; HO track gauge 16.5 mm",
            None,
            "moulded grab irons and separately applied handrail wire; a fan and radiator grille on "
            "the "
            "roof; a coupler pocket at each end; a bogie sideframe with visible brake shoes",
            "ABS shell over a die-cast chassis",
            ["red", "orange", "yellow", "green", "blue"],
            "Railway liveries are strong reds, oranges, yellows, greens and blues; cyan and "
            "magenta are "
            "rare in prototype schemes.",
            "medium",
            True,
            "Road numbers and reporting marks are text.",
            ["path following", "fixed-track route", "junction choice"],
        ),
        s(
            "wooden_toy_train_engine",
            "magnetic wooden toy train engine",
            "110 x 40 x 50 mm; running on 40 mm-wide grooved track",
            None,
            "a magnetic coupler disc at each end; turned wooden wheels on steel axles; a painted "
            "body "
            "with a bare-wood chamfer at the edges; a peg chimney and a dowel handrail",
            "beech with water-based paint, steel axles, ferrite magnets",
            ALL,
            "Toy ranges are painted in a full rainbow including turquoise.",
            "low",
            True,
            "",
            ["path following", "grooved-track route", "junction choice", "maze"],
        ),
        s(
            "slot_car",
            "1:32 slot car",
            "approx. 140 mm long, guide-slot depth 8 mm",
            None,
            "a guide flag with braided pickups under the nose; a clear one-piece cockpit and "
            "driver "
            "shell; silicone rear tyres with a visible wear band; a single body-mount screw at "
            "each end",
            "polycarbonate or resin body, die-cast chassis",
            ALL,
            "Race liveries are fully saturated across the gamut.",
            "medium",
            True,
            "Race numbers and sponsor decals are text.",
            ["fixed-track route", "path following", "lap / circuit"],
        ),
        s(
            "robot_vacuum",
            "robot vacuum cleaner",
            "340 mm diameter x 92 mm tall",
            None,
            "a bumper seam around the front arc; a side brush with three bristle arms; a single "
            "front "
            "caster and two sprung drive wheels; a dust-bin handle recess and an LED status ring",
            "ABS shell, rubber drive tyres",
            ["red", "orange", "green", "cyan", "blue"],
            "Bodies are usually white, black or grey - specify a coloured-shell model, or track "
            "the LED "
            "ring's hue instead of the body.",
            "medium",
            True,
            "",
            ["path following", "floor coverage", "obstacle avoidance", "maze"],
        ),
        s(
            "line_following_toy_robot",
            "line-following toy robot",
            "25-73 mm diameter (pocket robot to sphere-format)",
            None,
            "a domed translucent shell over a visible PCB; an underside optical sensor window; two "
            "charging contact pads; an RGB status LED that washes the whole shell",
            "polycarbonate shell, silicone tyres",
            ALL,
            "The status LED supplies the hue and covers the full gamut by design.",
            "low",
            False,
            "Small; use a close framing or the sphere format.",
            ["line following", "maze", "path following", "junction choice"],
        ),
        s(
            "tracked_pool_cleaner",
            "robotic pool cleaner",
            "approx. 400 x 350 x 280 mm",
            None,
            "rubber tracks over visible drive sprockets; a top intake grille; a latched filter "
            "hatch; a "
            "floating cable on a swivel at the top",
            "ABS shell, rubber tracks, PVC cable",
            ["blue", "cyan", "green"],
            "Bodies are blue, white or grey. The setting (tiled pool, caustics) is the main draw "
            "here, "
            "not the hue range.",
            "medium",
            True,
            "",
            ["path following", "floor coverage", "curved route"],
        ),
        s(
            "miniature_street_sweeper",
            "model street sweeper",
            "1:24 model approx. 180 mm long",
            None,
            "a glazed cab with mirror arms; twin front gutter brushes on angled hubs; a hopper "
            "with a "
            "tipping hinge and a hydraulic ram; treaded wheels on a dual rear axle",
            "die-cast body, ABS brushes",
            ["orange", "yellow", "green", "blue"],
            "Municipal fleet liveries are overwhelmingly orange, yellow and green - which is also "
            "why "
            "the object reads instantly as what it is.",
            "high",
            True,
            "Fleet numbers are text.",
            ["curved kerb route", "path following", "coverage"],
        ),
        s(
            "warehouse_forklift",
            "counterbalance forklift truck",
            "approx. 2.3 m long excluding forks, mast 2-4 m",
            None,
            "a two- or three-stage mast with lift chains and a carriage; steel fork tines with "
            "worn "
            "tips; an overhead guard cage; a cast counterweight at the rear over solid cushion "
            "tyres",
            "steel, cast counterweight, solid rubber tyres",
            ["red", "orange", "yellow", "green", "blue"],
            "Fleet liveries are saturated by convention (safety visibility).",
            "high",
            True,
            "Capacity plates are text.",
            ["path following", "route between racks", "pick and place"],
        ),
        s(
            "camera_dolly_on_rails",
            "film-set camera dolly on curved track",
            "dolly approx. 1.2 m; track tube 50 mm on 600 mm sleepers",
            None,
            "four bogie wheel-pairs riding twin tube rails; a hydraulic centre column; a levelling "
            "head "
            "with a bubble vial; a cable loop hung on the rear hanger",
            "aluminium and steel, rubber-tyred bogies",
            ["red", "orange", "yellow", "blue"],
            "Rigs are usually black or grey; the hue would have to come from a marked track or a "
            "taped "
            "cable. Treat body hue as UNMEASURABLE and gate on the track instead.",
            "high",
            True,
            "",
            ["curved rail route", "path following"],
        ),
        s(
            "shopping_trolley",
            "supermarket shopping trolley",
            "approx. 1.0 x 0.6 x 1.0 m",
            None,
            "a wire basket lattice that shows the floor through it; a folding child seat with a "
            "moulded "
            "flap; four swivel casters, one of which judders; a coin-lock handle block",
            "zinc-plated steel wire, moulded handle",
            ["red", "green", "blue"],
            "The plastic handle and coin block carry the hue; the basket itself is bare steel.",
            "medium",
            True,
            "Store branding on the handle is text.",
            ["aisle route", "path following", "pick and place"],
        ),
        s(
            "rc_crawler_truck",
            "radio-controlled rock crawler",
            "approx. 400 mm long, 200 mm wheelbase",
            None,
            "a tube roll-cage over the cab; oversize knobbly tyres with visible foam inserts; "
            "coil-over shocks at each corner; a battery tray with a velcro strap",
            "polycarbonate body, aluminium chassis, rubber tyres",
            ALL,
            "Lexan bodies are hand-painted from the inside in any hue.",
            "medium",
            True,
            "",
            ["path following", "terrain route", "obstacle course"],
        ),
        s(
            "canal_narrowboat_model",
            "painted canal narrowboat",
            "full size 17.4 m x 2.1 m; a 1:24 model approx. 725 mm",
            None,
            "a long shallow hull with a pronounced bow rake; brass porthole rings and cabin window "
            "frames; mushroom roof vents and a chimney; rope fenders at bow and stern",
            "steel hull with enamel paint, brass fittings, hemp fenders",
            ["red", "orange", "yellow", "green", "blue"],
            "Traditional canal livery is saturated red, green, blue and yellow with panel "
            "decoration.",
            "high",
            True,
            "Boat names painted on the cabin side are text.",
            ["winding-channel route", "path following", "lock passage"],
        ),
    ],
)

ROLE_F = (
    "f",
    "tool_instrument",
    "a tool or instrument",
    ["static", "mover", "annotation-replacement"],
    "Tools give a scene its REASON: a bench with a tool on it is a place where work "
    "happens, which is the clause VIPE leaves implicit and its own ablation shows matters "
    "most. Most tools are chrome or black, so the hue almost always lives in a moulded "
    "grip, a dipped handle or an anodised band - say which.",
    [
        s(
            "cushion_grip_screwdriver",
            "cushion-grip slotted or cross-head screwdriver",
            "200 mm overall, 100 mm blade, handle 32 mm across",
            None,
            "a tri-lobe handle with a soft over-moulded grip on a hard core; a hex bolster at the "
            "handle-blade junction; a blackened or sandblasted tip; a hanging hole through the "
            "butt",
            "chrome-vanadium steel, PP core with TPE over-mould",
            ["red", "orange", "yellow", "green", "blue"],
            "Professional sets colour-code the handle by tip type and size - a real convention "
            "that "
            "gives you a saturated, task-justified hue.",
            "low",
            True,
            "Size stamps on the blade are text.",
            ["context prop", "annotation replacement (a pointer)", "flat mover"],
        ),
        s(
            "colour_coded_hex_key",
            "anodised ball-end hex key",
            "1.5-10 mm across flats, long arm 50-100 mm",
            None,
            "a ball end on the long arm and a chamfered short arm; an anodised colour band or "
            "full-body "
            "colour that codes the size; a folding holder with a rivet pivot; worn anodising at "
            "the tip",
            "S2 tool steel, anodised",
            ALL,
            "Anodised key sets run the full gamut including a cyan.",
            "low",
            False,
            "Thin; only reads in a fan or a holder.",
            ["context prop", "sorting by size", "colour ordering"],
        ),
        s(
            "retractable_tape_measure",
            "retractable steel tape measure",
            "5 m tape, case 65 x 70 x 35 mm, blade 25 mm wide",
            None,
            "a sprung belt clip; a thumb lock slider with a ribbed pad; a hooked end tang with a "
            "slotted "
            "rivet; a rubberised over-mould on a hard shell",
            "ABS shell with TPR over-mould, nylon-coated steel blade",
            ["red", "orange", "yellow", "green", "blue"],
            "Yellow and orange dominate for visibility; red, green and blue are all sold.",
            "low",
            True,
            "The blade's graduations and numerals are text - keep it retracted.",
            ["context prop", "scale reference (without showing numbers)"],
        ),
        s(
            "dipped_grip_pliers",
            "combination pliers with dipped handles",
            "180 mm overall",
            None,
            "a box joint at the pivot; a serrated gripping jaw and a pipe-grip curve; a side "
            "wire-cutter "
            "notch; vinyl dipped handles with a moulded finger flare",
            "drop-forged steel, PVC dip coating",
            ["red", "orange", "yellow", "blue"],
            "Dipped handles come in red, blue, yellow and orange as stock.",
            "low",
            True,
            "",
            ["context prop", "flat mover", "annotation replacement"],
        ),
        s(
            "silicone_spatula",
            "one-piece silicone spatula",
            "270 mm overall, blade 60 x 75 mm",
            None,
            "a thin flexing blade edge that curls against a bowl; a steel or beech core visible at "
            "the "
            "handle; a hanging loop moulded at the butt; a matte silicone bloom",
            "platinum-cure silicone over a steel core",
            ALL,
            "Kitchen ranges cover the full gamut including teal.",
            "low",
            True,
            "",
            ["context prop", "flat mover", "pointer"],
        ),
        s(
            "piping_bag_and_nozzle",
            "piping bag with a star nozzle",
            "bag 400 mm, nozzle 35 mm long x 20 mm at the crown",
            None,
            "a threaded coupler ring holding the nozzle; a crown of cut star points at the tip; a "
            "rolled "
            "cuff at the bag's open end; icing residue drying at the nozzle lip",
            "stainless nozzle, polyurethane-coated bag",
            ALL,
            "The ICING is the hue - gel colours cover everything, which makes this the natural "
            "instrument "
            "for drawing a coloured `mark` element.",
            "low",
            True,
            "",
            ["drawing an answer mark", "trail of dots", "context prop"],
        ),
        s(
            "bypass_secateurs",
            "bypass secateurs",
            "200 mm overall, 25 mm cut capacity",
            None,
            "a curved cutting blade passing an anvil hook; a sap groove down the blade; a wire "
            "spring "
            "return between the handles; a sliding locking catch at the pivot",
            "hardened steel blade, forged aluminium handles, powder coat",
            ["red", "orange", "green"],
            "Professional secateurs are red or orange by house convention; garden ranges add "
            "green.",
            "low",
            True,
            "",
            ["context prop", "annotation replacement", "cutting / vanish event"],
        ),
        s(
            "spirit_level",
            "box-section spirit level",
            "600 mm long x 50 x 22 mm section",
            None,
            "a milled aluminium box section with machined reference edges; three acrylic vials "
            "with a "
            "green fluid bubble and two hairlines; rubber end caps; a magnetic strip let into one "
            "edge",
            "extruded aluminium, acrylic vials, rare-earth magnets",
            ["orange", "yellow", "green", "blue"],
            "Bodies are typically yellow, orange or blue; the vial fluid is a fluorescent green.",
            "low",
            True,
            "Brand printing along the body is text.",
            ["context prop", "horizontal reference", "flat mover"],
        ),
        s(
            "flat_paint_brush",
            "flat decorator's paint brush",
            "25 mm wide, 250 mm overall",
            None,
            "a crimped ferrule with two nail dimples; a lacquered beech handle with a hanging "
            "hole; "
            "splayed and slightly uneven bristle tips; dried paint stiffening the heel",
            "natural bristle or synthetic filament, tin ferrule, beech handle",
            ALL,
            "The paint on the bristles is the hue and covers everything.",
            "low",
            True,
            "",
            ["drawing an answer mark", "context prop", "colour source"],
        ),
        s(
            "digital_multimeter",
            "digital multimeter with silicone test leads",
            "body 180 x 90 x 45 mm, probes 200 mm",
            None,
            "a rotary function dial with detents; two shrouded banana jacks; a removable rubber "
            "holster "
            "boot with a tilt stand; one red and one black silicone lead, coiled",
            "ABS body, TPE holster, silicone leads",
            ["red", "orange", "yellow"],
            "Bodies are yellow, orange or red by trade convention; the black lead is UNMEASURABLE "
            "and "
            "must never be a tracked element.",
            "medium",
            True,
            "The display shows digits - specify it powered off.",
            ["context prop", "two-terminal connection", "annotation replacement"],
        ),
        s(
            "drafting_set_square",
            "tinted acrylic drafting set square",
            "300 mm hypotenuse, 45 degrees, 2 mm thick",
            None,
            "bevelled inking edges lifted off the paper; a finger hole punched in the web; "
            "engraved and "
            "ink-filled graduations; a transparent tint that darkens where two edges overlap",
            "cast acrylic, fluorescent-tinted",
            ["orange", "yellow", "green", "blue", "magenta"],
            "Fluorescent tinted acrylic is the norm for drawing instruments - amber, green and "
            "blue.",
            "low",
            True,
            "Graduations are text.",
            ["geometric silhouette", "context prop", "static structure"],
        ),
        s(
            "soldering_station_iron",
            "temperature-controlled soldering iron in its stand",
            "iron 190 mm, stand base 110 x 90 mm",
            None,
            "a silicone cord with a strain-relief boot; a knurled barrel nut holding the tip "
            "cartridge; "
            "a conical or chisel tip with a tinned face; a coil stand with a damp sponge tray",
            "ABS handle, silicone cord, plated copper tip",
            ["yellow", "blue"],
            "Bench stations are blue or yellow by long-standing house colours - narrow but "
            "instantly "
            "recognisable.",
            "medium",
            True,
            "",
            ["context prop", "heat source", "one-at-a-time joining"],
        ),
        s(
            "dial_calipers",
            "dial calipers",
            "150 mm capacity, 40 mm dial",
            None,
            "a hardened jaw pair with knife edges; a thumb roll on the slide; a dial face with a "
            "rotating bezel and a needle; a depth rod extending from the tail",
            "hardened stainless steel, chrome-plated dial",
            [],
            "Bare steel and chrome: hue-UNMEASURABLE. Use as untracked scenery only.",
            "medium",
            True,
            "The dial face carries numerals.",
            ["context prop", "scenery only"],
        ),
    ],
)

ROLE_G = (
    "g",
    "fruit_food_item",
    "fruit or food item",
    ["mover", "static", "vanisher"],
    "Food is the cheapest way to make a scene read as a real place, and image models "
    "render it extremely well. The hue comes free and is intrinsic to the object rather "
    "than painted on - a lemon cannot be the wrong yellow. The one gap is cyan, which does "
    "not occur in unprocessed food; see the cyan notes.",
    [
        s(
            "lemon",
            "lemon",
            "70 x 55 mm",
            None,
            "a pebbled rind full of oil glands that catch tiny highlights; a nipple at the stylar "
            "end; a "
            "brown calyx scar at the stem end; a faint green blush where it ripened against a leaf",
            "citrus rind, pith",
            ["yellow"],
            "Yellow only, but an extremely reliable and saturated yellow.",
            "low",
            True,
            "",
            ["mover", "sorting", "counting", "static cluster"],
        ),
        s(
            "navel_orange",
            "navel orange",
            "75-85 mm diameter",
            None,
            "a navel scar at the blossom end showing the secondary fruit; a dimpled rind with a "
            "coarse "
            "gland pattern; a faint equatorial ridge; a scuffed patch from packing",
            "citrus rind, pith",
            ["orange"],
            "Orange only; the canonical saturated orange object.",
            "low",
            True,
            "",
            ["mover", "sorting", "counting", "container entry"],
        ),
        s(
            "green_apple",
            "Granny Smith apple",
            "75 mm diameter",
            None,
            "a deep stem well with a woody stalk; pale lenticel freckles scattered over the skin; "
            "a "
            "waxy sheen that takes a broad soft highlight; an asymmetric shoulder",
            "apple skin, flesh",
            ["green"],
            "A strong, unambiguous green.",
            "low",
            True,
            "",
            ["mover", "sorting", "counting", "topple"],
        ),
        s(
            "bell_pepper",
            "bell pepper",
            "90 x 80 mm",
            None,
            "three or four lobes separated by deep flutes; a woody curled stem in a sunken crown; "
            "a "
            "glossy waxy skin with mirror-sharp highlights along the lobe ridges; a collar at the "
            "shoulder",
            "capsicum skin, flesh",
            ["red", "orange", "yellow", "green"],
            "Red, orange, yellow and green are supermarket standard; purple and chocolate "
            "cultivars "
            "exist but are muddy.",
            "low",
            True,
            "",
            ["mover", "sorting by colour", "counting", "static cluster"],
        ),
        s(
            "cherry_tomato_on_the_vine",
            "cherry tomatoes on the truss",
            "22-28 mm per fruit, truss 150 mm",
            None,
            "a five- or six-point green star calyx on each fruit; a high-gloss skin; the fruits "
            "held on "
            "a ribbed green truss; a faint crease at the shoulder of the larger fruits",
            "tomato skin, green calyx and truss",
            ["red", "orange", "yellow"],
            "Red, orange, yellow and a near-magenta 'black' cultivar.",
            "low",
            True,
            "",
            ["mover", "counting", "one-at-a-time removal", "static cluster"],
        ),
        s(
            "blueberry",
            "blueberry",
            "10-14 mm diameter",
            None,
            "a five-point crown calyx at the blossom end; a powdery waxy bloom over the dark blue "
            "skin "
            "that rubs off where handled; a small stem dimple; a slight flattening at the crown",
            "berry skin with epicuticular wax",
            ["blue"],
            "The only common natural BLUE food. The bloom desaturates it, so specify washed "
            "berries when "
            "the hue is tracked.",
            "low",
            False,
            "12 mm is small - use a heap or a close framing.",
            ["mover", "counting", "vanish (eaten)", "static cluster"],
        ),
        s(
            "french_breakfast_radish",
            "French Breakfast radish",
            "25 x 50 mm",
            None,
            "a magenta shoulder fading abruptly to a white tip; a fine taproot tail; cut "
            "leaf-stalk "
            "stubs at the crown; fine soil in the shoulder ring",
            "radish skin, flesh",
            ["magenta"],
            "One of very few natural MAGENTA foods.",
            "low",
            True,
            "",
            ["mover", "sorting", "counting"],
        ),
        s(
            "macaron",
            "French macaron",
            "35-40 mm diameter x 18 mm (competition spec 3-4 cm)",
            "macaron",
            "two domed shells each with a ruffled 'foot' collar at the base; a ganache or "
            "buttercream "
            "bead squeezed between them; a matte shell with a faint sheen; a hairline crack on one "
            "dome",
            "almond meringue shell, ganache filling",
            ALL,
            "Patisserie colouring covers the full gamut: pistachio green, blue curacao, violet, "
            "raspberry. The best FULL-SPECTRUM food object in the list.",
            "low",
            True,
            "",
            ["mover", "sorting by colour", "grid layout", "counting"],
        ),
        s(
            "gummy_bear",
            "gummy bear",
            "20 x 12 x 8 mm",
            None,
            "a moulded seam around the silhouette; a slightly sticky sheen with a starch-dusted "
            "matte "
            "underside; a translucent body that glows when backlit; a squashed base from the tray",
            "gelatine, glucose syrup, food colour",
            ALL,
            "Confectionery colouring covers the gamut including a blue-raspberry cyan.",
            "low",
            False,
            "20 mm is small - use as a group.",
            ["mover", "sorting by colour", "counting", "vanish"],
        ),
        s(
            "jelly_bean",
            "jelly bean",
            "20 x 13 mm",
            None,
            "a panned hard shell with a satin gloss; a slight flat spot where it rested; a faint "
            "shell "
            "seam; a colour that reads slightly deeper in the shadow half",
            "sugar shell over a gelled centre",
            ALL,
            "Full gamut; the panning gives an even, reliable colour.",
            "low",
            False,
            "Small - use as a group or a close framing.",
            ["sorting by colour", "counting", "mover", "grid layout"],
        ),
        s(
            "iced_butterfly_pea_drink",
            "layered butterfly-pea or blue-spirulina iced drink",
            "glass 70 mm diameter x 150 mm",
            None,
            "a gradient from deep indigo to a bright cyan where citrus has shifted the pH; a stack "
            "of "
            "ice cubes casting caustics; a condensation film beading on the outside; a straw "
            "leaning "
            "against the rim",
            "infusion, ice, glass",
            ["cyan", "blue", "magenta"],
            "THE natural-food answer to the cyan gap: butterfly-pea infusion is cyan-to-indigo and "
            "turns "
            "magenta with acid, so one prop covers three hard hues and gives a reason for the "
            "colour.",
            "medium",
            True,
            "",
            ["colour mixing", "static scenery", "colour source"],
        ),
        s(
            "carrot",
            "carrot",
            "180 x 30 mm at the crown",
            None,
            "fine circumferential growth rings; a pale crown ring where the leaves were cut; a "
            "tapering "
            "tip with lateral rootlet scars; a slightly matte skin that scuffs paler",
            "root skin, flesh",
            ["orange"],
            "Orange (also purple and yellow heritage cultivars).",
            "low",
            True,
            "",
            ["mover", "counting", "sorting", "static"],
        ),
        s(
            "broccoli_floret",
            "broccoli floret",
            "60 mm head x 70 mm stem",
            None,
            "a dense bead cluster reading as fine texture rather than shape; a cut stem showing "
            "the pale "
            "core and a ring of vascular dots; small leaf scars on the stalk; a slightly glaucous "
            "bloom",
            "brassica head and stem",
            ["green"],
            "Green only.",
            "low",
            True,
            "",
            ["mover", "counting", "static cluster"],
        ),
        s(
            "lime_wedge",
            "lime wedge",
            "50 mm fruit, wedge 50 x 20 mm",
            None,
            "a translucent segmented flesh face with visible juice vesicles; a bright white pith "
            "band; a "
            "thin oil-glanded rind; a wet cut face that catches a specular streak",
            "citrus",
            ["green"],
            "A more yellow-green than an apple; distinguishable from it in the same frame.",
            "low",
            True,
            "",
            ["mover", "geometric wedge silhouette", "counting"],
        ),
    ],
)

ROLE_H = (
    "h",
    "fabric_paper_soft_goods",
    "fabric, paper or soft-goods piece",
    ["static", "mover", "mark"],
    "Soft goods are the most hue-reliable objects in the whole vocabulary: dyed textile "
    "and uncoated paper are almost purely diffuse, so the hue blob the gate looks for "
    "survives any lighting. They also drape, which sells 'real' at almost no render cost. "
    "Use them for grounds, cloths and any element that must hold an exact colour.",
    [
        s(
            "wool_felt_square",
            "wool-blend craft felt square",
            "230 x 230 mm (9 in), 1 mm thick",
            None,
            "a cut edge that does not fray, showing a slightly fuzzy fibre fringe; a matte fibrous "
            "surface that eats specular entirely; a soft self-supporting fold; a needle-hole "
            "speckle",
            "wool / rayon blend felt",
            ALL,
            "Craft felt ranges run to 100+ colours including several turquoises - the most "
            "reliable "
            "full-gamut flat material available.",
            "low",
            True,
            "",
            ["ground", "grid cell", "flat mover", "colour match"],
        ),
        s(
            "colour_coded_microfibre_cloth",
            "colour-coded microfibre cleaning cloth",
            "400 x 400 mm",
            "nhs_microfibre",
            "an overlocked hem in matching thread; a split-fibre waffle pile that reads as a fine "
            "regular texture; a slightly matted worn centre; a hanging loop at one corner",
            "polyester/polyamide split microfibre",
            ["red", "yellow", "green", "blue"],
            "The four-colour national cleaning code (red, blue, green, yellow) is a real "
            "convention: it "
            "gives the hue a REASON, which is exactly what the setting clause needs.",
            "low",
            True,
            "",
            ["ground", "flat mover", "sorting by colour", "context prop"],
        ),
        s(
            "origami_kami_square",
            "origami kami paper square",
            "150 x 150 mm, 60 gsm",
            None,
            "a coloured face and a white reverse that flashes at every fold; a razor-cut edge; a "
            "crisp "
            "mountain or valley crease that holds a hard shadow line; a slight cupping across the "
            "sheet",
            "machine-made kami paper",
            ALL,
            "Standard packs are 15-50 colours across the full gamut.",
            "low",
            True,
            "",
            ["grid cell", "flat mover", "folding / state change", "colour match"],
        ),
        s(
            "cotton_bandana",
            "cotton bandana",
            "550 x 550 mm",
            None,
            "a narrow rolled and stitched hem; a fold-creased grid still visible from the packet; "
            "a "
            "printed paisley or a plain dyed field; a slightly bleached patch from washing",
            "cotton poplin",
            ["red", "orange", "yellow", "green", "cyan", "blue", "magenta"],
            "Bandana dye lots are saturated and cover the gamut.",
            "low",
            True,
            "",
            ["ground", "cloth cover", "vanish (covering something)", "flat mover"],
        ),
        s(
            "embroidery_floss_skein",
            "stranded cotton embroidery floss skein",
            "8 m skein, 90 mm long x 12 mm",
            None,
            "two paper bands holding the skein; six loosely twisted strands with a mercerised "
            "sheen; a "
            "loop at one end where the skein doubles back; a slightly fuzzed cut end",
            "mercerised cotton",
            ALL,
            "The full gamut, in 400+ numbered shades.",
            "low",
            False,
            "The paper bands carry numbers (text). Small unless grouped.",
            ["colour ordering", "sorting by colour", "grid layout"],
        ),
        s(
            "grosgrain_ribbon",
            "grosgrain ribbon on a card spool",
            "25 mm wide, spool 50 mm diameter",
            None,
            "a pronounced transverse rib running across the width; a heat-sealed cut end; a slight "
            "curl retained from the spool; a matte face with a faint sheen along the ribs",
            "polyester grosgrain",
            ALL,
            "Full gamut in stock ranges.",
            "low",
            True,
            "",
            ["path / line element", "flat mover", "colour ordering"],
        ),
        s(
            "fat_quarter_quilting_cotton",
            "fat quarter of quilting cotton",
            "460 x 560 mm (18 x 22 in)",
            None,
            "a selvedge stripe with the printer's colour dots along one edge; a pinked or raw cut "
            "edge "
            "shedding a thread; a pressed fold cross; a printed repeat that shifts across the fold",
            "quilting-weight cotton",
            ALL,
            "Quilting ranges are built around saturated solids and cover the gamut.",
            "low",
            True,
            "Selvedge printing carries maker text.",
            ["ground", "cloth cover", "flat mover", "colour match"],
        ),
        s(
            "bunting_pennant",
            "sewn bunting pennant",
            "200 mm wide x 250 mm drop",
            None,
            "a double-sided sewn triangle with a topstitched edge; a folded bias-tape header "
            "carrying "
            "the string; a tip that hangs, twists and catches the light differently front and "
            "back; a "
            "slight puckering at the seam",
            "cotton or polyester with bias tape",
            ALL,
            "Full gamut.",
            "low",
            True,
            "",
            ["geometric triangle silhouette", "one-at-a-time appearance", "static scenery"],
        ),
        s(
            "scouring_sponge",
            "two-layer scouring sponge",
            "150 x 95 x 45 mm",
            None,
            "a green abrasive pad bonded to a yellow foam body with a visible glue line; an "
            "open-cell "
            "face that reads as fine random texture; a compressed dish in the middle; scored "
            "finger grooves",
            "polyurethane foam, nylon abrasive web",
            ["orange", "yellow", "green", "blue"],
            "The yellow/green pairing is near-universal; blue and orange pads exist for different "
            "grades.",
            "low",
            True,
            "",
            ["flat mover", "sorting", "context prop"],
        ),
        s(
            "crepe_paper_streamer",
            "crepe paper streamer",
            "45 mm wide roll, 10 m",
            None,
            "a fine gauffered crimp that stretches and relaxes; torn rather than cut ends; a "
            "slight "
            "waviness where it has been pulled; a matte face that shows the crimp shadow",
            "crepe paper",
            ALL,
            "Party ranges cover the gamut.",
            "low",
            True,
            "",
            ["path / line element", "trail", "static scenery"],
        ),
        s(
            "rolled_yoga_mat",
            "rolled yoga mat",
            "1730 x 610 x 5 mm",
            None,
            "a rolled cylinder that springs slightly open at the free edge; an embossed grip "
            "texture on "
            "one face; a colour-matched carrying strap; compressed dents where knees rest",
            "PVC or TPE foam",
            ALL,
            "Full gamut including teal.",
            "low",
            True,
            "",
            ["ground", "large flat mover", "static scenery"],
        ),
        s(
            "terry_face_cloth",
            "terry face cloth",
            "300 x 300 mm",
            None,
            "a looped pile that reads as a dense soft texture; a flat woven hem band on two edges; "
            "a "
            "darkened patch where it is damp; a slightly crushed pile where folded",
            "cotton terry",
            ALL,
            "Towelling ranges cover the gamut.",
            "low",
            True,
            "",
            ["ground", "cloth cover", "flat mover"],
        ),
        s(
            "coloured_file_folder",
            "coloured manila file folder",
            "320 x 240 mm closed, 10 mm tab",
            None,
            "a scored spine fold that opens slightly; a cut tab on the rear leaf; a slightly "
            "furred cut "
            "edge; a bruised corner from the drawer",
            "coloured manila board",
            ["red", "orange", "yellow", "green", "blue"],
            "Office ranges are strong but slightly chalky; cyan and magenta are rare.",
            "low",
            True,
            "Tab labels are text.",
            ["grid cell", "sorting by colour", "flat mover"],
        ),
    ],
)

ROLE_I = (
    "i",
    "light_source_lamp",
    "light source or lamp",
    ["trail", "static", "mover", "beam"],
    "Families where state is signalled rather than moved - lights coming on one at a time, "
    "an indicator changing, a beam appearing. A lamp is the ONLY object whose hue survives "
    "being small, because it emits rather than reflects: a 20 px lit lens still reads as its "
    "colour where a 20 px painted disc does not. Specify the OFF appearance too, or the "
    "first plate has nowhere to put the unlit lamps.",
    [
        s(
            "panel_mount_pilot_lamp",
            "panel-mount LED pilot lamp",
            "22 mm panel cutout, lens dome approx. 29 mm, body approx. 45 mm deep",
            "iec_indicators",
            "a chromed or matt-black bezel ring clamping the panel; a domed prismatic lens that "
            "scatters "
            "the LED into an even disc; a rear body with screw terminals and a lamp block; a halo "
            "that "
            "washes the bezel and the panel around it when lit",
            "polyamide body, polycarbonate lens, plated bezel",
            ["red", "orange", "yellow", "green", "blue"],
            "IEC 60073 / IEC 60204-1 assign meaning to colour: red = hazard, yellow = abnormal, "
            "green = "
            "normal, blue = mandatory action, white = other. Using the right colour for the right "
            "state "
            "is what makes the panel read as real rather than decorative.",
            "low",
            True,
            "Legend plates beside each lamp are text.",
            ["one-at-a-time lighting", "state indication", "grid of indicators"],
        ),
        s(
            "stack_light_tower",
            "andon stack / tower light",
            "70 mm diameter, 50 mm per segment, 4-5 segments",
            None,
            "stacked translucent segments with a fine vertical fluting; an opaque black spacer "
            "ring "
            "between segments; a domed cap; a tube-mounted base with a cable gland",
            "polycarbonate lenses, ABS spacers",
            ["red", "orange", "yellow", "green", "blue"],
            "Standard stacks are red / amber / green, sometimes with blue and white. The vertical "
            "order "
            "is itself a convention worth honouring.",
            "low",
            True,
            "",
            ["one-at-a-time lighting", "ordered state", "vertical sequence"],
        ),
        s(
            "traffic_signal_head",
            "three-aspect traffic signal head",
            "300 mm (12 in) lens, head approx. 1.1 m tall",
            None,
            "a visored hood over each lens throwing a hard shadow across it; a prismatic or "
            "fresnel lens "
            "face; a hinged door with two latches down the side; a black back-board behind the "
            "head",
            "polycarbonate housing, prismatic lenses",
            ["red", "orange", "green"],
            "Red, amber and green ONLY - and the colours are fixed to their positions, so do not "
            "reassign them.",
            "medium",
            True,
            "",
            ["one-at-a-time lighting", "ordered state", "gating a route"],
        ),
        s(
            "taxiway_edge_light",
            "elevated blue taxiway edge light",
            "FAA L-861T elevated omnidirectional fixture, blue lens",
            "faa_l861t",
            "a die-cast aluminium body with cooling ribs; a frangible coupling at the base that "
            "shears "
            "on impact; a cylindrical blue lens ring emitting in all directions; a base can set "
            "flush "
            "in the pavement",
            "die-cast aluminium, glass or polycarbonate lens",
            ["blue"],
            "The canonical saturated BLUE lamp in a real outdoor setting, and the blue is mandated "
            "rather "
            "than decorative - the strongest 'reason this is blue' in the whole vocabulary.",
            "medium",
            True,
            "",
            ["route edge marking", "one-at-a-time lighting", "path following"],
        ),
        s(
            "glow_stick",
            "chemiluminescent glow stick",
            "150 x 15 mm (6 in)",
            None,
            "a translucent polyethylene tube with a moulded hook end; the internal glass ampoule "
            "visible "
            "before it is snapped; a soft even glow with no hotspot; a lanyard hole through the "
            "cap",
            "polyethylene tube, glass ampoule, oxalate/dye",
            ALL,
            "Sold in the full gamut including aqua; the glow is genuinely uniform, unlike an LED.",
            "low",
            True,
            "",
            ["one-at-a-time lighting", "line / path element", "trail"],
        ),
        s(
            "illuminated_arcade_button",
            "illuminated arcade pushbutton",
            "28 mm bezel, 33 mm mounting hole, 40 mm deep",
            None,
            "a translucent domed plunger over a lamp holder; a snap-in bezel collar with four "
            "legs; a "
            "microswitch body clipped to the rear; a slightly scuffed plunger crown from use",
            "polycarbonate plunger, nylon housing",
            ALL,
            "Arcade button ranges cover the full gamut including cyan.",
            "low",
            True,
            "",
            ["one-at-a-time lighting", "grid of indicators", "state indication"],
        ),
        s(
            "bicycle_rear_light",
            "bicycle rear light",
            "45 x 35 x 25 mm",
            None,
            "a red fresnel lens with concentric ridges; a rubber strap mount with a ladder catch; "
            "a "
            "matte-capped mode button; a hinged USB port flap",
            "ABS body, acrylic lens, silicone strap",
            ["red", "orange", "yellow"],
            "Rear lights are red by law; front lights are white. A narrow but strongly justified "
            "palette.",
            "low",
            True,
            "",
            ["one-at-a-time lighting", "moving light", "route marking"],
        ),
        s(
            "festoon_bulb",
            "lacquered festoon / fairy-light bulb",
            "60 x 30 mm (C9 format)",
            None,
            "a faceted or smooth lacquered glass envelope; a screw base seated in a coloured "
            "socket; a "
            "twisted two-conductor lead; a visible filament or LED board inside the envelope",
            "lacquered glass, brass base, PVC cable",
            ALL,
            "Festoon sets are sold in full-rainbow strings.",
            "low",
            True,
            "",
            ["one-at-a-time lighting", "trail along a line", "static scenery"],
        ),
        s(
            "led_strip_in_channel",
            "LED strip in an aluminium channel",
            "channel 16 x 12 mm, strip 10 mm, LEDs at 16 mm pitch",
            None,
            "an extruded aluminium channel with a frosted snap-in diffuser; visible LED hotspots "
            "through "
            "the diffuser at close range; an end cap with a cable exit; a mounting flange",
            "anodised aluminium, acrylic diffuser, PCB strip",
            ALL,
            "RGB strips render any hue.",
            "low",
            True,
            "",
            ["line / path element", "progressive lighting", "beam"],
        ),
        s(
            "camping_lantern",
            "pressure camping lantern",
            "150 mm tall x 90 mm diameter",
            None,
            "a wire bail handle over a vented cap; a glass globe inside a mesh guard; a base fuel "
            "tank "
            "with a knurled valve knob; a pump plunger at the tank side",
            "steel tank, glass globe, wire guard",
            ["orange", "yellow", "green", "red"],
            "Lantern bodies are green or red by long tradition; the flame itself is a warm "
            "yellow-orange.",
            "medium",
            True,
            "",
            ["static light source", "moving light", "context prop"],
        ),
        s(
            "coloured_glass_votive",
            "tealight in a coloured glass votive",
            "70 mm tall x 60 mm diameter",
            None,
            "a moulded or hand-blown glass cup with a slightly uneven wall; a pooled wax disc with "
            "a "
            "black wick stub; a soot bloom on the upper inside wall; a bright caustic ring on the "
            "table",
            "soda-lime glass, paraffin wax",
            ALL,
            "Votive glass is sold in the full gamut and the flame reads through it.",
            "low",
            True,
            "",
            ["one-at-a-time lighting", "ordered lighting", "static scenery"],
        ),
        s(
            "laser_line_level",
            "cross-line laser level",
            "body 100 x 60 x 60 mm, projected line 1-3 mm wide",
            None,
            "a class-2 diode window behind a glass shroud; a magnetic pivot mount with a detented "
            "head; "
            "a bubble vial on the top plate; a battery hatch with a captive screw",
            "ABS body, glass window",
            ["red", "green"],
            "Laser diodes are red (650 nm) or green (532 nm) - only two hues, but they are the "
            "cleanest "
            "way to render the contract's `beam` element kind.",
            "medium",
            True,
            "The projected line is thin. Under the contract, a beam is drawn as a glow, not placed "
            "as an "
            "object - see the beam gate.",
            ["beam", "drawn line / answer mark", "reference line"],
        ),
        s(
            "neon_tube_loop",
            "bent neon tube, abstract loop",
            "12 mm tube diameter, 400 mm across the loop",
            None,
            "hand-bent glass tubing with visible bend radii; electrode ends sealed into a "
            "supporting "
            "block; a phosphor coating that glows the whole tube evenly; a soft halo on the "
            "backing panel",
            "glass tubing, phosphor, noble gas",
            ALL,
            "Neon and argon-phosphor combinations cover the gamut including cyan.",
            "high",
            True,
            "Neon LETTERING is text - specify an abstract loop, arc or geometric figure.",
            ["beam", "line element", "static scenery", "one-at-a-time lighting"],
        ),
    ],
)

ROLE_J = (
    "j",
    "transparent_optical",
    "transparent or optical element",
    ["static", "beam", "mover"],
    "Refraction, reflection, colour-mixing and lens families - and the one role where the "
    "answer depends on the PHYSICS of the staging. The contract's rule is binding here: a "
    "mixed colour must follow the medium. Subtractive pigment mixing and additive light "
    "mixing give opposite answers, so pick the medium that reproduces the abstract's result "
    "or the variant is wrong no matter how good it looks.",
    [
        s(
            "equilateral_dispersing_prism",
            "equilateral dispersing prism",
            "50 mm sides (Thorlabs stocks 5-50 mm)",
            "thorlabs_prism",
            "polished faces with a fine chamfered arris; a ground frosted face on some stock; an "
            "internal "
            "caustic visible through the body; a dispersed spectrum thrown onto whatever sits "
            "beside it",
            "N-BK7 or F2 glass",
            ALL,
            "The prism is colourless; the SPECTRUM it throws supplies every hue at once, which is "
            "exactly "
            "what a dispersion family needs.",
            "medium",
            True,
            "",
            ["refraction", "beam", "dispersion", "static optical element"],
        ),
        s(
            "plano_convex_lens",
            "mounted plano-convex lens",
            "50.8 mm (2 in) diameter, in a lens tube",
            None,
            "a blackened ground edge; a threaded retaining ring seating the glass; an AR coating "
            "showing "
            "a magenta or green sheen at an angle; a chamfer at both faces",
            "N-BK7 with a broadband AR coating",
            ["green", "magenta"],
            "The coating colour is the only hue; the glass is clear. Track the beam, not the lens.",
            "medium",
            True,
            "",
            ["refraction", "focusing a beam", "static optical element"],
        ),
        s(
            "lighting_gel_sheet",
            "theatrical colour filter (gel) sheet",
            "508 x 610 mm (20 x 24 in) sheet",
            "roscolux",
            "a slightly wavy polyester sheet that never lies quite flat; a clean guillotined edge; "
            "a "
            "spring clip or frame holding one corner; a hot-spot bloom where the lamp sits behind "
            "it",
            "polyester or polycarbonate base with a dyed coating",
            ALL,
            "Manufacturer ranges are built to span the gamut by number, including several distinct "
            "blue-greens - the most controllable full-hue transmissive material there is.",
            "low",
            True,
            "Gel numbers printed in the corner are text.",
            ["additive colour mixing", "beam colouring", "static optical element"],
        ),
        s(
            "cobalt_glass_bottle",
            "coloured glass bottle",
            "230 mm tall x 70 mm diameter",
            None,
            "a mould seam running up both sides to the shoulder; an embossed base ring; a rolled "
            "or "
            "applied lip; a wall that darkens visibly where the glass thickens at the shoulder",
            "soda-lime glass, metal-oxide coloured",
            ["orange", "yellow", "green", "cyan", "blue"],
            "Bottle glass is cobalt blue, emerald and olive green, amber and the yellow-green "
            "'Vaseline' "
            "uranium glass. Red and magenta glass is expensive and rare.",
            "low",
            True,
            "Embossed brand names are text.",
            ["transmission", "colour filtering", "static scenery", "topple"],
        ),
        s(
            "test_tube_of_dyed_solution",
            "test tube of dyed solution",
            "16 x 150 mm tube, liquid column 100 mm",
            None,
            "a rolled rim and a hemispherical base; a curved meniscus at the liquid top; a bubble "
            "train "
            "clinging to the inner wall; a bright caustic cast on the bench behind",
            "borosilicate glass, aqueous dye",
            ALL,
            "Copper sulfate is a textbook CYAN, potassium permanganate a magenta, potassium "
            "dichromate an "
            "orange, nickel sulfate a green. Solution chemistry covers the gamut with a real "
            "reason.",
            "medium",
            True,
            "",
            ["subtractive colour mixing", "transmission", "colour ordering"],
        ),
        s(
            "tinted_cast_acrylic_sheet",
            "tinted cast acrylic sheet",
            "300 x 200 x 3 mm",
            None,
            "a protective film peeling back at one corner; a laser-cut polished edge that glows "
            "brightly "
            "where light pipes along it; a slight bow across the sheet; a chamfered corner",
            "cast PMMA, bulk-dyed",
            ALL,
            "Cast acrylic is sold across the full gamut in both transparent and fluorescent tints.",
            "low",
            True,
            "",
            ["transmission", "overlap / colour mixing", "static structure"],
        ),
        s(
            "stained_glass_panel",
            "leaded stained glass panel piece",
            "100 x 150 x 3 mm",
            None,
            "lead came or copper foil around the edge with visible solder beads at the joints; a "
            "hand-rolled surface with reamy striations; a slight surface bloom from age; putty "
            "residue "
            "in the came",
            "hand-rolled antique glass, lead came, solder",
            ALL,
            "Art glass covers the gamut, cyan and magenta included.",
            "medium",
            True,
            "",
            ["transmission", "colour mixing", "static structure"],
        ),
        s(
            "magnifying_glass",
            "handheld magnifying glass",
            "75 mm lens, 180 mm overall",
            None,
            "a chromed or turned wooden bezel gripping the lens; a shaped handle with a ferrule; "
            "visible "
            "spherical distortion and a dark ring at the lens rim; a bright focused spot below it",
            "crown glass, brass or beech",
            [],
            "Colourless - track the magnified content or the focused spot, not the lens.",
            "low",
            True,
            "",
            ["magnification", "focusing", "context prop"],
        ),
        s(
            "glass_block",
            "prismatic hollow glass block",
            "190 x 190 x 80 mm",
            None,
            "a fluted or prismatic inner face that fractures anything behind it; a frosted mortar "
            "edge; "
            "a hollow seam line around the equator where the two halves are fused; a strong "
            "caustic band "
            "on the floor",
            "pressed soda-lime glass",
            ["green", "cyan"],
            "Mostly clear with a green edge tint from the iron content; coloured blocks exist but "
            "are "
            "specialist.",
            "medium",
            True,
            "",
            ["refraction", "static structure", "wall / barrier"],
        ),
        s(
            "clear_ice_cube",
            "clear ice cube",
            "50 mm cube",
            None,
            "slightly rounded arrises from melting; an internal fracture plane catching light; a "
            "wet "
            "meniscus where it sits; a frosted zone where it has re-frozen",
            "water ice",
            [],
            "No hue. A negative example: a colourless mover is UNMEASURABLE - put the hue in the "
            "liquid "
            "around it instead.",
            "low",
            True,
            "",
            ["melting / vanishing", "refraction", "static scenery"],
        ),
        s(
            "gelatine_block",
            "moulded gelatine block",
            "80 mm cube",
            None,
            "a wobbling translucent body that deforms visibly when touched; a moulded fluted "
            "flank; a wet "
            "sheen on the top; a slightly domed surface from setting",
            "gelatine, water, food colour",
            ALL,
            "Jelly colouring covers the gamut including a blue-raspberry cyan.",
            "low",
            True,
            "",
            ["transmission", "deformation", "colour mixing", "mover"],
        ),
        s(
            "camera_filter",
            "screw-in camera filter",
            "77 mm thread, 6 mm deep ring",
            None,
            "a knurled aluminium ring; an engraved thread designation; coated glass showing a "
            "distinct "
            "colour cast in reflection; a fine dust ring at the seat",
            "optical glass, anodised aluminium ring",
            ["orange", "yellow", "green", "blue", "magenta"],
            "Colour-correction and effect filters cover warm, cool and magenta/green corrections.",
            "low",
            True,
            "Thread markings are text.",
            ["transmission", "colour filtering", "static optical element"],
        ),
        s(
            "beam_splitter_cube",
            "beam-splitter cube",
            "25 mm cube",
            None,
            "two cemented right-angle prisms with a visible diagonal interface; polished faces "
            "with a "
            "black-painted ground side; a bright split of an incident beam into two paths; a "
            "chamfered arris",
            "N-BK7 with a dielectric coating",
            [],
            "Colourless; the value is that it makes one beam become two, which is what a "
            "branching-path "
            "family needs.",
            "high",
            True,
            "",
            ["beam splitting", "branching path", "static optical element"],
        ),
    ],
)

ROLE_K = (
    "k",
    "geometric_silhouette",
    "object whose silhouette is an unambiguous geometric shape",
    ["mover", "static", "mark"],
    "Shape-identification, sorting-by-shape and matching families, where the abstract "
    "object IS a triangle or a hexagon and the natural twin must still be unmistakably that "
    "shape from the camera's angle. Two rules: a shape only reads from the angle it is "
    "designed to read from (a hex nut is a hexagon from above and a slab from the side), and "
    "a shape whose identity depends on fine detail will lose it at 960x640.",
    [
        s(
            "roadside_warning_triangle",
            "folding roadside warning triangle",
            "approx. 430 mm per side (ECE R27 class)",
            None,
            "a hinged folding frame with a sprung latch; a retroreflective face that flares back "
            "at the "
            "camera; a black outer frame around the reflective band; a folding weighted leg base",
            "ABS frame, retroreflective sheeting",
            ["red", "orange"],
            "Red by regulation - the most unambiguous large TRIANGLE object there is, and it comes "
            "with "
            "its own reason to be on a road.",
            "low",
            True,
            "",
            ["triangle", "mover", "static marker"],
        ),
        s(
            "billiards_rack_triangle",
            "billiards rack triangle",
            "approx. 300 mm per side internal, 20 mm section",
            None,
            "an open frame with an inner chamfer to seat the balls; a rounded apex boss; a "
            "lacquered "
            "hardwood or moulded body; scuffs along the inner faces",
            "hardwood or moulded plastic",
            ["red", "orange", "yellow", "green", "blue"],
            "Wooden racks are natural; plastic and powder-coated racks come in saturated colours.",
            "low",
            True,
            "",
            ["triangle", "static frame", "arrangement boundary"],
        ),
        s(
            "hex_nut",
            "hexagonal nut",
            "M20: 30 mm across flats, 16 mm thick (M10: 17 mm across flats)",
            None,
            "six flats meeting at chamfered corners; a chamfered top face around the bore; a flat "
            "washer "
            "face on the underside; a plated finish showing the tool marks from the wrench",
            "zinc-plated or yellow-passivated steel",
            ["yellow", "orange"],
            "Yellow-chromate passivation is a genuinely saturated gold-yellow; anodised aluminium "
            "nuts "
            "cover the gamut but are a niche product.",
            "low",
            True,
            "Grade markings stamped on the face are text.",
            ["hexagon", "mover", "grid cell", "sorting by shape"],
        ),
        s(
            "hexagonal_floor_tile",
            "hexagonal floor tile",
            "200 mm across flats x 8 mm",
            None,
            "six equal edges with a slightly proud arris; a matte glazed face with fired colour "
            "variation tile to tile; a grout line surrounding each tile; an unglazed biscuit edge",
            "glazed porcelain",
            ["red", "orange", "yellow", "green", "cyan", "blue"],
            "Encaustic and glazed hex ranges cover most hues; teal is a standard choice.",
            "low",
            True,
            "",
            ["hexagon", "grid cell", "static ground pattern", "path tile"],
        ),
        s(
            "hexagonal_pencil",
            "hexagonal lacquered pencil",
            "176 x 7 mm across flats",
            None,
            "six lacquered flats that catch six different shades of the same colour; a crimped "
            "ferrule "
            "and an eraser plug; a sharpened conical tip with a bare wood collar; teeth marks near "
            "the ferrule",
            "cedar, lacquer, aluminium ferrule",
            ALL,
            "Pencil lacquer covers the gamut.",
            "low",
            True,
            "Brand and grade printing along the barrel is text.",
            ["hexagon (in cross-section)", "line element", "sorting", "mover"],
        ),
        s(
            "board_game_hex_tile",
            "hexagonal board-game terrain tile",
            "65 mm across flats x 2 mm",
            None,
            "a chamfered card or wood edge; a linen-embossed face texture; a printed illustration; "
            "a "
            "slightly worn corner from shuffling",
            "laminated card or laser-cut plywood",
            ALL,
            "Printed tiles can be any hue; plain laser-cut acrylic covers the gamut.",
            "low",
            True,
            "Printed numbers and icons are text/symbols.",
            ["hexagon", "grid cell", "path tile"],
        ),
        s(
            "star_cookie_cutter",
            "tinplate star cookie cutter",
            "75 mm across the points, 25 mm deep",
            None,
            "a rolled safety rim at the top edge; a soldered or crimped seam at one point; a crisp "
            "five-point silhouette with equal arms; a slight dent in one point from the tin",
            "tinplate, or coloured-coated steel",
            ["red", "orange", "yellow", "green", "blue"],
            "Bare tin is unsaturated; coated and plastic cutters come in saturated primaries.",
            "low",
            True,
            "",
            ["star", "mover", "sorting by shape", "mark stencil"],
        ),
        s(
            "carambola_slice",
            "starfruit (carambola) slice",
            "60 mm across the points, 6 mm thick",
            None,
            "five ribbed points radiating from a small seed pocket; a translucent flesh that glows "
            "when "
            "backlit; a waxy yellow rind band around each point edge; a wet cut face",
            "carambola fruit",
            ["yellow", "green"],
            "The only natural five-point star in the vocabulary - a genuinely elegant answer when "
            "the "
            "abstract shape is a star and the family needs a food domain.",
            "low",
            True,
            "",
            ["star", "mover", "sorting by shape", "counting"],
        ),
        s(
            "plastic_star_confetti",
            "plastic star confetti / table scatter",
            "15 mm across the points, 0.3 mm thick",
            None,
            "a die-cut five-point silhouette; a metallised or matte face with a curled edge; a "
            "slight "
            "cup from the punch; a bright specular flash on the metallised stock",
            "metallised PET or coated card",
            ALL,
            "Full gamut in both matte and metallic.",
            "low",
            False,
            "15 mm is far too small alone; only usable as a scatter.",
            ["star", "scatter", "trail markers"],
        ),
        s(
            "tile_spacer_cross",
            "cross-shaped tile spacer",
            "2, 3 or 5 mm joint width; arms approx. 25 mm tip to tip",
            "tile_spacer",
            "four equal arms meeting at a moulded centre boss; a slight draft taper on each arm; a "
            "mould "
            "gate nub on one face; chamfered arm tips for insertion",
            "HDPE",
            ["red", "orange", "yellow", "green", "blue"],
            "Manufacturers colour-code spacers by joint width, so a mixed handful is naturally "
            "multi-hued AND explains itself.",
            "low",
            False,
            "25 mm is small; use a handful or a close framing. This is the cleanest CROSS "
            "silhouette "
            "available.",
            ["cross", "grid intersection marker", "sorting by size", "scatter"],
        ),
        s(
            "safe_condition_cross_sign",
            "first-aid / safe-condition cross sign",
            "150 x 150 mm panel, cross arms 40 mm wide",
            None,
            "a Greek cross with four equal arms on a contrasting panel; radiused panel corners; "
            "two "
            "countersunk mounting screws; a slight gloss on the printed face",
            "photoluminescent rigid PVC or aluminium",
            ["green", "red"],
            "ISO 7010 safe-condition signs are GREEN with a white cross; first-aid crosses are "
            "also red "
            "on white. Two saturated hues with a reason.",
            "low",
            True,
            "Most real signage carries wording - specify the symbol alone.",
            ["cross", "static marker", "answer mark"],
        ),
        s(
            "square_beer_mat",
            "square pulpboard coaster",
            "95 x 95 x 1.5 mm",
            None,
            "a compressed pulpboard edge showing the fibre; a slightly domed face from the press; "
            "a "
            "chamfered arris; a ring stain and a damp-softened corner",
            "pulpboard",
            ALL,
            "Printed coasters can be any hue; blanks come dyed in a narrower range.",
            "low",
            True,
            "Printed branding is text.",
            ["square", "grid cell", "flat mover"],
        ),
        s(
            "round_wooden_playing_counter",
            "turned wooden playing counter",
            "25 mm diameter x 6 mm",
            None,
            "a turned disc with a slightly domed face; a chamfered edge; end grain visible on the "
            "rim; "
            "a painted face over a bare-wood rim",
            "beech, water-based paint",
            ALL,
            "Board-game component ranges cover the gamut.",
            "low",
            False,
            "Small; use in groups.",
            ["circle", "counter", "grid cell", "sorting"],
        ),
        s(
            "equilateral_sandwich_half",
            "diagonally cut sandwich half",
            "approx. 110 x 110 x 40 mm triangle",
            None,
            "a clean diagonal cut showing the filling in section; two crusted edges and one cut "
            "edge; a "
            "slight compression at the cut from the knife; a visible bread crumb structure",
            "bread, filling",
            ["red", "orange", "yellow", "green"],
            "The FILLING supplies the hue; the bread does not. A good triangle when the family "
            "needs a "
            "kitchen domain.",
            "low",
            True,
            "",
            ["triangle", "mover", "counting", "sorting by shape"],
        ),
    ],
)

ROLE_L = (
    "l",
    "sequential_marker",
    "markers that appear one at a time",
    ["trail", "mark", "late"],
    "The contract's `trail` and `mark` element kinds: path dots, lit lights, drawn lines, "
    "pins going into a board. These are the highest-risk elements in the whole pipeline "
    "because they do not exist in the first plate at all - they are stamped or drawn into "
    "the final plate and then gated on coverage. Choose one whose deposit is DENSE and "
    "COMPACT: a chalk smudge with a soft halo fails a 50 % coverage gate that a piped icing "
    "bead passes.",
    [
        s(
            "survey_stake_flag",
            "survey / utility marking stake flag",
            "flag 102 x 127 mm (4 x 5 in) on a 533 mm (21 in) wire staff",
            "stake_flag",
            "a heat-sealed vinyl flag folded and crimped around the wire; a wrinkled fly edge that "
            "catches the wind; a bent staff where it was pushed in; a fluorescent face that stays "
            "saturated even in shade",
            "PVC flag, high-carbon steel wire",
            ALL,
            "The APWA Uniform Color Code assigns eight colours to eight services - red electric, "
            "yellow "
            "gas, orange comms, blue potable water, green sewer, purple reclaimed water, pink "
            "survey, "
            "white proposed excavation. Seven saturated hues with a documented, visible REASON to "
            "be "
            "placed one at a time along a route. The single best marker in this vocabulary.",
            "low",
            True,
            "",
            ["trail along a route", "one-at-a-time placement", "path marking"],
        ),
        s(
            "map_push_pin",
            "map push pin",
            "10 mm dome head x 25 mm pin",
            None,
            "a glossy moulded dome with a sprue mark at the crown; a slight neck where the head "
            "meets "
            "the steel; a shadow ring cast on the board around it; a dimple in the cork where it "
            "entered",
            "polystyrene head, steel pin",
            ALL,
            "Push-pin packs are full-gamut.",
            "low",
            False,
            "10 mm is small; use a dense trail or a close framing.",
            ["trail on a map", "one-at-a-time placement", "grid marker"],
        ),
        s(
            "colour_coding_label_dot",
            "self-adhesive colour-coding label dot",
            "19 mm (3/4 in) diameter",
            None,
            "a matte paper face with a die-cut circle edge; a slightly lifted arc where it did not "
            "seat; "
            "a faint backing sheen at the rim; a fingerprint burnish at the centre",
            "coated paper with permanent adhesive",
            ["red", "orange", "yellow", "green", "blue"],
            "Office ranges are red/yellow/green/blue/orange; specialist ranges add more.",
            "low",
            False,
            "Small; works as a trail, not as a single mark.",
            ["trail", "one-at-a-time placement", "grid marker", "answer mark"],
        ),
        s(
            "piped_icing_bead",
            "piped royal-icing bead line",
            "6 mm bead width, any length",
            None,
            "a star-tip ridge running the length of the bead; a thicker start blob and a drawn-out "
            "tail; "
            "a satin sheen that dulls as it sets; a slight flattening where it settles",
            "royal icing with gel colour",
            ALL,
            "Gel colours cover the gamut. The deposit is DENSE and has a hard edge, which is "
            "exactly what "
            "the mark gate's 50 % coverage rule wants - far safer than chalk or spray.",
            "low",
            True,
            "",
            ["answer mark", "drawn line", "trail of dots"],
        ),
        s(
            "chalk_line_on_slate",
            "chalk stroke on slate",
            "8-12 mm stroke width",
            None,
            "a granular deposit heavier where the stroke began; a soft dust halo at the edges; a "
            "broken "
            "centre where the board's texture skipped; a dust line collecting at the bottom of the "
            "board",
            "calcium sulfate chalk on slate",
            ["red", "orange", "yellow", "green", "blue", "magenta"],
            "Coloured chalk is saturated in the pan but deposits pale and dusty. Flagged as a RISK "
            "for "
            "the mark gate: the soft halo spills beyond the abstract mark's pixels.",
            "low",
            True,
            "Anything written is text - specify a stroke, not a word.",
            ["answer mark", "drawn line", "path marking"],
        ),
        s(
            "locate_spray_paint_mark",
            "inverted-marking-paint locate mark",
            "40-60 mm stroke on asphalt or turf",
            None,
            "an overspray fringe fading at the stroke edge; a slightly wet sheen when fresh; a "
            "dash, "
            "arrow or cross-hatch stroke made in one pass; the aggregate texture showing through",
            "solvent or water-based inverted marking paint",
            ALL,
            "Same APWA colour code as the flags. Wider and denser than chalk, so it survives the "
            "coverage "
            "gate better, but the overspray fringe still spills - keep the stroke fat.",
            "low",
            True,
            "Locate marks usually carry lettering - specify plain strokes only.",
            ["answer mark", "path marking", "trail"],
        ),
        s(
            "glass_head_sewing_pin",
            "glass-head sewing pin",
            "38 mm pin, 3 mm glass head",
            None,
            "a tiny coloured glass bead fused onto a steel shaft; a bright pinpoint specular on "
            "the "
            "bead; a slight bend in a used pin; a puckering of the fabric where it entered",
            "steel shaft, soda-lime glass head",
            ALL,
            "Full gamut in pin assortments.",
            "low",
            False,
            "3 mm is far too small to gate. Scatter only.",
            ["trail on fabric", "one-at-a-time placement"],
        ),
        s(
            "golf_tee",
            "golf tee pushed into turf",
            "70 mm long, 10 mm cup",
            None,
            "a cupped head with a shallow rim; a tapered shaft with a moulded seam; a grass stain "
            "at the "
            "ground line; a slight lean from the last strike",
            "moulded plastic or painted birch",
            ALL,
            "Tee packs are full-gamut.",
            "low",
            False,
            "Thin; only reads as a row or in close framing.",
            ["trail on turf", "one-at-a-time placement", "path marking"],
        ),
        s(
            "cribbage_peg",
            "cribbage peg in a board hole",
            "20 mm long x 3 mm shaft, 5 mm head",
            None,
            "a turned head over a tapered shaft; a countersunk hole ring in the board; a polished "
            "sheen "
            "from being handled; a pair of pegs marking current and previous score",
            "turned brass, wood or moulded plastic",
            ["red", "orange", "yellow", "green", "blue"],
            "Peg sets are usually two or three colours per board.",
            "low",
            False,
            "Small; only reads in a dense track of holes.",
            ["ordered trail", "one-at-a-time placement", "grid marker"],
        ),
        s(
            "pegboard_light_peg",
            "translucent light-board peg",
            "8 mm diameter x 20 mm",
            None,
            "a translucent conical peg that lights from below; a flanged head sitting proud of the "
            "board; a moulded grip ring; a glow that spreads slightly into the black board around "
            "it",
            "translucent polystyrene over a backlight",
            ALL,
            "Full gamut, and because it EMITS it stays legible at a size where a reflective marker "
            "would "
            "not - the exception to the small-object rule.",
            "low",
            True,
            "",
            ["trail", "grid marker", "one-at-a-time lighting", "answer mark"],
        ),
        s(
            "bingo_dauber_blot",
            "bingo dauber ink blot",
            "20 mm dot",
            None,
            "a wet ink disc with a darker rim where it pooled; a soft bleed halo into the paper; a "
            "circular foam-tip ring impression; a slight cockling of the paper under it",
            "water-based dauber ink on card",
            ["red", "orange", "yellow", "green", "blue", "magenta"],
            "Dauber ranges are saturated; the bleed halo is a mark-gate risk, as with chalk.",
            "low",
            True,
            "",
            ["answer mark", "grid marker", "one-at-a-time placement"],
        ),
        s(
            "magnetic_whiteboard_dot",
            "magnetic whiteboard dot",
            "20 mm diameter x 1 mm",
            None,
            "a flexible magnetic disc with a matte printed face; a die-cut edge; a hairline gap "
            "where it "
            "does not sit flat; a soft shadow on the glossy board",
            "flexible ferrite magnet with a vinyl face",
            ALL,
            "Planning-magnet sets are full-gamut.",
            "low",
            False,
            "Small; works as a set on a board.",
            ["grid marker", "one-at-a-time placement", "trail"],
        ),
        s(
            "kolam_powder_dot",
            "rangoli / kolam powder dot",
            "20-30 mm mound",
            None,
            "a loose pigment mound with a soft grain edge; a faint pour trail from the fingertips; "
            "a "
            "slightly flattened crown; the ground texture showing at the fringe",
            "coloured rice flour or limestone powder",
            ALL,
            "Rangoli powders are intensely saturated across the gamut and the practice supplies "
            "the "
            "reason for dots appearing one at a time along a pattern.",
            "low",
            True,
            "The soft grain edge is a mark-gate risk; specify tight dense mounds.",
            ["trail", "one-at-a-time placement", "answer mark", "path marking"],
        ),
    ],
)


def surf(key, name, material, colour, light, notes, hue_conflicts):
    return {
        "key": key,
        "name": name,
        "material": material,
        "colour": colour,
        "light_behaviour": light,
        "notes": notes,
        "hue_conflicts": hue_conflicts,
    }


SURFACES = [
    surf(
        "white_laminate_worktop",
        "white laminate kitchen worktop",
        "melamine-faced chipboard with a postformed front edge",
        "cool white, faintly grey",
        "a broad soft sheen with no mirror image; shows every crumb and scratch at a grazing angle",
        "The closest natural analogue to the abstract white background, which makes it the "
        "lowest-risk ground for a first port of a white-background family.",
        [],
    ),
    surf(
        "maple_butcher_block",
        "end-grain maple butcher block",
        "laminated hard maple, oiled",
        "warm honey with darker glue seams",
        "satin; the oil lifts the grain so light reads as a fine directional streak",
        "Block seams give a subtle grid that helps a viewer read scale without drawing a grid.",
        ["orange", "yellow"],
    ),
    surf(
        "honed_black_granite",
        "honed black granite counter",
        "honed granite with mica flecks",
        "near-black with silver flecks",
        "almost no specular; a chalky bloom where dust settles; tiny mica pinpoints",
        "Maximum contrast against any saturated object; the single best ground for hue-gated work.",
        [],
    ),
    surf(
        "carrara_marble_slab",
        "honed Carrara marble pastry slab",
        "honed marble",
        "cool white with grey veining",
        "a cool diffuse bounce; a faint translucency at the chipped arris",
        "The veining is organic and will not be mistaken for a drawn line.",
        [],
    ),
    surf(
        "stainless_prep_table",
        "stainless steel prep table",
        "304 stainless, #4 brushed finish",
        "neutral steel grey",
        "anisotropic streak highlights along the brush grain; blows out badly under a hard key",
        "Bounce the light or the top becomes a white field. Reflects coloured objects as smeared "
        "streaks that can confuse a hue blob test.",
        [],
    ),
    surf(
        "esd_bench_mat",
        "green ESD anti-static bench mat",
        "dissipative two-layer rubber",
        "mid-green, sometimes blue",
        "almost purely diffuse; kills specular entirely",
        "Superb hue stability, but it OWNS its hue - never stage a green mover on a green mat.",
        ["green", "cyan"],
    ),
    surf(
        "haccp_cutting_board",
        "colour-coded HDPE cutting board",
        "high-density polyethylene",
        "red, blue, green, yellow, brown or white per the HACCP code",
        "matte with a fine knife-hatch texture that scatters; no highlight",
        "The colour code (red raw meat, blue raw fish, green produce, yellow poultry, white dairy, "
        "brown cooked) gives the ground a reason to be that colour.",
        ["red", "blue", "green", "yellow"],
    ),
    surf(
        "self_healing_cutting_mat",
        "self-healing cutting mat",
        "three-ply PVC",
        "dark green or grey with a printed grid",
        "flat matte; the printed grid stays legible at any angle",
        "WARNING: the grid is a field of thin printed lines. Do not use under a family whose "
        "abstract has drawn structure - the gate may key on the mat.",
        ["green"],
    ),
    surf(
        "black_epoxy_lab_bench",
        "cast epoxy resin laboratory bench",
        "cast phenolic epoxy resin",
        "matte charcoal",
        "drinks light; a faint sheen only at grazing angles",
        "The lab-standard dark ground; excellent for glassware and lit indicators.",
        [],
    ),
    surf(
        "beech_lab_bench",
        "solid beech workbench top",
        "oiled solid beech",
        "warm pale brown",
        "satin with a visible ray fleck; light pools along the grain",
        "Reads instantly as a workshop.",
        ["orange", "yellow"],
    ),
    surf(
        "cork_noticeboard",
        "pressed cork noticeboard",
        "pressed cork granules on hardboard",
        "warm tan, mottled",
        "fully matte with a fine granular micro-shadow",
        "The natural home for pins and flags appearing one at a time.",
        ["orange"],
    ),
    surf(
        "felt_desk_blotter",
        "wool felt desk blotter",
        "thick wool felt",
        "charcoal, olive or oxblood",
        "total diffuse; absolutely no highlight",
        "The most hue-neutral soft ground; ideal when the movers must carry all the colour.",
        [],
    ),
    surf(
        "kraft_paper_roll",
        "kraft paper roll on a bench",
        "90 gsm unbleached kraft",
        "mid brown with fibre fleck",
        "matte with a slight roll curl catching a soft gradient",
        "Cheap to render, reads as a packing or craft bench.",
        ["orange"],
    ),
    surf(
        "cartridge_paper",
        "cold-press cartridge / watercolour paper",
        "cotton rag paper",
        "warm white",
        "raking light reveals the tooth as a fine random relief",
        "The right ground for drawn answer marks - paint and ink sit on it convincingly.",
        [],
    ),
    surf(
        "slate_chalkboard",
        "honed slate chalkboard",
        "honed slate",
        "near-black with chalk ghosting",
        "matte; old chalk leaves a faint grey bloom that catches light",
        "The natural ground for a chalk `mark` element.",
        [],
    ),
    surf(
        "porcelain_whiteboard",
        "porcelain-enamel whiteboard",
        "vitreous enamel on steel",
        "bright white",
        "high gloss; mirrors the lighting rig badly",
        "Avoid a direct key. Marker strokes sit ON it with a visible bead edge, which the mark "
        "gate likes.",
        [],
    ),
    surf(
        "perforated_pegboard",
        "powder-coated perforated pegboard",
        "powder-coated steel or hardboard",
        "grey, white or a saturated powder coat",
        "matte with a regular field of dark holes",
        "The hole grid is regular structure - useful when the abstract HAS a grid, risky when it "
        "does not.",
        [],
    ),
    surf(
        "melamine_cafeteria_tray",
        "melamine cafeteria tray",
        "melamine-formaldehyde",
        "saturated red, green, blue or amber",
        "semi-gloss; the rolled lip catches a clean rim highlight",
        "A tray bounds the action, which helps a top-down camera.",
        ["red", "green", "blue"],
    ),
    surf(
        "anodised_sheet_pan",
        "anodised aluminium sheet pan",
        "anodised aluminium",
        "matte silver-grey",
        "a broad soft highlight; slight warping shows as a lazy light band",
        "Neutral and bounded - a good tray for small coloured objects.",
        [],
    ),
    surf(
        "enamel_baking_tray",
        "speckled enamel baking tray",
        "vitreous enamel on pressed steel",
        "black-blue with white speckle",
        "small hard specular pinpoints in the speckles over a dark matte field",
        "Dark ground with texture; good contrast without being featureless.",
        [],
    ),
    surf(
        "bamboo_board",
        "laminated bamboo serving board",
        "laminated bamboo strips, oiled",
        "straw gold with darker node lines",
        "satin; a strong parallel linear grain",
        "The linear grain is directional - align it away from any abstract line the gate reads.",
        ["yellow", "orange"],
    ),
    surf(
        "billiard_baize",
        "worsted billiard cloth",
        "worsted wool cloth",
        "championship green or tournament blue",
        "wholly diffuse; the nap direction reads as a soft band across the table",
        "Iconic and instantly legible, but it OWNS green or blue.",
        ["green", "blue", "cyan"],
    ),
    surf(
        "card_table_baize",
        "napped card-table felt",
        "napped wool felt",
        "burgundy, forest green or navy",
        "diffuse with a faint sheen along the nap",
        "A bounded play surface with an obvious reason for chips and cards.",
        ["red", "green", "blue"],
    ),
    surf(
        "astroturf",
        "artificial turf",
        "polyethylene monofilament with rubber crumb infill",
        "mid green with a yellow thatch",
        "a directional sheen along the pile; crumb infill sparkles at grazing light",
        "Outdoor without weather risk.",
        ["green"],
    ),
    surf(
        "concrete_garage_floor",
        "power-floated concrete floor",
        "power-floated concrete",
        "warm grey with oil ghosts",
        "matte, with a slight polish sheen in the traffic lanes",
        "The default industrial ground; extremely cheap to render convincingly.",
        [],
    ),
    surf(
        "polished_terrazzo",
        "polished terrazzo floor",
        "cement terrazzo with marble chips",
        "pale grey with multi-colour chips",
        "a wet-look gloss that reflects objects as a soft vertical smear",
        "The reflection doubles every object - check the gate does not count the reflection as a "
        "second blob.",
        [],
    ),
    surf(
        "encaustic_tile_floor",
        "encaustic cement tile floor",
        "pigmented cement tiles",
        "ochre, teal and off-white patterning",
        "fully matte, chalky, no highlight at all",
        "A patterned ground that is unmistakably a floor, not a diagram.",
        ["cyan", "orange"],
    ),
    surf(
        "riven_slate_paving",
        "riven slate paving",
        "riven slate slabs",
        "blue-grey with rust banding",
        "cleft facets catch specular in irregular patches",
        "Outdoor, textured, dark - strong contrast for saturated objects.",
        [],
    ),
    surf(
        "oak_parquet",
        "herringbone oak parquet",
        "oak blocks with a satin lacquer",
        "mid brown",
        "a soft sheen band running along each block, alternating with the herringbone",
        "The herringbone is regular structure - a mild risk near grid families.",
        ["orange"],
    ),
    surf(
        "vinyl_safety_flooring",
        "homogeneous vinyl safety flooring",
        "vinyl with quartz aggregate",
        "mid grey, blue or sand",
        "matte with a fine embedded sparkle",
        "Institutional and neutral; renders cheaply.",
        [],
    ),
    surf(
        "woven_jute_rug",
        "woven jute rug",
        "woven jute",
        "natural straw",
        "no specular; the weave casts a coarse regular micro-shadow",
        "Warm and domestic; the weave is coarse enough to read at 960x640.",
        ["yellow"],
    ),
    surf(
        "linen_tablecloth",
        "washed linen tablecloth",
        "washed linen",
        "off-white, indigo or ochre",
        "soft fold shadows with a slight slub sheen where the yarn thickens",
        "Drape sells 'real' at essentially zero render cost.",
        [],
    ),
    surf(
        "waxed_canvas_tool_roll",
        "waxed canvas tool roll, unrolled",
        "waxed cotton duck",
        "olive or tan",
        "a waxy semi-sheen concentrated along the creases",
        "Bounds a row of tools and explains why they are laid out.",
        [],
    ),
    surf(
        "corrugated_cardboard",
        "corrugated cardboard sheet",
        "double-wall kraft board",
        "tan with a paler liner",
        "matte; the cut edge shows the flutes as a row of dark arcs",
        "Reads as packing or a workshop offcut; extremely cheap.",
        ["orange"],
    ),
    surf(
        "foam_packing_insert",
        "die-cut foam packing insert",
        "cross-linked PE foam",
        "charcoal, blue or black",
        "completely matte; the cut cells read as a fine speckle",
        "Bounded compartments with an obvious purpose - a natural sorting ground.",
        [],
    ),
    surf(
        "seamless_backdrop_paper",
        "photographic seamless backdrop paper",
        "heavyweight backdrop paper sweep",
        "mid grey, white or a saturated colour",
        "a smooth continuous gradient falloff with no horizon line",
        "The most controllable ground: no corner, no texture, no competing structure. Use when "
        "the abstract's background is featureless and everything must ride on the objects.",
        [],
    ),
    surf(
        "beach_sand",
        "damp beach sand",
        "quartz sand",
        "warm pale grey-gold",
        "grain sparkle at grazing light; footprints hold a crisp shadow",
        "Outdoor; the surface records where objects have been, which can be a help or a leak.",
        ["yellow"],
    ),
    surf(
        "pea_gravel",
        "pea gravel bed",
        "rounded aggregate",
        "mixed grey, tan and rust",
        "heavy micro-shadowing; no coherent highlight",
        "Visually busy - avoid under small objects.",
        [],
    ),
    surf(
        "light_table",
        "opal acrylic light table",
        "backlit opal acrylic",
        "self-luminous white",
        "a perfectly even emissive field; silhouettes anything opaque",
        "Use ONLY for the transparent/optical role: it turns an opaque mover into a black "
        "silhouette and makes it hue-UNMEASURABLE.",
        [],
    ),
    surf(
        "bamboo_rolling_mat",
        "bamboo sushi rolling mat",
        "bamboo slats on cotton string",
        "straw gold",
        "each slat catches its own highlight, giving a strong parallel line pattern",
        "WARNING: a ruled line field. Same risk as the cutting mat.",
        ["yellow"],
    ),
]


def setting(key, name, activity, why_objects, indoor, props):
    return {
        "key": key,
        "name": name,
        "named_activity": activity,
        "why_the_objects_are_there": why_objects,
        "indoor_outdoor": indoor,
        "context_props": props,
    }


SETTINGS = [
    setting(
        "electronics_repair_bench",
        "electronics repair bench",
        "reworking a board under a magnifier lamp",
        "components and colour-coded parts are laid out in order of assembly",
        "indoor",
        ["magnifier lamp on an arm", "solder spool", "parts tray", "anti-static wrist strap"],
    ),
    setting(
        "ceramics_studio",
        "ceramics studio bench",
        "laying out glaze test tiles before a firing",
        "each tile is a recorded glaze trial waiting to be compared",
        "indoor",
        ["glaze buckets", "hake brush", "kiln shelf", "wire cutter"],
    ),
    setting(
        "print_shop",
        "screen-print shop",
        "mixing a spot colour on the ink slab",
        "swatches and ink pots are being matched to a target",
        "indoor",
        ["palette knife", "ink tins", "squeegee", "drying rack"],
    ),
    setting(
        "tailors_cutting_room",
        "tailor's cutting room",
        "laying a paper pattern onto cloth",
        "pattern weights and pins hold the layout while it is checked",
        "indoor",
        ["tracing wheel", "tailor's chalk", "pin cushion", "shears"],
    ),
    setting(
        "bakery_prep_table",
        "bakery prep table",
        "piping decoration onto a tray of shells",
        "the piped bead is the work in progress",
        "indoor",
        ["piping bags", "cooling rack", "dredger", "bench scraper"],
    ),
    setting(
        "barista_station",
        "espresso bar station",
        "dialling in a new coffee",
        "capsules, cups and a shot glass are staged for a tasting",
        "indoor",
        ["tamper", "knock box", "scales", "milk jug"],
    ),
    setting(
        "potting_shed",
        "potting shed bench",
        "pricking out seedlings into cells",
        "trays and pots are queued in the order they will be filled",
        "indoor",
        ["dibber", "seed packets face-down", "watering can", "compost heap"],
    ),
    setting(
        "pool_hall",
        "pool hall table",
        "racking up for a break",
        "the balls are being arranged before the shot",
        "indoor",
        ["rack triangle", "chalk cube", "cue rest", "low pendant shade"],
    ),
    setting(
        "bowling_pin_deck",
        "bowling alley pin deck",
        "resetting after a frame",
        "the pins stand in the spotted triangle waiting for the ball",
        "indoor",
        ["ball return", "approach dots", "pinsetter shroud", "lane oil sheen"],
    ),
    setting(
        "model_railway_club",
        "model railway club layout",
        "testing a newly laid loop",
        "the locomotive is being run in around the new curve",
        "indoor",
        ["controller", "track gauge", "scenic foam", "ballast tray"],
    ),
    setting(
        "slot_car_club",
        "slot car club track",
        "a club race heat",
        "cars are being staged on the grid before a heat",
        "indoor",
        ["lap counter (no digits visible)", "controllers on hooks", "tyre truer", "pit board"],
    ),
    setting(
        "bike_workshop",
        "bicycle workshop",
        "truing a wheel on the stand",
        "tools and small parts sit in trays beside the stand",
        "indoor",
        ["truing stand", "spoke keys", "degreaser bottle", "wheel hung on the wall"],
    ),
    setting(
        "fabrication_shop",
        "metal fabrication shop",
        "setting out a weld on the bench",
        "clamps and squares hold the parts where they will be joined",
        "indoor",
        ["F-clamps", "welding screen", "wire brush", "chalk-marked offcuts"],
    ),
    setting(
        "school_chemistry_lab",
        "school chemistry lab",
        "running a titration",
        "the tubes and flasks hold the solutions being compared",
        "indoor",
        ["burette stand", "conical flask", "wash bottle", "tile under the flask"],
    ),
    setting(
        "optics_bench_lab",
        "optics laboratory bench",
        "aligning a beam through a prism",
        "each optic sits on a post at a measured height along the rail",
        "indoor",
        ["breadboard with tapped holes", "post holders", "iris", "beam card"],
    ),
    setting(
        "pharmacy_dispensary",
        "pharmacy dispensary",
        "counting tablets on the triangle tray",
        "the counting tray and vials are the work surface",
        "indoor",
        ["counting spatula", "amber vials", "label printer (off)", "shelf of stock bottles"],
    ),
    setting(
        "parcel_sorting_room",
        "parcel sorting room",
        "sorting the day's post into pigeonholes",
        "each item is going into a numbered slot",
        "indoor",
        ["franking machine", "roll cage", "elastic band ball", "sack trolley"],
    ),
    setting(
        "warehouse_pick_face",
        "warehouse pick face",
        "picking an order to a tote",
        "the totes and bins are the destinations",
        "indoor",
        ["pallet racking", "pick trolley", "shrink wrap roll", "floor line marking"],
    ),
    setting(
        "recycling_picking_line",
        "materials recycling picking line",
        "hand-sorting at the belt",
        "items are being routed to the correct chute by colour and material",
        "indoor",
        ["conveyor belt", "chute mouths", "gloves on a rail", "dust extraction hood"],
    ),
    setting(
        "nursery_classroom",
        "nursery classroom carpet",
        "a shape-sorting activity",
        "the shapes and trays are laid out for the child to match",
        "indoor",
        ["low table", "storage tubs", "carpet squares", "book box"],
    ),
    setting(
        "primary_art_room",
        "primary school art room",
        "a colour-mixing lesson",
        "paint pots, palettes and brushes are set out per place",
        "indoor",
        ["drying rack", "aprons on hooks", "water pots", "newspaper on the table"],
    ),
    setting(
        "architecture_studio",
        "architecture studio",
        "reviewing a massing model",
        "blocks stand in for buildings on a base board",
        "indoor",
        ["rolled drawings", "scale rule", "desk lamp", "foamboard offcuts"],
    ),
    setting(
        "jewellers_bench",
        "jeweller's bench",
        "setting stones at the bench pin",
        "stones and findings are laid out on the bench skin",
        "indoor",
        ["bench pin", "leather bench skin", "ring mandrel", "loupe"],
    ),
    setting(
        "farmers_market_stall",
        "farmers market stall",
        "weighing produce for a customer",
        "produce is graded into crates and trays on the stall",
        "outdoor",
        ["balance scales", "wooden crates", "awning", "chalkboard price slate (blank)"],
    ),
    setting(
        "cocktail_bar",
        "cocktail bar station",
        "building a layered drink",
        "bottles and glassware are staged in pouring order",
        "indoor",
        ["jigger", "bar spoon", "ice well", "citrus press"],
    ),
    setting(
        "campsite_pitch",
        "campsite camp kitchen",
        "cooking at the pitch",
        "enamelware and utensils are set out on the table",
        "outdoor",
        ["camp stove", "gas canister", "folding table", "guy lines"],
    ),
    setting(
        "rooftop_allotment",
        "rooftop allotment",
        "watering the beds",
        "pots and trays are grouped along the bed edge",
        "outdoor",
        ["watering can", "raised bed timber", "water butt", "bamboo canes"],
    ),
    setting(
        "municipal_depot",
        "municipal works depot yard",
        "loading a locate kit before a dig",
        "marking flags and paint are being loaded in service-colour order",
        "outdoor",
        ["flag bundles", "marking paint applicator", "cable locator", "flatbed van"],
    ),
    setting(
        "construction_setting_out",
        "construction site setting out",
        "flagging a service run",
        "flags are being placed along a surveyed line",
        "outdoor",
        ["total station on a tripod", "ranging rod", "spray paint can", "spoil heap"],
    ),
    setting(
        "road_lane_closure",
        "road maintenance lane closure",
        "laying cones to the taper",
        "cones are being set out one at a time along the taper",
        "outdoor",
        ["cone stack in the van", "arrow board (no text)", "hi-vis jacket on a hook", "kerb line"],
    ),
    setting(
        "airfield_apron",
        "airfield apron at dusk",
        "marshalling an aircraft to stand",
        "the edge lights define the taxi route",
        "outdoor",
        ["stand line paint", "chocks", "GPU cart", "windsock"],
    ),
    setting(
        "canal_lock",
        "canal lock",
        "working a narrowboat through",
        "the boat follows the channel through the lock",
        "outdoor",
        ["lock gate beam", "windlass", "mooring bollard", "towpath"],
    ),
    setting(
        "golf_practice_green",
        "golf practice green",
        "a putting-gate drill",
        "tees and balls mark the drill line",
        "outdoor",
        ["putter", "alignment stick", "hole flag", "ball bag"],
    ),
    setting(
        "croquet_lawn",
        "croquet lawn",
        "setting the hoops for a match",
        "the balls sit at the start line while hoops are placed",
        "outdoor",
        ["hoops", "mallet", "corner flag", "centre peg"],
    ),
    setting(
        "school_playground",
        "school playground",
        "chalking a hopscotch grid",
        "the chalk grid is being drawn one mark at a time",
        "outdoor",
        ["chalk box", "painted court lines", "railing", "bench"],
    ),
    setting(
        "museum_conservation_lab",
        "museum conservation lab",
        "surface-cleaning a panel",
        "swabs and solvents are laid out in order of use",
        "indoor",
        ["raking light lamp", "swab jars", "vacuum hose", "condition photograph on a board"],
    ),
    setting(
        "theatre_props_table",
        "theatre props table",
        "the pre-set check before curtain",
        "every prop has an outlined position on the table",
        "indoor",
        [
            "taped outlines",
            "running list on a clip (no text visible)",
            "blue work light",
            "flight case",
        ],
    ),
    setting(
        "tv_studio_floor",
        "TV studio floor",
        "a dolly rehearsal",
        "the dolly follows marked track through the shot",
        "indoor",
        ["track sections", "sandbags", "cable runs", "lighting grid overhead"],
    ),
    setting(
        "tabletop_photo_studio",
        "tabletop photography studio",
        "a still-life shoot",
        "the objects are arranged on a sweep under controlled light",
        "indoor",
        ["softbox", "seamless sweep", "reflector card", "tripod leg"],
    ),
    setting(
        "makerspace",
        "makerspace bench",
        "post-processing a 3D print",
        "printed parts and tools are laid out for cleanup",
        "indoor",
        ["flush cutters", "print bed sheet", "IPA bottle", "filament spool"],
    ),
]


OUT_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "docs", "real-omni-v3", "research")
)
DATE = "2026-09-17"

RAW_ROLES = [
    ROLE_A,
    ROLE_B,
    ROLE_C,
    ROLE_D,
    ROLE_E,
    ROLE_F,
    ROLE_G,
    ROLE_H,
    ROLE_I,
    ROLE_J,
    ROLE_K,
    ROLE_L,
]

HUE_OPENCV = {
    "red": "0 / 179",
    "orange": "15",
    "yellow": "30",
    "green": "60",
    "cyan": "90",
    "blue": "120",
    "magenta": "150",
}


def roles():
    out = []
    for letter, key, label, kinds, note, subs in RAW_ROLES:
        out.append(
            {
                "letter": letter,
                "key": key,
                "label": label,
                "contract_element_kinds": kinds,
                "note": note,
                "subtypes": subs,
            }
        )
    return out


ROLES = roles()


def src_md(skey):
    if not skey:
        return ""
    title, url = SOURCES[skey]
    return f" ([source]({url}))"


def hue_cell(hues):
    if not hues:
        return "**none (unsaturated)**"
    return ", ".join(hues)


def build_json():
    hue_counts = Counter()
    for r in ROLES:
        for st in r["subtypes"]:
            for h in st["saturated_hues"]:
                hue_counts[h] += 1
    doc = {
        "title": "Real object vocabulary for real-omni-v3 staging briefs",
        "generated": DATE,
        "purpose": (
            "A bank of real, nameable object subtypes with plausible proportions and visible "
            "construction features, so a staging brief can say 'a 39 mm clay-composite poker "
            "chip with a milled edge-spot inlay' instead of 'a coloured block'. Consumed by the "
            "brief writer for docs/real-omni-v3; the element contract it must satisfy is "
            "docs/natural-domain-variants-contract.md."
        ),
        "hue_reference_opencv": HUE_OPENCV,
        "hard_constraint": (
            "Every tracked element must KEEP the abstract element's hue. Black, white, grey and "
            "chrome objects are invisible to the tracker (object_mask keys on saturation), so a "
            "subtype with an empty saturated_hues list can only be untracked scenery."
        ),
        "counts": {
            "roles": len(ROLES),
            "subtypes": sum(len(r["subtypes"]) for r in ROLES),
            "subtypes_by_role": {r["letter"]: len(r["subtypes"]) for r in ROLES},
            "surfaces": len(SURFACES),
            "settings": len(SETTINGS),
            "sources_cited": len(SOURCES),
            "subtypes_with_cited_dimensions": sum(
                1 for r in ROLES for st in r["subtypes"] if st["dimensions_source"]
            ),
            "subtypes_per_hue": dict(sorted(hue_counts.items(), key=lambda kv: -kv[1])),
            "full_gamut_subtypes": sum(
                1 for r in ROLES for st in r["subtypes"] if set(st["saturated_hues"]) == set(ALL)
            ),
            "unsaturated_negative_examples": sum(
                1 for r in ROLES for st in r["subtypes"] if not st["saturated_hues"]
            ),
        },
        "roles": ROLES,
        "surfaces": SURFACES,
        "settings": SETTINGS,
        "sources": {k: {"title": v[0], "url": v[1]} for k, v in sorted(SOURCES.items())},
    }
    return doc


MATERIAL_CLASS = {
    "dyed_manufactured": (
        "plastics, glass, anodising, textile dye, confectionery colour, paint, LEDs"
    ),
    "grown_or_traded": (
        "fruit and vegetables, sports equipment, bare hardwood, bare metal, vehicle and "
        "safety liveries"
    ),
}


def hue_by_role(hue):
    """(letter, label, count, first three example names) per role for one hue."""
    rows = []
    for r in ROLES:
        names = [st["name"] for st in r["subtypes"] if hue in st["saturated_hues"]]
        rows.append((r["letter"], r["label"], len(names), names[:3]))
    return rows


def build_md(doc):
    L = []
    w = L.append
    c = doc["counts"]

    w("# Real object vocabulary for staging briefs")
    w("")
    w(
        f"*Compiled {DATE} for `docs/real-omni-v3`. Companion to "
        "[`vipe-prompt-standard.md`](vipe-prompt-standard.md), which fixes the CLAUSE ORDER of a "
        "brief; this file supplies the NOUNS that go in clause 4 (`elements`), clause 3 (`ground`) "
        "and clause 2 (`setting`). Machine-readable twin: "
        "`real-object-vocabulary.json` - both are generated from one source, so they cannot drift.*"
    )
    w("")
    w(
        f"**{c['subtypes']} object subtypes across {c['roles']} roles · {c['surfaces']} working "
        f"surfaces · {c['settings']} settings · {c['sources_cited']} cited sources "
        f"({c['subtypes_with_cited_dimensions']} subtypes carry a cited dimension).**"
    )
    w("")
    w("---")
    w("")

    # 0
    w("## 0. Why this exists and what it is not")
    w("")
    w(
        "The owner's verdict on the previous Omni batch was that *\"there were not enough "
        'variations in background or objects and details"*. The prompts behind those clips said '
        "things like *a coloured block* and *a table top*. This file is the fix for the object "
        "half of that: a bank of things a photographer could actually go and shoot, each with "
        "proportions and construction features concrete enough to write into a brief."
    )
    w("")
    w("Two things it is **not**:")
    w("")
    w(
        "- **Not a claim that any of this improves a score.** Nothing here is measured. The "
        "design brief at `127.0.0.1:8766` says the same about its own proposals, and the VIPE "
        "paper publishes no length or vocabulary ablation. Detail is an inference from VIPE's "
        "realism ladder (background 24% -> 59% scene consistency) plus the owner's verdict."
    )
    w(
        "- **Not a scene list to copy.** The local design gallery is a *design* reference for the "
        "level of object character we want, not a set of scenes and not a photographic reference. "
        "Its own worked example (D1) shows the target register; the dominoes, chocolate and phones "
        "in it are its studies, not our catalogue."
    )
    w("")
    w("### How a brief consumes an entry")
    w("")
    w(
        "The design brief's object-description order is: **recognizable subtype and proportions -> "
        "construction features -> material response -> limited use marks -> reason for the "
        "arrangement**. Each entry below is stored in that order, so an element's `real` text is "
        "close to a concatenation:"
    )
    w("")
    w(
        "> Replace each small red square with **a 39 mm clay-composite poker chip** *(subtype + "
        "proportions)* **with a milled edge-spot inlay in a contrasting colour, a dished face and "
        "a raised stacking rim** *(construction)*, **its fine matte clay tooth scattering the "
        "light rather than glinting** *(material response)*, **one worn arris from handling** "
        "*(use marks)*, **of exactly the same size, position and shape** *(the geometric rider, "
        "from the VIPE skeleton)*."
    )
    w("")
    w(
        "Pick the subtype for the family's **motion class and answer type** first, the hue "
        "second, and the domain-diversity ledger third. A subtype is only valid for a family if "
        "**the natural outcome equals the abstract answer** - the contract's "
        "`answer_preserved_by` field is the test, and it is where most bad choices die."
    )
    w("")

    # 1
    w("## 1. The constraint that actually decides the list: saturated hue")
    w("")
    w(
        "From `natural-domain-variants-contract.md`: *\"Keep every tracked element's HUE... black, "
        "white and grey objects are invisible to the tracker (`object_mask` keys on saturation), "
        'so a grey mover cannot be gated."* That single rule removes most of what a naive '
        "vocabulary would contain - chrome tools, steel bearings, cream dominoes, white pins - and "
        "it is the reason each entry below records which saturated hues the subtype **plausibly "
        "exists in**."
    )
    w("")
    w(
        "Hue reference (OpenCV 0-179): "
        + " · ".join(f"{k} ~ {v}" for k, v in HUE_OPENCV.items())
        + "."
    )
    w("")
    w("Coverage across the whole vocabulary:")
    w("")
    w("| hue | subtypes that plausibly come in it |")
    w("|---|---|")
    for h in ALL:
        w(f"| {h} | {c['subtypes_per_hue'].get(h, 0)} |")
    w("")
    w(
        f"**{c['full_gamut_subtypes']} subtypes span the full seven-hue gamut**, and "
        f"**{c['unsaturated_negative_examples']} are recorded with NO saturated hue at all** - "
        "steel boules, chrome calipers, clear ice, a cream domino. Those are deliberate negative "
        "examples: they are exactly the plausible-looking choices that would come back "
        "UNMEASURABLE from the gate."
    )
    w("")
    w("### Cyan and magenta are constrained, but by MATERIAL CLASS, not by headcount")
    w("")
    w(
        f"Cyan appears in {c['subtypes_per_hue']['cyan']} of {c['subtypes']} subtypes and magenta "
        f"in {c['subtypes_per_hue']['magenta']}, against {c['subtypes_per_hue']['green']} for "
        "green - so at first glance neither is scarce. That headline is misleading, and the real "
        "division is the one that decides a family:"
    )
    w("")
    w(
        f"- **Dyed manufactured goods** ({MATERIAL_CLASS['dyed_manufactured']}) come in *every* "
        "hue, because a dye range is designed to. Every full-gamut entry in this vocabulary is one "
        "of these."
    )
    w(
        "- **Grown, quarried, forged or trade-standard goods** "
        f"({MATERIAL_CLASS['grown_or_traded']}) "
        "come in the hues nature or a standards body gave them. **Cyan occurs in none of them.** "
        "There is no cyan fruit, no cyan pool ball, no cyan bare hardwood, no cyan hex nut. "
        "Magenta is nearly as thin: a radish, a snooker pink, a pool four. Where a subtype from "
        "this class does appear in a cyan row below, it is because a PAINTED or DYED version of "
        "it exists (a painted stacking block, a coloured-shell robot) - say which in the brief."
    )
    w("")
    w(
        "So the rule is not *avoid cyan*, it is: **a family whose abstract carries a cyan element "
        "cannot be staged in a natural-materials domain.** If the abstract's cyan disc has to "
        "become fruit, there is no answer; it has to become dyed manufactured goods, and the "
        "domain choice follows from that, not the other way round."
    )
    w("")
    w("Options per role for the two constrained hues (count, with examples):")
    w("")
    w("| role | cyan options | magenta options |")
    w("|---|---|---|")
    cy = {t[0]: t for t in hue_by_role("cyan")}
    mg = {t[0]: t for t in hue_by_role("magenta")}

    def cell(t):
        _, _, n, ex = t
        if n == 0:
            return "**0 - none**"
        return f"{n} — e.g. " + "; ".join(ex)

    for r in ROLES:
        w(
            f"| **({r['letter']})** {r['label']} | {cell(cy[r['letter']])} | "
            f"{cell(mg[r['letter']])} |"
        )
    w("")
    w(
        "The three most reliable cyan answers overall: a **vitreous glass mosaic tile** (turquoise "
        "is a staple mosaic colour), a **test tube of copper sulfate solution** (a textbook cyan "
        "with a physical reason for being that colour), and **anodised aluminium** (teal is a "
        "stock dye). In food the only honest answer is a **butterfly-pea or blue-spirulina "
        "drink**, whose cyan is real and whose pH shift to magenta is a bonus. In an outdoor "
        "setting, the **FAA blue taxiway edge light** and the **blue potable-water survey flag** "
        "are the two whose colour is mandated rather than chosen."
    )
    w("")

    # 2
    w("## 2. Four selection rules, each from a defect the pipeline already hit")
    w("")
    w(
        '1. **Legibility beats detail at 960 x 640.** The design brief: *"The first visible '
        "differences should survive at the delivered 960 x 640 size. Microscopic scratches cannot "
        'substitute for silhouette, moulding or hardware."* Every entry carries a '
        "`reads_at_960x640` flag; the ones set false (19 mm chips, 12 mm berries, 3 mm pin heads) "
        "are usable only as dense groups or under a close camera."
    )
    w(
        "2. **Matte holds hue; gloss destroys it.** A mirror-finish sphere under a hard key blows "
        "a white hotspot straight through the middle of the hue blob the gate is looking for. "
        "Where a subtype has a matte sibling - lacrosse ball over pool ball, felt over laminate, "
        "matte-flock bauble over mirror - the entry says so."
    )
    w(
        "3. **Text is banned, and most real objects carry some.** Denominations on chips, numbers "
        "on pool balls, grades on pencils, graduations on glassware, liveries on vehicles. Each "
        "entry's `caution` names its text risk so the brief can pre-empt it (*blank unprinted "
        "chips*, *an unnumbered training ball*, *tiles face-down showing only the coloured back*). "
        "The snooker ball is the rare sphere with nothing printed on it at all."
    )
    w(
        "4. **The ground must not share a hue with a tracked element.** This kills more "
        "combinations than it looks: billiard baize owns green and blue, an ESD mat owns green, a "
        "HACCP board owns whichever of four colours it is. Surface entries carry an explicit "
        "`hue_conflicts` list for this reason."
    )
    w("")
    w(
        "A fifth rule is about the *place*, not the object, and is the one VIPE measures and then "
        "does not write a clause for: **give the scene a reason to exist.** A colour-coded "
        "microfibre cloth is blue *because the national cleaning code says bathrooms are blue*; a "
        "taxiway light is blue *because ICAO says so*; a survey flag is orange *because orange "
        "means communications*. A hue with a reason is worth more than a hue with a swatch."
    )
    w("")

    # 3 roles
    w("## 3. The roles")
    w("")
    w(
        "Each role names the contract element kinds it can serve (`mover`, `static`, `trail`, "
        "`mark`, `beam`, `vanisher`, `exiter`)."
    )
    w("")
    for r in ROLES:
        w(f"### ({r['letter']}) {r['label']}")
        w("")
        w(
            "*Contract element kinds: "
            f"{', '.join('`' + k + '`' for k in r['contract_element_kinds'])} "
            f"· {len(r['subtypes'])} subtypes*"
        )
        w("")
        w(r["note"])
        w("")
        w(
            "| subtype | dimensions | construction features | materials | saturated hues | note / "
            "caution |"
        )
        w("|---|---|---|---|---|---|")
        for st in r["subtypes"]:
            feats = "; ".join(st["construction_features"])
            note = st["hue_note"]
            if st["caution"]:
                note = (note + " " if note else "") + "**Caution:** " + st["caution"]
            if not st["reads_at_960x640"]:
                note += " **Small at 960x640.**"
            w(
                f"| **{st['name']}** | {st['dimensions']}{src_md(st['dimensions_source'])} | "
                f"{feats} | {st['materials']} | {hue_cell(st['saturated_hues'])} | {note.strip()} |"
            )
        w("")

    # 4 surfaces
    w("## 4. Working surfaces")
    w("")
    w(
        f"{len(SURFACES)} grounds for the brief's clause 3. `hue conflict` is the operative "
        "column: a surface listed as conflicting with a hue must not host a tracked element of "
        "that hue, because the gate's hue blob test cannot separate the two."
    )
    w("")
    w("| surface | material | colour | how light reads on it | hue conflict | note |")
    w("|---|---|---|---|---|---|")
    for s in SURFACES:
        hc = ", ".join(s["hue_conflicts"]) if s["hue_conflicts"] else "-"
        w(
            f"| **{s['name']}** | {s['material']} | {s['colour']} | {s['light_behaviour']} | "
            f"{hc} | {s['notes']} |"
        )
    w("")

    # 5 settings
    w("## 5. Settings, each with a named activity")
    w("")
    w(
        f"{len(SETTINGS)} places for the brief's clause 2. The **named activity** is the point: "
        "VIPE's own ablation puts the biggest single jump in scene consistency on the full "
        "realistic background (24% -> 59%), and a background is only realistic if something is "
        "happening in it. The *why the objects are there* column is what turns a list of props "
        "into a reason."
    )
    w("")
    w(
        "| setting | named activity | why the objects are there | in/out | context props (beside "
        "the action, never in it) |"
    )
    w("|---|---|---|---|---|")
    for s in SETTINGS:
        w(
            f"| **{s['name']}** | {s['named_activity']} | {s['why_the_objects_are_there']} | "
            f"{s['indoor_outdoor']} | {', '.join(s['context_props'])} |"
        )
    w("")
    w(
        "Two placement rules carried over from the design brief, both backed by a defect in its "
        'own studies: **context props go beside the action, never in it** (*"Keep context props '
        'outside the contact path"* - no wrapper bridging a gap, no prop concealing a base), and '
        "**nothing overhead under a top-down camera** - an overhead prop is geometrically "
        "impossible in a plan view and was a real failure mode in earlier renders."
    )
    w("")

    # 6 sources
    w("## 6. Sources")
    w("")
    w(
        "Dimensions carrying a `(source)` link in the tables above are cited here. Every other "
        "dimension is a commonly sold or commonly measured size recorded from general knowledge "
        "and marked without a link - **treat those as approximate and verify before quoting one "
        "as a fact.**"
    )
    w("")
    for k, v in sorted(SOURCES.items(), key=lambda kv: kv[1][0]):
        w(f"- [{v[0]}]({v[1]})")
    w("")
    w(
        "Governing in-repo documents: `docs/natural-domain-variants-contract.md` (the element "
        "contract and the hue rule), `docs/real-omni-v3/research/vipe-prompt-standard.md` (clause "
        "order and what VIPE does and does not establish), and the local design gallery at "
        "`http://127.0.0.1:8766/index.html` with its brief at `/design-brief.md`."
    )
    w("")
    return "\n".join(L) + "\n"


def main():
    doc = build_json()
    os.makedirs(OUT_DIR, exist_ok=True)
    jp = os.path.join(OUT_DIR, "real-object-vocabulary.json")
    mp = os.path.join(OUT_DIR, "real-object-vocabulary.md")
    with open(jp, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2, ensure_ascii=False)
        f.write("\n")
    with open(mp, "w", encoding="utf-8") as f:
        f.write(build_md(doc))
    c = doc["counts"]
    print(json.dumps(c, indent=2))
    print("wrote", jp)
    print("wrote", mp)

    # integrity checks
    keys = [st["key"] for r in ROLES for st in r["subtypes"]]
    assert len(keys) == len(set(keys)), "duplicate subtype keys"
    for r in ROLES:
        assert 8 <= len(r["subtypes"]) <= 15, (r["letter"], len(r["subtypes"]))
        for st in r["subtypes"]:
            assert len(st["construction_features"]) >= 3, st["key"]
            assert st["dimensions"], st["key"]
            assert st["materials"], st["key"]
            if st["dimensions_source"]:
                assert st["dimensions_source"] in SOURCES, st["key"]
    assert 25 <= len(SURFACES) <= 40, len(SURFACES)
    assert 25 <= len(SETTINGS) <= 40, len(SETTINGS)
    skeys = [s["key"] for s in SURFACES]
    assert len(skeys) == len(set(skeys))
    tkeys = [s["key"] for s in SETTINGS]
    assert len(tkeys) == len(set(tkeys))
    print("integrity checks passed")


if __name__ == "__main__":
    main()
