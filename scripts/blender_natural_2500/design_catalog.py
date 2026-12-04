#!/usr/bin/env python3
# ruff: noqa: E501
"""Author the 500 family-specific natural scene briefs without running Blender.

The explicit family sibling selections below are the design, not a random theme
assignment. Shared recipes describe real construction and give the renderer a
bounded vocabulary. Every family has five distinct categories AND environments.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT.parent / "vbvr-bench500-blender/configs/bench500/families"
DEST = ROOT / "configs/blender_natural_2500/families"

# key | environment | actor | category | title | construction details
# No random sampling: each family selects five compatible entries explicitly.
RECIPE_TEXT = r"""
tailor|tailoring|fabric_patch|woven garment pattern pieces|Tailor's wool pattern layout|A visible woven face and thinner backing;Bound cut edges following the measured silhouette;Separate fine seam line inset from the task boundary;Pressed flat without folds through diagnostic corners
gasket|gasket_inspection|rubber_gasket|die-cut industrial seals|Pump-seal inspection bench|Dense matte elastomer cut face;Fine parallel cutter striations on the sidewall;Shallow compression polish around the existing perimeter;No added hole or locating tab that changes the source topology
metal|bearing_inspection|metal_blank|stamped metal components|Instrument-panel metal blanks|Brushed metal face with protected identity enamel;Narrow rolled or deburred edge inside the measured outline;Fine tool marks concentrated on the sidewall;Manufacturing witness marks confined to noncritical faces
glass|stained_glass|glass_piece|foiled glass inlays|Stained-glass fitting session|Solid glass thickness with softly transmitted window light;Narrow copper foil side edge contained within the footprint;Sparse internal bubbles away from the task boundary;Coloured body matching required identity hue
ceramic|mosaic_restoration|ceramic_cutout|glazed restoration inserts|Conservator's mosaic inserts|Coloured glazed face over a separate clay core;Unglazed sidewall with fine pores;Small bevel that leaves the top silhouette intact;Restrained glaze pooling confined to the inside edge
soap|soap_packing|soap_cutout|cut soap pieces|Soapmaker's pattern packing|Satin waxy face with shallow cut striations;Fine mould seam along the sidewall;Rounded internal bevel below the protected top boundary;Paper wrapping offcuts kept outside the task layout
wax|instrument_repair|wax_cutout|casting wax patterns|Lost-wax instrument-part layout|Translucent coloured casting wax;A crisp machined top boundary;Subtle wax-tool striations on the sidewall;Small core-to-skin translucency difference without obscuring the shape
leather|bookshop|leather_patch|leather cover inlays|Bookbinder's leather inlay layout|Fine leather grain scaled to the piece;Burnished cut sidewall;An inset crease following the original silhouette;Flat suede underside visible at the contact edge
pcb|electronics|circuit_plate|routed circuit-board coupons|Circuit-board shape inspection|Coloured soldermask over a fibreglass edge;Copper rim visible only on the sidewall;Sparse nonconnecting surface pads away from task marks;Tiny corner milling finish that preserves all diagnostic vertices
pastry|pastry|cookie_kit|iced biscuit cutouts|Pastry cutter quality check|Distinct baked crumb sidewall;Thin coloured icing where source hue identifies the piece;Crisp cutter profile at the protected outline;A faint browned lower rim and restrained crumb texture
wood|renovation_floor|wooden_block_kit|wooden joinery pieces|Carpenter's dry-fit layout|Longitudinal grain on faces and end grain on cuts;A real chamfer below the measured outline;Sanded contact faces;Small saw marks placed on noncritical sides
sign|park_path|sign_blank_kit|painted metal sign panels|Park-sign fabrication layout|Powder-coated coloured face;Thin folded metal return at the edge;Fine satin paint finish;Back brackets kept hidden or inside the source footprint
foam|museum_archive|foam_cutout_kit|conservation foam inserts|Museum packing-foam trial|Dense closed-cell foam skin;Fine porous cut sidewall;A thin archival fabric backing;Flat exact-cut profiles without loose cells on the boundary
felt|recording_studio|fabric_patch|acoustic felt components|Studio acoustic-panel assembly|Dense pressed wool fibres;Layered felt edge with shallow bevel;A darker acoustic backing layer;Flat cut boundaries kept clear of stray fibres
rubber_floor|sports_equipment|rubber_gasket|sports-floor rubber inserts|Gym flooring repair layout|Fine granulated rubber face;Dense black rubber sidewall;A recessed colour-bearing top skin;Flat contact patch with no curling corners
packing|warehouse_aisle|metal_blank|coated packaging dies|Distribution packing-die check|Powder-coated metal cutting-template face;Thin laminated edge;Small rolled corner finish below the silhouette;No projecting fasteners within adjacent piece clearances
tile|ceramic_workshop|ceramic_cutout|fired tile samples|Tile-shop sample layout|Separate vitreous glaze and porous clay body;Glaze-free contact edge;Fine moulding lines on the sidewall;Crisp top boundaries protected from decorative chipping
botanical|greenhouse|wax_cutout|coloured propagation-medium plugs|Propagation tray plug sorting|Solid waxy growing-medium plugs in exact die-cut forms;Subtle fibrous sidewall;A slightly compressed flat base;Identity tint supplied by a stable coloured top coat
icing|confectionery|cookie_kit|fondant-topped pastry pieces|Confectioner's fondant fitting|Thin coloured fondant face over baked bases;Separate crumb and icing layers;Clean cutter-shaped perimeter;Small finish variation on the sidewall only
embroidery|tailoring|fabric_patch|embroidered textile badges|Embroidery badge inspection|Woven backing cloth;Dense satin-stitch face inside the protected boundary;A narrow bound edge;Thread highlights scaled so they do not become extra task marks
labels|warehouse_aisle|label_card|die-cut dispatch labels|Dispatch-label proof table|Matte printed card stock;A visible thin paper edge;Small corner compression below the task silhouette;Exact original glyphs and numerical values without decorative answer text
postcards|museum_archive|label_card|archival printed cards|Museum catalogue-card review|Uncoated archival card;Fine paper fibres below the line-width scale;A clean cut edge and restrained age tone;Exact task glyphs and chart marks printed on the shared card surface
proofs|printmaking|decal_print|ink proofs on printmaking paper|Printmaker's registration proof|Real cotton paper supported on the proofing bed;Separate saturated ink impressions;Fine dry ink grain away from diagnostic strokes;All edges and text retain their exact source mask
engraving|bearing_inspection|metal_blank|engraved instrument plates|Instrument engraving inspection|Brushed metal plate body;Dark infill in the exact source glyphs;A shallow engraved edge without extra lettering;Tool wear confined to the plate margin
swatches|tailoring|fabric_patch|printed textile swatches|Textile repeat proofing|Flat cotton swatch support;Pigment-printed figures with exact outlines;Fine weave visible between symbols;A narrow selvedge and fold-free task region
ceramic_transfer|ceramic_workshop|ceramic_cutout|ceramic transfer plaques|Ceramic transfer proofing|Fired ceramic body;Flat glazed face;Crisp transfer-printed task symbols;Unglazed foot rim and controlled glaze reflections
glass_etch|stained_glass|glass_piece|etched glass design panels|Glass-etching proof bench|Flat glass substrate with real thickness;Frosted exact-shape etching or opaque print;A narrow contained edge foil;Reflections limited so fine task strokes remain legible
leather_stamp|bookshop|leather_patch|embossed leather samples|Book-cover embossing proof|Grained leather panel;Shallow debossed source symbols;Coloured infill only when the source uses colour;Burnished edge and flat pressed backing
rubber_stamp|gasket_inspection|rubber_gasket|rubber printing matrices|Rubber-stamp matrix inspection|Matte vulcanised rubber face;Exact raised or inked source figures;Layered backing visible on edges;No decorative cells or holes resembling answer marks
control|electronics|circuit_plate|electronic control-panel modules|Bench control-panel calibration|Soldermask face and fibreglass edge;Small contained metal pads;Machined or printed exact task legends;Perimeter connector details kept outside diagnostic regions
lamp|theatre|proc:led_dot|stage indicator lamps|Theatre cue-light rehearsal|Recessed light-emitting face;Dark lens bezel contained within the original disc;Independent opaque housing;Restrained emission with no bloom merging adjacent lights
studio_lamp|recording_studio|proc:led_dot|audio-console signal lamps|Recording-console lamp check|Diffusing indicator cap;Dark contained socket rim;Brushed front-panel support;Controlled emissive face retaining required on/off states
plant_lamp|greenhouse|proc:led_dot|horticultural controller indicators|Greenhouse controller test|Sealed coloured indicator lens;Short moulded socket body;Matte weather-resistant faceplate;Light emitted only from the selected original lamp masks
warehouse_lamp|warehouse_aisle|proc:led_dot|loading-bay signal lamps|Warehouse dispatch-light test|Recessed industrial lens;Separate dark protective bezel;Powder-coated mounting face;No halo crossing from one lamp into another
meter_lamp|instrument_repair|proc:led_dot|instrument status lights|Instrument status-lamp repair|Small glass indicator lens;Bakelite-style dark socket;A restrained metal retaining ring;Exact original switch times and dark-state visibility
steel_ball|bearing_inspection|proc:plain_ball|precision calibration balls|Bearing-motion inspection|Continuous spherical silhouette;Hard polished body with satin identity coating if required;A readable contact highlight and shadow;No axis-dependent decoration that invents rotation evidence
billiards|billiards_room|proc:billiard_ball|billiard balls|Neighbourhood billiards practice|Spherical resin shell;Separate inset number spot only when nonsemantic;Fine satin contact highlights;Cloth and rubber cushion support with no invented pockets
bowling|bowling_lane|proc:bowling_ball|bowling balls|Bowling-equipment test lane|Three recessed finger holes;Solid resin sphere;Distinct rim finish around the holes;Wooden lane contact and visible stationary ball rack outside play
hockey|air_hockey|proc:hockey_puck|air-hockey pucks|Air-hockey rebound test|Low rigid puck with a flat base;Moulded concentric sidewall;Smooth coloured face;A continuous contact shadow over the perforated bed
practice_ball|sports_equipment|proc:plain_ball|practice sports balls|Sports-equipment motion test|Moulded spherical shell;Fine material seam if compatible with source silhouette;Satin coloured body;Rubber test floor and scale cues outside the travel envelope
beach_ball|beach_sports|proc:plain_ball|inflatable training balls|Beach-club ball practice|Spherical inflated shell;Subtle welded seam;Soft vinyl response with no simulated deformation claim;Clean hard court patch surrounded by sand in the context band
coin|coin_service|proc:wooden_disc|wooden service tokens|Coin-mechanism test tokens|Turned disc with visible shallow chamfers;Fine face grain;Flat contact face;Crisp cylindrical edge and no non-source numerical legend
hoop|sports_equipment|proc:hoop|exercise hoops|Gym hoop alignment drill|Round tubular section;A contained join seam;Satin coloured polymer;Real tube thickness with unchanged outer and inner radii
seal|gasket_inspection|proc:o_ring|elastomer O-rings|Hydraulic seal fitting|Round dense rubber section;Continuous smooth inner bore;Restrained compression sheen;No seam gap or free-ended cord interpretation
donut|pastry|proc:donut|ring pastries|Bakery ring-pastry sorting|Raised dough body;Continuous central aperture;Separate coloured glaze where identity is required;Light fried or baked texture on the lower edge
glass_ring|stained_glass|glass_piece|glass annular inlays|Circular glass-inlay alignment|Real annular glass section;Narrow copper foil on both boundaries;A lightly tinted body;No false glass fill across the source aperture
coil|electronics|proc:hoop|insulated cable loops|Cable-loop assembly check|Round insulated jacket;A contained sleeve joint;Subtle cable bend shading;Loop opening remains fully clear and radius matched
book|bookshop|book|closed hardback books|Bookshop display cascade|Separate page block and covers;A recessed spine hinge;Jacket edge and shallow spine bands;A flat lower edge that can stand without invisible support
soap_bar|soap_packing|soap_bar|standing soap bars|Soapmaker's arranged cascade|Fine cut striations;Satin waxy skin and separate edge finish;Small mould seam below the top face;Flat standing base and dimensions appropriate to the recovered gaps
timber|renovation_floor|timber_offcut|standing timber offcuts|Carpenter's toppling demonstration|End grain on the upper cut;Longitudinal face grain;Fine saw kerf texture on the side;Flat supporting end without pegs or hidden braces
standing_tile|ceramic_workshop|ceramic_cutout|standing ceramic sample tiles|Tile-maker's cascade trial|Coloured fired glaze over clay;Unglazed supporting edge;Real tile thickness and moulding line;Small bevel below the protected silhouette
wafer|confectionery|wafer|chocolate-coated wafer fingers|Confectioner's wafer cascade|Separate chocolate shell;Visible wafer and cream layers at an end;Fine moulded shell seam;A flat support face and shell highlights distinct from wood or plastic
crate|warehouse_aisle|proc:stage_crate|rigid transit crates|Warehouse stack rehearsal|Separate framing battens;Recessed panel faces;Contained corner protectors;Flat load-bearing top and bottom faces
brick|renovation_floor|proc:wood_block|wooden masonry mockup blocks|Renovation stacking mockup|Solid block with real thickness;Visible end grain;Sanded contact faces;Small perimeter chamfer without rounding away the required block corners
lego|instrument_repair|proc:lego_brick|interlocking construction bricks|Model-construction repair desk|Regular moulded stud geometry;Side mould seam;Hollow underside recess where visible;Authentic body-to-stud proportion without stretching stud pitch
dolly|film_studio|camera_dolly|camera dollies|Film-studio dolly move|Articulated bogies and separate wheels;Platform head and lens assembly;Contained cable and mounting fasteners;A support rail that follows only the original route
cleaner|residential_pool|pool_cleaner|tracked pool cleaners|Residential pool cleaning pass|Ribbed continuous tracks;Separate rollers and intake grille;Sealed top hatch;Matte housing visible through controlled water glare
sweeper|park_path|road_sweeper|street sweepers|Park-maintenance sweeping pass|Cab glazing and framing;Wheel hubs and steering geometry;Separate rotary brushes;Rear hopper and grille with no projections entering obstacles
boat|canal_basin|workboat|canal workboats|Canal maintenance transit|Hull sheer and solid deck;Cabin window frames;Fenders and roof vents;Rear tiller and a water support region containing the entire hull
car|sports_equipment|proc:toy_car|die-cast test cars|Vehicle handling test floor|Separate tyres and metal wheel hubs;Cabin glazing and body shell;A recessed bumper band;Wheel travel and heading constrained by the original trajectory
vacuum|museum_archive|proc:robot_vacuum|robot vacuum cleaners|Museum after-hours floor pass|Distinct bumper ring;Low domed housing;Recessed lid and sensor puck;Wheels and contact plane kept below the protected top silhouette
gantry|greenhouse|proc:robot_vacuum|round pot-spacing carriers|Greenhouse carrier route|Low circular carrier body;Separate bumper and load deck;Small protected status lens;No leaves or carried load masking cell occupancy
pawn|bookshop|proc:wooden_disc|magnetic tabletop game pieces|Bookshop game-table demonstration|Turned wooden playing disc;Flat felt contact face;Shallow inset colour-bearing top;Movement presented as a magnetically actuated tabletop demonstration
pin|museum_archive|proc:push_pin|archive-map pins|Museum route-pin board|Separate broad pin cap and narrow collar;Short shank embedded in the board;Satin identity-coloured cap;No labels that disclose the correct route
terminal|electronics|proc:push_pin|electrical terminal posts|Electronics continuity layout|Contained terminal cap;Separate collar and socket;Small metal contact surface;Only task-prescribed edges may connect the terminals
eyelet|tailoring|proc:o_ring|sewing eyelets|Tailor's lacing layout|Thin metal eyelet rim;A clear central aperture;Short flanged base;Thread follows exactly the required connections without extra loops
jack|recording_studio|proc:o_ring|audio patch sockets|Studio patch routing|Metal ferrule around a dark opening;Contained retaining collar;Flat rack-face support;Only original graph edges receive cable
port|dye_lab|proc:push_pin|fluid manifold ports|Wet-bench tubing layout|Short polymer port collar;Separate capped connection face;Satin identity colour where required;Tubing routing preserves every required node and crossing
paint|printmaking|liquid_fill|pigment proof films|Printmaker's pigment-mix demonstration|Thin wet pigment layer;A distinct liquid meniscus at the original boundary;Fine diffuse pigment scattering;Exact required colour rather than an arbitrary blend approximation
glaze|ceramic_workshop|liquid_fill|ceramic glaze test pools|Potter's glaze mixing check|Shallow pigmented glaze film;Wet highlight kept off the task centre;A slight meniscus;Ceramic support distinct from the liquid region
dye|dye_lab|liquid_fill|dyed liquid samples|Dye-laboratory mixture assay|Transparent or translucent coloured liquid;A narrow meniscus;Distinct glass support and liquid interfaces;Exact sample colour protected from lighting spill
ink|electronics|liquid_fill|conductive-ink test films|Printed-electronics ink trial|Thin coloured liquid film on an inspection carrier;Restrained surface sheen;A clear film boundary;Electrical props remain disconnected from the task graphic
fondant|confectionery|liquid_fill|coloured confectionery coating|Confectionery colour-proof tray|Thin smooth coloured coating;A restrained meniscus;Small surface viscosity cues;Colour evolution presented as a controlled visual mixing demonstration
stage_light|theatre|proc:light_pool|theatre spotlight patches|Theatre additive-colour rehearsal|Real emitters with lens rings in the context band;Softly edged but mask-matched light patches;Matte receiving screen;Distinct lamp housings and no coloured solid pretending to emit
studio_light|recording_studio|proc:light_pool|recording-studio cue projections|Studio cue-projection calibration|Lens-housed emitters;Matte acoustic-panel receiving face;Controlled independent projected patches;Minimal spill outside protected source regions
optical_light|optics_lab|proc:light_pool|optical-bench light spots|Optics colour-superposition bench|Aperture-controlled sources;Opaque source barrels;A matte neutral viewing screen;Physical light addition in the overlap with preserved task colours
museum_light|museum_archive|proc:light_pool|exhibit projection patches|Museum projection-alignment test|Contained projector housings;Archival white receiving panel;Separate colour-filtered beams;No projection on surrounding artifacts that could mimic task objects
print_light|printmaking|proc:light_pool|proofing-light spots|Printshop light-box colour check|Diffused lamp apertures;Neutral proofing screen;Independent coloured source patches;Emission kept distinct from printed pigment
optics|optics_lab|glass_block|optical glass components|Classroom ray-optics station|Solid glass volume with crisp surface normals;A contained mounting lip;Controlled transparency and restrained reflections;Visible source aperture and matte receiving region
gel|dye_lab|glass_block|clear gelatin optical cells|Gelatin ray-path demonstration|Transparent gelatin cell with a flat prescribed optical face;A separate support tray;Subtle volume scattering;No rippled boundary or substituted refractive index
glass_display|museum_archive|glass_block|display glazing samples|Museum glazing optical check|Real flat glazing sample;Contained dark support foot;Crisp protected incidence face;Reflection kept distinct from a second incident ray
glass_factory|stained_glass|glass_block|architectural glass samples|Glazing-shop optical test|Thick clear sample block;Clean polished optical face;Small edge polish bevel away from incidence;Restrained absorption and stable refractive index
optical_control|electronics|glass_block|sensor-window samples|Sensor-window alignment bench|Separate clear window and dark mounting fixture;Flat calibrated interface;Minimal tint;Source and sensor hardware kept away from the measured beam paths
clock|instrument_repair|decal_print|mechanical clock dials|Clockmaker's dial-setting demonstration|Real shared dial substrate;Crisp original hour ticks;Separate hand pivot and hand edge when recovered;No added second hand or minute ticks that change the task
ceramic_clock|ceramic_workshop|decal_print|ceramic wall-clock dials|Ceramic clock-face studio|Fired ceramic face;Transfer-printed exact tick marks;A contained brass pivot;Shallow glaze reflection kept off the moving hand
studio_clock|recording_studio|decal_print|studio timing dials|Studio timing-instrument service|Brushed instrument dial carrier;Exact source numerals;Dark hand and small contained pivot;No extra timing scale or digital answer readout
garden_clock|greenhouse|decal_print|greenhouse timer dials|Greenhouse timer calibration|Sealed cream control face;Original hour scale printed clearly;Simple pivot cap;Weathered casing beyond the task region without fake extra hands
shop_clock|bookshop|decal_print|bookshop mantel-clock dials|Bookshop mantel-clock repair|Painted enamel dial;Original sparse hour markings;Dark moving hand;A contained brass centre and wooden case outside the dial
vessel_lab|dye_lab|liquid_fill|communicating laboratory columns|Laboratory hydrostatic-level demonstration|Separate transparent columns;Visible menisci and calibrated marks;Bottom connecting manifold and joints;Opaque supports kept clear of liquid boundaries
vessel_greenhouse|greenhouse|liquid_fill|irrigation header standpipes|Greenhouse irrigation-level check|Clear standpipes on a shared header;Contained hose unions;Coloured test water with clean menisci;No foliage masking the common connecting channel
vessel_pool|residential_pool|liquid_fill|pool-service sight columns|Pool-service equalization test|Clear service columns;Separate polymer fittings;Calibrated liquid height marks;A shared lower manifold with visible but unobtrusive clamps
vessel_workshop|bearing_inspection|liquid_fill|machine-reservoir sight tubes|Workshop reservoir-level check|Transparent reservoir sight tubes;Metal retaining brackets;A shared lower passage;Stable coloured liquid boundaries distinct from oily metal highlights
vessel_optics|optics_lab|liquid_fill|glass hydrostatic teaching apparatus|Optics-room hydrostatic apparatus|Polished glass columns;Black printed scale marks;A clear connecting base;Precise flat support and distinct menisci
pipe_rubber|gasket_inspection|rod_rail|rubber elbow channels|Flexible-channel loop assembly|Continuous round channel section;Contained elbow radius;Dark rubber edge and coloured identification stripe;Connections meet exactly at the source tile boundaries
pipe_studio|recording_studio|rod_rail|audio-cable elbow guides|Patch-cable routing puzzle|Separate insulated cable sections;Smooth elbows;Contained sleeve marks;No extra junction or cable crossing not present in the source
pipe_water|dye_lab|rod_rail|fluid-tube elbows|Wet-bench manifold assembly|Cylindrical tube wall;Contained elbow connectors;Short ferrule details;Open connectivity only where the source defines a connection
pipe_copper|electronics|rod_rail|copper-track modules|Circuit routing-module alignment|Raised metal track;Separate coloured insulating base;Small sidewall finish;No decorative copper trace that creates an alternative connection
pipe_garden|greenhouse|rod_rail|irrigation elbow modules|Greenhouse drip-manifold alignment|Round polymer tubing;Short compression collars;Matte coloured identification band;Exact right-angle connections on supported modules
buoyancy_lab|dye_lab|proc:wood_block|coated test cubes|Liquid-density cube comparison|Identical sealed cube bodies;Matching coloured top coat;Sharp calibrated faces;A shallow contact line at the liquid surface without changing cube volume
buoyancy_pool|residential_pool|foam_cutout|closed-cell flotation blocks|Pool flotation-material test|Identical closed-cell foam blocks;Fine moulded skin;Flat test faces;A clean wet contact line and no deformation during the measurement
buoyancy_greenhouse|greenhouse|wax_cutout|propagation flotation plugs|Propagation-float density trial|Matched wax-coated growing plugs;Fine fibrous sidewall;Flat sealed faces;No plant growth or absorbed water changing the comparison
buoyancy_workshop|bearing_inspection|metal_blank|sealed hollow test blocks|Workshop hydrometer-block test|Identical sealed thin-wall boxes;Contained soldered seam;Flat enamel identity face;No open hole that would flood one block differently
buoyancy_pastry|confectionery|soap_cutout|moulded wax demonstration blocks|Food-lab syrup-density demonstration|Matched food-safe demonstration wax blocks;Fine mould seam;Flat support and wetting edge;Blocks remain intact instead of dissolving into the test liquid
"""

DEFAULT_PROPS = {
    "bearing_inspection": ["caliper", "bearing_cage", "parts_tray", "cloth"],
    "billiards_room": ["cue_rack", "chalk", "scoreboard", "cloth"],
    "orchard_packing": ["crate", "scale", "carton", "basket"],
    "putting_corner": ["putter", "basket", "bench", "sports_ball"],
    "coin_service": ["screwdriver", "spring", "parts_tray", "manual"],
    "bookshop": ["books", "bookend", "receipt", "twine"],
    "ceramic_workshop": ["tile_stack", "sponge", "glaze_jar", "bucket"],
    "soap_packing": ["wrapping_roll", "stamp", "twine", "scale"],
    "confectionery": ["mould", "scraper", "ingredient_jar", "wrapping_roll"],
    "renovation_floor": ["timber_stack", "ruler", "gloves", "tool_case"],
    "film_studio": ["sandbag", "light_stand", "tool_case", "cable_coil"],
    "residential_pool": ["skimmer", "towel", "deck_chair", "bucket"],
    "park_path": ["bench", "bin", "bollard", "plant_pot"],
    "canal_basin": ["rope_coil", "bollard", "shed", "tool_case"],
    "warehouse_aisle": ["pallet", "hand_truck", "shelving", "carton"],
    "greenhouse": ["watering_can", "seed_packets", "trowel", "plant_pot"],
    "scrap_yard": ["tyre_stack", "bin", "tool_case", "scale"],
    "museum_archive": ["archive_box", "framed_art", "cloth", "ledger"],
    "tailoring": ["scissors", "ruler", "thread_spool", "fabric_swatches"],
    "stained_glass": ["pliers", "foil_roll", "brush", "tool_case"],
    "gasket_inspection": ["caliper", "parts_tray", "gloves", "manual"],
    "mosaic_restoration": ["brush", "mortar_bowl", "scraper", "chart_clipboard"],
    "pastry": ["rolling_pin", "cutter", "cooling_rack", "ingredient_jar"],
    "electronics": ["probe_holder", "multimeter", "cable_coil", "parts_tray"],
    "recording_studio": ["headphones", "meter_rack", "cable_coil", "manual"],
    "printmaking": ["squeegee", "ink_tin", "cloth", "wrapping_roll"],
    "theatre": ["light_stand", "meter_rack", "tool_case", "cloth"],
    "optics_lab": ["protractor", "clamp", "cloth", "tool_case"],
    "dye_lab": ["pipette_stand", "bottle", "beaker", "cloth"],
    "instrument_repair": ["loupe", "parts_tray", "clock_movement", "manual"],
    "bowling_lane": ["ball_rack", "bowling_pin", "scoreboard", "towel"],
    "air_hockey": ["hockey_mallet", "scoreboard", "sports_ball", "cloth"],
    "sports_equipment": ["sports_ball", "basket", "towel", "bench"],
    "beach_sports": ["net_post", "sports_ball", "deck_chair", "towel"],
}

# Exactly five categories and five environments per family, chosen as one sibling set.
# The explanatory sentence is the real activity that makes the layout meaningful.
FAMILY_DESIGNS = {
    "G-3": (
        "tailor metal soap pastry foam",
        "Sort manufactured pieces by both profile and size before packing matched sets.",
    ),
    "G-5": (
        "ceramic pcb leather gasket pastry",
        "Place each component onto its colour-coded registration station during assembly.",
    ),
    "G-8": (
        "metal tailor foam soap glass",
        "Align the selected inspection component directly beneath its reference sample.",
    ),
    "G-9": (
        "tailor metal soap glass foam",
        "Inspect the requested component profiles only within the designated work zones.",
    ),
    "G-13": (
        "gantry steel_ball pawn terminal vacuum",
        "Demonstrate a numbered three-station service route on a clearly gridded working surface.",
    ),
    "G-15": (
        "vacuum gantry pawn steel_ball hockey",
        "Navigate a gridded test layout whose blocked cells are explicit no-go stations.",
    ),
    "G-16": (
        "gantry pawn vacuum terminal coin",
        "Visit every service checkpoint before parking at the marked output station.",
    ),
    "G-18": (
        "vacuum gantry pawn hockey steel_ball",
        "Demonstrate a shortest orthogonal route between marked service positions.",
    ),
    "G-21": (
        "foam tailor pcb ceramic_transfer leather",
        "Reveal a stationary inspection arrangement after an opaque protective cover passes over it.",
    ),
    "G-24": (
        "gasket glass pastry wood foam",
        "Slide pre-cut components into matching registration outlines without turning them.",
    ),
    "G-25": (
        "metal tailor ceramic soap glass",
        "Rotate each component to its template orientation and then slide it into its matching seat.",
    ),
    "G-29": (
        "postcards proofs engraving swatches ceramic_transfer",
        "Read a genuine printed or engraved measurement chart and mark the requested extreme.",
    ),
    "G-31": (
        "terminal jack pin port proofs",
        "Follow a directed connection diagram rendered as a real routing or service display.",
    ),
    "G-39": (
        "metal pastry leather foam soap",
        "Transfer a temporary inspection frame between two unchanged sample components.",
    ),
    "G-41": (
        "control postcards leather_stamp ceramic_transfer proofs",
        "Demonstrate weighted grid routing on an actual service or teaching board with all costs legible.",
    ),
    "G-43": (
        "wood foam ceramic_transfer engraving glass_etch",
        "Identify room function from a complete architectural miniature or faithfully printed furniture plan.",
    ),
    "G-45": (
        "pawn terminal pin gantry proofs",
        "Demonstrate a keyed route where the required key and destination retain their explicit identity.",
    ),
    "G-47": (
        "terminal pawn pin gantry proofs",
        "Demonstrate a service route that collects both access tokens before reaching its destination.",
    ),
    "G-51": (
        "ceramic_transfer swatches control proofs leather_stamp",
        "Continue a colour-repeat proof using the same physical sample or printed proof system.",
    ),
    "G-54": (
        "eyelet jack terminal port pin",
        "Connect the matching endpoints during lacing, patching, plumbing or route-board preparation.",
    ),
    "G-131": (
        "pastry gasket tile leather pcb",
        "Choose the next size and colour in a graduated manufacturing sample series.",
    ),
    "G-134": (
        "foam glass soap wood felt",
        "Select the matching small component in an alternating large-small sample sequence.",
    ),
    "G-135": (
        "ceramic tailor metal icing rubber_floor",
        "Select the matching large component in an alternating small-large sample sequence.",
    ),
    "G-136": (
        "glass_etch proofs swatches control postcards",
        "Inspect points inside the shared coverage of two transparent physical overlays or printed masks.",
    ),
    "G-138": (
        "soap ceramic tailor metal icing",
        "Find the lone colour batch among otherwise repeated inspection samples.",
    ),
    "G-140": (
        "tailor leather glass foam pcb",
        "Identify the unobscured top piece in a stack of real thin components.",
    ),
    "G-147": (
        "gasket pastry wood tile leather",
        "Find a single wrong component profile in a batch of matching parts.",
    ),
    "G-158": (
        "seal jack glass_ring donut proofs",
        "Separate genuinely hollow samples from solid or filled examples without altering the hole predicate.",
    ),
    "G-160": (
        "labels engraving postcards ceramic_transfer leather_stamp",
        "Compare authentic printed stock numbers or calibrated sample values and mark the maximum.",
    ),
    "G-161": (
        "soap pastry metal foam tile",
        "Inspect the second-largest part in a measured size set.",
    ),
    "G-167": (
        "metal tailor glass leather wood",
        "Measure the longest straight cut edge of one manufactured outline.",
    ),
    "G-168": (
        "tile labels leather gasket glass",
        "Select the blank whose measured rectangular aspect ratio is nearest square.",
    ),
    "G-169": (
        "eyelet jack terminal port proofs",
        "Locate the exact crossing of two laid-out reference runs without treating the crossing as a connection.",
    ),
    "G-174": (
        "billiards coin pastry gasket ceramic",
        "Arrange circular stock by decreasing outside circumference on a packing or service surface.",
    ),
    "G-189": (
        "engraving swatches proofs ceramic_transfer postcards",
        "Lay out the perpendicular construction line through the middle measured point between two reference rails.",
    ),
    "G-193": (
        "swatches proofs leather_stamp ceramic_transfer control",
        "Extend a repeating size pattern in a real production proof without inventing a new rule.",
    ),
    "G-194": (
        "seal hoop glass_ring coil donut",
        "Bring two intact annular objects into concentric alignment while preserving their different radii.",
    ),
    "G-202": (
        "engraving proofs postcards control swatches",
        "Review a measured waveform and place inspection marks only at its local peaks.",
    ),
    "G-206": (
        "gasket glass pastry leather metal",
        "Identify the single five-sided manufactured component in a mixed-profile batch.",
    ),
    "G-212": (
        "sign control swatches postcards proofs",
        "Inspect a circular direction-label sequence and mark the sole reversed indicator.",
    ),
    "G-217": (
        "terminal pin engraving swatches proofs",
        "Locate the sample at the exact centre of the observation field using position alone.",
    ),
    "G-218": (
        "wood glass metal tailor proofs",
        "Compare the three interior corners of a precisely cut or plotted triangular template.",
    ),
    "G-219": (
        "soap tile tailor packing icing",
        "Identify the leftmost component in a production inspection layout.",
    ),
    "G-221": (
        "ceramic glass leather pcb proofs",
        "Inspect nested square inlays or proof panels and trace the innermost boundary.",
    ),
    "G-222": (
        "billiards pastry ceramic gasket proofs",
        "Identify the external contact point of two circular profiles without adding overlap.",
    ),
    "G-223": (
        "eyelet jack pcb metal proofs",
        "Identify level straight runs among horizontal and vertical workshop reference segments.",
    ),
    "G-240": (
        "tailor ceramic soap metal proofs",
        "Complete the missing finishing outline on the unbordered pieces while preserving existing borders.",
    ),
    "G-247": (
        "postcards proofs engraving leather_stamp ceramic_transfer",
        "Find the Chinese glyph within a real type, catalogue or transfer proof of mixed symbols.",
    ),
    "G-248": (
        "gasket tailor glass wood icing",
        "Reject the only asymmetric profile in a set of otherwise symmetric manufactured parts.",
    ),
    "G-250": (
        "glass_etch proofs swatches control postcards",
        "Demonstrate the common area of three real transparent masks or documented overlapping circles.",
    ),
    "G-273": (
        "buoyancy_lab buoyancy_pool buoyancy_greenhouse buoyancy_workshop buoyancy_pastry",
        "Compare equal-volume test bodies in two liquid baths without changing the density relation.",
    ),
    "O-2": (
        "paint glaze dye ink fondant",
        "Show an explicit pigment-mixing proof, keeping the two input swatches separate from the result window.",
    ),
    "O-5": (
        "labels swatches leather_stamp ceramic_transfer proofs",
        "Remove one designated symbol from a real production proof while retaining all other positions.",
    ),
    "O-6": (
        "metal gasket tailor glass wood",
        "Rotate one fabricated component around its actual registration pivot into the target outline.",
    ),
    "O-9": (
        "proofs swatches engraving leather_stamp ceramic_transfer",
        "Transfer a demonstrated scale rule to a second design in a physical pattern or engraving proof.",
    ),
    "O-10": (
        "proofs ceramic_transfer swatches leather_stamp engraving",
        "Apply the demonstrated fill or outline finish to a second motif in a real proofing workflow.",
    ),
    "O-11": (
        "proofs swatches control leather_stamp ceramic_transfer",
        "Transfer both the demonstrated colour and vertical registration shift to the second proof motif.",
    ),
    "O-12": (
        "ceramic_transfer proofs swatches control leather_stamp",
        "Apply a two-stage colour-and-size specification on a clearly divided manufacturing proof.",
    ),
    "O-13": (
        "engraving proofs swatches leather_stamp ceramic_transfer",
        "Apply the demonstrated outline finish and vertical placement change to the second motif.",
    ),
    "O-14": (
        "swatches ceramic_transfer proofs leather_stamp engraving",
        "Apply the demonstrated scale and outline changes in the stated order on a real proof carrier.",
    ),
    "O-15": (
        "billiards hockey steel_ball bowling practice_ball",
        "Replay a measured enclosed rebound trajectory using an object whose planar collision envelope fits it.",
    ),
    "O-16": (
        "stage_light optical_light studio_light museum_light print_light",
        "Superpose two actual coloured-light patches on a matte receiving surface.",
    ),
    "O-18": (
        "optics gel glass_display glass_factory optical_control",
        "Demonstrate refraction through a calibrated transparent interface without changing its normal or index.",
    ),
    "O-19": (
        "optics glass_display glass_factory optical_control gel",
        "Demonstrate a calibrated reflective interface with the exact incident and reflected beam geometry.",
    ),
    "O-21": (
        "wood ceramic glass gasket pcb",
        "Fit the matching precision-cut insert into a real structure's measured missing patch.",
    ),
    "O-22": (
        "crate wood soap tile lego",
        "Rearrange load-bearing blocks among three stack locations to match the separate target layout.",
    ),
    "O-23": (
        "book standing_tile soap_bar timber wafer",
        "Stage a branching toppling demonstration with a trunk, two branches and a deliberately measured stopping gap.",
    ),
    "O-24": (
        "book soap_bar timber standing_tile wafer",
        "Stage a linear toppling demonstration whose freestanding pieces and stopping gap remain measurable.",
    ),
    "O-25": (
        "lego wood ceramic pcb foam",
        "Assemble one matching modular part onto an existing structure using the provided step reference.",
    ),
    "O-27": (
        "billiards steel_ball coin hockey practice_ball",
        "Move two identity-coloured objects into their own marked receiving positions.",
    ),
    "O-29": (
        "control postcards swatches ceramic_transfer leather_stamp",
        "Show counted collections on a real tally or transfer display with the exact absorption rule explicit.",
    ),
    "O-30": (
        "book soap_bar timber standing_tile wafer",
        "Insert new pieces into the nearest-height grouping on a purposeful stock-display surface.",
    ),
    "O-31": (
        "control proofs postcards swatches ceramic_transfer",
        "Present a greedy size-consumption demonstration using deliberately representational physical task media.",
    ),
    "O-32": (
        "dolly cleaner sweeper boat gantry",
        "Follow the stored continuous guide curve with a recognisable machine whose support and turning envelope fit that sample.",
    ),
    "O-33": (
        "gasket pastry tailor ceramic wood",
        "Count all complete components in a real stock-inspection layout exactly once.",
    ),
    "O-34": (
        "eyelet jack terminal port pin",
        "Connect numbered service points in order using a real thread, cable, tube or route-board convention.",
    ),
    "O-36": (
        "tile pcb soap wood foam",
        "Shift the entire registered component batch by the instructed number of grid positions.",
    ),
    "O-37": (
        "lamp studio_lamp plant_lamp warehouse_lamp meter_lamp",
        "Test the positional switching rule on actual lamps in five distinct working systems.",
    ),
    "O-38": (
        "pastry tailor soap pcb ceramic",
        "Keep the majority-colour production batch and visibly deselect the other batches.",
    ),
    "O-39": (
        "pin terminal pawn gantry proofs",
        "Mark the traversed route through an unchanged maze using a real route-board or service-layout convention.",
    ),
    "O-43": (
        "tailor soap gasket ceramic icing",
        "Remove only components selected by the supplied inspection predicate from a mixed batch.",
    ),
    "O-44": (
        "pipe_rubber pipe_studio pipe_water pipe_copper pipe_garden",
        "Rotate supported elbow modules until the four existing connections form one closed loop.",
    ),
    "O-45": (
        "leather_stamp proofs swatches ceramic_transfer control",
        "Complete a real serial proof of colours, shapes or printed numbers with its rule unchanged.",
    ),
    "O-46": (
        "wood gasket glass pastry foam",
        "Transfer each shaped component into its own matching jig in the stated order.",
    ),
    "O-47": (
        "wood ceramic metal soap pcb",
        "Solve an actual numbered sliding-tile tray with one empty seat and preserved move order.",
    ),
    "O-49": (
        "ceramic swatches glass pcb proofs",
        "Complete a symmetrical tile, fabric, glazing, circuit-proof or print pattern across its existing centre line.",
    ),
    "O-52": (
        "warehouse_lamp lamp studio_lamp plant_lamp meter_lamp",
        "Test a paired stop/go controller with the exact countdown and opposite signal changes.",
    ),
    "O-53": (
        "clock ceramic_clock studio_clock garden_clock shop_clock",
        "Set a real dial forward by the requested time while preserving its sparse source markings.",
    ),
    "O-54": (
        "control studio_lamp plant_lamp warehouse_lamp meter_lamp",
        "Calibrate a real slider-and-switch assembly whose button changes at the specified threshold.",
    ),
    "O-55": (
        "wood ceramic metal wax glass",
        "Inspect five materially different rigid polycube constructions through the same measured 180-degree camera orbit.",
    ),
    "O-56": (
        "ceramic_transfer proofs swatches leather_stamp engraving",
        "Complete a real pattern-study matrix on a natural production proof carrier.",
    ),
    "O-58": (
        "labels swatches leather_stamp ceramic_transfer proofs",
        "Delete the designated item from a proof sequence and close only the resulting gap.",
    ),
    "O-59": (
        "labels swatches leather_stamp ceramic_transfer proofs",
        "Insert a specified symbol into a real production proof and shift the remaining sequence to make room.",
    ),
    "O-60": (
        "labels swatches leather_stamp ceramic_transfer proofs",
        "Replace one designated production-proof symbol while keeping every other entry in place.",
    ),
    "O-61": (
        "labels swatches leather_stamp ceramic_transfer proofs",
        "Insert the requested matching symbols into a production sequence until its count constraint is met.",
    ),
    "O-62": (
        "practice_ball steel_ball billiards beach_ball bowling",
        "Show a measured vertical motion experiment with gravity and initial conditions kept explicit.",
    ),
    "O-64": (
        "pastry embroidery ceramic foam leather",
        "Fit animal-profile manufactured pieces into matching silhouette seats without substituting live animals.",
    ),
    "O-65": (
        "pastry embroidery ceramic foam leather",
        "Sort animal-profile manufactured pieces by their measured size while keeping every species silhouette intact.",
    ),
    "O-75": (
        "vessel_lab vessel_greenhouse vessel_pool vessel_workshop vessel_optics",
        "Equalise connected liquid columns through a physically visible common lower manifold.",
    ),
    "O-85": (
        "metal tailor ceramic glass wood",
        "Turn each rigid manufactured profile about its own centroid at the instructed angle and speed.",
    ),
}

# Symbol manipulation uses real proof/inspection media: no rigid object is claimed to grow,
# change shape or disappear by itself. These source dynamics remain a represented operation.
PROOF_FAMILIES = {
    "G-29",
    "G-41",
    "G-51",
    "G-136",
    "G-160",
    "G-189",
    "G-193",
    "G-202",
    "G-212",
    "G-247",
    "G-250",
    "O-5",
    "O-9",
    "O-10",
    "O-11",
    "O-12",
    "O-13",
    "O-14",
    "O-29",
    "O-31",
    "O-45",
    "O-56",
    "O-58",
    "O-59",
    "O-60",
    "O-61",
}
OPTICS_FAMILIES = {"O-18", "O-19"}
GRID_FAMILIES = {"G-13", "G-15", "G-16", "G-18", "G-41", "G-45", "G-47", "O-36", "O-39"}
TOPPLE_FAMILIES = {"O-23", "O-24"}


def recipes() -> dict[str, dict]:
    """Parse the explicit recipe table."""
    result = {}
    for raw in RECIPE_TEXT.strip().splitlines():
        key, environment, actor, category, title, details = raw.split("|")
        result[key] = {
            "recipe": key,
            "environment": environment,
            "actor": actor,
            "subject_category": category,
            "title": title,
            "object_details": details.split(";"),
        }
    return result


def mark_actor(recipe: dict) -> str:
    """Choose an inspection-mark mechanism consistent with its workshop."""
    if recipe["environment"] == "tailoring":
        return "proc:chalk_trail"
    if recipe["environment"] in {"theatre", "electronics", "recording_studio"}:
        return "proc:led_line"
    return "proc:marker_trail"


def element_binding(family: str, element: dict, recipe: dict) -> dict:
    """Bind actual card element IDs, retaining source contours and semantic roles."""
    eid, source_role, shape = element["id"], element["role"], element["shape_class"]
    desc = element.get("abstract", "")
    lower = (eid + " " + desc).lower()
    actor, role = recipe["actor"], "solid"
    details = [
        "Source element: " + desc,
        "Retain this element's recovered count, contour, position and visibility interval.",
    ]
    if source_role == "background":
        actor, role = "environment_ground", "structure"
        details.append(
            "The environment supplies this whole-scene background; do not create a white overlay."
        )
    elif (
        eid
        in {
            "e_trail",
            "e_stop_marker",
            "e_mark",
            "e_box_source",
            "e_box_target",
            "e_gap_outline",
            "e_outline_dark",
            "e_object_rim",
        }
        or (eid == "e_ring" and family != "G-194")
        or (family == "O-27" and eid.startswith("e_target_"))
    ):
        actor, role = mark_actor(recipe), "mark"
        details.append(
            "This is a source outline, measurement cue or trajectory overlay; it is never an extra rigid actor."
        )
    elif source_role in {"annotation_answer", "annotation_info", "text_label"} or any(
        word in eid for word in ("mark_ring", "answer_ring", "highlight", "mark_point")
    ):
        actor, role = ("decal_print" if "text" in shape else mark_actor(recipe)), "mark"
        details.append(
            "Exact source text or cue only; print on the shared task carrier rather than a plaque for every glyph."
        )
    elif "text" in shape:
        actor, role = "decal_print", "mark"
        details.append(
            "Render the original glyph mask on the natural task carrier with unchanged legibility."
        )
    elif family == "G-273" and eid == "e_liquid":
        actor, role = "liquid_fill", "fluid"
        details.append(
            "Separate liquid body from the two matched test objects; retain their buoyant-depth ordering."
        )
    elif family == "O-75" and eid == "e_liquid":
        actor, role = "liquid_fill", "fluid"
        details.append(
            "A single connected liquid manifold with the recovered column heights and timing."
        )
    elif family == "O-16" and eid in {"e_disc_a", "e_disc_b", "e_overlap"}:
        actor, role = "proc:light_pool", "light"
        details.append(
            "A light patch on a neutral shared receiving screen, never a recolouring solid disc."
        )
    elif family == "O-2" and eid in {"e_pigment_left", "e_pigment_right", "e_mix_fill"}:
        actor, role = "liquid_fill", "fluid"
        details.append(
            "Keep the source input and result colours exact; this is a controlled proof, not a chemistry prediction."
        )
    elif family in OPTICS_FAMILIES and any(w in lower for w in ("ray", "beam")):
        actor, role = "beam", "light"
        details.append(
            "Keep the recovered centreline, optical intersection and timing; scattering makes the beam visible."
        )
    elif family in OPTICS_FAMILIES and any(
        w in lower for w in ("glass", "mirror", "surface", "interface")
    ):
        actor, role = "glass_block", "structure"
        details.append(
            "Use the actual optical interface, with an opaque reflective coating for O-19 and calibrated transmission for O-18."
        )
    elif source_role == "structure":
        role = "structure"
        if family in {"O-75", "G-273"} and any(w in lower for w in ("wall", "tank", "headspace")):
            actor = "glass_block" if "headspace" not in lower else "environment_ground"
        elif "text" in shape or "outline" in lower or "grid" in shape:
            actor = "decal_print"
        elif any(w in shape for w in ("line", "curve", "ring")):
            actor = "rod_rail"
        else:
            actor = "wall_strip" if "wall" in lower else recipe["actor"]
        details.append(
            "Do not thicken, add or remove a task boundary; add construction detail only inside its allowed envelope."
        )
    elif source_role in {"vanishing", "appearing"} and any(
        w in lower for w in ("badge", "arrow", "question", "caption", "callout")
    ):
        actor, role = "decal_print", "mark"
        details.append(
            "An instruction or inspection overlay carried by a real sign/proof panel, with the original show/hide timing."
        )
    elif family in PROOF_FAMILIES:
        actor, role = "decal_print", "mark"
        details.append(
            "A represented operation on the recipe's physical proof carrier; no claim that a rigid part grows or vanishes."
        )
    elif family == "G-43":
        actor, role = "decal_print", "mark"
        details.append(
            "Furniture semantics remain exact measured plan marks on a single physical model/plan carrier; do not replace icons with arbitrary blocks."
        )
    elif family == "O-55":
        actor, role = "polycube", "solid"
        details.append(
            "Requires one reconstructed three-dimensional polycube and camera orbit; never animate projected faces independently."
        )
    elif family == "O-54":
        if "knob" in eid:
            actor, role = "proc:wooden_disc", "solid"
            details.append(
                "A compact real control knob with a contained collar; source translation remains along its guide."
            )
        else:
            actor, role = "proc:light_pool", "light"
            details.append(
                "A masked illuminated readout or switch face, not a rigid panel whose body changes shape."
            )
    elif family == "G-31" and "agent" in eid:
        actor, role = "decal_print", "mark"
        details.append(
            "The triangular navigation indicator remains an exact-shaped service-display cursor, not a round physical terminal."
        )
    elif family == "G-31" and "node_" in eid and recipe["recipe"] == "jack":
        actor, role = "metal_blank", "solid"
        details.append(
            "A circular jack mounting face with its socket contained inside the measured node disc; no annular footprint substitution."
        )
    elif family == "G-54" and eid == "e_shape":
        actor = {
            "eyelet": "fabric_patch",
            "jack": "metal_blank",
            "terminal": "circuit_plate",
            "port": "rubber_gasket",
            "pin": "metal_blank",
        }[recipe["recipe"]]
        details.append(
            "The endpoint is a shaped mounting tab with its connector detail contained inside; retain the source disc, square or triangle profile."
        )
    elif family == "G-158" and eid == "e_solid_point":
        actor = {
            "seal": "rubber_gasket",
            "jack": "metal_blank",
            "glass_ring": "glass_piece",
            "donut": "proc:cookie_round",
            "proofs": "decal_print",
        }[recipe["recipe"]]
        role = "mark" if actor == "decal_print" else "solid"
        details.append(
            "This member is solid: it has no central hole even when other inspected members do."
        )
    elif family == "G-169" and eid == "e_segment":
        actor, role = "rope_line", "solid"
        details.append("Two taut reference runs; crossing means projected overlap, not a junction.")
    elif family in {"G-45", "G-47"} and "key" in eid:
        actor, role = "metal_blank", "solid"
        details.append(
            "A diamond-profile access token; retain its exact colour and disappearance at collection, not the mover's circular body."
        )
    elif family == "O-34" and eid == "e_dot" and recipe["recipe"] in {"eyelet", "jack"}:
        actor, role = "proc:push_pin", "solid"
        details.append(
            "A solid-headed lacing peg or capped patch post, preserving the filled circular source dot rather than introducing a ring hole."
        )
    elif family == "G-223" and "e_line_" in eid:
        actor, role = "rope_line", "solid"
        details.append(
            "A taut thread, cable or manufactured reference strip with precisely horizontal or vertical centreline."
        )
    elif family in GRID_FAMILIES and "agent" not in eid and source_role != "mover":
        actor, role = "decal_print", "mark"
        details.append(
            "A flush station/obstacle mark retaining exact cell occupancy; context objects cannot alter traversability."
        )
    elif family in {"G-54", "O-34", "G-169"} and any(
        w in shape for w in ("line", "curve", "polyline")
    ):
        actor, role = "rope_line", "solid"
        details.append(
            "A thread, insulated cable or tube with exact recovered centreline; crossings are not new junctions."
        )
    elif recipe["actor"] in {"proc:led_dot", "proc:light_pool"}:
        actor, role = recipe["actor"], "light"
    elif recipe["actor"] == "liquid_fill":
        actor, role = "liquid_fill", "fluid"
    elif recipe["actor"] == "decal_print":
        actor, role = "decal_print", "mark"
    details.extend(recipe["object_details"][:2] if role == "solid" else [])
    result = {"element": eid, "actor": actor, "role": role, "details": details}
    if actor == "polycube":
        result["material_actor"] = recipe["actor"]
    return result


def limits(family: str, card: dict, recipe: dict) -> list[str]:
    """State family-specific conditions that the renderer must not silently ignore."""
    values = [
        "Keep all context props outside the union of task silhouettes and swept paths; nothing may hide a target or create a false candidate.",
        "Construction detail stays inside the protected silhouette; surface wear cannot create extra holes, corners, symbols or edges.",
    ]
    if card.get("recovery", {}).get("generic_ok") is False:
        values.append(
            "The source card requires extra recovery beyond colour blobs; satisfy its recorded needs before claiming a matched natural video."
        )
    if family in PROOF_FAMILIES or family == "G-43":
        values.append(
            "This is a real physical proof/inspection carrier displaying the symbolic operation. It is not a claim of spontaneous growth, recolouring or vanishing of rigid objects."
        )
    if family in TOPPLE_FAMILIES:
        values.extend(
            [
                "These are deliberately arranged demonstration pieces. Their standing faces must be flat and their thickness must not close the stopping gap.",
                "Source motion replay preserves the measured sequence; it is not a new Bullet simulation. Check contacts and ground clearance separately for every sample.",
                "If red-on-fall is retained, show it as a controlled inspection illumination or separate status convention, not a physical material changing colour.",
            ]
        )
    if family == "O-32":
        values.extend(
            [
                "Apply this machine only if every segment is a supported continuous route. Reject a sample with ballistic jumps, unsupported spans or a bend smaller than the machine's turn envelope.",
                "The whole machine must remain inside its rail, floor or water support; retain the source path and stop point. Animate wheels, tracks, bogies or steering where visible.",
                "The original red disc's footprint is not an automatic licence to replace its bounding box with a large vehicle; validate clearance and source-to-object correspondence first.",
            ]
        )
    if family in GRID_FAMILIES:
        values.append(
            "Several sources move cell by cell with one-frame jumps. A solid mobile machine cannot teleport: preserve the discrete task with an explicitly actuated board/demo, or flag a timing mismatch instead of silently smoothing it."
        )
    if family == "O-55":
        values.append(
            "Recover the voxel assembly, hidden faces and camera elevation from source evidence. Material-specific cube construction must not alter voxel occupancy; a 2D mask extrusion cannot satisfy this brief."
        )
    if family in {"G-3", "G-24", "G-25", "G-140", "G-174", "G-194"}:
        values.append(
            "Maintain rigid identity and full contours through overlaps. Use supported thin layers and valid paint/height order; never shrink or merge same-colour bodies when they overlap."
        )
    if family in {"O-5", "O-38", "O-43", "O-58", "O-59", "O-60", "O-61"}:
        values.append(
            "Source fade events are inspection/proof animation conventions. If depicting physical removal, show a compatible carrier or actuator and do not describe an unexplained dissolve as real mechanics."
        )
    if family in {"O-15", "O-27", "O-62"}:
        values.append(
            "Choose rolling versus sliding according to this object. Replayed trajectories are task animation, not automatically a friction, inertia or restitution simulation."
        )
    if family in OPTICS_FAMILIES:
        values.append(
            "Preserve interface normals, incidence point and refractive index or mirror law. A different named material must use the required calibrated optical properties; do not infer a new answer from its usual index."
        )
    if family in {"O-75", "G-273"}:
        values.append(
            "Preserve connected volume, liquid boundaries and relative buoyant depths. A mask replay is not a Navier–Stokes or fluid-rigid-body simulation; record that distinction."
        )
    if family in {"G-158", "G-194", "G-222"}:
        values.append(
            "Holes, tangencies and overlapping rings are the task. Do not replace solid source discs with hollow rings, fill source holes, or let thick 3D rims change the predicate."
        )
    if family in {"O-25", "O-22", "O-47"}:
        values.append(
            "Rigid assemblies must preserve part occupancy and legal move order. Isometric source faces require coherent 3D reconstruction, not independent profile fragments."
        )
    if family in {"O-16", "O-2"}:
        values.append(
            "Preserve the exact stated colour operation and per-sample result. Emission, pigment and transparent filtering are different mechanisms and cannot be interchanged silently."
        )
    return values


def build() -> list[dict]:
    """Write all cards and a reviewable five-sibling design table."""
    library = recipes()
    inventory = json.loads(
        (ROOT / "outputs/blender-natural-2500-20260917/planning/family-inventory.json").read_text()
    )
    expected = {f["family_id"] for f in inventory["families"]}
    assert set(FAMILY_DESIGNS) == expected, (
        expected - set(FAMILY_DESIGNS),
        set(FAMILY_DESIGNS) - expected,
    )
    DEST.mkdir(parents=True, exist_ok=True)
    cards = []
    for family in sorted(expected, key=lambda f: (f[0], int(f.split("-")[1]))):
        source = json.loads((SOURCE / f"{family}.json").read_text())
        keys, activity = FAMILY_DESIGNS[family]
        siblings = [library[k] for k in keys.split()]
        assert len(siblings) == 5
        assert len({r["subject_category"] for r in siblings}) == 5, family
        assert len({r["environment"] for r in siblings}) == 5, (
            family,
            [r["environment"] for r in siblings],
        )
        variants = []
        for index, recipe in enumerate(siblings):
            variant = {
                "index": index,
                "key": family.lower().replace("-", "") + "_" + recipe["recipe"],
                "title": recipe["title"],
                "subject_category": recipe["subject_category"],
                "environment": recipe["environment"],
                "task_fit": activity
                + " This sibling uses "
                + recipe["subject_category"]
                + ". "
                + (
                    "The task is represented on a genuine physical proof carrier with its symbols and operation unchanged. "
                    if family in PROOF_FAMILIES or family == "G-43"
                    else ""
                )
                + "Required source relation: "
                + source["task"],
                "object_details": recipe["object_details"]
                + [
                    "Keep task-bearing hue, holes, corner count, size ordering and text exactly as required by this sample; local wear is confined to noncritical surfaces.",
                ],
                "props": DEFAULT_PROPS[recipe["environment"]],
                "protected_state": [
                    source["task"],
                    "Preserve all source element identities, task-bearing colours, counts, topology, relative positions and ordering.",
                    "Preserve source native frame count, frame rate and visibility/event times, or explicitly record and reject a required timing mismatch.",
                    "Preserve the source camera relation and observable task boundary; no answer-bearing decoration or added directional cue.",
                    "Dynamic source invariant: " + source["dynamics"],
                ],
                "physical_limits": limits(family, source, recipe),
                "element_map": [element_binding(family, e, recipe) for e in source["elements"]],
                "sibling_distinction": [
                    {
                        "index": j,
                        "category": other["subject_category"],
                        "environment": other["environment"],
                    }
                    for j, other in enumerate(siblings)
                    if j != index
                ],
                "source_card": str(SOURCE / f"{family}.json"),
                "source_recovery_requirements": source.get("recovery", {}),
                "requires_recovery": list(source.get("recovery", {}).get("needs", []))
                + (["rigid_3d_polycube_and_camera_orbit"] if family == "O-55" else [])
                + (["coherent_isometric_modular_assembly"] if family == "O-25" else [])
                + (
                    ["sample_specific_route_support_and_vehicle_clearance"]
                    if family == "O-32"
                    else []
                ),
            }
            if family in PROOF_FAMILIES or family == "G-43":
                carrier_actor = recipe["actor"]
                if carrier_actor in {"decal_print", "proc:printed_card"}:
                    carrier_actor = "label_card"
                variant["task_carrier"] = {
                    "actor": carrier_actor,
                    "material_category": recipe["subject_category"],
                    "construction": recipe["object_details"],
                    "layout": "One shared physical carrier below the complete task region; a neutral face preserves source marks, with category-specific material visible on its border, thickness and backing.",
                    "protected": "The carrier never adds a candidate, a centre cue or an answer label; keep all task symbols and annotations in the same relative geometry.",
                }
            variants.append(variant)
        card = {"family": family, "variants": variants}
        (DEST / f"{family}.json").write_text(json.dumps(card, indent=2, ensure_ascii=False) + "\n")
        cards.append(card)
    write_docs(cards, inventory)
    return cards


def write_docs(cards: list[dict], inventory: dict) -> None:
    """Write the complete design document and disclose implementation conditions."""
    lines = [
        "# Five natural variants for every VBVR-Bench family",
        "",
        "**Design catalog, 2026-09-17.** Exactly 100 family cards × five variants, each intended for its family's five source samples: **2,500 requested videos**. This document does not claim that rendering or visual acceptance is complete.",
        "",
        "The sibling sets were selected together from the exact source inventory. Each family has five distinct subject categories and five distinct environments. This is not a universal five-theme cycle: a toppling family receives freestanding books, soap, timber, tiles and wafers; a colour-addition family receives five actual light-projection systems; shape predicates receive precisely made real components; inherently symbolic operations use genuine proof or inspection media.",
        "",
        "Object construction follows the recent v2 standard: separate bodies and surface layers, category-specific edges, functional details and coherent scale cues. Four contextual props per scene occupy the context band, outside the task envelope. See [the research and scene guide](blender-natural-2500-reference-guide.md) for primary references including VIPE, Kubric, LucidSim and physical demonstrations. The scenes below are our design proposals, not scenes claimed to appear in those papers.",
        "",
        "Task fidelity conditions are explicit in every card. Recovered mask replay does not automatically establish physical dynamics. O-55 requires a rigid 3D assembly and camera orbit; O-32 vehicles require sample-specific route support and turning clearance; symbolic fade/scale operations require a representational carrier; old recovery failures are not silently accepted. The existing benchmark annotation protocol is retained in exact element maps rather than replaced by freeform images.",
        "",
        "Card files: `configs/blender_natural_2500/families/<family>.json`. Every card records five variants, construction details, props, protected state, physical limits, and a map for every exact existing source element ID. No existing production renderer is changed by this authoring script.",
        "",
    ]
    names = {f["family_id"]: f["family_name"] for f in inventory["families"]}
    for card in cards:
        family = card["family"]
        lines += [
            f"## {family} — {names[family]}",
            "",
            FAMILY_DESIGNS[family][1],
            "",
            "| Variant | Objects and natural setting | Construction | Additional objects |",
            "|---|---|---|---|",
        ]
        for v in card["variants"]:
            lines.append(
                f"| {v['index'] + 1} — {v['title']} | {v['subject_category']}; `{v['environment']}` | "
                + "; ".join(v["object_details"][:4])
                + " | "
                + ", ".join(p.replace("_", " ") for p in v["props"])
                + " |"
            )
        extra = card["variants"][0]["physical_limits"][2:]
        if extra:
            lines += ["", "Conditions: " + " ".join(extra)]
        lines += [""]
    path = ROOT / "docs/blender-natural-2500-designs.md"
    path.write_text("\n".join(lines))


if __name__ == "__main__":
    written = build()
    print(
        f"Authored {len(written)} family cards / {sum(len(c['variants']) for c in written)} variants"
    )
