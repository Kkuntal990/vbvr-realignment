# Prior-campaign diagnosis — how the previous Omni run actually lacked variation

Measured 2026-09-17 against the sibling worktree `/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex`.
Every number below is computed from that campaign's own JSON/CSV artifacts and its submitted
prompt files on disk, not from reading the prose summaries. Analysis scripts:
`<scratchpad>/an/a1.py` … `a19.py`.

The owner's verdict was *"there were not enough variations in background or objects and
details."* That is three separate defects. This document separates them, names the mechanism
that produced each, and ends with a banned/overused list keyed to counts.

---

## 0. Which campaign the owner actually watched

Two different artifacts get called "the 500×5 campaign", and only one of them ever produced
video. Getting this wrong would mean diagnosing a document instead of a defect.

| Run | What exists on disk | Videos |
|---|---|---|
| `outputs/natural-omni-100-families-v1` | 201 plans, **200 delivered videos** (100 families × 2 samples), 253 submitted image prompts, 205 submitted video prompts, 202 advisory reviews, `results.csv` | **626 mp4** |
| `outputs/natural-omni-500x5-v1` | full controller/verification scaffolding, the frozen 100-domain catalog | plans for **5 families**; video for **G-131 only** (534 mp4 are padded sources + G-131 attempts) |
| `docs/natural-omni-500x5-domain-catalog-v1.{md,json}` | 100 selected + 200 reserved domains, authored, `status: selected_unused` | **0** |

**So the videos that were judged came from `natural-omni-100-families-v1`.** The 500×5 catalog
is the *plan for the next* campaign — and it repeats the same structural defect in a different
costume, which is why it is diagnosed here too rather than adopted.

Both corpora are analysed below: **A** = the 201 delivered plans / 253 submitted prompts,
**B** = the 100-domain catalog authored for the 500 items.

---

## 1. How many distinct settings — counted, not claimed

### Corpus A (delivered): 201 unique strings, ~14 real scenes, 3 surfaces

All 201 scene descriptions are byte-distinct. That is the only sense in which they vary.

**Primary surface noun** (the thing the task sits on), 201 plans:

| surface | n | share |
|---|---|---|
| table | 78 | 39% |
| desk | 46 | 23% |
| board | 35 | 17% |
| workbench | 12 | 6% |
| wall | 5 | 2% |
| tabletop / bench | 8 | 4% |
| mat / floor / shelf / surface / panel / stage | 12 | 6% |
| none identifiable | 4 | 2% |

**79% of the entire campaign is a table, a desk or a board.** The most repeated exact phrase is
**"a wooden drafting table", 15 times verbatim**; adding `drafting desk` (13), `drafting board`
(14) and `drafting table` elsewhere, the drafting-furniture family alone carries **~79 of 201
scenes**.

**Environment archetype** (regex over the 201 scene strings; a scene can match more than one):

| archetype | n | share |
|---|---|---|
| office / desk | 118 | 59% |
| drafting / drawing studio | 89 | 44% |
| craft / art studio | 39 | 19% |
| school / classroom / lab | 36 | 18% |
| workshop / garage / machine shop | 30 | 15% |
| home / living space | 3 | 1% |
| kitchen / food | 1 | 0.5% |
| retail / warehouse / industrial | 1 | 0.5% |
| sports / game | 1 | 0.5% |
| **outdoors / nature** | **0** | **0%** |
| matched no archetype | 9 | 4% |

**173 of 201 (86%) are a drafting / craft / studio / workshop / desk scene.** The word
"drafting" appears in 84 of 201 scenes (42%). "wooden" appears in 106 of 201 scenes (53%) and in
137 of 201 full prompt blobs.

**Zero outdoor scenes. One kitchen. One sports scene. Three domestic.**

### Corpus B (the 500-item catalog): 100 settings over 500 items — 5× by construction

The catalog assigns **one domain per family, applied to all five samples**, and its own rule 8
states: *"All five video seeds for one source use the same natural reference and same event
prompt."* So over the 2,500 requested videos there are **100 stagings, each used 25 times**;
over the 500 distinct items, **each setting is used exactly 5 times**. Variation across a
family's five samples was designed to be zero.

Its 100 titles are all distinct — and all one archetype:

| title head noun | n |
|---|---|
| inspection | 12 |
| test | 8 |
| tray | 5 |
| station / demonstrator / preview | 12 |
| display / exhibit / proof | 9 |
| alignment / simulator / model / board / check / rig / lineup / panel / console | 18 |

Scene-string vocabulary over the 100: **room 32, panel 25, surface 17, workshop 11, tray 10,
bay 10, shop 7**. **88 of 100 scenes match work/industrial/craft/inspection vocabulary; 0 are a
genuinely outdoor scene; 3 are domestic; 45 of 100 are a flat horizontal work surface.**

Background details are fixed at **exactly 3 per family in 100/100 families**, drawn from one
closet: **cabinet 27, "closed" 22, rack 17, shelves 17, machine 16, case 13, storage 12, rolls
12**. Ten background-detail strings are literally reused across families ("a closed sewing
machine", "a tool cabinet", "a parts drawer", "cable reels", …).

### The mechanism that allowed this

`natural-omni-domain-usage-registry-v1.json`, `policy.comparison`:

> "All 100 curated choices were compared with their recorded earlier family settings. **Exact
> title/scene reuse is checked mechanically.** … This is an auditable human ideation record, not
> an embedding-based guarantee of semantic novelty."

**The anti-repetition control was a string-identity check.** One hundred uniquely-worded names
for the same indoor inspection bench pass it trivially. The registry's own 300 historical
settings show the same signature: **desk 40%, table 33%**.

That is the root cause of defect 1: *diversity was enforced on the name, never on the scene.*

---

## 2. What the prompts looked like

### Structure

Submitted prompts on disk (`images/*/*/attempt-*/prompt.txt`, `videos/…`):

| | median | mean | min | max |
|---|---|---|---|---|
| image prompt | **166 words** | 172 | 110 | 294 |
| video prompt | **149 words** | 165 | 86 | 468 |

Length was never the problem. **Composition was.** Token-share over the 253 submitted image
prompts:

- **constraint/preservation tokens: 8.5%** (preserve, maintain, exact, unchanged, source, margins, silhouette, …)
- **descriptive material/finish/lighting tokens: 0.7%**

VIPE-axis coverage over the 201 plans (the fields that become the prompt):

| detail axis | families naming it | share |
|---|---|---|
| recognizable subtype / real product class | 1 / 201 | 0% |
| proportions or real-world dimensions | 2 / 253 prompts (mm/cm/inch) | 1% |
| construction features (seam, bevel, groove, hinge, pip, rivet…) | 3 / 201 plans · 19 / 253 prompts | 1–8% |
| use marks / wear (scratch, scuff, chip, patina…) | 3 / 201 plans · **3 / 253 prompts** | 1% |
| material response (gloss, satin, matte, grain, translucency) | 11 / 201 | 5% |
| lighting direction / quality | 1 / 201 | 0% |

**57 of 253 submitted image prompts contain no material, finish or lighting descriptor at all.**

### What the objects became

Across 201 plans the task objects were described as, in order of frequency:
**wooden blocks 21, wooden token 16, paper cutout 9, wooden puck 7, wooden block 7, ceramic tiles
6, wooden tokens 6, acrylic tiles 5, wooden tile 5, ceramic tile 5.** Material words overall:
**wooden 68, paper 50, acrylic 19, glass 13, tile 12, plastic 10.**

**68 of 201 plans (34%) turn the task objects into "wooden" something.** The entire object
vocabulary of a 200-video campaign is *block / token / puck / tile / cutout / disc.*

And **40 of 201 plans (20%) keep the abstract annotation as an AR / projected / glowing
overlay**; **75 of 201 (37%)** render the answer marker as projected light or a printed decal.
In corpus B this hardens into policy: **28 of 100 families are classified
`symbolic_or_nonphysical_operation_on_real_display_or_proofing_surface`** — a screen, lightbox
or proofing panel instead of physical objects — and **92 of 100 object substitutions use a
flat/printed/projected treatment** (flat 49, projected 34, thin 28, flush 13, printed 13).

That is defect 2 stated exactly: *the objects were never given an identity, only a material
adjective — and a fifth of the time not even that, because the abstract graphic was carried over
as a projection.*

### Corpus B is worse on this axis, not better

Catalog directives are longer but emptier. Per-family *descriptive* budget:

| part | median words |
|---|---|
| scene | 10 |
| 3 background details | 10 |
| object substitution | 18 |
| **total family-specific description** | **38** |

Everything else is boilerplate: **6 sentences (77 words, 50% of the median 154-word image
directive) and 5 sentences (71 words, 60% of the median 119-word video directive) are
byte-identical across all 100 families.**

And **100 of 100 families cover every task object with a single blanket clause** whose
`source_role` is literally *"All source task objects and intentional task annotations"*. Not one
family describes an object individually. The design reference's clause order — subtype,
proportions, construction, material response, use marks, reason for the arrangement, props,
lighting — has **zero** representation.

### Three verbatim prompts

**(a) `plans/G-131/00000/attempt-01/raw.txt` — the single most representative scene in the
corpus.** This exact wooden-drafting-desk formula recurs 15× verbatim and ~79× in family:

> **scene:** "A wooden drafting desk covered with a large white sheet of paper, surrounded by a
> metal ruler, a yellow pencil, and rolled blueprints in the background."
>
> **object_mapping:** "The blue squares are wooden cubic blocks of increasing size. The bottom row
> candidates are a large blue wooden cube, a large blue wooden triangular prism, and a large blue
> wooden cylinder. The red circle is a projected ring of red light."

**(b) `images/O-24/00000/attempt-01/prompt.txt` — the submitted dominoes prompt, 175 words:**

> "Edit this abstract opening into a photograph of A realistic woodworking workbench featuring a
> metal toolbox, tape measure, and coffee mug in the background. Preserve the original side-view
> framing and black margins. **Replace every blue rectangle one-for-one with a realistic blue
> wooden domino carrying the same small printed numeral:** exactly 8 pieces in total. Match each
> source outer footprint, baseline, height, width, spacing and the unusually large gap after piece
> 2; do not distribute the pieces evenly. Add wood grain, subtle bevels, coherent daylight and
> contact shadows without enlarging or moving any piece. Keep the workbench foreground clear. All
> original instructional text, the H marker, arrows and the question badge are **projected
> annotations**, not physical objects… Furnish the unused background with the listed room details
> without obscuring the dominoes. All pieces are upright initially; show no fallen dominoes or
> future answer."

Ten words of object identity ("a realistic blue wooden domino carrying the same small printed
numeral") against ~150 words of preservation constraint. Compare the design reference's D1 brief
for the same family — cream face over dark wooden back, visible layer seam, recessed black pips
with correct one-to-six arrangements, a fine centre groove, a small brass pin, restrained edge
wear, distinct grain, a sliding-lid case and score slip, broad window light. **The prior prompt
asked for a blue block.**

**(c) `outputs/natural-omni-500x5-v1/plans/G-131/00000/attempt-01/reviewed-plan.json` — the
catalog-era video instruction, showing both the emptiness and the measurement leak:**

> "…Natural setting: a patisserie packing counter with a pale silicone food mat **Object-by-object
> mapping: Blue shapes become thin blue fondant cutouts. The red marker ring is a red light
> projected onto the mat.** Opening inventory… **Measured source-native ring center x,y=[256.5,
> 768.5]; final bounding box x,y,width,height=[196, 708, 122, 122]. Measured visible-ring radius
> guide: t=0.166667s: radius=3.54px; t=0.600000s: radius=30.70px; t=1.066667s: radius=56.66px**…"

Two sentences of object description for an entire six-object task; 60+ words of pixel
coordinates that the model then **printed into the frame** (see §3.2).

---

## 3. Failure modes the campaign's own documents recorded

### 3.1 Aggregate scores (`results.csv`, n=200 delivered videos)

- **56/200 usable, 144/200 not usable** (advisory).
- realism mean **3.29/5**; distribution **{2: 36, 3: 70, 4: 94}** — **no video in the campaign
  scored 5/5 on realism, and 36 scored 2**.
- fidelity mean **2.69/5**; distribution **{2: 117, 3: 27, 4: 56}** — the modal video is a 2.

### 3.2 Frequency of each defect across the 202 parsed advisory reviews

| defect (regex over `observations` + `correction`) | n / 202 |
|---|---|
| final state wrong | 69 |
| motion / path / order wrong | 49 |
| camera moved, zoomed or panned when it should be fixed | 33 |
| **flat / 2D / diagram-like appearance** | **31** |
| **looks rendered / CGI / synthetic** | **27** |
| **spurious on-screen text, numbers or labels** | **24** |
| objects change size, morph or drift | 16 |
| **generic / sterile / bland / minimal scene** | **10** |
| lighting or shadow problems | 10 |
| abstract look retained / not natural | 9 |
| plastic / toy-like | 2 |

The scene vocabulary the *reviewer itself* reported seeing: **desk 37, paper 17, wood 16, wooden
15, drafting 8, table 8, lamp 5.** The monotony is visible in the outputs, not just the prompts.

### 3.3 Named, reproducible defects

From `natural-omni-100-families-v1-results.md` (25 manual comparison records):

- extra ending object in **G-158/00000**; delayed early motion in **G-18/00000**
- **extra dominoes in O-24**
- **altered sculpture geometry and incomplete camera orbits in O-55**
- **incorrect countdowns in O-52**
- **mutated stationary target blocks in O-22**
- wrong starting tile and abbreviated path in **G-13/00000** (review verbatim: *"the puck starts
  at (2,2) instead of on the green start tile at (2,1)… fails to visit the numbered tiles in
  sequence"*)
- five sources exceed the 10-second Omni edit-input limit (G-158/00001, O-52/00000, O-52/00002,
  O-22/00000–00001) and had to be segment-chained

From `natural-omni-500x5-early-observations.md` (first six manually inspected G-131 clips — a
50% hard-defect rate on a hand-picked sample):

- **G-131/00003/505 and /00002/101, /00002/202: "unwanted pixel-measurement text beside the
  ring", "editor-style handles around the growing ring"** — and the doc's own read: *"The
  generated measurement text resembles the numeric dimensions supplied in the instructions. This
  is evidence of a likely prompt-leakage problem."* **Numeric measurements in the prompt get
  rendered as on-screen text.**
- **G-131/00000/303: "Top row shifts downward and several shapes roughly double in size… Provider
  review falsely accepts it."**
- **G-131/00003/303: "answer ring substantially too large and thick. The original provider review
  accepted it. The measured ring veto rejects it."**
- *"The three inspected selected references preserved the central counts and layout. That did not
  guarantee the generated video would preserve its opening."* — a good plate does not imply a
  good clip.

From `natural-omni-500x5-publication-veto-v1.md`: the whole reject-only veto layer exists because
a **positive prose judgment overruled a documented contradiction** — the provider review accepted
a clip while the independent inventory had already recorded displaced centers.

From the local design reference (`http://127.0.0.1:8766/design-brief.md`), on the Blender side of
the same problem: the three inspected designs *"read as variations of one rectangular prop"*;
context objects *"sit behind the row and are largely hidden"*; *"physical number plaques reinforce
the experimental-prop appearance."*

### 3.4 The two structural failures that produced the owner's verdict

1. **A seed is not a variant.** Catalog rule 8 freezes one reference and one prompt per family
   for all five seeds; the v3 spec notes Omni exposes no seed parameter at all. 2,500 requested
   videos, 100 stagings.
2. **Novelty was checked as a string.** §1 above. A new name, a new lens angle or one changed
   background prop passed as a fresh domain — which the registry's own `next_run_rule` warns
   against while its `comparison` rule permits.

---

## 4. Banned / overused list for the new plan

Counts are `delivered` = occurrences across the 201 delivered plans (scene + object_mapping +
image_instruction), `catalog` = occurrences across the 100 authored catalog scenes + background
details.

### BANNED — do not use in any of the 300 v3 stagings

These are the campaign's signature. Any one of them re-creates the look the owner rejected.

| term | delivered | catalog |
|---|---|---|
| drafting (table / desk / board / lamp / paper) | **86** | 0 |
| wooden drafting table (verbatim) | **15** | 0 |
| desk lamp | **70** | 0 |
| coffee mug / mug | **41** | 0 |
| rolled blueprints / blueprint | **35** | 0 |
| metal ruler / ruler | **33** | 0 |
| yellow pencil / pencil | **48** | 0 |
| compass (drafting) | 22 | 0 |
| potted plant | 14 | 0 |
| cutting mat | 10 | 0 |
| craft table / crafting table / craft room | **22** | 0 |
| art studio / studio desk | 18 | 0 |
| whiteboard / dry-erase board | 8 | 0 |
| white sheet of paper as the ground | 5 | 0 |
| "inspection tray" / "sorting tray" / "parts tray" | 0 | **6** |
| "proofing panel" / lightbox / light table | 2 | **3** |
| closed cabinet / tool cabinet / ventilation cabinet | 1 | **31** |
| sample rack / shelves of samples | 3 | **17** |
| showroom | 0 | 7 |

Also banned as *treatments*, regardless of the noun:

- **"projected", "AR overlay", "glowing projection", "status lighting"** as the way an answer
  mark or annotation is realised — 75/201 delivered, 34/100 catalog. If the mark cannot be a
  physical object, the family is a `mark`-kind element under the v3 contract, not a projector.
- **"symbolic / display exception"** staging — a screen, monitor, proofing pane or lightbox
  standing in for physical objects. 28/100 in the catalog. Cap at the families where the source
  operation is genuinely non-physical, and justify each in writing.
- **"thin", "flat", "flush", "printed decal"** as the object's construction — 92/100 catalog.
  This is what "flat diagrams in real materials" is made of.

### CAP AT ONE USE ACROSS ALL 300 STAGINGS

Generic containers of the archetype. Each may appear once, and only when the family's task
genuinely belongs there:

`workbench` (17 delivered) · `workshop` (16) · `laboratory bench` (2) · `inspection station` ·
`packing counter` · `sorting tray` · `calibration panel` · `demonstration plinth` ·
`assembly board` · `test rig` · `control console` · `sample lineup`

### CAP AT TWO USES — the head nouns, which is where the real collapse happened

Across all 300 v3 stagings, **no more than two may share a primary-surface noun**:

`table` (78/201 = 39% before) · `desk` (46 = 23%) · `board` (35 = 17%) · `bench` · `counter` ·
`tray` · `panel` · `mat`

That single rule, applied, would have blocked 159 of the 201 prior scenes.

### QUOTA — the axes the prior campaign scored zero on

| axis | prior | v3 floor |
|---|---|---|
| outdoor / natural-light scenes | **0 / 201** | ≥ 40 of 300 |
| kitchen / food / domestic | **4 / 201** | ≥ 30 of 300 |
| sports / game / play | **1 / 201** | ≥ 20 of 300 |
| street / vehicle / transport | 0 | ≥ 20 of 300 |
| retail / warehouse / industrial floor | 1 | ≥ 20 of 300 |
| object described with a named subtype | **1 / 201** | 300 / 300 |
| object with construction features named | **3 / 201** | 300 / 300 |
| object with use marks named | **3 / 253 prompts** | 300 / 300 |
| lighting direction named | **1 / 201** | 300 / 300 |

### MATERIAL CAP

"wooden" carried 68 of 201 object substitutions and 106 of 201 scenes. **Cap any single material
word at 30 of 300 stagings**, and require the material to come with a finish (`satin`, `glazed`,
`anodised`, `brushed`, `unglazed`, `translucent`) rather than standing alone.

---

## 5. What this means for the v3 plan, in one line each

1. **Diversity must be enforced on the scene, not the name** — a head-noun quota and an archetype
   quota, checked in code before any spend, because the string check demonstrably passes 100
   inspection benches with 100 different names.
2. **Three stagings per family, genuinely different environments**, because a seed was never a
   variant and Omni has no seed parameter anyway.
3. **Every object gets its own clause** in the design reference's order (subtype → proportions →
   construction → material response → use marks → reason for the arrangement → props → lighting)
   — 100/100 of the prior catalog used one blanket clause for the whole task.
4. **Budget the prompt by composition, not length.** 166 words at 0.7% descriptive tokens is a
   thin prompt. Keep the preservation clauses (they are load-bearing) and add description on top.
5. **Never put pixel measurements in the video prompt** — measured to be rendered as on-screen
   text in 3 of the first 6 inspected clips, and 24/202 reviews report spurious text.
6. **A physical answer mark beats a projection.** 37% of the prior campaign projected its answer;
   the projection is also what the oversized-ring veto kept rejecting.
7. **Check the generated clip's opening, not just the plate** — the campaign measured that a good
   reference does not imply a preserved opening.
