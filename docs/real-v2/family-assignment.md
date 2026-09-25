# Real-v2 — real objects and environments for all 100 families

Section: **family assignment**. Written 2026-09-16 against `configs/bench500/families/*.json`
(all 100 read), `docs/bench500-blender-interfaces.md`, `docs/family-classification.md`,
`docs/bench500-reseed-constraints.md`, `scripts/bench500/{archetypes,engine_geometry,gate_render}.py`.

**Brief (owner, verbatim):** "replace abstract objects like circles, squares, etc. with something
real like cars, legos, bowling balls, etc. which can fit the video. Backgrounds with varied
background like parking lot, billiards table, etc. whichever is appropriate."

**What this section decides.** For every family: which *property* of each answer-bearing element
carries the answer (that is the thing a real replacement must preserve), and three stagings —
environment plus one real object per element — that a person recognises at a glance. Latent-state
extraction, plan geometry and gates are untouched; a staging here is a *skin over the recovered
state* (position, size, colour, presence per frame come from `state.json`, never from the object).

## 0. Rules the assignment obeys

1. **The state owns geometry.** A real object is only admissible if its top-down (or side)
   silhouette is the state's shape class: a car is a `rect`, a Roomba/puck/ball/coin is a `disc`,
   a hex nut is a `polygon`, a pizza slice is a `triangle`. Silhouette gate: IoU ≥ 0.50 (≥ 0.75
   for exact-footprint archetypes). A 2:1 car on a `square` layer scores ≈ 0.55 — never do it.
2. **Answer colour is `keep_hue`** (or `keep_exact` for mixing families): the object is *tinted*
   to the recovered colour, so "yellow ball" means the ball takes the state's yellow. Objects with
   strong intrinsic patterns (dice pips, billiard numbers, wood grain on a mark) are out on
   answer-bearing elements. Matte/satin only (reseed §3).
3. **Marks** (thin rings, lines, outlines, text) stay decals/prints in the mark presentation
   layer (another section); this section only chooses a *world* whose ground class lets every
   mark clear ΔL* ≥ 8 and ΔE00 ≥ 25 — the gate takes the MIN over all marks, so a family with
   near-black marks gets a pale neutral ground, one with red/yellow/white marks a dark neutral
   ground, and chromatic grounds (green felt, tarmac with paint) only where every answer-bearing
   element is a solid body. Column **Gnd**: P = pale neutral L\* > 75, D = dark neutral L\* < 30,
   C = chromatic allowed.
4. **Camera = the card's `view`** (TD = top_down | oblique_low ≤ 12°; SIDE = side). A vertical
   board seen straight on (whiteboard, fridge door, optical breadboard, clock face) is a legal
   TD world: the plane-normal projection is identical and the engine does not model gravity.
5. **No hands, no arms, no shadows crossing the play area.** Objects that vanish/appear in the
   state do so by cut, so prefer worlds where that has a story (collected, switched off, poured,
   eaten) and accept a stop-motion look elsewhere.
6. **Assets are CC0 / CC-BY with recorded provenance**; the index has zero selectable 3D models,
   so every row's objects are also the shopping list (§4).

## 1. Environment packs (reused across rows)

| Pack | World | Ground (class) | Objects it supplies | Families |
|---|---|---|---|---|
| BOARD | board-game table: plain wood or slate 10×10 / 4×4 lined board | pale maple (P) or slate (D) | draughts pieces, Go stones, felt squares, number cards, wooden pawns | G-13/15/16/18/41, G-31, O-47, O-44, O-21, G-51, O-49, O-56 |
| POOL | billiard / snooker table | green cloth (C) | cue and object balls, cushions, chalk marks, cue-chalk dust | O-15, O-27, G-222, G-174-alt |
| LOT | car park / road surface from a drone | dark asphalt (D) with white paint | cars, vans, buses, cones, painted bays/arrows/diamonds, tape | G-21, G-168, G-212, G-8, O-36-alt, G-189 |
| BAKERY | steel/enamel baking tray, marble counter | white enamel (P) | iced biscuits in cutter shapes (star, heart, diamond, hexagon, pentagon, triangle, arrow, cross), ring doughnuts | O-58–61, O-5, O-43, G-206, G-248, G-240, O-45, G-193, G-161, O-46 |
| HARDWARE | workbench mat | pale grey rubber (P) / black rubber (D) | hex nuts, washers, O-rings, coins, bolt heads, set-squares, pipe elbows, tiles | O-10/13/14, G-158, G-147, G-3, G-9, O-44 |
| CLASS | classroom whiteboard / felt board / desk | white board (P) | magnet shapes, felt shapes, Scrabble & mahjong tiles, number cards, marker lines | O-9–O-14, G-247, G-160, O-34, G-169, G-223, G-202, O-22-alt |
| LAB | optics / fluids bench, vertical breadboard | matte black (D) | laser pointer, glass block, mirror, glass tubes, tanks, printed scales | O-18, O-19, O-75, G-273, O-62 |
| GARDEN | lawn, gravel, sand | mown grass (C) / pale sand (P) / dark bark (D) | hedge maze (foliage), hula hoops, rope, stepping stones, golf balls, tees | G-45/47, O-39, G-250, G-194, O-32, G-202, G-217 |
| STAGE | dark studio floor | black dance floor (D) | spotlight pools, LED pucks, bulbs, gels, backlit acrylic tiles | O-16, O-37, O-52, O-11/O-12 recolour, G-39, O-33 |
| TOY | playmat / LEGO baseplate / puzzle board | pale baseplate (P) | LEGO bricks, Duplo, wooden blocks, animal-face puzzle pieces, toy cars | O-25, O-64, O-65, G-5, O-36, G-43 (dollhouse) |
| LOGISTICS | warehouse / container yard | pale concrete (P) | crates, containers, pallets, tape, stencilled numbers, round AGVs, gantry crane | O-22, O-30-alt, O-47-alt, G-29-alt, G-41-alt |
| CASINO | felt table | dark green/blue felt (C) or black (D) | poker chips, dominoes, playing cards, dice | O-29, O-23, O-24-alt, G-140, O-38 |

## 2. The assignment — one row per family

