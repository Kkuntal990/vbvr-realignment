# The VIPE prompt standard — what the primary sources actually establish

*Compiled 2026-09-17 for `docs/real-omni-v3`. Sources fetched this session; every quotation is
marked verbatim or paraphrased. Read §6 before using any of this as a rule — the paper's own
prompts are far SHORTER than what we want, and the long form we want is our own extension,
not theirs.*

## 0. Sources and dates

| Source | What it is | Fetched |
|---|---|---|
| arXiv:2607.25537, *Visual prompt engineering for video models* — Geirhos, Li, Wiedemer, Kalibhat, Wang, Malek, Tafjord, Swersky, Kim, Jaini (Google DeepMind). Submitted **2026-07-28**. | The paper. Abstract + appendix prompt listings. | 2026-09-17 |
| https://visual-prompt-engineering.github.io/ | Project gallery: per-task variant grids, labels, ACE edit strings. | 2026-09-17 |
| `docs/vipe-quality-survey.md` (in-repo, 2026-08-21) | Our own earlier read of the same paper; carries the canonical instruction and the realism-ladder ablation. | in-repo |
| `docs/vipe-instructions/{G-12,O-15,O-17,O-18,O-39}.md` (in-repo, 2026-09-01) | 60 hand-written long-form staging instructions, 12 per family. | in-repo |
| http://127.0.0.1:8766/design-brief.md + `/index.html` — "Design preview v2: recognizable objects and plausible staging", 16 Blender studies, 2026-09-17 | The **design** reference for object character. Not a photographic reference. | 2026-09-17 |

Disambiguation, repeated from `vipe-quality-survey.md`: this is DeepMind's **VIPE**
(arXiv:2607.25537), not NVIDIA's **ViPE** video-pose engine (arXiv:2508.10934).

---

## 1. What a VIPE prompt contains, clause by clause

### 1a. The canonical instruction (verbatim, VPCT task, main paper)

> "Transform this into a realistic photograph, without changing the camera perspective that is
> facing the wall dead on. Replace the white circle with a small red billiard ball. Replace each
> black line by a wooden shelf board of exactly the same length, orientation, and placement. Do
> not add anything else."

**52 words. Four clauses, in this order:**

1. **Global restyle + camera lock** — "Transform this into a realistic photograph, without
   changing the camera perspective that is facing the wall dead on."
2. **Element substitution, one sentence per abstract element** — "Replace the white circle with
   a small red billiard ball." Always *`Replace <abstract element> with <real element>`*, naming
   the abstract element by its drawn appearance (white circle, black line), not by its role.
3. **Geometric invariant, welded onto the substitution clause** — "of exactly the same length,
   orientation, and placement." The invariant is not a separate paragraph; it rides on the
   element it protects.
4. **Closed-world terminator** — "Do not add anything else."

### 1b. Length

- Canonical instruction: **52 words**.
- Instructions shown in the paper's figures: **≈50–150 words** per freeform variant.
- ACE edits are single operations, ~10–20 words: e.g. *"REPLACE flat color of the two blue
  circles with a 3D glossy material"* (gallery, verbatim).
- **The paper publishes no long-form (300+ word) prompt.** Our `docs/vipe-instructions/*` blocks
  run **260–772 words (mean ≈ 520)** — that length is ours, justified below, not VIPE's.

### 1c. Base task/motion text is a SEPARATE string

The image instruction never states the task. The task lives in a fixed text prompt handed to the
video model, e.g. verbatim:

- Maze: *"Create a 2D animation based on the provided image of a maze. The red circle slides
  smoothly along the white path, stopping perfectly on the green circle. The red circle never
  slides or crosses into the black areas."*
- Conjunctive search: *"The two blue balls begin to glow."*
- Connect the dots: *"Connect each pair of same-colored circles with a line."*
- VPCT: *"The ball moves down in a physically plausible way, sliding down the obstacles, and ends
  up in one of the three containers at the bottom."*
- RushHour: ~250 words of movement rules (no rotation, minimal moves, nothing added/removed).

The ideator is explicitly told to keep the image variant **"compatible with fixed text
instructions"** — i.e. appearance may change; the task sentence may not. This maps exactly onto
our split: `prompt_first` (appearance) vs `prompt_video` / `motion` (event).

---

## 2. Object replacement vs background vs added detail; protected state

**Replacement is element-wise and exhaustive.** Every drawn primitive gets its own `Replace X
with Y` sentence. There is no "make it look like a pool hall" shorthand in the canonical
instruction — the thematic label ("Billiard trick shot", "Industrial factory chutes", "Marble run
toy", "Macro PCB electronics", "Retro pachinko machine", "Candy sweets landscape", "Claymation
stop motion", "Construction site steel", "Garage Rube Goldberg", "Neon cyberpunk arcade",
"Wooden physics puzzle", "Baking kitchen prep") is the *ideator's* internal handle for the
variant; what reaches the editor is the element-wise text.

