# Natural-domain variant contract (what a staging must satisfy to run on the generic recipe)

This is the input contract for `scripts/natural_alt/bench500.py`, which runs every VBVR-Bench
item through the generic Omni recipe from a JSON registry of natural variants
(`outputs/analysis/natural_variants_v1.json`). A variant is a **spec, not code**: the runner
binds it to each of the family's five samples by hue at run time.

## The recipe (what happens to a variant)

1. **First plate.** Nano Banana Pro (`gemini-3-pro-image`) edits the abstract FIRST FRAME
   element by element: "replace the plain white background with <ground>; replace <abstract
   element> with <real element>, of exactly the same size, position and shape; remove
   <annotation>; no other objects, <bans>". Five candidates; a hue gate requires every
   tracked element to have a blob of ITS OWN HUE within 60 px (of 1024) of its abstract
   centroid; a listwise judge picks among the passers.
2. **Ground plate.** Nano Banana removes the movers/vanishers (validated: no mover-hue blob
   left near where it stood); OpenCV inpaint as the fallback. With no movers the first plate
   is the ground.
3. **Final plate, built deterministically.** Each mover's sprite is cut from the first plate
   (plate minus ground) and pasted where the abstract ends. Trail markers are stamped from a
   Nano Banana sprite. Beams are drawn as a glow along the abstract's ray mask. So the final
   plate IS the answer by construction, never generated.
4. **Omni Flash** (`gemini-omni-1.1-flash`, edit task) receives the ABSTRACT CLIP plus a 1 s
   hold as the motion guide, the first plate as `<FIRST_FRAME>` and the final plate as
   `<LAST_FRAME>`, and one motion sentence. Five draws.