Property codes: **P** position/path · **C** colour identity · **S** size/length · **Sh** shape
identity · **N** count · **O** order · **Pr** presence (appear/vanish) · **T** text · **A**
angle/orientation · **D** depth/stack order. Flags: **S!** shape identity is the answer (§3.1) ·
**X** overlap / pass-over (§3.2) · **G** in-place growth/scale · **H** teleport hop · **R**
in-place recolour · **V** vanish/appear without mechanism · **L** growing line/ray · **3D**
needs a custom plugin.

| Family | Task (≤ 8 words) | Cam | Gnd | Answer-bearing elements → property (MUST preserve) | Staging A (environment; element → object) | Staging B | Staging C | Flags |
|---|---|---|---|---|---|---|---|---|
| G-13 | Visit numbered cells in order, shortest path | TD | P | start/end/waypoint cells → P+C (3 classes); digits → T (order); agent → P per frame. Keep cell positions, 3 distinct hues, legible 1/2/3, agent centred per cell | BOARD: plain wood 10×10 lined board; cells → green/red/yellow felt squares; digits → printed number cards; agent → orange draughts piece | Tiled hall: 10×10 pale tiles, grey grout = grid; cells → coloured floor mats; digits → number stickers; agent → orange round robot vacuum | LOGISTICS: bay grid painted on concrete; cells → coloured tape squares; digits → stencilled bay numbers; agent → orange puck-shaped AGV | H, T |
| G-15 | Shortest path avoiding X-marked cells | TD | P | start/goal → P+C; X marks → P (blocked); agent → P. Keep X legible as "blocked" | BOARD: blue/red felt squares; X → black tape crosses; agent → yellow draughts piece | Tiled hall + yellow round robot; X → black hazard-tape crosses | LOT-lite: pale concrete bay grid; blue/red painted bays; X → black taped crosses; agent → yellow round sweeper | H |
| G-16 | Visit three blue cells, then red end | TD | P | start/blocks/end → P+C; agent → P | BOARD as G-13 (green/blue/red felt, orange piece) | Tiled hall + orange robot, blue mats | LOGISTICS bay grid, blue tape squares, orange AGV | H |
| G-18 | Shortest Manhattan path start → end | TD | P | start/end → P+C (hue varies per sample); agent → P | BOARD: black-lined board; cells → felt squares in sample hue; agent → painted wooden disc | Tiled hall (dark grout), coloured mats, round robot in sample hue | Hopscotch-style black-painted grid on pale tarmac, coloured painted cells, coloured puck | H |
| G-41 | Max-cost 4×4 path, printed costs | TD | P | cost digits → T; start/goal tiles → P+C; agent → P (covers a digit = by state) | BOARD: 4×4 wooden board; costs → printed cards per cell; agent → yellow token | LOGISTICS: 4×4 floor cells with stencilled numbers, green/red tape cells, yellow puck AGV | Casino-style felt 4×4 with printed values, yellow poker-chip stack | H, T |
| G-45 | Fetch coloured key, reach matching door | TD | P | walls → P (maze); agent green → P; keys → C+Sh (diamond)+Pr; doors (hollow rect) → C+P | GARDEN: hedge maze on pale gravel; agent → green ball; keys → coloured diamond "gem" tokens; doors → coloured painted gate frames | Supermarket from ceiling cam: shelving = walls; agent → green round floor-robot; keys → coloured diamond signs; doors → coloured tape rectangles | Rat maze: dark acrylic walls, white floor, green puck, coloured diamond tiles, coloured recessed doorways | S!(key), V(collected) |
| G-47 | Collect both keys, then red door | TD | P | as G-45 (keys orange/cyan/magenta/blue; door red) | GARDEN hedge maze as G-45 | Supermarket aisles as G-45 | Rat maze as G-45 | S!, V |
| O-39 | Solve 15×15 maze, mark route | TD | P | walls → P; start disc green, flag red → P; route dots → P+O (appear per frame) | GARDEN: drone over hedge maze, white gravel corridors; start → green ball; goal → red flag; route → yellow golf balls set cell by cell | Corn maze (dark maize walls, pale straw floor), yellow pebbles as route | Rat maze: dark walls, white floor, route → yellow floor LEDs lit in order | L |
| G-31 | Shortest directed path over arrow graph | TD | P | nodes → P+C (green/red/white); edges → geometry; arrowheads → A (direction); agent blue triangle → P | Drone over a canal network: nodes → round basins painted green/red/white; edges → canals; arrows → painted flow arrows; agent → blue triangular sail-boat | BOARD: printed route-map board (Ticket-to-Ride style) with one-way arrows; agent → blue triangular pawn | Airport apron: stand circles, taxiway lines with painted arrows, blue triangular pushback tractor | S!(arrow dir.), T3 control |
| O-15 | Ball bounces N times inside box | TD | C | ball → P per frame; trail → P (growing polyline); stop dot → P+Pr | POOL: cue ball rolling through a dusting of blue chalk; trail → chalk track; walls → cushions; stop dot → red sticker | Kids' art: marble dipped in orange paint rolling in a white shoebox lid; trail → paint line | Air-hockey table: black puck, LED-projected orange trail, rails | L |
| O-24 | Which domino falls last before gap | SIDE | P | dominoes → P+A+C (blue standing → red fallen); caption → T; TOO FAR bracket, ellipse → P | Wooden table, light-up dominoes (blue face, lit red when tipped), numbers printed; caption → chalkboard behind; bracket/ellipse → tape and rope ring | CASINO: felt table, same dominoes | Bookshelf: standing books with blue spines that light red when tipped (tilt LED) | R (§3.4) |
| O-23 | Toppling chain branches past a gap | TD | P | START/trunk/branch pieces → P+A (in-plane turn)+C (darken); which never turn → Pr of change | CASINO: dominoes lying flat on felt, each on a pivot pin, spinning 80° and dimming (LED-backlit tiles) | Top-down spinner-paddle chain toy on a pale board | Flip-card turnstile chain on dark floor | R (§3.4) |
| O-62 | Ball under gravity 3 s, ticks | SIDE | D | ball → P (height vs frame); ticks/labels → T+P; g label → T; ground strip → P | Gym wall: red basketball tossed beside a height-taped wall; ground → dark rubber floor edge it drops behind | LAB: red ball on a drop tower with printed metre scale | Playground: red ball beside a painted height chart, drops into a dark pit | — |
| O-75 | Connected tubes level out | SIDE | any | liquid → P (column heights per frame, volume); scales → T | LAB: glass communicating-vessel apparatus, blue-dyed water, printed mm scales; info text → printed card | Acrylic U-tube classroom kit on a stand | Linked glass jars with a bottom hose (kitchen) | — |
| G-273 | Which cube floats higher | SIDE | any | cubes → P (depth); mark → P; liquids → non-AB | LAB: two glass tanks, yellow wooden cubes, red tape frame as mark | Kitchen: two glass jars (water vs syrup), yellow LEGO 2×2 cubes | Aquarium shop: two small tanks, yellow foam cubes | — |
| O-18 | Refracted ray into glass | SIDE | D | interface line → P; normal → P; incident ray → A; angle text → T; refracted ray → A (growing) | LAB: laser into a glass block on a vertical optical breadboard, fog; angle → printed protractor card | Aquarium side view: laser from upper-left into water (interface = surface, hatch = water) | Swimming-pool window: laser into pool at night | L |
| O-19 | Reflected ray off mirror | SIDE | D | mirror line → P; incident → A; text → T; reflected → A (growing) | LAB: laser + plane mirror in fog on breadboard | Still pond at night: laser reflecting off the surface | Bathroom mirror + laser pointer, fog | L |
| O-32 | Ball follows dashed platform curve | TD | P | ball → P along path; dashes → P (structure) | GARDEN: red ball hopping stepping stones across a pale sand/gravel bed (stones blue slate) | TOY: red marble on a curved track of blue LEGO plates | Koi pond: blue lily pads, red ball | — |
| G-21 | Occluder slides over row of objects | TD | D | objects → Pr+Sh+C (must reappear unchanged); occluder → P | LOT: pastel shapes painted on dark playground tarmac (disc/triangle/square/diamond road markings); grey street-sweeper/van drives straight over them | Kitchen: pastel biscuits on a dark slate; grey serving tray slides across | Warehouse: pastel painted floor markers, grey flatbed trolley passes | — |
| O-2 | Subtractive mix fills the square | TD | P | left/right pigments → C (keep_exact); mix fill → C (keep_exact, recolour) | Artist's palette on white paper: two paint dabs; mixing square → masking-tape square filling with the mixed paint | Watercolour pans on white ceramic tile, taped square | Food-colouring drops on a white plate, square dish | R (natural) |
| O-16 | Two discs merge with additive mix | TD | D | discs → P+C (keep_exact); overlap → C (keep_exact) | STAGE: two coloured spotlight pools on a black dance floor gliding together (additive = light) | Two coloured torch beams on a dark wall | Two RGB LED pucks under frosted glass? — no: pools only | X (resolved: light pools) |
| O-37 | Light lamps selected by rule | TD | D | lamps → P (index)+C (lit gold/grey) | STAGE: row of bare bulbs on a black board; lit → emissive gold | Runway/taxiway edge lights on dark tarmac | Row of LED indicator lights on a black server rack panel | R (natural) |
| O-52 | Countdown, then swap signals | TD | D | lights → C (red/green); countdown → T; box → P | Model-railway crossroads (toy): in-road LED signal discs, printed countdown panel | Drone over a junction at night: in-pavement LED discs, white countdown board | Board game "traffic" set, LED discs | R (natural), T |
| O-54 | Slide fader, flip toggle, button turns green | TD | D | knob → P; fill → S; toggle → C+P; button → C; percent → T | Audio mixing console: fader knob, illuminated toggle, lit button, 7-segment readout | Industrial control panel | Modular synth panel | R (natural), T |
| G-51 | Continue the colour pattern, fill slot 5 | TD | P | four squares → C+O; answer → C+Pr | Paint-chip cards laid on white paper; slot 5 → card placed | Coloured square coasters on a white table | LEGO 2×2 bricks on a white baseplate | S!(colour), V |
| O-38 | Keep majority colour, fade the rest | TD | P | kept → C+N+Sh; faded → C+Pr | Candy tray: coloured sweets (round, square, oval) on a white tray; minority ones removed | Buttons on white felt | Coloured tiles/coasters on a pale counter | X (statics overlap → flat objects), V |
| G-3 | Group by shape type, order by size | TD | P | pieces → Sh (2 classes)+S (3 sizes)+P (row order) | HARDWARE: coins (disc) and square tiles / hex? no — squares and triangular set-squares on a pale mat, slid into a row | BAKERY: round cookies, square crackers, triangular tortilla chips | Coasters (round, square, triangular) on a pale table | S!, X (cards) |
| G-174 | Sort circles by circumference left→right | TD | P | circles → S+C+P (pass over each other) | Round coasters/lids of different sizes on a pale table (flat, can slide over) | Pizza bases / tortillas on white marble | Vinyl records + CDs (dark; then D ground) | X (flat only) |
| G-24 | Slide each shape right into its outline | TD | P | objects → Sh+S+A+C; outlines → Sh+P (dashed marks) | Kids' shape-sorter mat: wooden shapes (hexagon, triangle, disc, square) slid into chalk-dashed outlines | BAKERY: iced biscuits into dashed icing outlines on parchment | Fridge door: magnet shapes into dashed marker outlines | S!, X |
| G-25 | Rotate piece, slide into outline | TD | P | pieces → Sh+S+A(rotation)+C; outlines → Sh+P | Same as G-24 (wooden shapes on a pale mat; rotation visible on squares/triangles/hexagons) | BAKERY biscuits | Magnet board | S!, X |
| G-5 | Move each object onto same-colour star | TD | D | objects → C+Sh+P; stars → C+P (thin marks) | Fairground bumper-car floor (dark): coloured bumper cars (round/rect) drive onto painted coloured stars | Warehouse: coloured pallets/pucks to coloured star tape | TOY: coloured toy vehicles on a dark playmat to star stickers | — |
| G-8 | Slide bordered object under starred one | TD | P | mover → P+Sh; green border → P (moves with it); target + red star → P | Shop shelf from above: products on a white counter; mover on a green tray; target carries a red star sticker | LOT-lite: pale concrete, cars, mover car on a green-taped trailer plate | Kitchen: dishes on white cloth, green placemat under the mover | — |
| O-27 | Slide balls into same-colour rings | TD | C | balls → C+P; rings → C+P (dashed marks) | POOL: pink and pale-blue balls into chalk-dashed rings | Boules court (pale sand): coloured boules into drawn circles | Curling sheet: stones with pink/blue handles into painted rings | — |
| O-46 | Move shape cards into matching outlines | TD | P | cards → Sh+C+P+O; outlines → Sh+P | BAKERY: iced biscuits into icing outlines, divider → knife/ruler | Puzzle board: wooden shapes into recessed outlines (TOY) | Magnet board with marker outlines | S! |
| O-64 | Animal faces into matching silhouettes | TD | P | faces → Sh+C+P; outlines → Sh+P | TOY: wooden animal-face puzzle pieces into a puzzle board with recessed silhouettes | BAKERY: animal-face iced biscuits into icing outlines | Felt board: felt animal faces into marker outlines | S!, X (start overlapped) |
| O-65 | Line up animal faces by size | TD | P | faces → S+Sh+P+O; baseline → P | TOY: wooden animal-face pieces on a pale playmat, tape baseline | BAKERY animal biscuits on a white tray, baseline = tray edge line | Felt board | S!, X |
| O-30 | Cluster books by height, insert new ones | SIDE | P | items → S (height)+C (2 classes)+P+O | Bookshelf: books with two spine colours (cluster colour vs insert colour) | Bar shelf: bottles of two label colours | Fence: pickets of two paints | — |
| O-36 | Translate all blocks by k cells | TD | P | blocks → P+C; grid → P | LOGISTICS: square crates on a painted floor grid, all shifted together | TOY: LEGO 2×2 bricks on a baseplate (studs are the grid) | LOT: square golf-cart bays? no — square-footprint robots on a bay grid | — |
| O-47 | Solve 3×3 sliding puzzle | TD | P | tiles → P; digits → T (move with tile) | Wooden numbered 8-puzzle on a table (the real object) | LOGISTICS: eight numbered square crates in a 3×3 taped bay, one bay free | Numbered square floor-scrubber robots in a 3×3 grid | T |
| O-44 | Rotate pipe tiles into a closed loop | TD | P | pipes → A (rotation)+Sh (elbow); tiles → P | HARDWARE: four square tiles each with a blue pipe elbow, rotated on pins | Wooden train-track puzzle: four square boards with curved track | Road-tile mat: four square tiles with a curved blue cycle-lane | S!(elbow), A |
| O-21 | Pick polyomino that fills the gap | TD | P | structure cells → Sh+P; candidates → Sh; panels → C (verdict); moving piece → P+Sh | Paving: blue paving slabs with a gap; four candidate slab groups on grey panels that light pink/green (LED trays) | Wooden pentomino puzzle: blue pieces, candidates on labelled trays | Chocolate bar with missing squares; candidate pieces on plates | S!, R |
| O-22 | Blocks world: reach target stacking | SIDE | P | blocks → C+T (letter)+P+O (stack); target blocks → same; solved text → T | LOGISTICS: lettered coloured shipping containers, gantry crane restacks (crane stays out of the play area) | Alphabet blocks on a table (TOY) | Lettered coloured crates on warehouse shelves | T |
| O-25 | Place brick at correct stud position | SIDE | P | structure → Sh+P; moving brick → P+Sh+C; callout → Sh+T | TOY: real LEGO (already LEGO); callout → printed instruction card | Duplo (larger studs) | Masonry: bricks on a mortar-lined wall, callout → site drawing | — |
| O-6 | Rotate polygon about pivot onto outline | TD | P | shape → Sh+A+P; target → Sh+P (dashed); pivot → P | Wooden L/arrow/triangle block on a pale mat pinned at the pivot, chalk-dashed target | Cardboard sign on a pivot bolt, dashed tape target | Toy road-sign shapes on a whiteboard | S! |
| O-85 | Rotate every shape by stated angle | TD | P | shapes → Sh+A+C; arrows → A; angle text → T; title → T | HARDWARE: coloured shape tiles (hex nut, square tile, set-square, pentagon coaster) on pivot pins; arrows/labels printed on the mat | BAKERY: biscuits rotated on a white tray with printed arrows | Road-sign shapes on a whiteboard | S!(rotation unseen on discs), T |
| G-194 | Slide two rings until concentric | TD | C | rings → S (radii)+C (same hue)+P | GARDEN: two same-colour hula hoops sliding on grass to concentric | Two embroidery hoops on a pale cloth | Two rope rings on sand | X (rings cross → flat hoops fine) |
| O-29 | Red cluster absorbs smaller clusters | TD | C | red balls → N+P (grid grows); targets → C+N+Pr; labels → T | CASINO: red poker chips in a 2-wide raked group; target chips other colours; labels → chalk on felt | Bottle crate: red-capped bottles... no — chips only | Coins on a dark counter with printed labels | G, V, T |
| O-31 | Black ball eats red balls, grows | TD | P | eater → S (×1.4 steps)+P; food → S+P+Pr | Droplet coalescence: black dye drop on a waxed white tile gliding into red dye drops (bead grows on contact) | Oil drop on white ceramic absorbing red drops | Black mercury-like bead in a dark-rimmed white dish | G (natural via droplet) |
| G-39 | Hand green box to the other object | TD | P | objects → Sh+P; source box → P+S (vanishing); target box → P+S (appearing) | STAGE-lite on a white counter: two products; green projected light frame jumps to the other | Two parked toy cars, green LED bay-frame switches | Two plates, green tape square re-laid | V (projected) |
| O-33 | Count the shapes, show total | TD | P | objects → N+Sh+C; count label → T | BAKERY: 6–19 round cookies (or square crackers, star biscuits) on white; count → chalkboard tag | Buttons on white felt, printed count card | Coins on a pale counter | T |
| O-9 | Scale B by A→A' factor | TD | P | shapes → Sh+S; answer → S (morphing) | BAKERY: steel-blue iced biscuits, answer biscuit "grows" (cut) | CLASS: magnet shapes on a whiteboard, printed arrows | STAGE: gobo-projected shapes (scaling is natural for a projection) | S!, G |
| O-10 | Apply outline/fill style change | TD | P | shapes → Sh + style (ring vs disc, stroke width) | HARDWARE: washer (thin outline), thick nut/ring (bold outline), coin/bolt head (fill) in the shape class; arrows printed on mat | Cookie cutter (outline) vs iced biscuit (fill) | Wire shapes vs felt shapes | S! |
| O-11 | Recolour then shift vertically | TD | D | example → C+P; query → Sh+C; recoloured copy → C (recolour); moved copy → P | STAGE: backlit acrylic shape tiles on a light table (colour change = backlight) | LED-lit cookie-cutter outlines? — no: acrylic tiles only | Coloured felt shapes; recolour by cut | S!, R |
| O-12 | Recolour then rescale | TD | D | as O-11 with S | STAGE light-table acrylic tiles; scale → second tile | Whiteboard magnets | Felt board | S!, R, G |
| O-13 | Restyle then shift vertically | TD | P | shapes → Sh + style + P | HARDWARE washers/nuts/coins (as O-10) | Cookie cutters vs biscuits | Wire vs felt | S! |
| O-14 | Rescale then restyle | TD | P | shapes → Sh + S + style | HARDWARE: washer/nut/coin families in 2 sizes | Cutters vs biscuits in 2 sizes | Wire vs felt | S!, G |
| O-45 | Continue the sequence, replace "?" | TD | P | items → C (circle cycle) / Sh (shape cycle) / T (numbers); answer → same | Colour cycle → coloured round sweets; shape cycle → iced biscuits; numbers → house-number tiles; "?" → printed card | Buttons / cookie cutters / number stickers on white | Magnet shapes/numbers on whiteboard | S!, T |
| O-56 | Fill Raven matrix bottom-right | TD | P | patterns → Sh+N+S (black outlines); answer → same | CLASS: wire/black-outline cookie-cutter shapes in a taped 3×3 grid on white paper | Black rubber O-rings, wire triangles, wire squares on a white board | Black marker on whiteboard (decal only) | S!, T3 control |
| G-131 | Continue size/colour sequence, circle it | TD | P | figures → Sh+S (20 px steps)+C cycle; ring → P | BAKERY: square crackers / round cookies / triangular chips in graded sizes, sample colours; ring → red rope ring | Coloured coasters in graded sizes on white | Magnet shapes on whiteboard | S! |
| G-134 | Big-small-big pattern, circle the small | TD | P | figures → Sh+S; ring → P | BAKERY as G-131 | Coasters | Magnets | S! |
| G-135 | Small-big-small, circle next big | TD | P | as G-134 | BAKERY | Coasters | Magnets | S! |
| G-193 | Draw next shape at cycle size | TD | P | row → Sh+S+C; answer → S (grows from a point) in box | BAKERY: five cookies (or triangular chips) in graded sizes; answer → cookie appears in a taped box | Coins/washers in graded sizes | STAGE: gobo-projected discs (growth natural) | S!, G |
| O-58 | Delete symbol at position, close gap | TD | P | symbols → Sh+C+O+P; target → Pr | BAKERY: iced biscuits (triangle, diamond, heart, star, arrow, square, circle, ring doughnut) in a row on a white strip | CLASS: magnet symbols on a whiteboard | Felt symbols on a pale felt strip | S!, V |
| O-59 | Insert symbol at position, shift right | TD | P | as O-58; new → Pr+P | BAKERY | Magnets | Felt | S!, V |
| O-60 | Replace symbol at position | TD | P | as O-58; replacement → Sh+Pr | BAKERY | Magnets | Felt | S!, V |
| O-61 | Insert copies to satisfy count | TD | P | as O-58; inserted → N+Sh | BAKERY | Magnets | Felt | S!, V |
| O-5 | Remove the red-framed symbol | TD | P | symbols → Sh+C+P; target → Pr; red frame → P | BAKERY row; frame → red tape square | Magnets; frame → red marker square | Felt; red ribbon square | S!, V |
| O-43 | Remove object(s) named by rule | TD | P | keep → Sh+C+P; removed → Sh+C+Pr | BAKERY: biscuits (square, round, triangle up/down) | Coloured coasters / tiles | Magnets | S!, V |
| G-136 | Circle dots inside the overlap | TD | P | shapes → Sh+P (translucent); overlap → region+C; dots → P; rings → P | Two theatre gels (disc/rect/triangle/hex) on a white light-table, overlap painted in the state's blend; dots → black sesame seeds; rings → red marker | Two coloured cellophane shapes on white paper, poppy seeds | Two tinted acrylic sheets, black beads | X (statics) |
| G-138 | Outline the unique-colour shape | TD | P | pieces → C (uniqueness)+Sh+S; outline → Sh+P (black) | BAKERY: pastel iced biscuits (triangle, hexagon, rectangle) on white enamel; outline → black icing | Pastel felt shapes on white | Pastel paper cut-outs | S!(colour) |
| G-140 | Outline the topmost overlapping figure | TD | P | figures → Sh+C+D (stack order, translucent); outline → P (red) | CASINO-lite on white: translucent coloured plastic cards/tiles stacked; red marker trace | Coloured acetate shapes overlapping on a light table | Tracing-paper cut-outs | X (stack), S! |
| G-147 | Circle the odd-shaped figure | TD | P | figures → Sh (one differs)+C (all blue); ring → P | HARDWARE: blue-painted discs and set-squares/square tiles; ring → red rope ring | BAKERY blue-iced biscuits | Blue felt shapes | S! |
| G-158 | Ring every hollow point | TD | P | solid → Sh (disc); hollow → Sh (ring); marks → P (red) | BAKERY: round black cookies vs ring doughnuts (black glaze); red rope rings | HARDWARE: black rubber pucks vs black O-rings; red wire rings | Bagels vs buns (dark rye) | S!(hollow) |
| G-160 | Circle the largest number | TD | P | numbers → T (magnitude)+P; ring → P | CLASS: printed number cards scattered on a white desk; red rope ring | Lottery-style numbered discs? no — cards only (digits are state glyphs) | Price tags on white cloth | T |
| G-161 | Mark the middle-size figure | TD | P | figures → Sh+S (3 graded); mark → Sh+P (red outline) | BAKERY: three graded cookies/crackers/chips; red icing outline | Three graded coasters | Three graded magnets | S! |
| G-167 | Circle the longest polygon side | TD | P | polygon → geometry (side lengths, dark outline); mark → P | Rope laid as the polygon on pale sand; red ring → red rope loop | Black tape polygon on a white gym floor | Dark string on pins on a white board | — |
| G-168 | Circle the most square rectangle | TD | D | rectangles → S (aspect)+C; ring → P | LOT: coloured cars, vans, a bus and a Smart-sized car in a dark car park; ring → white painted circle | Books/phones/postcards on dark cloth | Coloured picture frames on dark felt | — |
| G-169 | Circle where two segments cross | TD | P | segments → A+P; ring → P | Two black chopsticks crossed on a white cloth; red rope ring | Two black tape lines on a white floor | Two dark pencils on white paper | — |
| G-189 | Perpendicular through the median point | TD | P | parallels → P; points → P (blue); red line → P (growing) | Two black tape lines on a pale gym floor, blue bottle caps between, red tape laid (line grows) | Two chopsticks + blue beads on white cloth, red string | LOT (pale concrete): two painted lines, blue cones, red paint line | L |
| G-202 | Mark every wave peak | TD | P | wave → geometry (blue polyline); rings+dots → P (red) | Blue rope laid zigzag on pale sand; red rope rings + red golf balls | Blue garden hose on a pale patio; red tees | Blue string on a white board; red marker | L |
| G-206 | Circle the only pentagon | TD | P | pentagon → Sh (5 sides); distractors → Sh (3/4/6/7/near-circle); ring → P | HARDWARE-BAKERY mix: pentagon coaster/biscuit, triangular chip, diamond, hex nut, 50p-style heptagon coin, round cookie; red rope ring | Road-sign shapes on a whiteboard (school-crossing pentagon, yield triangle, diamond warning, octagon) | Cookie cutters | S! |
| G-212 | Circle the arrow pointing the wrong way | TD | D | arrows → A (tangent direction) + P; guide circle → P; ring → P | LOT: drone over a roundabout, painted white arrows on dark asphalt, one reversed; ring → red paint | Arrow-shaped cocktail picks on a dark plate ring | Dart-shaped magnets round a circle on a dark board | S!(arrow) |
| G-217 | Circle the dot at frame centre | TD | P | dots → P (relative to frame centre); ring → P | Black buttons in a column on a white cloth; red rope ring | Black bolts in a column on a pale mat | Black pebbles on pale sand | frame-centre: coverage must stay symmetric |
| G-218 | Mark the obtuse vertex | TD | P | triangle → A (angles, dark outline); mark → P | Dark string triangle on three pins on a white board; red ring | Black tape triangle on a pale floor | Dark rope on pale sand | — |
| G-219 | Circle the leftmost shape | TD | P | shapes → P+Sh+C; ring → P | BAKERY: coloured biscuits (square, triangle, round); red rope ring | Coloured coasters | Magnets | S! (mild) |
| G-221 | Trace the innermost nested square | TD | any | squares → S (nesting)+C; outline → P (blue) | Square nesting-box lids stacked concentric on a table; blue tape outline | Square coasters stacked | Square carpets/rugs nested (drone) | — |
| G-222 | Mark the tangent point of touching discs | TD | C | discs → S+P (tangency); mark → P (tiny black ring) | POOL: two/three balls, one pair touching; black sticker ring at contact | Bowling balls on a pale lane approach | Round plates on a white cloth | mark is 10 px: needs presentation |
| G-223 | Ring every horizontal segment | TD | P | segments → A+C; rings → P (dark) | Coloured pencils on a white desk, dark rope rings | Coloured matchsticks on white | Coloured chopsticks | — |
| G-240 | Add a border to unbordered shapes | TD | P | shapes → Sh+C + border attribute; new borders → Sh+P | BAKERY: iced biscuits, some with black icing border; new border → black icing traced | Felt shapes with/without black piping | Coloured tiles with/without black tape rim | S!(border) |
| G-247 | Circle the Chinese character | TD | P | glyphs → T (script identity)+P; ring → P | CLASS: Scrabble letter/number tiles plus one mahjong character tile on a white desk; red rope ring | Letterpress blocks (inked faces) | Fridge magnets + one Chinese character magnet | T, S! |
| G-248 | Circle the only asymmetric shape | TD | P | shapes → Sh (symmetry)+C; ring → P | BAKERY: star, cross, hexagon, heptagon biscuits + one broken/irregular shard | Cookie cutters + one bent one | Felt shapes + one torn | S! |
| G-250 | Colour the triple-overlap region red | TD | C/P | circles → S+P (black outlines); region → P+C (red fill) | GARDEN: three black hula hoops on pale sand; region → red sand poured | Three black rope rings on grass; red petals | Three chalk circles on pale tarmac, red paint | — |
| G-9 | Outline named shapes inside named region | TD | P | regions → Sh (square vs circle outline)+P; shapes → Sh+P; outline → Sh+P (green) | Playground: chalk square and circle on pale tarmac; shapes → coloured wooden blocks (trapezoid, square, disc, triangle); green chalk outline | Kitchen: square placemat outline + round one; biscuits | Gym: taped square + circle, coloured cones? (cones are discs) — blocks only | S! |
| G-54 | Join same-colour pairs, curves not crossing | TD | P | shapes → C (pairs)+Sh+P; curves → C+geometry (growing) | Pastel felt shapes on white cloth; coloured yarn laid between pairs | Pastel biscuits, icing lines | Coloured pegs on a white board, coloured string | L |
| O-34 | Connect numbered dots 1→5 in order | TD | P | dots → P; digits → T+O; segments → P (growing red) | Blue numbered golf balls/pegs on a pale lawn mat; red string laid | Blue bottle caps with number stickers on white; red tape | Orienteering markers (drone), red rope | T, L |
| O-49 | Mirror the left half into the right | TD | P | filled cells → P+C (navy); new cells → P+Pr | Mosaic tray: navy tiles placed into a white grid (LEGO mosaic) | Navy LEGO on a white baseplate | Navy post-it notes on a whiteboard grid | V |
| G-29 | Outline the extreme chart item | TD | P | bars/sectors/points → S (height/angle/position)+C; value labels → T; outline → P (red) | LEGO bar chart: coloured brick towers on a white baseplate, printed labels; pie → real pizza with coloured toppings per slice; scatter → coloured pins on a white board | Printed chart on a whiteboard | Stacked coloured books as bars | T |
| G-43 | Box the named room in the floorplan | TD | P | walls → P (lattice); furniture → Sh (semantic: stove, fridge, tub…); box → P+S (green) | Open-top dollhouse from above, real miniature furniture; green tape box | Stage set: floor plan taped on a pale stage with real furniture | Architectural model (white walls, tiny furniture) | S!(semantic) |
| O-53 | Advance the hour hand N hours | TD | P | hand → A; numerals/ticks → T+P | Real wall clock, straight on (white dial) | Playground human-sundial clock: black plank hand on pale paving, painted numerals | Station clock face | T |
| O-55 | Orbit 180° around a polycube | SIDE | any | cubes → Sh (3D, lavender)+A (viewpoint); edges → geometry | Lavender-painted wooden cubes glued into a polycube on a turntable (object rotates = camera orbits) | Lavender foam cubes on a lazy susan | Stacked lavender cardboard boxes, drone orbit | 3D (§3.6) |