**Background is NOT given a dedicated clause in the canonical instruction** — it is folded into
the global restyle ("a realistic photograph") and then *closed off* by "Do not add anything
else." This is a real gap for us and is where the paper under-specifies relative to what we need
(§6). The ablation the paper does run says the background matters enormously:

> Human-rated scene consistency of Veo generations: baseline synthetic **0%** → +railway tracks
> **11%** → +wagons **24%** → +full realistic background **59%**. "Unnatural textures" — 3D
> structure without photorealism — showed minimal improvement.

So: **realism of the whole scene, not 3D-ness, carries the gain**, and the background is the
single largest step in their own ladder (24% → 59%). VIPE measures that the background matters
and then does not write a background clause. We should write one.

**Added detail is requested only through ACE's learned patterns**, which the paper reports as the
strategies successful mutations converge on (paraphrased from the ACE analysis):

- increasing **"realism of material properties"** — e.g. *"matte clay"*, *"textured chalkboard"*;
- **"high-contrast target isolation"** — solid dark backgrounds or thick borders to keep the
  answer-bearing element legible;
- **"semantic simplification"** — replacing formal vocabulary with direct action verbs.
- "successful mutations frequently combine multiple patterns" rather than applying one.

Note the second one is a *legibility* strategy, not a beauty strategy — it is the same pressure
as our visibility gate.