5. **Trajectory gate** (`score_clip`): each tracked object starts within 60 px of the plate,
   ends within 60 px of the abstract end, visits every abstract waypoint (start, reversals,
   end) in order within 160 px, no teleport (peak speed ≤ 4× the abstract's), ≤ 2 extra
   reversals, at rest over the last 6 frames, colour within 50 Lab of the plate, nothing of
   an object's colour added or left behind. Beams are gated on end-state angle (2°) and
   far end (80 px).

## Hard constraints on a variant

- **Keep every tracked element's HUE.** The gates track by colour. A red disc must become a
  red thing; the ground must not share a hue with any tracked element. Saturated hue only:
  black, white and grey objects are invisible to the tracker (`object_mask` keys on
  saturation), so a grey mover cannot be gated — make it a colour, or accept UNMEASURABLE.
- **Same size, position, count.** The natural element sits where the abstract one sits.
  "Large legible movers" work; a 20 px object becomes a thumbnail Omni ignores.
- **The answer must survive the physics of the staging.** A mixed colour must follow the
  medium (pigment vs light); a bounce must be off a real wall; a float must float; a
  sinking thing must be denser. If the natural domain would give a DIFFERENT outcome than
  the abstract, the variant is wrong.
- **No text, digits, hands, people, faces**, no thin drawn lines as objects (Nano Banana
  cannot place a line to the pixel; use a beam or a physical edge). Labels that are the
  instruction (a "5m" tick, a "g=8.3" arrow) become physical marks or are removed as
  annotations; the answer must not depend on reading text.
- **Static structure that is dark on light** (walls, grids, mazes, outlines): declare
  `layout: "dark_walls"` — the runner rebuilds the chosen plate on the abstract's exact dark
  mask from the plate's own textures and gates it by wall IoU ≥ 0.90. Nano Banana alone
  simplified a 15×15 maze to IoU 0.72.
- **Diversity.** Every family gets a DIFFERENT domain (`domain_tag`), different from every
  other family's and from every variant in the used ledger. No two billiard tables, no two
  kitchen tables. Prefer the domain that gives the scene a reason to exist (why is this
  ball here, why does that light come on).
- **Aspect.** Leave `aspect_image`/`aspect_video` null; the runner derives them from the
  sample's frame shape (square → 1:1 plate / 16:9 padded clip; portrait → 3:4 / 9:16).

## Element kinds and hue binding

| kind | what it is | `match` | in first plate | in final plate |
|---|---|---|---|---|
| `mover` | a tracked object that moves | `largest` (the one largest of its hue) or `each` (every object of that hue) | yes | pasted at its abstract end |
| `static` | a tracked or untracked thing that stays | `largest` / `each` / null hue | yes | yes |
| `annotation` | an arrow, label, ruler that is NOT part of the scene | `largest` (so its track is ignored) or null | removed | removed |
| `exiter` | an untracked mover that leaves the frame | null | yes | absent |
| `vanisher` | a tracked object that disappears | `largest` / `each` | yes | absent |
| `trail` | markers of one hue that appear one by one (path dots, lit lights, drawn marks) | `late` | absent | stamped from `sprite` |
| `beam` | a thin ray of one hue | `any` | drawn as a glow | drawn as a glow |
| `mark` | an answer annotation that APPEARS at the end and has no track of its own (a black outline around the chosen shape, a drawn line, a circle around a point) | null; `hue` = the natural colour to draw it in | absent | drawn from the abstract's own mark: the pixels that changed between the abstract first and final frames, rendered as a stroke of `hue` (a line of piped icing, a chalk line, a laser trace) |

A `mark` is gated on end state: the last natural frame must contain a stroke of the mark's
hue that covers the abstract mark's pixels (≥ 50 % of them, after scaling) without spilling
far beyond them. Choose a mark hue at least 12 hue units from every object hue in all five
samples and from the ground. The `real` text says what the stroke is; the motion sentence
says it appears, tracing the abstract's mark, and nothing else moves.

`hue` is OpenCV hue 0–179 (red ≈ 0/179, orange ≈ 15, yellow ≈ 30, green ≈ 60, cyan ≈ 90,
blue ≈ 120, magenta ≈ 150). Read the hues from the abstract summary's tracks — they are the
generator's colours, not guesses. `hue_tol` default 12. `min_area` (px at 1024) separates a
large object from a small marker of the same hue.

**When the colours change from sample to sample** (most families: the generator draws a
different set of colours each time), do NOT bind by hue. Use `hue: null` with a
motion-class match, and write `abstract`/`real` generically ("each solid coloured shape" →
"a flat painted wooden tile of the same colour and shape"):

| `match` (with `hue: null`) | binds |
|---|---|
| `moving` | every object alive at frame 0 that moves (one element per object) |
| `largest_moving` | the one largest moving object |
| `still` | every object alive at frame 0 that does not move |
| `vanishing` | every object whose track ends before the clip does (a sinking, eaten or removed thing) |
| `late` | every object that appears after frame 0 (a trail, an answer mark) |

Bind by hue only when the family's colour is FIXED across all five samples (check the
summary: the same hue appears in every sample's tracks) or when the hue is the task
(sort the red ones). An element with `hue: null` and no `match` is untracked scenery.
Binding runs in kind priority (beam, trail, vanisher, mover, annotation, exiter, then
static), whatever the listing order, so a generic static element never takes the tracks a
mover or vanisher needs; each track binds to at most one element. Read ALL FIVE sample
prompts in the summary: the rule can differ per sample (O-43 removes "the red cone and the
two red spheres" in one sample and one odd shape in another), and the elements must be
written for the family's rule, not for sample 00000.

## Fields

```
key            snake_case, unique across the registry
domain_tag     short category, e.g. "billiards", "hedge-maze", "laser-lab", "bakery-counter"
scene          one sentence Nano Banana sees: what and from where ("... seen from directly above")
camera         "from directly above" | "from the side at eye level" | "from a low three-quarter angle"
ground_abstract what the abstract background is ("the plain white background")
ground         what it becomes ("a plain white laminate table top, filling the whole frame")
elements       list of {abstract, real, kind, hue, hue_tol, match, min_area, sprite}
motion         ONE positive sentence: what moves and where it ends, referencing <LAST_FRAME>
bans           "hands, people, labels or text" plus anything the domain invites
layout         null | "dark_walls"
feasibility    "high" | "medium" | "low"
answer_preserved_by  one sentence: why the natural outcome equals the abstract answer
risks          list of short strings
```