## 3. Flagged lists

### 3.1 Shape identity IS the answer — the real object must BE that shape

Anything that only *approximates* the class (a cone for a triangle, a car for a square) fails the
task before it fails the gate. Catalogue of admissible real objects per state shape class:

| State class | Real objects whose TD silhouette is exactly the class | Used by |
|---|---|---|
| disc | coins, coasters, cookies, poker chips, buttons, bottle caps, balls (top view), pucks, Roomba, plates, pizzas, lids | everywhere |
| ring | washers, O-rings, ring doughnuts, bagels, hula hoops, embroidery hoops, rope loops, bangles | G-158, O-10/13/14, G-194, G-250, O-27 targets |
| square | square coasters, tiles, crackers, post-its, 2×2 LEGO, dice (top), sugar cubes, square lids, Scrabble tiles | G-3, O-36, O-47, G-9, G-221, O-49 |
| rect | cars/vans/buses (top), books, bricks, dominoes, playing cards, containers, phones, picture frames | G-168, O-30, O-22, O-23/24, G-29 bars |
| triangle | set-squares, pizza/cheese/watermelon wedges, tortilla chips, yield/warning signs, pennants, sandwich halves, clothes hangers | G-3, G-131/134/135, G-147, G-206, O-43, G-9 |
| hexagon | hex nuts, honeycomb tiles, hex coasters, hex biscuits | G-138, G-206, G-248, O-9 |
| pentagon | school-crossing sign (US), home plate, pentagon cutter/coaster | **G-206 (the answer)**, G-240, G-248 |
| heptagon | UK 50p / 20p coin, heptagon cutter | G-206 distractor, G-248 |
| diamond | US diamond warning sign, kite, playing-card diamond, diamond "gem" key tokens | G-45/47 keys, O-58–61, G-24, G-21 |
| star | star biscuits/cutters, sheriff badge, star anise, star stickers (thin 4-point stars = tape/paint) | O-58–61, O-5, G-248, G-5 marks, G-8 star |
| heart | heart biscuits/cutters, heart candy box | O-58–61 |
| cross | first-aid cross, cross cutter, jack toy | O-56, G-248 |
| arrow | painted road arrows, arrow signs, darts, arrow cocktail picks, arrow magnets | G-212, O-58–61, G-31 arrowheads |
| trapezoid | trapezoid school table, trapezoid cutter, tangram piece | G-9 |
| irregular polygon / polyline | rope, tape, string on pins, chopsticks, pencils, hose | G-167, G-218, G-169, G-223, G-202, G-189 |
| polyomino / L | pentomino set, paving slabs, LEGO plates, chocolate-bar segments, pipe elbows | O-21, O-6, O-44 |
| text / digits | printed cards, stickers, stencils, Scrabble & mahjong tiles, 7-segment displays — **the glyph mask is the state's own; the object only carries it as a print** | G-13, G-41, G-160, G-247, O-22, O-24, O-34, O-45, O-47, O-52–54, O-62, O-75, O-85, G-29 |
| animal face | wooden animal-face puzzle pieces, iced animal biscuits, felt faces | O-64, O-65 |
| cube (3D) | painted wooden cubes, foam cubes, boxes | O-55, G-273 |

