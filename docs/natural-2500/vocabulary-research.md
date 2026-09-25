# Natural-2500 — master vocabulary research

Research note, 2026-09-17. Input to the 500-sample × 5-domain natural re-staging campaign
(`vbvr-bench500-blender`). Everything in §1 is **reported** from a page fetched on the date above,
with the URL given. Everything in §2–§5 is **proposal** unless it carries a citation.

Quality bar is the executed 16-video brief in `../vbvr-realignment/docs/design-preview-v2-ideas.md`
(D1 heritage café dominoes, C2 chocolate-coated wafer fingers, P1 refurbished keypad phones): a
**named place**, a **named real object described by its construction**, and **2–4 props** placed
outside the action. Two hard constraints inherited from measurement, not taste:

- the answer-mark visibility gate takes the **MIN over ~6 marks**, so an environment is only usable
  for a family whose every mark clears ΔL\* against its surface
  (`bench500-gate-compounding`, measured 2026-09-16);
- the previous pass produced *"flat diagrams executed in real materials"* — recognisability comes
  from **silhouette, relief and construction**, not from a texture swap
  (`bench500-real-objects-pivot`, owner feedback 2026-09-16).

---

## 1. Reference sweep

### 1.1 The one directly on-point paper

**VIPE — "Visual prompt engineering for video models"** (Geirhos, Li, Wiedemer et al., Google
DeepMind), [project page](https://visual-prompt-engineering.github.io/) ·
[arXiv:2607.25537](https://arxiv.org/abs/2607.25537) · [HTML](https://arxiv.org/html/2607.25537).
This is the same experiment we are running, published: take an abstract sketch-like reasoning task,
re-stage it as a photorealistic scene, measure the video model. **Wan2.2 (TI2V-5B and I2V-14B) is
one of the models under test.**

| what it reports | number / quote | why it matters here |
|---|---|---|
| Effect of re-staging | Veo 3.1 VPCT **41.3% → 59.3%**; Omni Flash **56.3% → 67.5%** | The headline that re-staging helps is measured, not assumed |
| Our base model | Wan2.2 TI2V is *"close to chance (random guessing) in the baseline sketch condition"* and rises above chance with VIPE | Directly predicts the direction for VBVR-Natural on the same model |
| **The control that matters** | an "unnatural texture" arm — 3D-looking, unrealistically textured: *"most models do not show a significant difference between the baseline and unnatural texture condition, suggesting that 3D alone is insufficient and it is indeed visual realism that drives the performance improvement"* | **This is our "flat diagrams in real materials" failure, measured by someone else.** A Blender render with PBR materials but toy staging is predicted to do nothing |
| Realism ladder (Fig. 7, scene consistency, 100 videos/condition) | synthetic baseline **0%** → +railway tracks **11%** → +rail wagons **24%** → +background **59%** | Every increment of *scene* realism (not material realism) paid. Argues for the props and backdrop columns in §2 being load-bearing, not decoration |
| Pipeline | Ideator (VLM) → Editor (**Nano Banana Pro / 2**) → Filter (best of *m*=5, **Gemini 3.1 Pro**); **20 variants/task**, 10 videos/sample, **18,160 videos** | A 5-variants-per-sample budget is one quarter of theirs; theirs is the precedent for best-of-*m* selection |
| Answer preservation | verified **manually** by the authors; they had to background-fill the buckets so *"the model still needs to simulate the trajectory, but the ball doesn't end up in a bucket that can be pre-specified"* | They hit an answer-leak in their own re-staging and patched it by eye. Our analytic reconstruction from stored latent state is strictly stronger — that is a defensible contribution |
| Winning edit patterns (ACE) | material realism (*"matte clay"*, *"textured chalkboard"*), high-contrast isolation (solid dark backgrounds, thick borders), semantic simplification | "High-contrast isolation" independently rediscovers our ΔL\* gate rule |

**The 118 named themes are the single most useful catalogue in the sweep** — theme names were read
from the page text and the `assets/videos/<task>_<id>_var_<theme>.gif` filenames; **no GIF was
viewed**, so the names are reported and the pixels are not. Grouped as they ship:

| task | themes (verbatim) |
|---|---|
| **Physics VPCT** (20) | industrial factory chutes · ancient stone ruins · baking kitchen prep · billiard trick shot · candy sweets landscape · claymation stop motion · construction site steel · garage rube goldberg · macro forest nature · marble run toy · mini golf course · neon cyberpunk arcade · office desk supplies · retro pachinko machine · science chemistry lab · steampunk brass mechanism · water park slides · winter ice slopes · wooden physics puzzle · zen garden bamboo |
| **Conjunctive Search** (19) | arcade joystick panel · billiard table felt · candy assortment countertop · deep sea bioluminescence · DJ mixer interface · fantasy crystal orbs · gemstone jewelry velvet · gym equipment wood floor · holiday ornaments snow · lab plasma balls · macro marbles and dice · neon mini golf · night pool LED floats · photorealistic 3D shapes · pinball arcade bumpers · sci-fi energy cores · synthwave neon grid · twilight LED bocce · vintage toys hardwood |
| **Connect the Dots** (20) | aerial flower beds · building block baseplate · chalk street art · corkboard pushpins · embroidery hoop · frosted cookies baking sheet · glowing neon nodes · gym floor vinyl spots · mobile puzzle UI · PCB terminal nodes · retro arcade CRT · round stickers cardboard · sewing buttons fabric · synth patchbay jacks · wax seals parchment · wet acrylic dollops · whiteboard magnets · wooden board game tokens · yarn pegboard · zen garden stones |
| **Sort 3 Numbers** (19) | AR notification badges · bubblegum bubbles · chalk shooting targets · dry ice smoke bubbles · giant bubble wrap · glass lightbulbs · glossy candy blobs · glowing fireworks · holographic data nodes · inflatable pool floats · latte foam bubbles · numbered balloons · papier mâché piñatas · pop art comic splats · popping boba pearls · soap bubbles · squishy jelly cubes · VR aim trainer targets · water balloons |
| **Maze** (20) | algorithmic pathfinding visualization · animated transit map infographic · classic 2D arcade game · classic Flash web animation · dark mode GPS tracking UI · dark mode UI motion · digital circuit routing · digital rhythm game interface · flat 2D physics sandbox · flat felt stop motion · glossy mobile puzzle interface · industrial cam simulation · layered 2D motion graphics · matte papercraft 3D · neon motion graphics · precise vector math animation · robot vacuum app map · sleek 2D vector puzzle · smooth arcade tabletop · vintage celluloid animation |
| **RushHour** (20) | 3D game engine viewport · anodized metal puzzle box · automated mechanical parking garage · carved wooden puzzle · casual mobile game 3D · drone asphalt parking lot · macro PCB electronics · magnetic whiteboard diagram · minimalist 3D diorama · neon holographic tactical map · port shipping container yard · retro pixel art arcade · sci-fi maglev depot · screen recording web UI · stop motion felt craft · studded plastic brick toy · tournament billiard table · toy slot car diorama · translucent ice blocks on frost · vintage cardboard board game |

**Read the Maze row carefully.** Of the six task families, Maze is the one where their themes are
**rendering styles, not places** — "dark mode UI motion", "precise vector math animation",
"vintage celluloid animation". RushHour, a grid task with *vehicles* in it, got real environments
(parking garage, container yard, maglev depot). Independently of our own findings, they appear to
have concluded that a bare grid does not naturally stage and fell back to style. §5 takes this as
the prior for our grid-pathfinding families. They also report the freeform ideator *"struggles to
find a single variant that is effective across task splits (e.g., Maze sizes or RushHour levels)"* —
i.e. one theme per family will not hold across difficulty.

### 1.2 The counterexample that must be cited, not hidden

| source | what it gives us |
|---|---|
| **Bongard-RWR** — [arXiv:2411.01173](https://arxiv.org/abs/2411.01173) | 60 Bongard problems re-staged from synthetic diagrams into **real photographs** (Pexels API, M=15 candidates/side, GPT-4o filter), 12 images/problem. **Going abstract → real made models worse:** GPT-4o **17/100 on synthetic BPs → 5/60 on Bongard-RWR**; Gemini 1.5 Pro 7/100 → 3/60; Claude 3.5 Sonnet 13/100 → 1/60. Verdict: poor performance *"is not due to domain specificity but rather reflects their general AVR limitations."* |
| **Bongard-RWR+** — [arXiv:2508.12026](https://arxiv.org/abs/2508.12026), ICLR 2026 | 5,400 instances from 54 source BPs, built Pixtral-12B caption → **Flux.1-dev** synthesis → manual verification. Nine concept groups: Size, Position, Count, Branching, Similarity, **Contour**, Shape, **Rotation**, **Angle**. Contour/Rotation/Angle fall below 50%, to ~19% at K=16. **It does NOT run an abstract-vs-real head-to-head** — it compares generated vs real images and finds *"model performance follows similar trends on both datasets."* Do not quote it as a realism delta. It supplies no scene or object taxonomy |

**The tension, stated plainly.** VIPE says re-staging abstract → realistic **helps**; Bongard-RWR
says it **hurts**. The reconciling read — and the framing the proposal should adopt — is that
realism helps when the task is *simulating dynamics the pretraining prior covers* and hurts when
the task is *inducing an abstract relation over a set*, because realism adds nuisance variance to
the induction. VBVR-Natural's physical families (toppling, bouncing, pouring, refraction) sit on
the VIPE side. Its relational families (Raven's, Venn, sorting, counting) sit on the Bongard side
and should be **predicted-null arms**, not expected wins.

### 1.3 Physical-reasoning benchmarks — what they staged, and the realism effect

| source | staged | realism finding |
|---|---|---|
| **Physion** — [arXiv:2106.08261](https://arxiv.org/abs/2106.08261) · [site](https://physion-benchmark.github.io/) | 8 scenarios verbatim: **Dominoes, Support, Collide, Contain, Drop, Link, Roll, Drape**. Renderer **ThreeDWorld (Unity3D)**. Explicitly abstract by design: *"We constructed scenes out of basic 'toy blocks' to avoid confounds from knowledge of object configurations that are common in the real world"* | None measured. But the load-bearing result is that **GNNs given ground-truth physical state match humans while vision models fall far short** — the bottleneck is extracting state from pixels, which is exactly what a natural domain should ease |
| **IntPhys 2** — [arXiv:2506.09849](https://arxiv.org/abs/2506.09849) | Unreal Engine; named environments BasicLevel, SaltFlats, DesertMap, RaceTrack, TropicalIsland, Egypt, ParkingGarage, PrisonCell, Restaurant. **Three splits are an explicit abstractness ladder:** Easy = *"simple environments, colorful shapes"*, Medium = *"diverse backgrounds, textured shapes"*, Hard = *"realistic objects, complex backgrounds"* | **VLMs lose ~4–10 pp Easy→Hard** (Gemini-2.5 Flash 64.4 → 54.5; GPT-4o 57.7 → 54.2) while **humans are flat (96.2 → 95.5)**. But the two *predictive* models go the other way (V-JEPA 2-h 54.0 → 59.4). Realism is not uniformly good or bad — it depends on the model class |
| **Physics-IQ** — [arXiv:2501.09038](https://arxiv.org/abs/2501.09038) · [site](https://physics-iq.github.io/) | **Real filmed video**: 66 scenarios, 396 videos, 8 s, **30 fps at 3840×2160**, Sony a6400 + 16–50 mm, **three perspectives (left/center/right)**, **each scenario shot twice**. Categories: Solid Mechanics, Fluid Dynamics, Optics, Thermodynamics, Magnetism | **"Visual realism is uncorrelated with physical understanding (Pearson's r = −0.46, p=.247 not significant)."** Lumiere is the most realistic and 3rd on physics; Sora is the least realistic and last. **Realism and reasoning are separable axes** — the confound our paired design exists to control |
| **Physics-IQ Verified** — [arXiv:2606.18943](https://arxiv.org/abs/2606.18943) | An audit that refined **57.6% of samples and 34.8% of prompts**; re-scoring moved the ranking by **Kendall's τ = 0.46** | Quote this leaderboard, not the 2025 one. Also a warning: a benchmark's own scoring choices moved half the ranking |
| **V-JEPA intuitive physics** — [arXiv:2502.11831](https://arxiv.org/abs/2502.11831) | Same model, synthetic vs real test sets | **IntPhys (synthetic) 98% → InfLevel-lab (real video) 62%.** A 36-point drop on the same competence from a visual-domain change alone — the strongest single number for "the visual domain moves the measurement" |
| **CLEVRER** — [arXiv:1910.01442](https://arxiv.org/abs/1910.01442) | **Blender + Bullet**; vocabulary is exactly **3 shapes × 2 materials × 8 colors**; 20,000 videos at 5 s / 25 fps; descriptive / explanatory / predictive / counterfactual QA | The canonical abstract staging we are replacing. Makes no claim about transfer |
| **CATER** — [arXiv:1910.04744](https://arxiv.org/abs/1910.04744) | CLEVR universe + inverted cones + a golden "snitch"; actions **rotate, pick-place, slide, contain**; snitch localisation on a **6×6 grid** | The abstract-grid-localisation task whose natural staging §5 has to solve |
| **ComPhy** — [arXiv:2205.01089](https://arxiv.org/abs/2205.01089) | Bullet + Blender, CLEVR vocabulary, hidden **mass ∈ {heavy, light}** and **charge** | Precedent for latent-property families |
| **CRAFT** — [arXiv:2012.04293](https://arxiv.org/abs/2012.04293) | **2D, Box2D** | The abstractness floor |
| **SPACE** — [arXiv:2108.06180](https://arxiv.org/abs/2108.06180) | containment, stability, contact; 15,000 videos with RGB+depth+segmentation+flow+normals | Reports that **synthetic pre-training improves a real-world object-interaction model** — a positive synthetic→real transfer result, the opposite worry |
| **MazeBench / "From Pixels to BFS"** — [arXiv:2603.26839](https://arxiv.org/html/2603.26839v2) | Procedural mazes at 1024², **four palettes (forest, desert, dungeon, meadow)**, with a group holding structure fixed across palettes | **Claude Sonnet 4.6: 6/100 from images → 80/100 from text grids**; Opus 4.7 31 → 90; GPT-4o 16.5% → 68.7% with a grid overlay. **The bottleneck is extracting the grid from pixels, not the search.** Re-staging a grid as a hedge maze moves the task *deeper* into the failing regime — treat grid families as expected-negative |
| **Perception bottleneck** — [arXiv:2512.21329](https://arxiv.org/abs/2512.21329) | Mini-ARC, ACRE, Bongard-LOGO split into perception and reasoning stages | **~80% of failures are perception errors, not reasoning errors** — the mechanism by which a familiar domain could help |
| **Geirhos et al., texture bias** — [arXiv:1811.12231](https://arxiv.org/abs/1811.12231) | *"ImageNet-trained CNNs are biased towards texture"* | The canonical prior that a material swap alone changes model behaviour — which is why the recolour control arm is mandatory |
| **VBVR** — [arXiv:2602.20159](https://arxiv.org/abs/2602.20159) | *"**200 curated reasoning tasks** … over one million video clips"*, with *"**VBVR-Bench, a verifiable evaluation framework** … rule-based, human-aligned scorers"* | ⚠ The paper says **200 tasks**; our local corpus has 100 bench families / 47 PR generators. Reconcile before quoting a family count anywhere |

### 1.4 Abstract-reasoning-into-real-imagery, outside physics

| source | what it gives us |
|---|---|
| **V-PROM** — [arXiv:1907.12271](https://arxiv.org/abs/1907.12271) | Raven's-style matrices built from **real photographs mined from Visual Genome**. The only usable real-object taxonomy in this group: **346 object categories, 84 object attributes, 38 human attributes, 10 counts (1–10)**; relations And/Or/Union/Progression; >300k instances. Best model **61.3%** vs **human 77.8%**. Framing: abstract reasoning *"is otherwise much easier to achieve when applied to a closed set of easily identified symbols"* — real imagery is positioned as harder |
| **KiVA** — [arXiv:2407.17773](https://arxiv.org/abs/2407.17773) · [code](https://github.com/ey242/kiva) | 1,400 object transformations over **real object meshes**, and it names its asset banks verbatim: *"We take 3D models of household objects from Downs et al. (2022)"* (= **Google Scanned Objects**) *"and objects commonly encountered by infants and children from Stojanov et al. (2021)."* Transformation taxonomy: colour, size, number, rotation, reflection. **It does not run an abstract-vs-real comparison** |
| **Gestalt RPM inpainting** — [arXiv:1911.07736](https://arxiv.org/abs/1911.07736) | The converse transfer: *"a self-supervised inpainting model trained only on photorealistic images of objects achieves a score of 27/36 on the Colored Progressive Matrices"* — average for a nine-year-old. Natural-image priors do reach abstract matrices |
| **ARC → natural imagery** | **Not found.** Four search formulations returned only grid-native work (ARC-GEN 2511.00162, "ARC Is a Vision Problem!" 2511.14761, EasyARC 2506.11595, ARC-AGI-2 2505.11831). Report this as *"did not surface in search"*, not as proof of absence — but the niche appears unoccupied |

### 1.5 Scene and object taxonomies to mine

| source | size / structure | what it gives us |
|---|---|---|
| **SUN397 / SUN Database** — [IJCV PDF via Archive](https://web.archive.org/web/2018id_/http://vision.princeton.edu/projects/2010/SUN/paperIJCV.pdf) · [397 labels](https://huggingface.co/datasets/tanganke/sun397/raw/main/README.md) | *"908 distinct scene categories and 131,072 images"*; the benchmark is **397 leaves → 15 second-level nodes → 3 top-level** (`indoor` / `outdoor natural` / `outdoor man-made`) | A human-validated **entry-level** scene vocabulary — the paper certifies these names sit at *"the same level of specificity as human discourse"*, which is exactly the level a video-model prompt wants. ⚠ **The Princeton site is dead (404)**; use the Archive PDF and the HF label list |
| **Places365** — [categories](http://places2.csail.mit.edu/models_places365/categories_places365.txt) · [hierarchy CSV](https://docs.google.com/spreadsheets/d/1H7ADoEIGgbF_eXh9kcJjCs5j_r3VJwke4nebhkdzksg/export?format=csv) | **365 categories**, ~1.8 M images (Standard); the hierarchy sheet is a **per-category multi-label matrix** over 3 top-level and **16 second-level** columns — indoor: `shopping and dining`, `workplace`, `home or hotel`, `transportation`, `sports and leisure`, `cultural`; outdoor man-made: `transportation (roads, parking, bridges…)`, `cultural or historical building/place`, `sports fields, parks, leisure spaces`, `industrial and construction`, `houses, cabins, gardens, and farms`, `commercial buildings, shops, markets, cities, and towns` | **The only downloadable machine-readable 3-level scene taxonomy.** Filter `indoor==1` for tabletop environments and `outdoor, man-made==1` for ground-plane ones; the 16 level-2 columns are a ready-made grouping axis for §2. ⚠ **HTTPS is refused** — plain HTTP only |
| **ADE20K** — [stats](https://raw.githubusercontent.com/CSAILVision/ADE20K/main/README.md) | 27,574 images over **365 scenes**; **707,868 objects from 3,688 categories**; **193,238 annotated object parts and parts of parts** | The **parts** layer is the unique contribution: it tells you a chair decomposes into `leg`/`back`/`seat` — i.e. which sub-parts must exist for an object to read as real rather than as a primitive. That is the §3 "construction" column, sourced empirically |
| **LVIS** — [v1 categories](https://raw.githubusercontent.com/facebookresearch/detectron2/main/detectron2/data/datasets/lvis_v1_categories.py) · [arXiv:1908.03195](https://arxiv.org/abs/1908.03195) | **1,203 entry-level categories**, ~2 M masks over the 164k COCO image pool, federated annotation. Frequency tiers defined in code: **r (rare, <10 images), c (common, 10–99), f (frequent, ≥100)** | The 150+ object backbone at entry-level granularity, **with a built-in frequency tier that proxies how much a generative model has seen a class.** Prefer `f` classes for the natural staging — that is where the pretraining prior VIPE relies on actually lives |
| **Objaverse / Objaverse-LVIS** — [site](https://objaverse.allenai.org/) · [arXiv:2212.08051](https://arxiv.org/abs/2212.08051) · [docs](https://objaverse.allenai.org/docs/objaverse-1.0/) | *"Objaverse 1.0 includes **818K 3D objects**, designed by 160K artists"*; *"a **47K LVIS categorized object subset** … uniquely assigned to one of **1156 LVIS categories**"*. ODC-By v1.0 on the whole; per-object licences vary | **The bridge from an LVIS name to a downloadable mesh.** `objaverse.load_lvis_annotations()` returns `{category_name: [uid, …]}` — precisely the lookup a name→mesh staging pipeline needs. Their own docs: *"I highly recommend using Blender for rendering"*. ⚠ Our own measurement stands: **vet 3–5 uids per class** (`bench500-asset-sources-verified`) |
| **YCB Object and Model Set** — [objects.json](http://ycb-benchmarks.s3-website-us-east-1.amazonaws.com/data/objects.json) · [arXiv:1502.03143](https://arxiv.org/abs/1502.03143) | *"**77 objects divided into 5 categories: Food items, kitchen items, tool items, shape items, task items**"*; ~100 model IDs once multi-variant items split. Verbatim IDs: `001_chips_can`, `004_sugar_box`, `025_mug`, `035_power_drill`, `048_hammer`, `061_foam_brick`, `062_dice`, `065-a_cups`, `070-a_colored_wood_blocks`, `073-a_lego_duplo`, `077_rubiks_cube` | The canonical **manipulable tabletop** set with real meshes and real masses. `062_dice`, `070-a_colored_wood_blocks`, `061_foam_brick`, `053_mini_soccer_ball` are direct natural stand-ins for abstract coloured blocks and bouncing dots. ⚠ **ycbbenchmarks.com returns HTTP 500**; the S3 JSON is live |
| **Google Scanned Objects** — [Fuel API](https://fuel.gazebosim.org/1.0/GoogleResearch/models) · [arXiv:2204.11918](https://arxiv.org/abs/2204.11918) | **1,033 models** (live `X-Total-Count`), every one **CC BY 4.0**. Names embed scale: `Threshold_Porcelain_Teapot_White`, `Tag_Dishtowel_Waffle_Gray_Checks_18_x_26`, `Sterilite_Caddy_Blue_Sky_17_58_x_12_58_x_9_14` | Photogrammetry-quality **real-product** meshes — the asset class that makes a render read as a photograph. Physical scale is partly recoverable from the name string. Already the asset bank KiVA and Kubric chose |
| **EPIC-KITCHENS-100** — [noun classes](https://raw.githubusercontent.com/epic-kitchens/epic-kitchens-100-annotations/master/EPIC_100_noun_classes_v2.csv) · [verb classes](https://raw.githubusercontent.com/epic-kitchens/epic-kitchens-100-annotations/master/EPIC_100_verb_classes.csv) | **300 noun classes / 97 verb classes**, each row carrying a **synonym cluster and a semantic super-category**: `crockery`, `cutlery`, `cookware`, `containers`, `utensils`, `appliances`, `storage`, `furniture`, `vegetables`, `cleaning equipment and material`, `rubbish`. Verbs grouped by outcome: `manipulate`, `split`, `merge`, `transition`, `leave`, `retrieve` | The densest **tabletop-scale** vocabulary in the sweep, and the verb taxonomy is directly reusable as the **action-primitive axis** — `merge` for colour mixing, `split` for partitioning, `transition` for path following |
| **Ego4D** — [site](https://ego4d-data.org/) · [annotation guidelines](https://ego4d-data.org/docs/data/annotation-guidelines/) | *"3,670 hours"*, **51 unique scenarios**; the Bristol paragraph names them verbatim: *"**card games, board games, video games, lego, reading**… **lab work, carpentry**… **cooking, cleaning, laundry, painting, caring for pets, tidying, watering the plants**… **fixing, gardening, woodwork**… **colouring, crafting, crochet, drawing, knitting, sewing**"* | ~15 activity names that double as environment+prop specs. ⚠ **The full 51-name list is not published as text** — it lives in the licence-gated `ego4d.json` `scenarios` field |
| **BEHAVIOR-1K** — [knowledgebase JSON](https://behavior.stanford.edu/knowledgebase/searchable_items.json) · [arXiv:2403.09227](https://arxiv.org/abs/2403.09227) | Exact counts from the index: **1,829 object categories**, **1,016 tasks**, **51 scenes**, 9,589 objects, 3,484 WordNet synsets. Scenes are *named*: `grocery_store_convenience`, `hall_train_station`, `hotel_gym_spa`, `office_cubicles_left`, `house_single_floor`, `Beechwood_0_garden` | **The best single mine for a 150+ object list** — larger and more household-specific than LVIS, WordNet-grounded, and it is the only source shipping an activity vocabulary and named interiors together, in **one fetch** |
| **RoboCasa / RoboCasa365** — [robocasa.ai](https://robocasa.ai/) | **2,500 kitchen environments = 50 real-home layouts × 50 styles**; **3,200+ objects across 150+ categories** sourced from **Objaverse 1.0, LightWheel AI and Luma AI (text-to-3D)**; 365 tasks | The proof-of-method for the structure §2 adopts: **place × style as two independent axes** yields thousands of scenes from ~100 authored pieces. It also validates text-to-3D as an acceptable asset source alongside scans |
| **Habitat family** — [HM3D](https://aihabitat.org/datasets/hm3d/) · [HM3D-Semantics](https://aihabitat.org/datasets/hm3d-semantics/) · [Replica](https://github.com/facebookresearch/Replica-Dataset) · [HSSD](https://3dlg-hcvc.github.io/hssd/) | HM3D **1,000 building-scale scans**; HM3D-Sem **216 spaces, 3,100 rooms, 142,646 instance annotations**, averaging *"661 objects from 106 categories"* per scene; HSSD **211 scenes / 18,656 object models** | Two things: a **clutter-density target** (≈660 objects / 106 categories per believable interior), and HSSD's finding that *"agents trained on just 122 scenes … outperform agents trained on 10,000 scenes from ProcTHOR-10K"* — **scene quality beats scene count**, which is the argument for ~88 curated environments rather than procedural thousands. ⚠ **Replica's 18 scene names exist only inside PNGs** and could not be recovered |
| **Poly Haven** — [api.polyhaven.com](https://api.polyhaven.com/assets) | Live counts 2026-09-17: **997 HDRIs · 861 textures · 521 models**, all **CC0**. Model categories with counts: `props 176`, `nature 110`, `industrial 97`, `furniture 85`, `decorative 76`, `tools 70`, `containers 68`, `plants 57`, `rocks 37`, `seating 34`, `ground cover 32`, `electronics 31`, `lighting 29`, `table 27`, `structures 26`, `appliances 22`, `food 19`, `dishes 13`, `office 12`. HDRI categories: `indoor 301`, `studio 96`, `overcast 134`, `night 61` | The CC0 ground-plane, lighting and prop layer, **API-queryable so the vocabulary can be regenerated rather than hardcoded**. `props 176` + `containers 68` + `tools 70` covers most of §3's prop column; `indoor 301` covers the tabletop lighting cases |
| **ambientCG** — [api](https://ambientcg.com/api/v2/full_json) | **2,010 materials** (exact), **427 HDRIs**, 127 decals, 60 atlases, ≥1,000 3D models; all **CC0, no attribution required** | The surface layer for §2's ground column. Named collections: Onyx, Metal, Fabric, Leather, Paving Stones, Ground, Sand, Rocks, Ice, Snow, Tiles |
| **Kubric** — [github](https://github.com/google-research/kubric) · [arXiv:2203.03570](https://arxiv.org/abs/2203.03570) | **Blender via `bpy`, rendering with Cycles**, physics via **PyBullet**. Asset libraries confirmed: **GSO** (*"≈1k high-quality textured meshes"*), **ShapeNetCore.v2** (51,300 models / 55 categories), **Poly Haven** HDRIs and textures, and **KuBasic** (*"eleven simple assets"* — the primitives). Apache-2.0 | **This is the reference implementation of our exact pipeline.** More useful still: the **KuBasic → GSO axis inside one codebase is a ready-made abstract-vs-natural ablation**, available to cite as precedent or to run as a cheap control |
| **ThreeDWorld (TDW)** — [arXiv:2007.04954](https://arxiv.org/abs/2007.04954) | Unity3D with HDRI skybox lighting; **~2,500 objects across 200 categories** (WordNet synsets) and **500+ materials in 10 categories, many scanned from real materials**; PhysX + NVIDIA Flex for cloth and fluids | The renderer behind Physion. Its material library and the fact that Physion deliberately *avoided* using its realism are both citable |

### 1.6 Fetch failures and caveats, stated

- No VIPE gallery GIF was viewed — **theme names only**, from static HTML and filenames.
- **Princeton SUN site: 404.** **places2.csail.mit.edu: HTTPS refused.** **lvisdataset.org: JS SPA,
  unscrapable.** **ycbbenchmarks.com: HTTP 500.** **Replica scene names: only inside PNGs.**
  **Ego4D's 51 scenario names: licence-gated.** All worked around above, but a re-run of this sweep
  will hit the same walls.
- **Physion++ (arXiv:2306.15668)** was fetched but the fetch degenerated; its accuracy figures are
  **not** quoted here. Its 9 scenario names (Mass-Dominoes, Elasticity-Wall, Friction-Slide, …) are.
- **CoPhy (arXiv:1909.12000)** was never fetched directly; nothing from it is quoted as measured.
- **PhysicsMind (arXiv:2601.16007)** — *"a unified benchmark with both real and simulation
  environments"* over Center of Mass, Lever Equilibrium and Newton's First Law — is the closest
  paper to our exact question, and its **PDF exceeded the fetch cap.** It is worth a manual read
  before the campaign freezes its claims.

## 2. Master environment catalogue

**Schema.** `key` · one-line place · **surface** (the ground or work plane the task is staged on) ·
**backdrop** (what fills the frame behind/around it — for a side view this IS the far wall, for a
top-down view it is the surround beyond the play area) · **props** (3–5 signature objects, always
outside the play area) · **light** · **cams** · **tone**.

- **cams** — `T` top-down over a table or floor · `S` side / eye-level · `O` oblique (a raked
  three-quarter, ≤ 30° off vertical for grid families, free for physical ones).
- **tone** — which lightness class the surface can honestly be built in, because an answer mark has
  to survive a ΔL* test against it: **P** = a pale surface is native here (L\* ≥ 85 — bleached
  maple, white melamine, quartz, plaster, paper, snow, porcelain), **D** = a dark one is native
  (L\* ≤ 20 — asphalt, slate, ebonised oak, black baize, ESD rubber, cast iron), **P/D** = both are
  ordinary in this place and the variant picks one, **M** = the place is intrinsically mid-tone and
  only reaches P or D by laying a tray, mat, board, cloth or paper down — which is legitimate but
  costs one of the environment's identity cues.
- **m/u** — proposal for metres per world unit at a play area ≈ 8.2 units wide, so a family's
  abstract coordinates land at a believable physical size. Table scale ≈ 0.1–0.3, room scale
  ≈ 0.5–1.5, outdoor scale ≈ 1.5–3.

Counts: **93 environments** across 12 categories — **18 P-native, 17 D-native, 37 P/D, 21 M-only** (§2.13).

### 2.1 Domestic — 8

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `dining_table_oak` | a single-slab family table mid-afternoon | oiled oak top, one long seam, ring stains near the edge | a sideboard, a chair back, a rug beyond | pepper mill, folded napkin, fruit bowl, a child's beaker | broad north window, one soft key | T O S | M (P via a linen cloth, D via a slate placemat) | 0.20 |
| `kitchen_worktop` | a domestic worktop between hob and sink | honed quartz (P) or a soapstone slab (D), a faint silicone joint at the upstand | tiled splashback, a knife rail, a kettle | wooden spoon in a crock, tea towel, chopping board, salt cellar | window left + a warm undercabinet strip that never crosses the play area | T O S | P/D | 0.15 |
| `laundry_room` | a utility room floor between machine and basket | pale vinyl sheet with a welded seam, or terracotta quarry tiles | washer front, a drying rack, a boiler door | peg basket, detergent bottle, folded towel stack, a lint brush | one overhead diffuser, cool | T O | P/D | 0.35 |
| `hall_runner` | a hallway floor with a long runner over boards | dark stained boards with a pale flatweave runner laid down the centre | skirting, a coat hook rail, stair spindles | shoe pairs, a post pile, an umbrella stand, a doorstop | hall pendant plus daylight through a fanlight | T O | D (boards) / P (runner) | 0.5 |
| `child_bedroom_floor` | the clear floor by a bed where games get laid out | short pale carpet, or a foam play mat in white/charcoal | bed valance, a toy crate, a low bookshelf | stacking cups, a soft toy, a torch, a tidy box | ceiling shade plus a bedside lamp, both neutralised | T O | P/D | 0.30 |
| `bathroom_shelf` | a glass shelf and basin surround | white ceramic basin deck or a black granite surround | tiled wall, a mirror edge, a towel rail | tooth mug, soap dish, a folded flannel, a jar of cotton buds | one frosted window, very soft, plus a mirror strip | S T | P/D | 0.08 |
| `home_desk` | a writing desk under a window | pale birch ply desk, or a black linoleum desktop (a real drafting finish) | a pinboard, a bookshelf edge, a curtain | anglepoise (off), a mug of pens, a phone charger, a stack of post | window key at 45°, lamp as fill only | T O S | P/D | 0.12 |
| `windowsill` | a deep painted sill, objects lined along it | gloss-painted timber sill, white | glazing bars and a blurred garden beyond | a plant pot, a jam jar, a candle stub, a key dish | strong backlight through the glass — needs a bounce card opposite | S O | P | 0.06 |

### 2.2 Food & drink — 8

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `cafe_table` | a worn café two-top by the window | dark waxed beech, visible tool marks and a cup ring | a bentwood chair, a service counter out of focus | espresso cup and saucer, a sugar pot, a folded paper, a sliding-lid game case | broad window light, one side | T O S | D (M if the table is scrubbed pine) | 0.15 |
| `pastry_board` | a baker's board with creased parchment | wooden board (M) under white parchment (P); or a dark slate patisserie slab | a stainless bench edge, a tiled wall, a rack of trays | palette knife, a dredger of sugar, an opened wrapper, a cooling rack | soft side light to read layers and coating ripple | T O S | P/D | 0.10 |
| `chocolate_bench` | a tempering bench in a small chocolaterie | white marble slab (the real tempering surface) | a stainless tempering machine, a rack of moulds | a polycarbonate mould, a scraper, a thermometer, a piping bag | cool overhead plus a low raking light for gloss | T O S | P | 0.10 |
| `pizza_prep` | a floured prep counter beside the oven | stainless top dusted with semolina (P after flour), or a dark stone peel board | oven mouth, a dough tray rack, a hanging peel | a peel, a dough scraper, a tin of oregano, a portion tub | warm oven glow behind, neutral key over the counter | T O S | P/M | 0.15 |
| `sushi_belt` | the stopped section of a kaiten conveyor | white food-grade PU belt, or a black modular belt | the belt loop, a stack of coloured plates, a chef window | soy bottle, ginger tub, a chopstick sleeve, a priced plate | cool overhead fluorescent, evenly diffuse | T S | P/D | 0.12 |
| `butcher_block` | an end-grain block, scrubbed | end-grain maple (M–P when freshly scraped) | a hanging rail, a steel, a tiled wall | a cleaver laid aside, a scraper, a salt box, paper sheets | cool overhead, slightly hard | T O | M (P when scraped) | 0.15 |
| `pub_bar_top` | a bar counter at closing | dark lacquered mahogany, or a zinc top (M) | pump handles, a back-bar mirror, glass shelves | beer mat, a bar towel, a shaker, a spent till roll | low warm downlights — only for families with no colour answer | S O | D | 0.15 |
| `market_stall` | a produce stall table under an awning | scrubbed deal boards under a white oilcloth, or a slate price board | crates stacked behind, a canvas awning, a scale | a brass scale, a punnet, a price spike, a paper bag roll | overcast daylight under an awning: soft, cool, directional from the open side | T O S | P/D | 0.25 |

### 2.3 Workshop & making — 9

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `woodwork_bench` | a joiner's bench with a tail vice | beech benchtop (M), or a sacrificial MDF sheet painted white | a tool wall with shadow-board outlines, a window | a bench dog, a marking gauge, a glue bottle, shavings swept to one side | window key plus a bench strip, cool | T O S | M (P via the sheet) | 0.15 |
| `fitters_bench` | a metalworker's bench, steel-topped | a steel plate with mill scale and a machined surface-plate insert (D), or a white epoxy top | a vice, a pillar drill, a tool chest | scribe, dividers, a can of cutting fluid, swarf brush | fluorescent tube overhead plus a task lamp | T O S | D/P | 0.12 |
| `electronics_esd` | an ESD bench during rework | grey or white dissipative mat, cloth finish | a component drawer wall, a scope face, a fume arm | tweezers, a reel of tape, a solder spool, a parts tray | a broad LED panel — flat, shadowless, cool | T O | P/D | 0.08 |
| `pottery_bench` | a wedging table in a studio | a plaster bat (P) or a canvas-covered wedging table (M) | shelves of greenware, a wheel, a damp cupboard | a rib tool, a wire cutter, a glaze test card, a sponge bucket | high north window, soft | T O S | P/M | 0.12 |
| `textile_cutting` | a long cutting table in a workroom | a self-healing cutting mat (D, with its printed grid — use only where the family HAS a grid), or a bleached calico cover | a bolt rack, a dress form, a pinboard | shears, a tailor's chalk, a pin tin, a tape measure | even overhead diffusers, cool, no coloured bounce | T O | D/P | 0.12 |
| `letterpress_stone` | a composing stone with furniture and quoins | a steel imposing surface (D), or a galley of white stock | type cases, a proof press, an ink slab | a composing stick, a quoin key, a tympan sheet, an ink knife | one raking lamp — relief on type faces is the whole point | T O | D | 0.06 |
| `jewellers_bench` | a bench pin and skin under a lamp | a light-coloured bench pin and a white bench skin, or a black jeweller's block | a tool rack, a drawing, a rolling mill | pliers, a ring mandrel, a loupe, a sieve of findings | one focused task lamp with a large diffuser | T S | P/D | 0.04 |
| `bike_workshop` | a repair floor beside a stand | sealed concrete, pale (P) or oiled dark (D) | a wheel rack, a stand, a tool board | a track pump, a chain tool, a wheel leant aside, a rag box | high-bay LEDs, neutral | T O | P/D | 0.5 |
| `model_baseboard` | a model-railway baseboard mid-build | a ply baseboard painted matt white, or matt black scenic base | backscene board, a cork roll, a control panel | a rail cutter, a scatter tub, a scale figure sprue, a spirit level | a photo panel from above, even | T O | P/D | 0.05 |

### 2.4 Retail — 7

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `supermarket_gondola` | a shelf bay, part-faced | a white melamine shelf, or a black slatwall shelf | the bay behind, a rail of shelf-edge labels | a price rail, a stock trolley end, a shelf divider, a facing pusher | high-bay fluorescents, hard and cool | T S O | P/D | 0.20 |
| `greengrocer_crate` | graded produce in a wooden crate bed | a crate lined with white tissue, or a black wet-look display tray | a stacked crate wall, a chalked board | a price spike, a paper bag stack, a pair of tongs, a woven basket | a canopy of neutral spots plus ambient daylight | T O | P/D | 0.08 |
| `hardware_bin_wall` | a bin wall and counter in an ironmonger | a zinc counter (M) or a white laminate sales top | rows of louvre bins, a chain reel, a key cutter | a scoop, a paper bag, a parts tin, a brass gauge | one hanging fixture, warm-neutral mix | T S | M/P | 0.10 |
| `pharmacy_counter` | a dispensing counter | white Corian dispensing top | a wall of labelled drawers, a fridge door, a screen | a counting tray, a spatula, a label roll, a mortar | flat, bright, clinical, cool | T S | P | 0.10 |
| `shoe_shop_floor` | the fitting area floor | pale terrazzo, or dark stained oak boards | a bench, a mirrored plinth, a stacked box wall | a foot gauge, a shoehorn, a tissue sheet, a stacked box | recessed downlights plus a shop window | T O | P/D | 0.4 |
| `checkout_belt` | a stopped checkout conveyor | black rubber belt with segment joints (D) — a real, honest dark plane | a till screen, a bagging shelf, a queue rail | a divider bar, a basket corner, a receipt curl, a card terminal | overhead strip, cool and even | T S | D | 0.12 |
| `florist_bench` | a wet bench in a flower shop | zinc bench (M) under white kraft paper, or black rubber matting | buckets of stems, a cooler door, a ribbon rack | secateurs, a twine spool, a spray mister, a card holder | cool daylight from the shopfront | T O | P/D | 0.12 |

### 2.5 Sport & games — 9

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `billiards_table` | a pool table bed, balls removed | green or black wool-nap cloth over slate; the nap direction is visible | pocket rims, a cue rack, a scoreboard | chalk cube, a triangle, a rest, a bridge | a low table light — but raised to ≥ 50° for top-down families | T O | D (P on an ivory cloth) | 0.30 |
| `air_hockey` | an air table with the blower off | white or black perforated PU deck, the hole grid is a real fine texture | goal mouths, a scoring display, an arcade wall | two mallets parked, a returned puck, a token cup | arcade ambient, neutralised, plus one soft top key | T O | P/D | 0.25 |
| `bowling_lane` | the pin deck end of a synthetic lane | synthetic maple lane (P) with the dark foul-line inlay and gutters | pinsetter mask, a ball return, a scoring monitor | a rack of balls, a shoe pair, a lane oil bottle, a foul light | house lighting plus a masking-unit wash — keep it cool | T S O | P | 0.35 |
| `shuffleboard_table` | a polished shuffleboard playfield | a hard-maple playfield, silicone-waxed, with score lines routed and inlaid | the cradle sides, a bar wall, a scoreboard | four weights in a tray, a bottle of wax, a brush, a chalk score | warm over-table light, neutralised for colour families | T O S | P | 0.30 |
| `foosball_table` | the field of a table-football table, rods pushed clear | printed green or blue-grey field (M) — replace with a plain field for colour families | rods, handles, a goal mouth, a score slider | a spare ball, a cork grip, a coin slot, a beer mat on the rail | overhead pendant | T O | M | 0.10 |
| `card_table_baize` | a folding baize table | dark green or black wool baize, a stitched edge | four chairs, a sideboard, a standard lamp | a shoe of cards, a chip tray, a cut card, a score pad | one standard lamp plus soft fill | T O | D | 0.12 |
| `curling_sheet` | pebbled ice at the house end | pebbled ice over painted rings — the only naturally P *floor* | side boards, a hack, a scoreboard | a broom, a stone in the rack, a stopwatch, a marked line | ice-rink high-bay, very cool and even | T O | P | 1.6 |
| `putting_green` | a practice green with cut holes | close-mown bentgrass (M) — a chroma hazard; only for non-colour families | a flag, a bunker lip, a clubhouse edge | a putter laid down, a ball marker, a flagstick, a rake | overcast daylight — flattest and safest | T O | M | 0.8 |
| `darts_oche` | the throw area and board wall | a rubber dart mat with a printed oche (D) | the board and its wire spider, a chalk scoreboard, a light ring | a set of darts in a case, a chalk stub, a flight box, a beer shelf | the board's own ring light plus room fill | S O | D | 0.20 |

### 2.6 Transport — 8

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `parking_lot` | a marked surface car park | asphalt with painted bays (D), or a painted indoor deck (P) | a low wall, a lamp column, parked rows | a wheel stop, a cone, a trolley bay, a ticket machine | high sun ≥ 50°, or overcast; deck = fluorescent | T O | D/P | 2.5 |
| `road_junction` | a four-way crossroads in a quiet town | asphalt with thermoplastic markings | kerbs, a signal head, a bus shelter, shopfronts | a bollard, a drain grate, a signal box, a road cone | overcast is safest; direct sun casts long marking shadows | T O | D | 3.0 |
| `rail_yard` | a flat-bottom track fan and a headshunt | ballast (a texture hazard — use a slab crossing) and concrete sleepers | a signal gantry, a wagon rake, a shed | a point lever, a buffer stop, a rail chair, a wheel chock | overcast, or floodlit at night | T O | M/P | 2.0 |
| `airport_apron` | a stand with its lead-in line | concrete apron slabs (P) with painted stand markings | a terminal pier, a jetway, a fence line | a chock, a cone, a baggage dolly, a ground power unit | flat overcast or apron floodlight | T O | P | 3.0 |
| `garage_bay` | a mechanic's inspection bay floor | epoxy-coated floor, pale grey or near-black, with a painted bay outline | a lift column, a tool chest, a parts shelf | a drain pan, a creeper, a torque wrench, a tyre stack | high-bay LEDs plus an inspection lamp | T O | P/D | 0.8 |
| `loading_dock` | a dock apron and the leveller plate | concrete apron, a steel dock plate (D) | roller shutters, a dock bumper, a trailer nose | a pallet truck, a strap reel, a wheel chock, a stacked pallet | overcast daylight into the shade of the canopy | T O S | M/D | 1.5 |
| `ferry_car_deck` | the vehicle deck between lashing rings | painted steel deck plate, non-slip, dark grey-green (D) or white | frames and stringers, a bulkhead door, a ladder | a lashing chain, a chock, a fire point, a deckhand's cone | deck fluorescents, cool, hard shadows | T O | D/P | 1.2 |
| `bike_rack_plaza` | a paved plaza with a cycle stand row | pale granite setts (P) or a dark resin-bound path (D) | a shelter, a planter, a signboard | a lock, a pannier, a pump post, a litter bin | overcast or high sun | T O | P/D | 1.0 |

### 2.7 Industrial — 8

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `conveyor_deck` | a stopped belt / roller deck section | white food-grade PU belt (P) or black rubber belt (D) | roller banks, a guard rail, a diverter arm | an E-stop mushroom, a photo-eye bracket, a tote, a label printer | overhead strips, flat | T S O | P/D | 0.6 |
| `warehouse_floor` | the floor of a racking aisle | power-floated concrete, pale (P), with bay lines | racking uprights, a mesh deck, a mezzanine edge | a pallet, a dolly, a floor label, a picking cart | high-bay LEDs, even | T O | P | 1.5 |
| `press_shop` | a press bed and its die area | a machined bolster plate, oiled cast iron (D) | the press frame, a guard screen, a coil rack | a die block, a lifting eye, an oil can, a blank stack | local machine lamps, hard | T S | D | 0.3 |
| `bottling_line` | a stopped filler table | stainless slat-top chain (P) | the filler carousel, a guard, a case packer | a crate, a cap hopper chute, an inspection mirror, a label reel | washdown fluorescents, very cool | T S | P | 0.12 |
| `paint_booth` | a booth floor with a grate and masking | a white booth floor, or a grey metal grating | filter walls, a downdraft plenum, a hanging jig | a mask roll, a spray gun in a stand, a mix cup, a tack cloth | booth lighting — the flattest, most even light there is | T S O | P | 0.6 |
| `recycling_sort` | a picking station over a sorting belt | a black belt under a stainless picking table | chutes, bunkers, a magnet drum | a grabber, a bin label, a glove pair, a dust mask | high-bay plus a task strip | T S | D | 0.5 |
| `pipe_yard` | stacked pipe and a laydown area | compacted hoggin (M) or a concrete laydown slab (P) | stillages, a gantry, a fence | a timber bearer, a cap, a paint stick, a tally board | overcast daylight | T O | M/P | 2.0 |
| `foundry_floor` | a moulding floor with sand and flasks | dark green moulding sand (D) | a cupola, a ladle, a pattern rack | a flask, a rammer, a riser pin, a sand riddle | one hot floodlight plus deep shadow — a genuinely D world | T O S | D | 1.0 |

### 2.8 Institutional — 7

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `classroom_desk` | a laminate desk with an inset tray | white or charcoal laminate, a bevelled ABS edge | a whiteboard, a window row, a chair back | a pencil tin, a ruler, an exercise book, a glue stick | ceiling louvres plus a window wall, cool | T O S | P/D | 0.12 |
| `lecture_bench` | a continuous lecture-theatre bench | a linoleum bench top, dark, with a cable grommet | tiered rows, a lectern, a screen edge | a lamp, a folded gown, a notepad, a clicker | downlights at the bench, screen glow excluded | T S | D | 0.15 |
| `library_table` | a reading-room table under a lamp | a green linoleum reading top (D–M) or a bleached ash table | stacks, a catalogue drawer, a window bay | a book rest, a slip box, a pencil, a green-shade lamp | one shaded lamp plus high window light | T O S | D/P | 0.15 |
| `museum_plinth` | a gallery plinth top, object removed | a matt-white plinth deck, or a matt-black one | a gallery wall, a label, a barrier post | a label card, a rail, a mount, a floor mark | museum spots at high elevation, very controlled | T S O | P/D | 0.15 |
| `hospital_ward` | a bay floor between beds | welded vinyl sheet, pale, coved at the wall | a bed frame, a curtain rail, a service panel | a drip stand, a chart holder, a hand-gel post, a stacked tray | flat ceiling luminaires | T O | P | 1.2 |
| `sorting_frame` | a post office sorting frame and bench | a pale sorting bench top, pigeon-hole frame behind | rows of labelled pigeon holes, a bag rack | a rubber thumb, a date stamp, a bundle strap, a tray | overhead strips | T S | P | 0.12 |
| `church_flags` | a flagged nave floor and a step | worn limestone flags (M–P) with lead-lettered ledger slabs | pew ends, a pillar base, a step | a kneeler, a candle stand, a hymn board, a rope post | window light in shafts — dramatic, but hard to control | T O | M | 1.0 |

### 2.9 Outdoor & nature — 8

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `garden_patio` | a patio slab and the lawn edge | riven sandstone slabs, buff (P) or a dark basalt paver (D); pointed joints | a border, a fence panel, a shed corner | a watering can, a trug, a kneeler, a pot of canes | high sun or bright overcast | T O | P/D | 0.8 |
| `hedge_maze` | box-hedge corridors on hoggin | compacted hoggin path, pale (P) | clipped hedge walls — the walls ARE the maze layer | a bench, a sign post, a rake, a gate | overcast is essential: sun puts hedge shadow across the path | T O (≤ 6°) | P | 1.0 |
| `vegetable_bed` | a raised bed with a sown grid | raked tilth, dark loam (D) or a sand-dressed seedbed (M) | bed boards, a cane wigwam, a greenhouse gable | a dibber, a seed packet, a string line, a label bundle | bright overcast | T O | D/M | 0.5 |
| `beach_flat` | wet sand at low tide | firm rippled sand (P when dry, M when wet) | a groyne, a tide line, dunes | a bucket, a driftwood stick, a shell pile, a rake | low sun for texture, or overcast for flatness | T O | P/M | 1.2 |
| `forest_floor` | a clearing of leaf litter and a stump | leaf litter (a texture hazard) with a sawn stump face (M–P) as the play plane | trunks, ferns, a fallen limb | a hand axe, a basket, a hat, a flask | dappled — the worst case; specify overcast or a clearing | T O S | M | 0.6 |
| `snow_field` | tracked, level snow | packed snow (P) — the single cleanest natural pale plane | a fence, a treeline, a ski track | a pole, a mitten pair, a flask, a marker flag | overcast snow light: enormous, soft, cool | T O | P | 1.5 |
| `dry_lakebed` | a cracked playa pan | pale cracked clay (P), the crack polygons are a real grid | distant range, a lone post | a survey peg, a stone cairn, a tyre track, a water bottle | high hard sun, deep blue sky | T O | P | 3.0 |
| `allotment_bench` | a potting bench in the open | a scrubbed deal bench top (M) under a black seed tray | a cold frame, a water butt, a cane bundle | a trowel, a pot stack, a twine ball, a label tin | bright overcast | T O S | M/D | 0.12 |

### 2.10 Water — 7

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `pool_floor` | a tiled swimming-pool floor seen through water | pale ceramic pool tile (P) with dark lane lines | pool walls, a ladder, a tile band | a lane rope, a float, a hose reel, a depth numeral | caustics from a high sun — beautiful and a genuine gate hazard; use a calm surface | T O | P | 0.8 |
| `harbour_water` | the water surface between pontoons | dark water (D) — objects float rather than rest | pontoon edges, hulls, a chain | a fender, a cleat, a mooring line, a buoy | overcast so the surface does not blow out | T O S | D | 1.5 |
| `aquarium_tank` | a bare tank with a gravel bed | pale aquarium sand (P) or black basalt gravel (D) | the back glass, a filter pipe, a bubble curtain (off) | a thermometer, a feeding ring, a plant weight, a net | one top LED bar, cool | S T | P/D | 0.15 |
| `sink_basin` | a deep butler sink part-filled | white glazed fireclay (P) | a mixer tap, a tiled splash, a draining board | a brush, a plug chain, a colander, a scourer | a window above the sink | T S | P | 0.10 |
| `water_trough` | a galvanised stock trough in a field | galvanised steel (M) holding still water | a gate, a fence, a hedge | a float valve, a moss line, a bucket, a salt lick | bright overcast | T S | M | 0.30 |
| `lock_chamber` | a canal lock with the gates shut | dark water in a stone chamber (D) | coping stones, a balance beam, a ladder recess | a windlass, a rope coil, a lock gauge, a fender | overcast; the chamber self-shades | T S O | D | 1.5 |
| `fountain_basin` | a shallow civic basin, pump off | pale limestone basin floor under still water (P) | a rim, a plinth, a plaza beyond | a coin scatter, a leaf, a skimmer net, a bollard | high sun with the water dead calm | T O | P | 0.8 |

### 2.11 Performance — 7

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `theatre_deck` | a black stage deck with tape marks | matt black hardboard deck (D) — the deepest honest dark plane available | black masking legs, a cyclorama edge, a fly bar | a spike-tape cross, a stage weight, a cable loom, a prop table | a warm-neutral wash from a high bar; specify ≥ 55° so props do not throw into the play area | T S O | D | 1.2 |
| `dance_floor` | a sprung studio floor by the mirror | pale sprung maple or grey marley (P/D) | a mirror wall, a barre, a piano | a rosin box, a water bottle, a towel, a tape roll | large north windows, very even | T O | P/D | 1.0 |
| `cyclorama` | an infinity cove in a photo studio | a seamless white cove (P), or black velour (D) | the cove itself — no horizon line at all | a C-stand base, a sandbag, a gaffer roll, a grey card | two large softboxes — the most controllable light in the catalogue | T S O | P/D | 0.6 |
| `news_desk` | a broadcast desk under key lighting | a white acrylic desk, or a dark walnut one | a printed backdrop, a monitor wall, a station logo | a mug, a script stack, a clicker, a lapel mic | a three-point key/fill/back rig, hard and clean | S O | P/D | 0.15 |
| `circus_ring` | a sawdust ring inside the curb | fine sawdust or tan bark (M) | the ring curb, tiered seating, rigging | a prop trunk, a hoop, a mark board, a rope coil | one big top wash — warm, so neutralise for colour families | T O S | M | 1.2 |
| `puppet_stage` | a small proscenium with a painted floor | a painted stage floor, pale cream or black | painted flats, a curtain, a bridge | a prompt book, a rod, a scene weight, a footlight bar | footlights plus a top wash; keep them neutral | S O | P/D | 0.08 |
| `dolly_track` | studio floor with a curved camera track | a painted studio floor, mid-grey, with the track laid on it | flats, a lighting stand, a cable run | a track joint, a wedge, a dolly bogie, a chalked mark | broad studio softboxes | T O S | M | 1.0 |

### 2.12 Lab & technical — 7

| key | place | surface | backdrop | props | light | cams | tone | m/u |
|---|---|---|---|---|---|---|---|---:|
| `optics_bench` | a breadboard in a darkened lab | a black anodised optical breadboard with its tapped-hole grid (D) — a real, honest grid | a black curtain, an enclosure, a rack | a post holder, a kinematic mount, a beam block, an iris | one low-angle lamp; the dark is the point | S T | D | 0.12 |
| `chem_bench` | a resin bench with a stand and clamps | white epoxy resin benchtop (P), or a black one | a fume hood sash, a reagent shelf, a services spine | a clamp stand, a wash bottle, a beaker, a tile pad | fume-hood strip plus room fluorescents, cool | T O S | P/D | 0.12 |
| `microscope_stage` | a stage with a slide and a mechanical vernier | a white ceramic stage insert (P) or a black stage plate (D) | the nosepiece, a condenser, a slide box | a slide box, a lens tissue, a cover-slip tin, a tally counter | transmitted light from below plus a ring light | T | P/D | 0.01 |
| `cleanroom_bench` | a laminar-flow bench | a perforated stainless work deck (M) or a white ESD mat | the HEPA face, a pass-through, a gowning window | a wafer carrier, tweezers, a wipe pack, a particle counter | the most even light possible — a full-width diffuser | T S | M/P | 0.06 |
| `survey_plot` | a staked field plot with a levelling staff | mown grass (M) or a dressed sand plot (P) | a tripod, a hedge, a trig point | a ranging pole, a peg, a tape reel, a field book | bright overcast | T O S | M/P | 1.5 |
| `core_tray` | a geology core tray on a logging bench | a white plastic core tray, or a dark steel bench | a rack of trays, a logging sheet, a rock saw | a hand lens, a scale bar, a marker, a chisel | flat overhead — logging light is deliberately neutral | T | P/D | 0.05 |
| `server_aisle` | a cold aisle between racks | perforated white raised-floor tiles (P), or black anti-static tiles (D) | rack doors, cable trays, a containment roof | a patch reel, a rack unit label, a trolley, a KVM cart | cool aisle lighting plus blue rack LEDs, which must be excluded from colour families | T O S | P/D | 1.0 |

### 2.13 Tone ledger

The gate takes a MIN over every answer mark, so an environment is only usable for a family whose
marks all clear ΔL\* against its surface. This is the allocation constraint that actually binds.

| tone | n | environments |
|---|---:|---|
| **P native** (L\* ≥ 85 with no prop laid down) | 18 | `windowsill` `chocolate_bench` `pharmacy_counter` `bowling_lane` `shuffleboard_table` `curling_sheet` `airport_apron` `warehouse_floor` `bottling_line` `paint_booth` `hospital_ward` `sorting_frame` `hedge_maze` `snow_field` `dry_lakebed` `pool_floor` `sink_basin` `fountain_basin` |
| **D native** (L\* ≤ 20 with no prop laid down) | 17 | `pub_bar_top` `letterpress_stone` `checkout_belt` `card_table_baize` `darts_oche` `lecture_bench` `road_junction` `press_shop` `recycling_sort` `foundry_floor` `harbour_water` `lock_chamber` `theatre_deck` `optics_bench` · D-dominant with a pale option: `cafe_table` (scrubbed pine) `billiards_table` (ivory cloth) `hall_runner` (the runner) |
| **P/D** (both ordinary here; the variant picks one) | 37 | `kitchen_worktop` `laundry_room` `child_bedroom_floor` `bathroom_shelf` `home_desk` `pastry_board` `sushi_belt` `market_stall` `fitters_bench` `electronics_esd` `textile_cutting` `jewellers_bench` `bike_workshop` `model_baseboard` `supermarket_gondola` `greengrocer_crate` `shoe_shop_floor` `florist_bench` `air_hockey` `parking_lot` `garage_bay` `ferry_car_deck` `bike_rack_plaza` `conveyor_deck` `classroom_desk` `library_table` `museum_plinth` `garden_patio` `aquarium_tank` `dance_floor` `cyclorama` `news_desk` `puppet_stage` `chem_bench` `microscope_stage` `core_tray` `server_aisle` |
| **M only** (reaches P or D only by laying a tray, cloth, board or paper) | 21 | `dining_table_oak` `butcher_block` `woodwork_bench` `pizza_prep` `pottery_bench` `hardware_bin_wall` `foosball_table` `putting_green` `rail_yard` `loading_dock` `pipe_yard` `church_flags` `vegetable_bed` `beach_flat` `forest_floor` `allotment_bench` `water_trough` `circus_ring` `dolly_track` `cleanroom_bench` `survey_plot` |

**Proposal — the pale side is the bottleneck, and it is worse than the raw count suggests.** Only 18
places are natively pale, and **6 of those** (`snow_field` `dry_lakebed` `curling_sheet` `pool_floor`
`fountain_basin` `airport_apron`) are outdoor, hard to light neutrally, and unavailable at tabletop
scale — leaving **12 pale tabletop/indoor places** against 17 dark ones. Families whose answer marks
are *light* (white pucks, cream tiles, pale counters, chalk) therefore compete for the D-native list
and the D side of the 37 P/D places. **Allocate D-native environments to pale-marked families
first**; the P side is deep enough to absorb what is left. The 21 M-only places cost one identity
cue each when a tray or cloth is laid, so spend them on families with few marks.
## 3. Master object catalogue

**Schema.** `key` · the real object · **size** (its actual physical size in metres — this is what
anchors the scene's scale, and it is the field most often got wrong) · **construction** (the detail
that makes it read as a manufactured or grown thing rather than a primitive: a seam, a bevel, a
draft angle, a fastener, a print registration, a layer, a wear pattern) · **env** (the environment
keys from §2 where it belongs without explanation).

Counts: **182 objects** across the 15 shape classes. Every entry is a **proposal**; sizes are
nominal real-world values for common instances of the object and should be checked against a
specific product before a render commits to them.

**The construction column is the whole point.** The measured failure of the last pass was "flat
diagrams executed in real materials" — a disc with a wood texture is still a disc. What separates
a poker chip from a cylinder is the moulded edge-spot inlay, the clay-composite rim wear and the
0.1 mm dish in the face; what separates a domino from a box is the layer seam, the recessed pip
with its own occlusion shadow, the centre groove and the brass pin. At 960 × 640 the **silhouette
and the relief** survive; micro-scratches do not.

### 3.1 `disc` — 14

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `poker_chip` | clay-composite casino chip | ⌀0.039 × 0.0033 | moulded edge-spot inlay in a contrasting colour, a centre label recess, a milled rim, face dish ≈ 0.1 mm, rim wear on a used chip | `card_table_baize` `pub_bar_top` `cafe_table` |
| `crown_cap` | bottle crown cap | ⌀0.0321 × 0.006 | 21 flutes, exactly; a rolled skirt, a printed lithographed top with visible registration, a PVC liner disc inside, bent flutes if prised | `pub_bar_top` `bottling_line` `kitchen_worktop` |
| `draughts_piece` | turned draughts / checkers man | ⌀0.032 × 0.008 | a turned concentric groove ring on the face, a slightly domed top, a chamfered base, lacquer sheen with edge scuffs | `card_table_baize` `cafe_table` `library_table` |
| `jar_lid` | preserving-jar lid | ⌀0.070 or ⌀0.086 | a stamped sealing bead, a coated inner face, a printed "button" centre that pops, a knurled band on a screw type | `kitchen_worktop` `pastry_board` `allotment_bench` |
| `hockey_puck` | vulcanised rubber puck | ⌀0.076 × 0.0254 | a diamond-knurled edge band, a moulded logo recess, a matte rubber that reads almost black, edge chips from boards | `air_hockey` `dance_floor` `gym` |
| `macaron` | almond macaron shell pair | ⌀0.045 × 0.02 | the "foot" ruffle where the shell rose, a faint dome crack, a filling bead squeezed at the seam, a slightly matte crisp shell | `pastry_board` `chocolate_bench` `cafe_table` |
| `petri_dish` | glass or PS Petri dish | ⌀0.09 × 0.015 | a stepped lid overlap, a moulding gate pip, a slight base ring, condensation if used | `chem_bench` `microscope_stage` `cleanroom_bench` |
| `beer_mat` | pulpboard coaster | ⌀0.095 × 0.0015 | a compressed die-cut edge with visible fibre, offset print with a slight halftone, a cup ring soaked in, a bent corner | `pub_bar_top` `cafe_table` |
| `steel_washer` | large flat washer | ⌀0.021, bore 0.0105 | punched, so one face has a rounded die roll and the other a sharp burr; a zinc plate with a faint chromate rainbow | `fitters_bench` `hardware_bin_wall` `bike_workshop` |
| `gym_spot` | rubber floor marker spot | ⌀0.23 × 0.003 | a moulded texture underside, a screen-printed numeral, scuffs from shoes, edges slightly curled | `dance_floor` `gym` `child_bedroom_floor` |
| `pot_lid` | glass saucepan lid | ⌀0.20 | a stainless rim band, a riveted phenolic knob, a steam vent hole, a tempered-glass edge highlight | `kitchen_worktop` `pizza_prep` |
| `vinyl_record` | 12″ LP | ⌀0.302 × 0.002 | a lead-in groove band, a paper label with a spindle hole, a raised outer lip, dust in the grooves | `home_desk` `news_desk` `cafe_table` |
| `clay_pigeon` | standard trap clay | ⌀0.110 × 0.026 | a domed top with concentric moulded rings, a flat rim flange, pitch-and-chalk matte finish, a chipped rim | `survey_plot` `garden_patio` |
| `manhole_cover` | ductile iron access cover | ⌀0.60 | a raised diamond or hex tread pattern, a lifting key slot, a seating frame with a grit line, tarmac creeping over one edge | `road_junction` `parking_lot` `bike_rack_plaza` |

### 3.2 `square` — 12

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `ceramic_tile` | glazed wall tile | 0.10 × 0.10 × 0.007 | a cushioned glazed edge, an unglazed biscuit back with ribs, a grout line that is a *joint*, not a painted stripe | `kitchen_worktop` `bathroom_shelf` `pool_floor` |
| `post_it` | sticky note | 0.076 × 0.076 | a gummed strip band visible through the top sheet, a slight curl off the adhesive, fibre edge, pen impression | `home_desk` `classroom_desk` `electronics_esd` |
| `scrabble_tile` | wooden letter tile | 0.0185 × 0.0185 × 0.004 | a routed face with an engraved and ink-filled letter and a subscript value, a rounded edge, end-grain on the sides | `library_table` `cafe_table` `dining_table_oak` |
| `carpet_tile` | contract carpet tile | 0.50 × 0.50 | a bitumen back with a stamped arrow, a cut pile with a lay direction that shifts with the light, a tight butt joint | `server_aisle` `hall_runner` `dance_floor` |
| `paving_slab` | riven concrete flag | 0.45 × 0.45 × 0.04 | a cast riven face, arrised edges, a mould number on the back, a pointed joint, moss in the joint | `garden_patio` `bike_rack_plaza` `church_flags` |
| `keycap` | injection-moulded keycap | 0.018 × 0.018, 19.05 mm pitch | a dished top (or a sculpted row profile), a stem cross underneath, a legend that is double-shot or laser-etched, a shine on the most-used caps | `electronics_esd` `home_desk` |
| `solar_cell` | monocrystalline cell | 0.156 × 0.156 | chamfered corners (the pseudo-square from a round ingot), silver busbars and fine fingers, an anti-reflective blue-black, a hairline crack | `electronics_esd` `server_aisle` `survey_plot` |
| `shortbread` | petticoat-tail shortbread | 0.05 × 0.05 × 0.012 | docker holes, a crimped edge, a sugar dusting that catches the light, a slightly darker rim | `pastry_board` `cafe_table` |
| `slide_mount` | 35 mm slide in a card mount | 0.05 × 0.05 | a card mount with a bevelled aperture, a thumb notch, a handwritten date, a film emulsion side that is duller than the base | `museum_plinth` `library_table` `home_desk` |
| `ravioli` | fresh filled pasta square | 0.045 × 0.045 | a crimped fork edge, a domed filling that pillows the centre, a semolina dusting, a translucent patch over the filling | `pizza_prep` `pastry_board` `kitchen_worktop` |
| `sample_chip` | paint/laminate sample chip | 0.05 × 0.07 | a printed colour field with a name and reference set in small type at the foot, a die-cut punched hole, slight card warp | `florist_bench` `textile_cutting` `pottery_bench` |
| `sugar_cube` | pressed sugar cube | 0.017 cube | pressed granular faces with visible crystal facets, a slightly crumbled arris, a faint mould draft | `cafe_table` `chem_bench` `kitchen_worktop` |

### 3.3 `rect` — 15

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `domino` | playing domino | 0.048 × 0.024 × 0.0075 | a cream face laminated to a dark back with a visible layer seam, recessed pips that carry their own shadow, a centre groove, a brass pin, edge wear | `cafe_table` `pub_bar_top` `library_table` |
| `wafer_finger` | chocolate-coated wafer finger | 0.10 × 0.02 × 0.02 | rounded coating shoulders, a fine enrobing ripple, a chipped corner exposing alternating wafer and cream layers, a flat cut base | `pastry_board` `chocolate_bench` `cafe_table` |
| `playing_card` | poker-size card | 0.063 × 0.088 | a linen-embossed finish, a white core visible at a nicked edge, a printed border with a registration tolerance, a bowed card from handling | `card_table_baize` `pub_bar_top` |
| `brick` | clay facing brick | 0.215 × 0.1025 × 0.065 | a frog or three perforations, a sanded stretcher face, a kiln colour drift across the batch, mortar snots on one edge | `garden_patio` `pipe_yard` `loading_dock` |
| `jenga_block` | hardwood stacking block | 0.075 × 0.025 × 0.015 | a sanded chamfer, a saw-mark ghost on one face, end grain on the short faces, a polished sheen on the handled faces | `child_bedroom_floor` `dining_table_oak` |
| `matchbox` | safety matchbox | 0.05 × 0.035 × 0.015 | a sliding inner tray, a striker strip with used smears, a wrapped label with a glued lap seam, a crushed corner | `cafe_table` `woodwork_bench` `kitchen_worktop` |
| `soap_bar` | pressed soap bar | 0.09 × 0.06 × 0.025 | a stamped brand relief, a parting-line flash around the middle, rounded ends, a wet-dulled underside | `bathroom_shelf` `laundry_room` `sink_basin` |
| `butter_block` | 250 g butter block | 0.11 × 0.06 × 0.045 | foil-wrapped with a folded end seal, a printed wrap with a crease, a knife face left flat, a softening sag at the edge | `pastry_board` `kitchen_worktop` `butcher_block` |
| `paperback` | B-format paperback | 0.129 × 0.198 × 0.02 | a cracked spine with title blocking, a text block with a slightly proud head, a foxed page edge, a bent cover corner | `library_table` `home_desk` `cafe_table` |
| `shelf_label` | shelf-edge price rail label | 0.06 × 0.04 | thermal print with a barcode and a small unit price, a rail channel gripping the top and bottom edge, curl at the ends | `supermarket_gondola` `hardware_bin_wall` `pharmacy_counter` |
| `seed_packet` | garden seed packet | 0.09 × 0.13 | a printed front, a glued side seam, a torn top, seeds sagging to one corner, a sowing calendar on the back | `allotment_bench` `vegetable_bed` `florist_bench` |
| `cassette` | compact cassette | 0.10 × 0.064 × 0.012 | five case screws, two hub windows, a felt pressure pad, a handwritten J-card, a broken write-protect tab | `home_desk` `news_desk` |
| `sanding_block` | cork sanding block | 0.11 × 0.06 × 0.03 | a cork body with visible granule structure, clamped abrasive, dust loaded into the grit, worn corners | `woodwork_bench` `model_baseboard` |
| `sim_envelope` | SIM / small parts envelope | 0.09 × 0.05 | a kraft envelope with a gummed flap, a printed window, a part number written on, a slight bulge | `electronics_esd` `sorting_frame` |
| `roof_slate` | natural roofing slate | 0.50 × 0.25 × 0.007 | a riven cleft face with a laminar edge, two punched nail holes, a bevelled tail, lichen on the exposed portion | `garden_patio` `church_flags` `pottery_bench` |

### 3.4 `triangle` — 11

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `give_way_sign` | give-way / yield sign | 0.90 side | a rolled edge with a hemmed lip, a retroreflective microprismatic sheet with a visible cell pattern, a channel bracket and two bolts on the back, a faded red band | `road_junction` `parking_lot` |
| `pool_rack` | triangle ball rack | 0.30 side | a moulded or turned frame with a rounded inner rail, a hanging hole, chalk residue, a nick from the cue | `billiards_table` `pub_bar_top` |
| `set_square` | drafting set square | 0.25 leg | a transparent acrylic with a bevelled inking edge, a moulded scale with ink-filled graduations, a finger hole, scratch haze | `home_desk` `classroom_desk` `model_baseboard` |
| `pizza_slice` | slice from a 12″ pizza | 0.15 long | a raised puffed cornicione with char blisters, cheese torn at the cut, a floured underside, an oil sheen | `pizza_prep` `cafe_table` |
| `cheese_wedge` | cut wedge from a wheel | 0.10 long | a natural rind with cloth marks, a paste with small mechanical eyes, a wire-cut face slightly matte, a rind crumb at the point | `market_stall` `butcher_block` `pastry_board` |
| `bunting_flag` | printed cotton bunting | 0.20 × 0.25 | a folded and stitched header tape, a pinked edge, a wind crease, a printed motif that shows through faintly | `market_stall` `circus_ring` `garden_patio` |
| `plectrum` | guitar pick | 0.026 | a moulded bevel at the tip, an embossed logo, a scuffed playing edge, a slight flex bend | `home_desk` `recording` |
| `tortilla_chip` | triangular corn chip | 0.06 | a blistered fried surface, a folded edge, a salt crystal scatter, a broken corner | `pub_bar_top` `cafe_table` |
| `wedge_doorstop` | rubber doorstop | 0.12 × 0.05 | moulded ribs on the underside, a taper that ends in a thin lip, a hanging hole, ground-in floor dirt | `hall_runner` `hospital_ward` `classroom_desk` |
| `warning_triangle` | vehicle breakdown triangle | 0.43 side | a folding hinged frame, a reflective band held in a channel, a weighted folding foot, a scuffed case | `road_junction` `garage_bay` `parking_lot` |
| `samosa` | folded pastry triangle | 0.08 | a crimped seam along one edge, blistered fried pastry, a slightly sunken face where filling settled, a flour dusting | `market_stall` `pizza_prep` |

### 3.5 `polygon` — 12

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `hex_nut` | M20 hex nut | 0.030 across flats | chamfered corners, a machined thread with visible pitch, a dull phosphate or a bright zinc plate, spanner marks on two flats | `fitters_bench` `hardware_bin_wall` `bike_workshop` |
| `hex_tile` | hexagonal floor tile | 0.20 across flats | a cushioned glazed edge, a slightly irregular handmade run, a joint that reads as grout, a colour drift batch to batch | `bathroom_shelf` `cafe_table` `pool_floor` |
| `stop_sign` | octagonal stop sign | 0.75 across flats | a rolled hem, a reflective sheet, a channel and two bolts, a bullet dent if rural | `road_junction` `rail_yard` |
| `football_panel` | pentagon panel on a stitched ball | 0.045 side | a stitched seam with visible thread, a slightly proud panel edge, a printed panel graphic, scuffing at the seams | `putting_green` `dance_floor` |
| `star_anise` | star anise pod | 0.03 | eight boat-shaped carpels each split to show a seed, a woody grain, one broken arm | `kitchen_worktop` `market_stall` `chem_bench` |
| `sheriff_badge` | five-point stamped badge | 0.075 | a stamped relief border, a pin and clasp on the back, plating worn at the points | `museum_plinth` `puppet_stage` |
| `pastry_cutter` | star-shaped cutter and its cut biscuit | 0.06 | for the cutter: a rolled top lip, a soldered seam, a sharpened lower edge; for the biscuit: a squeezed edge and a slightly domed face | `pastry_board` `chocolate_bench` |
| `starfish` | dried common starfish | 0.15 | a calcified plated skin with tubercles, an oral groove underneath, a curled arm, a slight asymmetry — no two alike | `beach_flat` `aquarium_tank` `museum_plinth` |
| `harlequin_tile` | diamond / rhombus floor tile | 0.20 diagonal | a lozenge laid in a two-colour field, a worn traffic line across it, a lipped edge where it has lifted | `church_flags` `shoe_shop_floor` `hall_runner` |
| `junction_plate` | cross-shaped junction box plate | 0.10 | four screw bosses, a moulded knockout ring, an earth label, a paint line where it was overpainted | `electronics_esd` `bike_workshop` `server_aisle` |
| `pentomino` | wooden puzzle pentomino | 0.025 unit | one piece routed from a single blank so the internal corners have a router radius, a chamfer, a lacquer with handling shine | `child_bedroom_floor` `classroom_desk` `dining_table_oak` |
| `hot_cross_bun` | cross-marked bun | 0.09 | a piped flour-paste cross that sits proud, a glazed dome, a torn side where buns were baked touching, a floured base | `pastry_board` `cafe_table` |

### 3.6 `ring` / annulus — 12

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `embroidery_hoop` | beech embroidery hoop | ⌀0.15–0.30 | two laminated bentwood rings, a brass tension screw with a knurled thumbnut, the fabric puckered where it grips, a finger-polished outer face | `textile_cutting` `craft` `home_desk` |
| `bagel` | boiled-then-baked bagel | ⌀0.10, hole ⌀0.025 | a glossy blistered crust from the boil, a torn seam where it was joined, seeds adhering unevenly, a flattened base | `pastry_board` `cafe_table` `market_stall` |
| `o_ring` | nitrile O-ring | ⌀0.030, cord 0.003 | a faint parting line all the way round, a matte rubber that takes no specular, a flattened set if it has been compressed | `fitters_bench` `bike_workshop` `chem_bench` |
| `deck_quoit` | rope or rubber deck quoit | ⌀0.16 | a laid rope whipped and spliced closed, or a moulded rubber ring with a parting seam; frayed at the wear point | `ferry_car_deck` `garden_patio` `circus_ring` |
| `jar_band` | preserving-jar screw band | ⌀0.070 | a rolled top edge, a knurled grip band, a rolled thread, rust spotting at a scratch | `kitchen_worktop` `allotment_bench` |
| `napkin_ring` | turned napkin ring | ⌀0.045 | a lathe-turned bead-and-cove profile, end grain visible on the bore, a polished exterior and a raw bore | `dining_table_oak` `cafe_table` |
| `pipe_flange` | bolted pipe flange | ⌀0.150, 8 bolt holes | a raised face with a machined serration, drilled bolt holes on a PCD, a gasket squeezed proud, paint chipped at the bolt heads | `pipe_yard` `bottling_line` `foundry_floor` |
| `tape_roll` | roll of packing tape | ⌀0.076 core, ⌀0.12 outer | a cardboard core with a wound edge, a lifted tape end with a fingerprint, a slight telescoping of the roll | `loading_dock` `woodwork_bench` `sorting_frame` |
| `lifebuoy` | SOLAS lifebuoy | ⌀0.60 | a moulded closed-cell body with a taped grab line at four points, retroreflective patches, a stencilled vessel name, sun chalking | `harbour_water` `ferry_car_deck` `pool_floor` |
| `sprocket` | bicycle sprocket | ⌀0.11 | machined ramp pins and shift gates, chamfered tooth tips, a hard-anodised face, wear polish on the drive flanks | `bike_workshop` `fitters_bench` |
| `onion_ring_raw` | a cut ring of onion | ⌀0.06 | concentric membranes that separate slightly, a translucent skin, a knife face slightly wet, one broken arc | `kitchen_worktop` `pizza_prep` `market_stall` |
| `curtain_ring` | wooden curtain ring | ⌀0.040 | a turned ring with an eyelet screwed into it, a wax finish, a flat wear line where it rides the pole | `hall_runner` `puppet_stage` `theatre_deck` |

### 3.7 `line` / segment — 13

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `dowel_rod` | beech dowel | ⌀0.012 × 1.0 | a centreless-ground surface with faint spiral marks, a saw-cut end showing end grain, a slight bow | `woodwork_bench` `model_baseboard` `allotment_bench` |
| `drinking_straw` | paper straw | ⌀0.006 × 0.21 | a spiral-wound seam, a cut end that has begun to soften, a printed stripe that follows the wind | `cafe_table` `pub_bar_top` `sushi_belt` |
| `matchstick` | safety match | 0.002 × 0.05 | a splint with a chamfered striking head in two colours, a wax-impregnated shaft, a charred head after use | `cafe_table` `woodwork_bench` `foundry_floor` |
| `spaghetti` | dried spaghetti strand | ⌀0.0017 × 0.26 | bronze-die roughness that scatters light, a snapped end with a ragged fracture, a faint bow | `kitchen_worktop` `pizza_prep` |
| `gaffer_tape` | a run of gaffer tape on a deck | 0.048 wide | a matte cloth weave, a torn end with frayed threads, a lifted corner picking up dust, a darker line where it has been trodden | `theatre_deck` `dance_floor` `dolly_track` |
| `steel_rule` | engineer's steel rule | 0.013 × 0.30 | etched and blacked graduations, a satin-chrome face, a rounded end, a worn zero end | `fitters_bench` `woodwork_bench` `model_baseboard` |
| `garden_cane` | bamboo garden cane | ⌀0.010 × 1.5 | nodes at irregular intervals, a split at the cut end, a green-then-straw colour gradient, a twine tie mark | `vegetable_bed` `allotment_bench` `garden_patio` |
| `lolly_stick` | birch craft stick | 0.010 × 0.094 × 0.002 | radiused ends, a die-cut fibre edge, one face smoother than the other, a glue bead if used | `child_bedroom_floor` `classroom_desk` `pottery_bench` |
| `welding_rod` | MMA electrode | ⌀0.0025 × 0.35 | a flux coating that stops short of the bare grip end, a struck tip with a slag cap, chalked batch code | `fitters_bench` `foundry_floor` `pipe_yard` |
| `chopstick` | lacquered chopstick | 0.23 tapered | a square section at the grip tapering to round, a lacquer with a dulled tip, a pair that is not quite identical | `sushi_belt` `cafe_table` `dining_table_oak` |
| `rail_length` | flat-bottom rail on sleepers | 0.15 web, per-length 18 m | a running-surface polish band on the head, a rusted web, rail chairs and clips, a fishplate joint with four bolts | `rail_yard` `model_baseboard` |
| `pencil` | hexagonal graphite pencil | 0.007 af × 0.175 | a six-flat body with a hot-foil imprint, a sharpened cone showing the glue line between the two casing halves, a flattened worn edge | `home_desk` `classroom_desk` `library_table` |
| `chalk_line` | a snapped chalk line on a floor | ~0.003 wide | a powdery deposit that is heavier where the string slapped, a broken run where the floor dips, a smudge at one end | `warehouse_floor` `theatre_deck` `woodwork_bench` |

### 3.8 `dot` / point — 11

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `pushpin` | map pushpin | head ⌀0.010 | a moulded head with a sink mark on top, a steel pin swaged in, a slight gloss, a lean where it went in crooked | `sorting_frame` `model_baseboard` `home_desk` |
| `ball_bearing` | loose steel ball | ⌀0.008 | a ground and lapped mirror surface that reflects the whole room, a tiny flat if it has been hammered, oil film | `fitters_bench` `bike_workshop` `electronics_esd` |
| `peppercorn` | black peppercorn | ⌀0.004 | a deeply wrinkled shrivelled skin, a pale stem scar, a matte surface | `kitchen_worktop` `butcher_block` `market_stall` |
| `sequin` | cup sequin | ⌀0.006 | a dished cup with a punched centre hole, an iridescent coating, a slightly bent rim | `textile_cutting` `circus_ring` `puppet_stage` |
| `led_indicator` | 5 mm panel LED | ⌀0.005 | a moulded dome lens with a sprue pip, a flat on the cathode side, the die and bond wire visible inside when off | `electronics_esd` `server_aisle` `news_desk` |
| `rivet_head` | domed rivet in a plate | ⌀0.005 head | a set head with hammer facets, a slight ring of displaced paint, rust weeping from the joint | `ferry_car_deck` `press_shop` `foundry_floor` |
| `boba_pearl` | tapioca pearl | ⌀0.008 | a glossy wet surface with an off-round form, a slightly paler centre, pearls sticking to each other | `cafe_table` `sushi_belt` |
| `dot_sticker` | coloured dot label | ⌀0.019 | a die-cut on a backing sheet with a visible kiss-cut ring, a matte face, one lifted edge | `sorting_frame` `supermarket_gondola` `classroom_desk` |
| `sunflower_seed` | striped sunflower seed | 0.012 long | a striped fibrous husk with a ridged seam, a pointed tip, a mixed batch of sizes | `vegetable_bed` `allotment_bench` `aquarium_tank` |
| `tactile_stud` | blister tactile paving stud | ⌀0.025, pitch 0.067 | a flat-topped truncated dome cast into the slab, a worn crown on the traffic line, dirt collected at the base fillet | `bike_rack_plaza` `road_junction` `hospital_ward` |
| `chocolate_chip` | baking chip | 0.010 | a moulded cone with a flat base and a sprue nipple, a slight bloom, a softened edge where it baked into dough | `pastry_board` `chocolate_bench` |

### 3.9 `arrow` — 11

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `road_arrow` | thermoplastic lane arrow | 4.0 long | a screeded thermoplastic 3 mm proud of the tarmac with glass beads embedded, a worn wheel-track gap, a slightly ragged cast edge | `road_junction` `parking_lot` `airport_apron` |
| `fingerpost` | cast fingerpost arm | 0.60 long | a cast blade with raised lettering, a pointed end, a through-bolt at the hub, blistered paint | `garden_patio` `hedge_maze` `survey_plot` |
| `weather_vane` | roof weather vane | 0.40 | a sheet-steel silhouette with a cut edge, a pivot and bearing cup, four cardinal letters on rods, streaked rust | `garden_patio` `allotment_bench` |
| `archery_arrow` | target arrow in a butt | 0.74 | a shaft with a nock, three vanes at 120°, a wrap and a cresting band, a bent vane from the pass-through | `survey_plot` `circus_ring` |
| `steel_dart` | tungsten dart | 0.15 | a knurled or ringed barrel, a slim stem thread, a folded polyester flight, a bent point | `darts_oche` `pub_bar_top` |
| `gauge_needle` | analogue gauge pointer | 0.05 | a stamped sheet pointer with a counterbalance tail, a red tip, a hub boss, a paint fleck missing | `chem_bench` `press_shop` `bottling_line` |
| `compass_needle` | magnetic compass needle | 0.04 | a pivoted needle on a jewel, a coloured north half, a slightly tarnished tail, a faint tremor | `survey_plot` `home_desk` `museum_plinth` |
| `chevron_sign` | bend chevron board | 0.60 | a folded-edge plate, retroreflective chevrons with a visible prismatic cell grid, a clip bracket, mud splash at the foot | `road_junction` `rail_yard` |
| `belt_arrow` | direction decal on a conveyor guard | 0.15 | a printed vinyl decal with a die-cut outline, lifted corners, a ghost where an older decal was removed | `conveyor_deck` `bottling_line` `recycling_sort` |
| `fire_exit_arrow` | photoluminescent exit sign arrow | 0.15 | a screen-printed rigid PVC sign with a glowing pigment layer, two fixing holes, a slight yellow cast in daylight | `hospital_ward` `theatre_deck` `server_aisle` |
| `windsock` | airfield windsock | 2.4 | a stitched tapering cone in alternating bands, a wire throat hoop, a swivel, faded and frayed at the tail | `airport_apron` `survey_plot` |

### 3.10 `grid` / board — 12

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `chessboard` | tournament board | 0.50, square 0.057 | a screen-printed or inlaid field with a printed border of file/rank letters, a rolled crease if vinyl, chalk-fine wear at the centre squares | `cafe_table` `library_table` `classroom_desk` |
| `optical_breadboard` | tapped optical table top | pitch 0.025, M6 | a black anodised stainless skin with a tapped-hole array, honeycomb core visible at the edge, dust and a scratch cluster where mounts slide | `optics_bench` `cleanroom_bench` |
| `egg_tray` | 30-cell moulded pulp tray | 0.30 × 0.30 | moulded pulp with a visible screen texture, cones between the cells, a crushed corner, a stamped date | `market_stall` `kitchen_worktop` `sorting_frame` |
| `muffin_tin` | 12-cup baking tin | 0.35 × 0.26 | drawn cups with a rolled rim, a non-stick coating stained and scratched, a slightly warped base | `pastry_board` `kitchen_worktop` |
| `pegboard` | perforated hardboard tool wall | pitch 0.025 | punched holes with a slightly torn back face, shadow-board outlines painted on, hook wear rings around used holes | `woodwork_bench` `bike_workshop` `hardware_bin_wall` |
| `seed_tray` | 40-cell propagation tray | 0.35 × 0.22 | vacuum-formed cells with draft, a drainage slot at each cell base, a flexed and cracked rim, compost spill | `allotment_bench` `vegetable_bed` |
| `drain_grate` | ductile gully grate | 0.30 × 0.30 | cast bars with a taper, a hinge lug, a silted corner, tarmac feathered up to the frame | `road_junction` `parking_lot` `loading_dock` |
| `cooling_rack` | wire cooling rack | 0.40 × 0.30 | welded wire crossings with a visible weld nugget, chrome flaking at the welds, four bent feet | `pastry_board` `chocolate_bench` |
| `ice_cube_tray` | flexible cube tray | 0.25 × 0.11 | draft-angled cells, a moulded rim runner so a spill flows between cells, a slight twist from use | `kitchen_worktop` `pub_bar_top` |
| `pigeon_frame` | post-office sorting frame | 0.10 per cell | ply dividers in dadoed slots, a printed route card in each cell holder, a polished edge where hands sweep | `sorting_frame` `library_table` |
| `cutting_mat` | self-healing cutting mat | 0.60 × 0.45, grid 0.05 | a three-ply self-healing surface, a printed grid and 45° guides, blade scores concentrated in one band, a curled corner | `textile_cutting` `craft` `model_baseboard` |
| `duckboard` | timber duckboard walkway | 0.60 × 1.2, slat 0.07 | slats screwed to bearers with a gap between, algae in the gaps, a split slat, a raised screw head | `harbour_water` `pool_floor` `garden_patio` |

### 3.11 `region` / zone — 11

A region is the hardest class to stage honestly: an abstract fill has no thickness, and every real
surface patch does. The rule is that the region must be a **material change, not a painted outline** —
a different substrate, a laid object, or a projected light pool.

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `parking_bay` | a marked parking bay | 2.4 × 4.8 | thermoplastic lines 0.10 wide with glass beads, worn through in the wheel tracks, an oil stain at the engine end, a kerb at the head | `parking_lot` `garage_bay` |
| `placemat` | cork-backed placemat | 0.30 × 0.45 | a melamine face with a printed image, a cork back slightly proud, a delaminated corner, heat blooming | `dining_table_oak` `cafe_table` |
| `parchment_sheet` | a creased baking parchment | 0.40 × 0.30 | fold creases that stand off the board, a silicone sheen, a scorched rim, grease translucency where something sat | `pastry_board` `chocolate_bench` |
| `doormat` | coir entrance mat | 0.60 × 0.40 | a bristly coir pile with a rubber bound edge, a worn tread path across the middle, grit trapped at the edges | `hall_runner` `shoe_shop_floor` `laundry_room` |
| `hatched_zone` | painted yellow hatched keep-clear | 2 × 3 | painted hatching with a visible brush or screed direction, chipped to bare concrete at the corners, a pallet scuff | `warehouse_floor` `loading_dock` `recycling_sort` |
| `light_pool` | a pool of light from a shaded lamp | ⌀0.5–1.5 | a soft-edged ellipse with a real penumbra, brighter at the centre, colour slightly warmer than the ambient, dust motes in the shaft | `theatre_deck` `museum_plinth` `library_table` |
| `flour_dusting` | a dusted region on a board | 0.3 × 0.3 | a fall-off at the edge with individual grains visible, a handprint or scraper sweep through it, thicker where it was tipped | `pizza_prep` `pastry_board` |
| `seed_bed` | a raked and marked planting block | 1 × 2 | a raked tilth with a drill line pressed into it, a string line and pegs at the ends, a footprint outside the bed | `vegetable_bed` `allotment_bench` |
| `chalk_court` | a chalked hopscotch / court | 2 × 4 | chalk laid heavier on the aggregate high points and missing in the low, scuffed by feet, rain-faded at one end | `bike_rack_plaza` `garden_patio` |
| `spill_puddle` | a shallow water puddle | ⌀0.4 | a meniscus at the rim wetting the surface darker, a reflected sky, a debris tide line, a boot print breaking it | `loading_dock` `road_junction` `bike_rack_plaza` |
| `tray_bed` | a laid steel or plastic tray defining a zone | 0.40 × 0.30 | a pressed tray with a rolled rim and a radiused corner, a drainage embossing, scuffed non-slip base | `sorting_frame` `pharmacy_counter` `core_tray` |

### 3.12 `text` / numeral — 12

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `letterpress_sort` | a 24 pt metal type sort | 0.024 body | a cast face in relief, the nick on the belly, a groove at the foot, ink residue in the counters, a battered shoulder | `letterpress_stone` `museum_plinth` |
| `split_flap` | a departure-board split-flap digit | 0.06 tall | two hinged flaps with a horizontal split line across the glyph, a drum rim, a worn paint at the flap edge | `rail_yard` `sorting_frame` `news_desk` |
| `house_number` | a cast or applied house numeral | 0.10 tall | a cast numeral with a draft taper and two rear studs, a shadow gap off the wall, weathering streaks below it | `garden_patio` `hall_runner` |
| `number_plate` | a pressed vehicle plate | 0.52 × 0.11 | pressed characters with a reflective ground, a rolled edge, a fixing bolt cap, a road-film line at the bottom | `parking_lot` `garage_bay` `road_junction` |
| `price_spike` | a market price card on a spike | 0.10 × 0.07 | a hand-lettered card with a marker bleed, a spiked hole with a torn crown, a rain-buckled edge | `market_stall` `greengrocer_crate` `florist_bench` |
| `racing_bib` | a pinned race number | 0.20 × 0.15 | a Tyvek sheet with four safety-pin holes and a small tear at one, a printed number in a heavy sans, a wind crease | `dance_floor` `survey_plot` |
| `pool_ball_number` | the numeral on a pool ball | 0.012 tall | a decal under the clear resin layer, so the numeral has *depth* below the surface, a circle ground for the number on a stripe ball | `billiards_table` `pub_bar_top` |
| `chalk_slate` | chalk on a slate board | glyph 0.05 | a riven slate ground, chalk sitting on the tooth of the surface, a ghost of a wiped previous entry, a chalk dust ledge | `market_stall` `cafe_table` `classroom_desk` |
| `rubber_stamp` | a struck rubber-stamp impression | 0.04 | ink heavier on one side where the stamp rocked, a broken letter, a halo of offset ink, a date wheel band | `sorting_frame` `library_table` `pharmacy_counter` |
| `lcd_readout` | a seven-segment LCD on a scale | digit 0.02 | segment ends cut at a bevel, a dead segment corner, a polariser sheen, a slight ghosting of unlit segments | `chem_bench` `kitchen_worktop` `bottling_line` |
| `engraved_label` | a traffolyte machine label | 0.06 × 0.02 | engraved through a two-colour laminate so the letters are a different colour *and* recessed, two screw holes, a paint overspray | `press_shop` `server_aisle` `bottling_line` |
| `clock_numerals` | the chapter ring of a wall clock | ring ⌀0.25 | printed or applied numerals on a dial with a minute track, a slight parallax under a domed crystal, foxing on an old paper dial | `classroom_desk` `rail_yard` `library_table` |

### 3.13 `container` / tube — 12

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `measuring_cylinder` | 250 ml glass cylinder | ⌀0.04 × 0.25 | a moulded hexagonal foot, printed white graduations with a longer decade mark, a spout, a meniscus that sits *below* the read line | `chem_bench` `microscope_stage` |
| `test_tube` | 16 × 150 mm tube | ⌀0.016 × 0.15 | a fire-polished rim with a slight bead, a rounded base with a thicker glass wall, a wax pencil mark | `chem_bench` `cleanroom_bench` |
| `gauge_glass` | a boiler sight glass | ⌀0.02 × 0.4 | a glass tube between two bronze fittings with packing nuts, a protective guard rod, a scale on a brass plate behind, limescale at the water line | `press_shop` `foundry_floor` `bottling_line` |
| `siphon_coffee` | a vacuum siphon brewer | 0.35 tall | two glass chambers with a ground joint and a rubber gasket, a cloth filter with a chain and hook, a spirit burner | `cafe_table` `chem_bench` |
| `soil_pipe` | 110 mm push-fit soil pipe | ⌀0.11 | a socketed end with a rubber seal ring visible, a printed batch line down the length, a saw-cut end deburred on one side only | `pipe_yard` `bike_workshop` `loading_dock` |
| `watering_can` | galvanised watering can | 0.30 tall, 9 L | a rolled rim and a seamed side, a riveted handle, a brass rose with a drilled plate, rust weeping at the base seam | `allotment_bench` `vegetable_bed` `garden_patio` |
| `beaker` | 250 ml borosilicate beaker | ⌀0.07 × 0.09 | a formed spout, printed graduations on a white enamel matte block, a slightly thickened rim, an etching panel | `chem_bench` `pottery_bench` |
| `funnel` | a plastic or glass funnel | ⌀0.10 | a ribbed inner cone so liquid can displace air, a moulded rim, a stem cut at an angle, staining at the throat | `chem_bench` `garage_bay` `pizza_prep` |
| `bucket` | 10 L builder's bucket | ⌀0.28 × 0.29 | a moulded litre scale inside, a wire handle in swaged lugs, a rolled rim, a plaster tide line and a cracked lip | `pipe_yard` `pottery_bench` `laundry_room` |
| `manometer` | a U-tube manometer on a board | 0.30 | two glass legs in clips on a scaled board, a coloured working fluid, two menisci that differ by the pressure, a zero adjuster | `chem_bench` `optics_bench` `press_shop` |
| `jug_measure` | a kitchen measuring jug | 1 L | a moulded spout, embossed *and* printed scales in two units on opposite faces, a scratched interior, a handle with a moulding seam | `kitchen_worktop` `pastry_board` |
| `syringe` | 20 ml Luer syringe | 0.12 | a barrel with printed graduations, a rubber plunger tip with two sealing rings, a flange, an air bubble held at the shoulder | `chem_bench` `pharmacy_counter` `cleanroom_bench` |

### 3.14 `ball` — 12

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `billiard_ball` | phenolic pool ball | ⌀0.0572 | a cast resin sphere with the number decal *under* the surface, a polished sheen, fine chalk-blue micro-scuffs, a slight flat where it is struck | `billiards_table` `pub_bar_top` |
| `golf_ball` | two-piece golf ball | ⌀0.0427 | 300–400 dimples in a geodesic pattern with a seam band, a printed alignment line and logo, a grass stain, a cut lip | `putting_green` `garden_patio` |
| `ping_pong` | 40 mm table-tennis ball | ⌀0.040 | a moulded seam around the equator, a printed star rating, translucency to backlight, a dent | `air_hockey` `classroom_desk` `cafe_table` |
| `glass_marble` | cat's-eye marble | ⌀0.016 | an internal coloured vane fused in, a sheared pontil scar, internal seed bubbles, a chipped surface | `child_bedroom_floor` `classroom_desk` `aquarium_tank` |
| `petanque_boule` | steel boule | ⌀0.074 | two hemispheres friction-welded with a visible equator line, striations turned into the surface, a stamped weight code, ground grit | `garden_patio` `bike_rack_plaza` |
| `bowling_ball` | house bowling ball | ⌀0.218 | three drilled finger holes with a bevelled edge, a pearlescent or solid cover with an engraved logo, an oil ring band from the lane | `bowling_lane` |
| `tennis_ball` | pressurised tennis ball | ⌀0.067 | a two-piece rubber core with a curved seam, a melton wool nap that is fuzzy in silhouette, a printed brand, a flattened dirty patch | `dance_floor` `garden_patio` `putting_green` |
| `bearing_ball_large` | 20 mm precision ball | ⌀0.020 | a mirror-lapped surface reflecting the room, a code etched on some, a light oil film that gathers dust | `fitters_bench` `press_shop` `optics_bench` |
| `gumball` | panned gumball | ⌀0.025 | a hard panned shell with slight pitting, a sugar polish gloss, a colour mottled at the seam | `supermarket_gondola` `cafe_table` `child_bedroom_floor` |
| `blueberry` | cultivated blueberry | ⌀0.012 | a waxy bloom that dulls the specular, a calyx crown scar, a soft dent, size variation across the punnet | `market_stall` `pastry_board` `greengrocer_crate` |
| `bowls_wood` | lignum / composite bowls bowl | ⌀0.12 | a lathe-turned bias with a ring-turned grip band, an ivory-coloured disc inlay on each face, checking in the end grain | `putting_green` `garden_patio` |
| `shot_put` | 4 kg shot | ⌀0.095 | a cast iron sphere with the parting line ground off, a painted finish chipped to grey metal, a stamped weight | `survey_plot` `dance_floor` |

### 3.15 `agent` / vehicle — 12

The agent class carries the motion, so its construction budget goes into **articulation** — a thing
that visibly moves a wheel, a track, a brush or a linkage reads as an agent; a sliding box does
not, however well textured.

| key | real object | size (m) | construction | env |
|---|---|---|---|---|
| `robot_vacuum` | domestic robot vacuum | ⌀0.34 × 0.09 | a bumper on a sprung gap, a side brush with three splayed arms, a caster and two sprung drive wheels, a lidar turret, scuffed bumper paint | `hall_runner` `child_bedroom_floor` `dance_floor` `hospital_ward` |
| `pool_cleaner` | tracked robotic pool cleaner | 0.40 | an articulated body, rubber tracks over sprockets, an intake grille, a filter hatch with a catch, a floating cable | `pool_floor` |
| `rc_car` | 1:10 RC touring car | 0.43 | a polycarbonate shell with body posts and cut wheel arches, sprung wishbones, treaded tyres on dished wheels, a chipped painted edge | `bike_workshop` `warehouse_floor` `parking_lot` |
| `agv_tug` | warehouse AGV / tug | 1.0 | a bumper skirt with a safety-scanner window, a lift deck, a charging contact strip, a beacon, forklift scars | `warehouse_floor` `conveyor_deck` `loading_dock` |
| `slot_car` | 1:32 slot car | 0.13 | a guide blade in the slot with braid pickups, a chassis visible through the wheel arch, a driver figure head, a rubbed-through paint nose | `model_baseboard` `child_bedroom_floor` |
| `oo_locomotive` | OO-gauge shunter | 0.10 | separately fitted handrails, a coupling hook, a printed number and works plate, wheel treads polished bright by the rail | `model_baseboard` `rail_yard` |
| `pallet_truck` | hand pallet truck | 1.6 | forks with entry rollers, a hydraulic ram with a chromed rod, a tiller with a lower/raise lever, chipped paint at the fork tips | `warehouse_floor` `loading_dock` `pipe_yard` |
| `robot_mower` | robotic lawnmower | 0.55 | a two-part shell on a floating deck, a rain sensor, a bump-sprung top cover, grass staining at the skirt, three pivoting blades underneath | `putting_green` `garden_patio` `survey_plot` |
| `street_sweeper_model` | model street sweeper | 0.25 (scale) | a glazed cab, two counter-rotating gutter brushes with splayed bristles, a hopper with a tipping hinge, a beacon | `road_junction` `model_baseboard` |
| `narrowboat_model` | model canal narrowboat | 0.60 | a long hull with a rubbing strake, painted cabin panels, roof vents and a chimney, a tiller, fenders on ropes | `lock_chamber` `harbour_water` |
| `shopping_trolley` | supermarket trolley | 1.0 | a welded wire basket with a folding child seat, four casters of which one shakes, a coin lock, a bent basket corner | `supermarket_gondola` `parking_lot` |
| `wind_up_toy` | tinplate wind-up walker | 0.10 | a lithographed tinplate body with folded tabs and a rolled edge, a key on a squared shaft, a moving linkage leg, rust at a scratch | `child_bedroom_floor` `museum_plinth` `cafe_table` |

## 4. Anti-repetition

### 4.1 The allocation arithmetic, first

500 design slots (100 families × 5 variants), realised over **93 environments** and **182 objects**.

| quantity | value | consequence |
|---|---|---|
| slots per environment if uniform | 500 / 93 ≈ **5.4** | an environment used 15 times is already 3× its share and will be visible as a house style |
| slots per primary object if uniform | 500 / 182 ≈ **2.7** | any object appearing more than ~5 times is a crutch |
| distinct (env, object) pairs available | 93 × 182 = 16,926, of which perhaps 1,500 are sensible | **there is no scarcity** — collapse onto five ideas is a failure of the selection process, not of the vocabulary |

**Proposed hard quotas, checkable by a script before any render is commissioned:**

1. **No environment in more than 8 of the 500 slots.**
2. **No primary object in more than 5 slots.**
3. **No (environment, primary object) pair used twice anywhere in the campaign.**
4. **Within one family's 5 variants, the 5 environments must come from 5 different §2 categories**
   — this is the rule that actually delivers "different place, different background, different real
   objects", and it is the one a tired designer will break first.
5. **Within one family's 5 variants, at most 2 may share a tone class** (P/P/P/P/P is five
   different places that photograph identically).
6. A **prop** may repeat freely. Props are the cheap diversity layer; the primary object is not.

### 4.2 The over-tempting classes, and what to reach for instead

These five account for almost every collapse. The pattern is identical each time: the tempting
object is one that is **already a discretised abstract token in real life** — which is exactly why
it feels safe, and exactly why it adds no natural-domain information. A LEGO brick is a primitive
with a logo on it.

| over-tempting | why it is tempting | why it fails | reach for instead |
|---|---|---|---|
| **LEGO / studded plastic brick** | unit-grid geometry for free, universally recognised, trivially colourable | it **is** the abstract grid, re-textured. Recolouring studs is a texture swap, and VIPE's unnatural-texture control says texture swaps buy nothing. It also drags the whole scene to child-toy scale, which flattens every other choice | `ceramic_tile` `paving_slab` `keycap` `solar_cell` `carpet_tile` `sample_chip` `letterpress_sort` `pentomino` · for *stacking* specifically: `brick` `jenga_block` `butter_block` `roof_slate` |
| **dominoes** | the canonical toppling object; genuinely correct for O-24 | correct **once**. Using it for all five O-24 variants, and then again for every other sequential-collapse family, is the collapse | `wafer_finger` `playing_card` (a house of cards falls too) `paperback` on a shelf `roof_slate` stacked on edge `shelf_label` in a rail `jenga_block` `sim_envelope` in a sorting frame · and for the *cause*: swap the actuator, not just the object — `wind_up_toy`, a released `petanque_boule`, a `pallet_truck` nudge |
| **insects / ladybirds / beetles** | a natural, self-propelled agent that reads as alive and needs no mechanism | uncontrollable gait, a silhouette that changes every frame, and it defeats the gate: a moving organic body has no stable answer mark. It also looks like a different *kind* of dataset from every other clip | `robot_vacuum` `pool_cleaner` `rc_car` `robot_mower` `slot_car` `oo_locomotive` `narrowboat_model` `street_sweeper_model` — all of which have a **rigid body, a known footprint and a visible drive mechanism** |
| **mobile phones** | dense, familiar construction detail; a flat rectangle at the right aspect | the flat glass slab is a near-mirror, so the answer mark is whatever the ceiling is doing; every phone in a row looks identical, which kills per-item identity; and the screens are an uncontrolled emissive source. The executed brief already had to specify *"powered-off or individually varied static screens"* | `cassette` `matchbox` `sim_envelope` `paperback` `soap_bar` `seed_packet` `sample_chip` `engraved_label` — flat rectangles with **matte faces and printed identity** |
| **billiard balls & glass marbles** | the default answer to "a ball"; VIPE uses billiards in three separate task families | a phenolic sphere is a mirror of the room, and a felt table is a single dark tone — five billiard variants are one variant. VIPE's own themes show the trap: `billiard trick shot`, `billiard table felt`, `tournament billiard table` across three tasks | `golf_ball` (dimples give a readable silhouette) `tennis_ball` (nap reads matte at any scale) `petanque_boule` `bowls_wood` `gumball` `blueberry` `shot_put` `bearing_ball_large` — pick by **surface finish**, which is the property the gate actually measures |

**Five more that are one rung less obvious but repeat just as fast:**

| over-tempting | reach for instead |
|---|---|
| **coins** (for `disc`) | `poker_chip` `crown_cap` `jar_lid` `beer_mat` `draughts_piece` `macaron` `clay_pigeon` `manhole_cover` |
| **sticky notes on a whiteboard** (for `square`/`region`) | `shelf_label` in a rail · `price_spike` on a market stall · `dot_sticker` on a sorting frame · `engraved_label` on a machine · `chalk_slate` |
| **chess pieces / chessboard** (for `grid`) | `egg_tray` `muffin_tin` `seed_tray` `pigeon_frame` `optical_breadboard` `pegboard` `ice_cube_tray` `drain_grate` `cooling_rack` |
| **apples and oranges in a bowl** (for counting/sorting) | `blueberry` in a punnet · `sunflower_seed` · `crown_cap` in a tin · `steel_washer` on a bench · `boba_pearl` · `gumball` |
| **neon / arcade / cyberpunk** (a *style*, not a place) | it is not a natural domain at all — it is a rendering style with a coloured-light budget that wrecks the ΔL\* gate. VIPE uses it five times across its themes; we should use it **zero**. If a glowing look is wanted, use `optics_bench` or `server_aisle`, where the light source is a real object with a real fixture |

### 4.3 Per-shape-class default, and the five alternatives that must be used first

Read this as: *the first column is what a designer will write down without thinking; use it at most
once in the campaign.*

| shape class | the default to ration | the five to spend first |
|---|---|---|
| `disc` | poker chip | `crown_cap` `jar_lid` `macaron` `gym_spot` `manhole_cover` |
| `square` | LEGO tile / post-it | `ceramic_tile` `keycap` `solar_cell` `slide_mount` `ravioli` |
| `rect` | domino | `wafer_finger` `matchbox` `seed_packet` `roof_slate` `cassette` |
| `triangle` | road sign | `pool_rack` `cheese_wedge` `samosa` `set_square` `bunting_flag` |
| `polygon` | hex nut | `hex_tile` `star_anise` `starfish` `pentomino` `hot_cross_bun` |
| `ring` | washer | `embroidery_hoop` `bagel` `deck_quoit` `pipe_flange` `lifebuoy` |
| `line` | pencil | `drinking_straw` `welding_rod` `garden_cane` `gaffer_tape` `spaghetti` |
| `dot` | pushpin | `sequin` `peppercorn` `boba_pearl` `tactile_stud` `rivet_head` |
| `arrow` | painted road arrow | `fingerpost` `weather_vane` `gauge_needle` `windsock` `steel_dart` |
| `grid` | chessboard | `egg_tray` `pegboard` `optical_breadboard` `seed_tray` `duckboard` |
| `region` | a coloured rug | `parchment_sheet` `light_pool` `flour_dusting` `hatched_zone` `spill_puddle` |
| `text` | printed card | `letterpress_sort` `split_flap` `chalk_slate` `rubber_stamp` `engraved_label` |
| `container` | beaker | `gauge_glass` `watering_can` `siphon_coffee` `manometer` `soil_pipe` |
| `ball` | billiard ball | `golf_ball` `tennis_ball` `petanque_boule` `bowls_wood` `gumball` |
| `agent` | toy car | `robot_vacuum` `pool_cleaner` `robot_mower` `oo_locomotive` `narrowboat_model` |

### 4.4 Two structural levers that beat object-swapping

1. **Vary the actuator, not only the object.** Physics-IQ's 66 real scenarios are staged with a
   very small object set (tennis balls, dominoes, wooden blocks, mugs) and get their variety from
   the *mechanism*: a **black rotating turntable** used as a universal actuator, a **black pipe**
   used as a ball launcher, a **grabber tool** used to place and release. Five variants of one
   family can differ by launcher, by gradient, by release mechanism and by camera while sharing an
   object class — and that reads as five experiments rather than five re-skins.
2. **Adopt RoboCasa's two-axis structure.** It generates 2,500 kitchens from **50 layouts × 50
   styles**. Our equivalent is **environment × (tone class, lighting, camera)**: `kitchen_worktop`
   in pale quartz under window light at top-down, and the same key in dark soapstone under
   undercabinet light at side view, are two different-looking scenes from one authored environment.
   That is how 93 environments honestly cover 500 slots without any of them appearing twice in the
   same dress.

---

## 5. What does NOT transfer

Some abstract elements have **no honest natural object** — there is no real thing in the world that
*is* a Raven's-matrix cell. Pretending otherwise produces the exact failure already measured:
"flat diagrams executed in real materials".

**The governing principle — proposal.** The convention is not to find a natural *object* for the
glyph. It is to make the glyph a **real inscribed artefact that a real person would have made, in a
place where people make such artefacts.** A printed card is a real object. Chalk on slate is a real
object. A projected light pool is a real optical event. What is never real is a glyph floating in
space with no substrate, no maker and no reason to be there. Every convention below is chosen so
that the environment *explains why the inscription exists* — which is also the cheapest realism
available, because the explanation is free and the geometry barely changes.

**Corroborating evidence, reported.** VIPE re-staged five of its six task families into places
(kitchens, parking garages, container yards, pool tables). For **Maze** it did not: all 20 Maze
themes are **rendering styles** — "precise vector math animation", "dark mode UI motion", "vintage
celluloid animation". A bare grid appears not to have staged naturally for them either. Separately,
MazeBench measures that the failure on grids is *grid extraction from pixels*, not search (Claude
Sonnet 4.6: **6/100 from images, 80/100 from text grids**) — so a hedge-maze staging moves a grid
family further into the failing regime, not out of it.

### 5.1 The elements with no natural object, and the convention for each

| abstract element | why nothing natural exists | 1st-choice convention | 2nd choice | environments that carry it natively | risk |
|---|---|---|---|---|---|
| **Raven's / matrix cell** | the cell is a *slot in an argument*, not a thing; its content is defined only by its relation to the other eight | **letterpress galley** — nine sorts locked up in a chase on a composing stone, each cell a real piece of type-high metal | **museum specimen tray** — nine card-mounted specimens in a compartment tray with printed labels | `letterpress_stone` `museum_plinth` `library_table` | high: the relation still lives in the *print*, so this is honest staging of an abstract task, not a natural version of it. **Predicted null** — flag it as such before running |
| **Venn / set-region outline** | a set boundary has no thickness and no material; overlapping fills are a notation, not an optical event | **projected light pools** — two gelled lamps overlapping on a dark deck. The overlap region is a *real* additive event, with a real penumbra | **overlapping glass discs** on a lightbox (real transmission), or two flour-dusting circles on a dark board | `theatre_deck` `optics_bench` `pastry_board` `museum_plinth` | medium. ⚠ Light overlap is **additive**; ink and pigment overlap is **subtractive**. Pick the one matching the family's own rule or the answer inverts |
| **"?" / unknown badge** | a question mark is a piece of metalanguage addressed to the reader | **a blank card in the run** — a same-stock, same-size card with nothing printed on it, in a place where blanks exist (a price spike with no price, an unlabelled pigeon hole, an empty shelf-edge rail) | **a covered position** — a lifted lid, a closed hatch, a card face-down. Physical occlusion is natural; a glyph is not | `market_stall` `sorting_frame` `supermarket_gondola` `card_table_baize` | low, and this one genuinely improves on the abstract: an empty slot is more legible than a "?" |
| **velocity / force arrow** | an arrow is a diagram of a quantity; real motion has no arrow attached to it | **delete it and let the motion carry it.** The arrow exists in the abstract clip because the clip is a diagram; in a video, direction is visible | if a *persistent* direction indicator is genuinely required by the task: `fingerpost` `weather_vane` `windsock` `chevron_sign` `road_arrow` — real objects whose *job* is to indicate direction | `road_junction` `airport_apron` `garden_patio` | low, but check the family's evaluator first — if the scorer measures the arrow, deleting it breaks the task |
| **selection / highlight ring** | a highlight is the interface speaking to the viewer | **a physical ring placed on the surface** — `deck_quoit`, `napkin_ring`, `embroidery_hoop`, a chalk circle, a rope ring | **a light pool** on the selected item (a real spot, with falloff) | `theatre_deck` `museum_plinth` `market_stall` | low |
| **coordinate axes / graph frame** | axes are a measuring convention drawn on nothing | **a real measuring instrument** — a `steel_rule` laid alongside, a scaled board behind a `manometer`, a survey `ranging pole`, a `core_tray` scale bar | **a marked-out floor** — a `hatched_zone`, a taped grid on a `theatre_deck`, lane lines on a `bowling_lane` | `chem_bench` `survey_plot` `optics_bench` `core_tray` | medium: instruments carry *units*, which the abstract family may not define |
| **bar-chart bar / pie slice** | a bar's length encodes a number; nothing physical is long *because* a number is large | **a real stack whose height IS the count** — books in piles, crates stacked, `poker_chip` stacks, coins in columns, seed trays filled to a level | **liquid columns** — graduated `test_tube`s or `measuring_cylinder`s filled to different levels (this is a real, readable analogue scale) | `library_table` `chem_bench` `warehouse_floor` `market_stall` | low, and it is the best conversion in this table: a stack is genuinely the same computation as a bar |
| **the grid itself** (pure pathfinding, no vehicles) | a lattice with no walls, no floor and no purpose | **a grid that exists for a reason**: `egg_tray`, `pigeon_frame`, `seed_tray`, `optical_breadboard`, `muffin_tin`, `ice_cube_tray`, `duckboard`, `drain_grate`, `carpet_tile`. Every one of these is a real grid a person built for a real purpose | **a floor of `paving_slab` or `ceramic_tile`** with the route marked in `gaffer_tape` | `sorting_frame` `allotment_bench` `optics_bench` `warehouse_floor` | **high — expected negative.** MazeBench and VIPE's Maze row both point the same way. Ship these as **predicted-null arms**, and say so in advance |
| **colour-mixing "mixed" patch** | ⚠ **measured**: O-17's mixed patch is **not a physical blend — 4 of 5 samples have R = 0** and the patch is *copied*, never derived (`think-gen-o17-mix-not-physical`) | **do not use any physically-correct mixing medium.** A real paint, ink, gel or dye mix will produce a physically correct colour and **destroy the label** | **a printed swatch pair and a printed result swatch** — `sample_chip` cards on a `craft_table`, or a `chalk_slate` — where the "mix" is an assertion by the maker, not a physical event | `florist_bench` `textile_cutting` `pottery_bench` | **critical.** This family is the one where realism actively breaks ground truth. Any Blender material that blends will invalidate the answer |
| **clock face / dial reading** | ⚠ **measured**: a VLM cannot reliably read a clock face — O-53's clock time scored **sighted 0.48 and 0.609 across two draws**, straddling the bar | keep it as a real clock (`clock_numerals`) but **do not expect the re-staging to fix it**; the deficit is reading, not domain | if the family allows, replace the analogue dial with a `split_flap` or `lcd_readout` — a discrete readout is legible where a swept hand is not, but **this changes the task** and needs an owner call | `classroom_desk` `rail_yard` `news_desk` | high: a legibility failure, not a staging failure |
| **numeric parameters that are not in the frame** | ⚠ **measured**: O-1's four RGB slots read 0.20–0.40 sighted and O-18's refractive index 0.20 — *"those values are not in the frame"*, so deleting them makes the task unsolvable | **a written specification in the scene** — a `chalk_slate` spec, an `engraved_label`, a `price_spike`, a works plate, a lab notebook page. Real workshops write their parameters down | a calibrated instrument that *displays* the value (`gauge_needle`, `lcd_readout`, `manometer`) | `letterpress_stone` `chem_bench` `fitters_bench` `press_shop` | medium. The inscription must be legible at 960 × 640, which sets a minimum glyph height |
| **rotation-by-N-degrees indicator** | an angular annotation is notation; and ⚠ **measured**, O-55's angles fail frame legibility, though the relative respec ("rotate 180° keeping elevation") is well-posed by construction (verified 1000/1000) | **a real indexed mechanism** — a rotation stage with an engraved vernier, a lathe chuck, a `turntable` with index marks, a protractor head on a `set_square` | **a relative instruction with a physical stop** — a detent, a pin, a quarter-turn fitting | `optics_bench` `fitters_bench` `museum_plinth` | medium |
| **set-membership bracket / grouping** | a brace is punctuation | **a physical container** — a tray, a punnet, a compartment, a taped zone. Containment is the natural form of set membership | **a `hatched_zone` or a chalk ring** | `sorting_frame` `greengrocer_crate` `warehouse_floor` | low |
| **per-item identity numeral** | a floating ID label is an experimental prop, and the executed brief already ruled against it: *"Keep IDs in metadata and review overlays unless the task explicitly requires visible identifiers"* | **no visible ID.** Keep it in metadata | if the task requires it: `pool_ball_number` (a decal under the surface), `racing_bib`, `number_plate`, `house_number` — numerals that objects in the real world actually carry | `billiards_table` `parking_lot` `dance_floor` | low |

### 5.2 The rule that decides when to stop

Three tests, in order. A family that fails any of them ships **abstract-only, as a declared negative
control** — which is already the stated scope position (~170 of 500 samples are intrinsically
abstract form).

1. **Does a real person, in a real place, have a reason to make this mark?** If no environment in
   §2 supplies the reason, the staging will read as a prop and the design is finished before it
   starts.
2. **Does the mark survive the gate against that environment's surface?** Compute
   `p_required = target^(1/marks)` **before** commissioning the render — the visibility gate takes
   the MIN over ~6 marks, so per-mark 49% → 55% moved candidate pass by ~1 pp
   (`bench500-gate-compounding`, measured).
3. **Does the natural version preserve the answer by construction?** Not "did it look right" —
   VIPE's answer preservation was *"verified by the authors"* by eye, and they still had to patch a
   leak they had introduced. Reconstruct from the stored latent state or do not ship the family.

### 5.3 Two gaps this vocabulary does not close

- **No T3 predicted-null family and no recolour control arm.** Without both, a uniform shift across
  the natural set cannot be distinguished from a pipeline artefact. §4.2's texture-swap argument and
  VIPE's unnatural-texture control both say the same thing: the recolour arm is the control that
  makes the result readable. Add `O-8` as the predicted-null family, per the existing plan.
- **Scores are not comparable across visual domains** — 86 of 100 evaluators hardcode colour
  (77 on the corrected audit) and EvalKit's ceiling is ~0.92, not 1.0. Every number produced against
  a natural domain has to be anchored to that domain's own floor and ceiling. This vocabulary makes
  the domains; it does not make them commensurable.