**Protected task state is stated inline, not separately.** In VIPE the protection is three
things and nothing more: (i) the per-element geometric rider ("of exactly the same length,
orientation, and placement"), (ii) the camera lock in clause 1, (iii) "Do not add anything else."
The heavier structural protection lives **outside the prompt**, in the filter, which is told to
pick the attempt that *"best follows the edit instruction while preserving the ESSENTIAL
STRUCTURE of the original image"*, checking **spatial layout, element count, and
element-to-element correspondence** (verbatim fragments, appendix). The ideator system
instruction carries the same three: preserve spatial structure, element count, correspondence.

**Implication for us:** VIPE's prompt is thin because VIPE's *verification is thin* — a VLM filter
plus a post-hoc author check that the edit "did not accidentally make the problem easier." We
run a hard hue/position/IoU gate and a trajectory gate, and we must also produce a matched
final plate. A VIPE-length prompt would hand our gate far more rejects than a specified one.

---

## 3. The sequential ideator and how diversity is forced

Pipeline (three models, per `vipe-quality-survey.md` §1 and the paper's appendix):

| Stage | Model | Role |
|---|---|---|
| Ideator | Gemini 3.1 Pro | proposes edit instructions in natural language |
| Editor | Nano Banana Pro / 2 | applies each instruction, **m = 5** candidates per instruction |
| Filter | Gemini 3.1 Pro | listwise-scores the 5, keeps the best |

**n = 20** variants explored per task.

Ideator system instruction (verbatim opening):

> "You are an expert AI researcher designing image variants for a visual reasoning benchmark. The
> video event is fixed—your goal is to explore diverse alternative visual scenes where a video
> generation model might perform better, while preserving the core reasoning challenge."

…with the instruction that **"Each proposal should be distinct from previous ones."**

**The diversity mechanism itself (verbatim):**

> "we iterate the entire automatic visual prompter n times in sequence, with each iteration's
> final edit instructions being appended to the next iteration's ideation prompt to encourage
> diversity."

That is the whole mechanism, and it is worth naming precisely: **diversity is enforced by a
growing ledger of already-used instructions carried into the next ideation call** — not by a
taxonomy, not by sampling temperature, not by a diversity score. It is open-loop (freeform);
ACE is the closed-loop alternative (tree search over single add/remove/replace concept edits,
with autorater feedback and learned "constitutions" guiding mutations).

We already have the ledger half of this in `natural-domain-variants-contract.md`
("different from every other family's and from every variant in the used ledger"). What we do
NOT have is VIPE's *sequential conditioning*: our variants are written per family, in one pass,
without the previous families' full instruction text in context. That is the concrete, cheap
upgrade the paper licenses.

**Second, separate ideator: the TEXT ideator.** Verbatim:

> "You are an expert AI researcher optimizing text prompts for a visual reasoning benchmark. The
> visual scene is fixed—your goal is to explore diverse alternative video events where a video
> generation model might perform better."

with constraints to **describe what should happen without leaking solutions**, preserve the core
reasoning challenge, and consider alternative framings of the video event. Note "without leaking
solutions" — the same rule Component 2 of this repo spent months measuring.

---

## 4. What the paper does NOT establish

Stated limitations (paraphrased from the paper's own limitations section):

1. "Quality of a prompt engineering variant is highly dependent on the quality of the image
   editing model."
2. "If the image editor changes the nature of the task or introduces artifacts, then it can
   become impossible for the downstream video model to solve the original task."
3. Cost overhead of visual prompt engineering.
4. Freeform ideation "struggles to find a single variant that is effective across task splits."

Not established, and therefore not ours to claim:

- **That longer, more detailed prompts are better.** The paper has no length ablation. Its own
  prompts are 50–150 words. Our 260–772-word blocks and the design brief's construction lists are
  an *inference* from the realism ladder (background 24% → 59%) plus the owner's verdict on our
  previous Omni videos — not a VIPE result.
- **That any particular scene/theme choice transfers.** The gallery's labels are examples, not a
  recommended taxonomy. The local design brief says the same about itself: "VIPE does not
  establish that any proposal below will improve our training generalization."
- **That VIPE helps beyond visual reasoning** (manipulation, planning are untested).
- **That the gains generalize past Veo / Wan / Omni Flash.**
- **Why** scene consistency improves — OOD-ness vs shifted priors is open; whether the realism
  bias survives better-trained video models is open.
- **Anything about producing matched ground-truth video.** VIPE edits the *task image only*. Our
  problem — item-matched GT, answer preservation under a hard gate, colour-keyed EvalKit
  detectors — is outside their scope entirely (`vipe-quality-survey.md` §3).
- **Anything about the 500-item benchmark economics.** n=20 × m=5 is their search budget for one
  task; it is not a recommendation for 500 items × 3 seeds.

---

## 5. What the local design gallery adds (design reference, not photographic reference)

The 16-study brief at `127.0.0.1:8766` supplies the one thing VIPE's prompts lack: an explicit
**object-description order**. Verbatim from its "Prompt construction" section:

> "Describe the object in this order: recognizable subtype and proportions; construction
> features; material response; limited use marks; reason for the arrangement; surface and a few
> context props; lighting and task visibility. The first visible differences should survive at
> the delivered 960 × 640 size. Microscopic scratches cannot substitute for silhouette, moulding
> or hardware."

And its worked example (verbatim, D1):

> "A documentary photograph of nine heritage dominoes deliberately arranged for a tipping
> demonstration on a worn café table. Each tile has a cream face over a dark wooden back,
> correctly arranged recessed black pips, a shallow centre groove and a small brass pin. Subtle
> individual edge wear and wood grain. A sliding-lid case and score slip sit beside the row. Soft
> window light reveals the layered edges and brass. A fixed three-quarter view shows every base
> and the open spaces between tiles. Preserve the source object's ordering and the supplied gap
> layout. Keep context props outside the contact path."

Three transferable rules from the brief, each backed by a measured defect in its own studies:

- **Name a real subtype and its proportions.** Its B4 phone failed because depth/height was 2.6×
  an iPhone 16's; its B1 domino had cylinder pips "despite naming them recessed." Generic nouns
  ("a phone", "a domino") produce experimental props.
- **Context props go beside the action, never in it.** "Keep context props outside the contact
  path"; no wrappers bridging a gap, no props concealing bases.
- **Separate the art direction from the reasoning prompt.** Verbatim: "These are
  renderer/art-direction instructions. Keep the reasoning prompt separate… The predicted stopping
  location belongs in ground-truth metadata, not in the model's task instruction." Same split as
  VIPE's image-vs-text ideators.

---

## 6. The standard we should adopt (and where it departs from VIPE)

Keep VIPE's **skeleton and its terminator**; add the two clauses VIPE leaves implicit (setting,
added detail) and the design brief's **object-description order** inside each `Replace` sentence.

Clause order, one prompt, no headings:

1. `restyle_camera` — "Transform this diagram into a realistic photograph taken <camera>, without
   changing the camera perspective."
2. `setting` — what the place is and why the scene exists there (VIPE's largest measured lever,
   and its least-specified clause).
3. `ground` — "Replace <ground_abstract> with <ground>": the surface, its material response, and
   the surround beyond the active area.
4. `elements` — one `Replace <abstract> with <real>, of exactly the same size, position and
   shape.` per element, where `<real>` is written in the brief's order: **subtype + proportions →
   construction features → material response → limited use marks**.
5. `context` — 2–4 named props placed *beside* the action, plus the lighting that makes the
   materials read differently.
6. `invariants` — count, hue, camera, closed boundary, nothing overhead, nothing on an answer
   pixel.
7. `bans` + terminator — "no hands, people, labels or text, <domain bans>. Do not add anything
   else."

Target length **180–320 words** per element-rich family. Justification for exceeding VIPE's
50–150: their filter is a VLM preference; ours is a hard hue/position/IoU gate plus a trajectory
gate plus a colour-keyed EvalKit, so under-specification costs us rejected renders rather than a
slightly worse picture. **This is an inference, not a VIPE finding — and it is testable:** run a
short-prompt arm against a long-prompt arm on the same items and read the gate pass-rate. Do that
before quoting 180–320 as a result.

Diversity: adopt VIPE's actual mechanism — **append the previous families' full final
instructions to the next ideation call**, on top of the `domain_tag` ledger we already keep.
Not a theme taxonomy.

Do not claim: that this beats our current prompts, that any listed setting helps, or that VIPE
validated long prompts. None of those are measured.