Families in this list: G-3, G-9, G-24, G-25, G-45, G-47, G-131, G-134, G-135, G-138 (colour
identity across mixed shapes), G-140, G-147, G-158, G-161, G-193, G-206, G-212, G-219, G-240,
G-247, G-248, G-31, G-43 (semantic furniture), O-5, O-6, O-9–O-14, O-21, O-43, O-44, O-45,
O-46, O-58–O-61, O-64, O-65, O-85, O-56, G-51 (colour). For these, a *fallback* to
`extruded_slab` in the state polygon is acceptable to the gate but not to the owner's brief —
the slab must carry the material of the named object (icing, anodised steel, painted wood).

### 3.2 Physical constraints that break the abstract dynamics, and the staging that resolves them

| Constraint | Families | Resolution |
|---|---|---|
| **Movers pass over / overlap each other** (abstract paints one on top) | G-174, G-24, G-25, G-3, G-194, O-64, O-65 (start overlapped), O-38, G-136, G-140 (static stacks) | Only **flat, card-like objects** — coasters, biscuits, cards, felt, magnets, hoops, gels — never balls, blocks or vehicles. Bind paint order → build height (later-painted layer sits a card-thickness higher, `tile`/`coin_token`, height_rule flat). Bowling balls / billiard balls are admissible only where the state never overlaps two movers: O-15, O-27, G-222, O-32. |
| **Two discs merge into one with a blended colour** | O-16 (additive), O-2 (subtractive) | O-16 → **coloured spotlight pools** on a dark floor (additive is literally what light does; `emissive_light`/decal, keep_exact). O-2 → **paint** (subtractive is what pigment does). Never two solid objects. |
| **An object grows in place** | O-31 (×1.4 per meal), O-29 (grid regrows), O-9/O-12/O-14 (scale), G-193 (grows from a point), rings that expand from a dot (G-147, G-160, G-168, G-206, G-219) | O-31 → **droplet coalescence** (a bead really grows on contact). Rings/answers that grow → **projected light** marks (STAGE) or accept as drawn (chalk/tape being laid). O-29 → chips raked into a growing stack (accept stop-motion). |
| **Agent teleports one cell per frame** | G-13, G-15, G-16, G-18, G-41, G-31 (node hops) | Stage as a **board game** (a moved piece between frames is exactly what a board-game timelapse looks like). Never a rolling ball or a driving car for a hopping agent; a round robot is the outer limit. |
| **In-place recolour** | O-24, O-23 (fallen = red/darker), O-11, O-12 (recolour), O-21 (panel verdicts), O-33 (dim), O-49 (cells darken), G-250 (fill), G-51 (slot fills), O-37, O-52, O-54 | Natural where the object *is* a light (O-37, O-52, O-54), paint (O-2, G-250) or a placed tile (G-51, O-49). O-24/O-23: side- and top-down tipping never reveals another face, so use **light-up dominoes** (tilt-lit red face, `emissive_light` on the face). O-11/O-12/O-21: **backlit acrylic tiles / LED trays**. Flag R in the table. |
| **Vanish / appear with no agent** | O-43, O-5, O-58–O-61, O-38, O-29 targets, O-31 food, G-45/G-47 keys, O-24 badge/arrow, O-21 outline, O-25 callout, O-39 route dots, G-39 boxes | Keys/food/lamps have a story (collected, eaten, off). Removal families: accept a cut on a stop-motion world (bakery tray, magnet board); never a hand. Route dots → balls/LEDs placed in order. |
| **A line or ray grows over frames** | O-18, O-19 (laser), O-15 trail, G-189, G-202, G-54, O-34, O-39 | Drawn/laid things (tape, chalk, string, paint trail) grow naturally. A laser through fog does not; accept the growth on O-18/O-19 (beam length from state) — flagged L. |
| **Answer defined relative to the frame** | G-217 (centre of canvas), G-219 (leftmost) | Play area must keep the state's centre and extent: `camera.coverage` symmetric, no crop, no oblique_low on these two. |
| **Translucent overlap has its own colour** | G-136, G-140 | The overlap is a separate state layer with its own RGB: render both sheets *opaque* and the overlap as an opaque decal in the recovered blend colour; gels are the story, not the physics. |
| **Structure that must not widen** | G-45, G-47, O-39 mazes; G-13/15/16/18/41 grids | `wall_strip`/`foliage`/`groove` on the exact mask (interface §4: never grow a grid). Hedges are `foliage`, capped 0.35× footprint on >20 % coverage. |
| **Text under a mover** | G-41 (digit under the agent), O-47 (digits move with tiles), O-22 (letters on blocks) | Print the glyph on the tile/block the state says carries it (decal_print bound to the moving layer); the covering is by state. |

### 3.3 Side-view (gravity) families

O-18, O-19, O-22, O-24, O-25, O-30, O-55, O-62, O-75, G-273. All stagings above are
gravity-consistent (crane, shelf, bench, tank, wall, turntable). `surround.board` is false for
side views (interface §4) — the world continues past the play area, so the LAB/LOGISTICS
backdrops must be dressed outside it.

### 3.4 Ground class per family (drives the visibility gate, min over marks)

- **Pale neutral only (P):** every family whose answer includes near-black marks or glyphs —
  G-13, G-15, G-16, G-18, G-41, G-45, G-47, O-39, G-31, G-136, G-138, G-158, G-160, G-167,
  G-169, G-189, G-218, G-222 (black mark), G-223, G-240, G-247, O-34, O-53, O-56, G-43, G-29,
  and the BAKERY/CLASS/HARDWARE families whose marks are red rope/icing on white.
- **Dark neutral only (D):** answer marks are red/yellow/white/lit — G-5, G-8-alt, G-168,
  G-212, O-16, O-37, O-52, O-54, O-62, O-18, O-19, O-11, O-12.
- **Chromatic allowed (C):** every answer-bearing element is a solid body with hue ≥ 25° from
  the ground — O-15, O-27, G-222 (felt + black mark is L\* 45 vs 10, passes), G-194, G-250,
  O-29 (chips on felt).
- **Both near-black and near-white answer layers on one ground** (the G-43 class, no single
  ground clears both): G-31 (white nodes, black edges), G-43 (charcoal walls, white fridge),
  O-52 (white box, black digit — local), O-22, O-24, O-47 (light glyph on a coloured body —
  local). Resolution is the mark-presentation section's backing plate; this section keeps the
  ground pale and relies on the coloured body as the glyph's local ground.

### 3.5 Owner examples vs. gate arithmetic

The owner's own examples pull two ways: **billiards** (green cloth, L\* ≈ 45, chroma high) is
exactly the mid-lightness chromatic ground the reseed measurements failed on for mark-heavy
families, and **parking lot** asphalt (L\* ≈ 20) is the dark-neutral ground the constraints
want. So the assignment uses the pool table for the four disc-physics families whose answers are
balls and chalk marks (O-15, O-27, G-222, G-174-alt) and the car park for rect/arrow families
(G-168, G-212, G-21, G-8-alt), and gives the 60+ mark-heavy families white enamel, white
cloth, pale sand, pale concrete or black rubber — worlds a person still names instantly
(bakery tray, whiteboard, workbench, beach, gym floor).

### 3.6 Needs a plugin or an engine change (not a staging problem)

- **O-55** — the state holds per-frame 2D face polygons; extruded slabs would read as flat
  cards turning. Needs a true polycube + 180° orbit built from the frame-0 face graph.
- **O-24** — already `domino_chain` plugin; the light-up face is an `emissive_light` binding on
  the red track (no new plugin).
- **G-273 / O-75 / O-18** — `liquid_fill`, `glass_block`, `beam` exist; verify the LAB back
  light (`back_light: true`) against the reseed "no coloured bounce" rule.
- **Foliage mazes (G-45, G-47, O-39)** — `foliage` exists; hedge texture must stay below the
  corridor width at 256 px view or fall back to `wall_strip` in dark bark.

## 4. What this assignment needs that the asset root does not have

The index (`configs/bench500/asset_index.json`) holds 25 HDRI + 65 PBR sets and **no selectable
3D model**; the three models on the PVC are excluded. Parametric archetypes cover discs, rings,
blocks, tiles, prisms, rods and walls, so ~70 families need *materials* not models (icing,
anodised steel, felt, painted wood, chalk, tape). Models that must be sourced (CC0/CC-BY, record
`source_url`, `licence`, `author` per file): cars/van/bus (G-168, G-21, G-8), bumper car (G-5),
round floor robot (grid families), draughts piece (BOARD), hex nut / washer / set-square
(HARDWARE), pentagon & heptagon shapes (G-206, G-248), animal-face pieces (O-64/65), LEGO
brick (O-25, O-36, G-29), domino (O-23/24), poker chip (O-29), cookie-cutter shape set
(BAKERY), hula hoop (G-194, G-250), glass block / laser pointer / lab tubes (LAB), mixing
console parts (O-54), wall clock (O-53), miniature furniture (G-43), gantry crane + container
(O-22). Poly Haven (CC0), Quaternius (CC0), Kenney (CC0), ambientCG models (CC0) first;
Sketchfab CC-BY with attribution recorded second.
