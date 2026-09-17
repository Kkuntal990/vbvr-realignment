# How much prompt detail Nano Banana Pro and Omni Flash actually absorb

Research note for the real-omni-v3 prompt redesign. Researched and written 2026-09-17; every
external source carries its access date below. **No API was called for this note** — the
in-repo numbers quoted here are from measurements already recorded in `experiments.md` and in
the `scripts/natural_alt/*` docstrings.

The question this answers: the owner's verdict on the previous Omni batch was "not enough
variations in background or objects and details", and the fix proposed is VIPE-style prompts
that name the replacement object, the setting and the added context explicitly. Before writing
those prompts we need to know whether these two models reward 400 words or punish them.

**Short answer.** The two models want opposite things, and the pipeline is already shaped to
exploit that:

| stage | model | today (measured) | recommended | why |
|---|---|---|---|---|
| first plate | `gemini-3-pro-image` | median **196 words** (154–288 over the 13 stagings in `generic_theme.STAGINGS`) | **~300 words, hard cap 400** | descriptive detail is what this model is documented to reward; the cost is in the number of *operations*, not words |
| ground plate | `gemini-3-pro-image` | ~45 words | unchanged | one operation, nothing to elaborate |
| video | `gemini-omni-1.1-flash` | median **89 words** (66–114) | **~75 words, hard cap 120** | Google documents the opposite guidance here, and our own ablation measured it |

All the new elaboration goes into the **image** prompt. It reaches the video anyway, as
pixels, because the plates are supplied as `<FIRST_FRAME>` / `<LAST_FRAME>`. Describing the
scene a second time in the video prompt competes with the images that already show it.

---

## 1. Image EDIT that must preserve geometry: structure and length

### What Google documents

Google's guidance for the Nano Banana family is *more* detail, not less, and narrative rather
than keywords:

- "Don't use simple keyword lists. Describe the scene narratively as a director would."
  Recommended skeleton: `[Subject] + [Action] + [Location/context] + [Composition] + [Style]`,
  with explicit materiality ("navy blue tweed", not "suit jacket") and explicit lighting.
  ([Google Cloud blog, ultimate prompting guide for Nano Banana][s1], accessed 2026-09-17)
- The photoreal template in the API docs is itself a full sentence of scene plus lighting plus
  camera; the docs state no character or token limit and the examples "range from moderate to
  substantial length", prioritising **specificity over brevity**.
  ([Gemini API image generation docs][s2], accessed 2026-09-17)
- Google's own product post: "simple prompts still work, achieving professional results
  requires more specific instructions", and lists Subject, Composition, Action, Location, Style
  as the things to name. ([blog.google Nano Banana Pro prompting tips][s3], accessed 2026-09-17)
- For edits specifically: "Change only \[specific element], keep everything else the same" —
  semantic masking through text, with explicit preservation language ("Same lighting", "Match
  original shadows"). ([s1], [s2], accessed 2026-09-17)

Note the one pull in the other direction inside Google's own material: the Vertex image
prompt guide says "Prompts don't need to be long or complex" and pushes **iterative
refinement** over a single comprehensive prompt
([Vertex AI image prompt guide][s4], accessed 2026-09-17). That guide is written for Imagen
and for an interactive user; our pipeline is a single-shot batch with a best-of-5 gate, so
iteration is not available to us per draw — which is an argument for front-loading detail,
not against it.

### Is there documented degradation with long multi-clause prompts?

**Not with length. With the number of distinct edit operations.** Nothing in Google's docs
warns about long image prompts. The research literature does warn, and it is specific about
what degrades:

- **ComplexBench-Edit** (arXiv 2506.12830, accessed 2026-09-17) benchmarks instructions that
  combine several modifications and separates *parallel* (independent) from *chain* (dependent)
  instructions. Reported scores: parallel **36.70**, two-chain **38.35**, three-chain **15.10**
  for the Gemini baseline — a ~59% collapse once the third instruction *depends* on the second.
  Their scoring is multiplicative along a chain, so one failed step zeroes the rest. Parallel
  three-step tasks scored **51.76** against **17.54** for three-step chains (~66% reduction).
  **The lesson is that dependency, not clause count, is the killer.**
- **Scale Your Instructions** (arXiv 2507.16240, accessed 2026-09-17) names the failure mode
  "instruction/text ignorance": with several sub-instructions in one prompt, attention
  concentrates on the early ones and "subsequent instructions experience progressively
  diminished processing". This is measured on diffusion text encoders rather than on Gemini,
  so treat it as a mechanism hypothesis, not a fact about Nano Banana Pro — but it is the only
  published account of *which* clause gets dropped, and it says the later ones.
- **EdiVal-Agent** (arXiv 2509.13399, accessed 2026-09-17) and **I2EBench2.0** (arXiv
  2606.15570, accessed 2026-09-17) both measure "substantial degradation across multiple
  dimensions" from single-round to multi-round editing. This is why the repo's existing rule —
  at most **one** correction turn via `previous_interaction_id`, never a chain — stays.
- **HYPE-EDIT-1** (arXiv 2602.00105, accessed 2026-09-17) reports per-attempt pass rates of
  **34–83%** across frontier editors on a 100-task binary pass/fail set, with effective cost
  per success of $0.66–1.42 after retries. Best-of-N with a hard gate is not optional at these
  rates — which the pipeline already does (5 candidates, hue gate, listwise VIPE filter).
- A third-party evaluation of Nano Banana Pro across 14 low-level vision tasks reports
  instruction-following failures at **sub-object, object and image level**, most often when a
  subject "has a complex and detailed visual design", and notes the model is driven by
  *semantic plausibility* — it will produce a coherent picture rather than a literally obedient
  one. ([arXiv 2512.15110][s5] via search summary, accessed 2026-09-17; the PDF exceeded the
  fetch size limit, so this is a second-hand read — verify before quoting as a number.)

### The structure to use

Keep the **operation count** fixed and make every operation **independent**. Our plate prompt is
already a parallel multi-instruction edit: one ground replacement plus one replacement per
tracked element plus one props block. That is the good case from ComplexBench-Edit. The rule
that follows:

> Never write a clause whose execution depends on another clause's result.
> "Replace the disc with a red snooker ball" ✓.
> "…and then make the cloth match whatever colour you chose" ✗.

Spend the extra words *inside* an existing operation (subtype, proportions, construction,
material response, use marks — the design brief's own order), never on new operations.

**Recommended plate skeleton** (the order is the design brief's, with the lock bracketed):

1. **Operation + camera lock** — "Transform this diagram into a realistic photograph taken
   `<camera>`, without changing the camera perspective or moving anything." *(strong verb
   first; [s1] says start with the primary operation)*
2. **Lock line (new)** — one sentence naming what is locked: every object's position, size,
   shape, count and colour. *(fal's Lock→Change→Amount→Constraints framework, [s6])*
3. **Scene + setting** — what the place is and why it exists.
4. **Ground** — one replacement.
5. **Per element** — "Replace `<abstract>` with `<real>`, of exactly the same size, position
   and shape." + the detail sentence (subtype and proportions → construction features →
   material response → limited use marks).
6. **Props** — one block, fenced (see §2).
7. **Lighting** — named source, direction, quality, what it reveals.
8. **Style** — one clause on photographic character.
9. **Bans + closing lock** — short negative list, then "Keep every object listed above at
   exactly the same position, size, shape and colour as in the source, and keep the same
   number of them. Add nothing else."

`scripts/natural_alt/generic_theme.prompt_first` already implements 1, 3–9; items 2 and the
bracketing are the change this note recommends.

---

## 2. "Add these context props" without moving the existing objects

### What is documented

- Google's edit guidance is the semantic-mask phrasing: name the change, then state the
  preservation explicitly ("Change only X, keep everything else the same"; "Same lighting",
  "Match original shadows"). For added elements the Cloud guide's formula is
  `[Base image] + [Reference images] + [Edit instruction] + [What to preserve]` — i.e. preserve
  **last**. ([s1], accessed 2026-09-17)
- Google also prefers **positive framing**: describe what you want, not what you do not
  ("empty street", not "no cars"). ([s1]) Our `bans` clause violates this; keep it short (≤ 8
  words) and convert what can be converted into positives.
- The one practitioner framework with an explicit ordering rule says the opposite: "List what
  stays before what changes, and say it again on every pass", and for additions: "Keep the
  \[existing objects and lighting]… Match the new objects' scale, texture, and contact shadows
  to the scene." It also warns "one change per message is optimal: ten edits stacked into one
  sentence is how you can lose track of which one broke the image."
  ([fal Nano Banana Pro prompting guide][s6], accessed 2026-09-17 — practitioner guidance, no
  measurements behind it.)

### Is there documented guidance on preserve-first vs preserve-last?

**No authoritative one.** The evidence is split and each side has a different provenance:

| position | source | strength |
|---|---|---|
| preserve **last** | Google Cloud edit formula ([s1]); Gemini prompt-design doc: "supply all the context first. Place your specific instructions or questions at the very *end* of the prompt" ([s7]) | Google's own, but [s7] is about long *text* context |
| preserve **first** | fal's Lock→Change framework ([s6]) | practitioner, unmeasured |
| later clauses get less attention | Scale Your Instructions ([s8]) | measured, but on diffusion text encoders, not Gemini |

**Recommendation: bracket it.** One short lock line early (item 2 above) and the full closing
lock last (item 9). This costs ~35 words, satisfies both camps, and matches [s6]'s "say it
again on every pass". Do not replace the closing lock — Google's own edit examples end with
"Keep everything else exactly the same", and Omni's documented closing line is the same
sentence ([s9]).

### Phrasing for props, given our gates

The props clause must survive `gate_first` and `score_clip`, so the phrasing has to carry
three constraints that no prompting guide knows about:

1. **Fence them.** "Add only these background details, all of them well clear of the objects
   above, touching none of them and overlapping none of them: …" — the current wording in
   `prompt_first` is already right; keep it verbatim.
2. **Cap at 3–5 props.** `gate_first` tolerates exactly **one** extra saturated blob before it
   calls an added object; each prop is a chance to spend that tolerance. More props also means
   more independent operations, which is the axis that degrades (§1).
3. **Desaturate and de-hue them.** The variant contract already forbids a prop sharing a
   tracked element's hue (`score_clip` counts objects of a tracked colour at the end). Write
   props as muted / neutral / weathered by construction — "a folded kraft-paper label", not "a
   red folded label" — so the hue constraint is satisfied by the noun rather than by a rule
   the model has to remember.
4. **Give each prop a place.** The design brief's instruction is "surface and a few context
   props… Place context props beside the action where the viewer can see them." A prop with no
   stated position is a prop the model may place on top of a tracked object.

---

## 3. The video model: what the prompt actually controls

### The documented picture

`gemini-omni-1.1-flash` is the one place where Google's guidance is explicitly **anti-detail**:

> "Simple prompts work best for video editing." Overly descriptive prompts "can lead to
> unintended changes." Add "Keep everything else the same" to maintain consistency.
> ([Gemini API Omni docs][s9], accessed 2026-09-17; same wording in Google's own
> `gemini-omni-flash-api` agent skill, [s10], accessed 2026-09-17)

Role tags and their declaration are documented as we already use them:

```
[# Sources <FIRST_FRAME>@Image1 <LAST_FRAME>@Image2]
[# References <IMAGE_REF_0>@Image1 <VIDEO_REF_0>@Video1]
```

`<LAST_FRAME>` requires `<FIRST_FRAME>`; reference indices start at 0 in upload order; the
prompt should end with a clarifying line about each input's role ([s9], [s10]).

For the frame-interpolation mode the sibling model's docs state the division of labour
plainly: with both opening and closing frames supplied, "the prompt controls the action and
transitions occurring between them" ([Veo docs][s11], accessed 2026-09-17). Timed clauses are
documented in Omni's own syntax — `[0-3s] A person is walking` — or as natural language
("After 3 seconds, …") ([s9]).

**Our configuration is not a documented one.** We send an `edit`-task interaction with an
uploaded guide video *and* `<FIRST_FRAME>` *and* `<LAST_FRAME>`. Google documents first/last
frames for *generation* and an uploaded video for *editing*; the combination is ours. So the
division of labour above is an inference, and the repo's own measurements are the better
evidence.

### What our own measurements say

From `experiments.md`, 2026-09-08, the information ablation (`ablation_omni.py`, O-15
dek_hockey × 5 arms and O-17 glass_filters × 2 arms, 4 draws each, identical plates and guide,
scored by `score_clip`):

- Arm A (long prompt, `<IMAGE_REF_0/1>`): median path error **480 px**, 0/4 pass.
- Arm C (arm B + minimal prompt, three sentences, no negatives): median **216 px**, 0/4 pass.
- O-17: **4/4 with the long prompt and 4/4 with the minimal one** — 8/8, no cost to shortening.

Recorded verdict: "**Shorter beats longer** … the direction Google's own guidance predicts",
and, for families whose motion is one event, "the minimal prompt is adopted (tie → shortest)".
Also measured there: keyframe plates as extra `<IMAGE_REF_n>` did **not** help (arm E, 0/4) —
"more references hurt" held.

So: **a long descriptive video prompt is harmful in direction and has never been shown to
help.** The video prompt's job is the residue that neither plate nor guide can show:

- which input is which (the role sentence),
- one sentence of what moves and where it ends,
- at most one sentence of *how* it moves (a wheel turning, a tile tipping onto its neighbour —
  `Staging.motion_detail`),
- the closing "Keep everything else the same."

Everything else — every word about material, setting, props, lighting — belongs in the plate,
because the plate is an input to this call.

---

## 4. Hard limits

### `gemini-omni-1.1-flash` (video)

| limit | value | source |
|---|---|---|
| uploaded video for edit/extend | **≤ 10 s** | [s9], [s10]; enforced in `google_client.MAX_UPLOAD_SECONDS` |
| aspect ratio | **16:9 or 9:16 only** | [s9], [s10]; `VIDEO_ASPECTS` |
| output resolution | 360p / 720p / 1080p / 4k | [s9], [s10] |
| generated duration | 3–10 s per turn, up to 40 s total via extension | [s10] |
| reference images | **3** per generation per the API docs ([s9]); "no stated maximum" in the agent skill ([s10]); a third-party guide claims 10 — **conflict, unresolved** | [s9] vs [s10] |
| reference videos | ≤ 3, each ~3 s | [s9], [s10] |
| prompt length | **not documented.** Veo, the sibling, documents **1,024 tokens** ([s11]) — treat ~1,000 tokens (~700 words) as the prudent ceiling | [s11] |
| unsupported | seed, negative_prompt, temperature, top_p, system_instruction, stop_sequences | `google_client.UNSUPPORTED_VIDEO_KNOBS`; [s9] |
| `aspect_ratio` in `response_format` | **rejected when `task="edit"`** ("Aspect ratio cannot be set in response format for edit task", 400) | measured in repo 2026-09-08, `google_client.restyle_video` |
| region | editing **uploaded** video unavailable in EEA, Switzerland, UK (and "some US states" per [s10]); editing model-generated video is available everywhere | [s9], [s10] |

### `gemini-3-pro-image` (Nano Banana Pro)

| limit | value | source |
|---|---|---|
| input tokens | **65,536** (Nano Banana 2: 131,072) | [s1] |
| output tokens | 32,768 | [s1] |
| image sizes | 1K / 2K / 4K (512px also listed for the 2-series) | [s2]; `IMAGE_SIZES` |
| aspect ratios | 1:1, 3:2, 2:3, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9 | [s2] |
| reference images | **14** per [s1]/[s2]; a third-party guide says 6 object + 5 character — **conflict**; we use 1, so it does not bind | [s1], [s2] |
| output MIME | **JPEG only** ("Supported values: 'image/jpeg'") | measured in repo 2026-09-04, `google_client.edit_image` |
| prompt length | no documented limit; the 65,536-token input budget is ~45,000 words, so **our cap is a quality decision, not an API one** | [s1], [s2], [s4] |

**Practical constraints from our own pipeline, not from Google:** plates are requested at
`image_size="1K"` with `aspect_image` from the sample's frame shape (1:1 square, 3:4 portrait,
3:2 in two stagings); the hue gate's position tolerance is 60 px of 1024, so any resampling
between the abstract frame and the returned plate eats directly into that budget. Guides are
square and are padded to 16:9 on the way into Omni and cropped back on the way out
(`pad_to_aspect` / `crop_to_original`), and the plate is padded identically so `<FIRST_FRAME>`
lands on the same pixels as frame 0.

---

## 5. Concrete recommendation

### First-plate prompt (`prompt_first`, level `rich`)

**Target 300 words. Acceptable 240–360. Hard cap 400.**

Baseline today: median **196 words**, range 154–288, over the 13 stagings in
`generic_theme.STAGINGS` (measured 2026-09-17 by rendering every staging's prompt; the `rich`
fields `setting` / `detail` / `props` / `lighting` / `style` are all empty in the registry, so
`rich` and `thin` currently produce identical text — the scaffolding exists and is unused).

Budget, so the cap is met by construction rather than by trimming after the fact:

```
  90 w   operation + camera lock + lock line + scene/setting
  25 w   ground
 N x d   per element, d = min(25, 220 // N) words of detail   (N = replaced elements)
  40 w   props block (3-5 props, each with a position)
  25 w   lighting + style
  35 w   bans + closing lock
```

For the common N = 3–5 this lands at 290–335 words. For a crowded family (N ≥ 9, e.g. G-273,
O-43 — already 284–288 words with no detail at all) the per-element budget collapses to ~12
words: **subtype and material only, no use marks, no construction sentence.** That is the right
trade: ComplexBench-Edit says the risk scales with operations, and a 10-element family is
already at the edge.

Do not go to 400+ words. Nothing in Google's guidance forbids it, but nothing supports it
either, and the only measured effects of extra clauses in the literature are negative.

### Video prompt (`prompt_video`)

**Target 75 words. Acceptable 55–95. Hard cap 120.**

Baseline today: median **89 words**, range 66–114. So this is a mild trim, not a redesign. Keep
exactly: role sentence naming `<FIRST_FRAME>` and `<LAST_FRAME>`, one scene noun phrase (not
the full `scene` string for the long stagings — O-39 and O-18 are at 112–114 words because the
scene string is doing double duty), `sp.motion`, at most one `motion_detail` sentence, "Keep
everything else the same." Add timed `[a-bs]` clauses only for families with more than one
motion event; the ablation's arm D produced the single best O-15 draw ever recorded (62 px mean)
but 0/4 overall, so timed clauses are a per-family experiment, not a default.

### Two things to do besides counting words

1. **Add the lock line and bracket the preserve clause** (§2). ~35 words, resolves a documented
   disagreement in the cheapest possible way.
2. **Measure it.** The `rich` / `thin` switch in `generic_theme.DETAIL_LEVEL` exists precisely
   so "the cost of detail is measurable rather than assumed". Run both arms on the same
   stagings with the same seeds and read `gate_first` pass rate and `score_clip` — the same
   design as the 2026-09-08 ablation, which is the only reason we know shorter helped Omni.
   **Until that runs, "elaborate prompts give higher quality" is a hypothesis, not a result.**

---

## What is NOT documented (do not assert these)

- Any prompt token or character limit for `gemini-omni-1.1-flash`.
- Any degradation curve for Nano Banana Pro as a function of prompt word count.
- Whether preserve-first or preserve-last is better for Gemini image edits (the two Google
  sources point in different directions and neither is about this case).
- How an `edit`-task Omni call divides control between an uploaded guide video, `<FIRST_FRAME>`,
  `<LAST_FRAME>` and the prompt. Google documents the frames for *generation* and the video for
  *editing*, not both together.
- Per-model reference-image caps agree across sources for neither model.

---

## Sources

| id | source | accessed |
|---|---|---|
| s1 | [Ultimate prompting guide for Nano Banana — Google Cloud blog](https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-nano-banana) | 2026-09-17 |
| s2 | [Image generation — Gemini API docs](https://ai.google.dev/gemini-api/docs/image-generation) | 2026-09-17 |
| s3 | [Prompting tips for Nano Banana Pro — blog.google](https://blog.google/products-and-platforms/products/gemini/prompting-tips-nano-banana-pro/) | 2026-09-17 |
| s4 | [Image generation prompt guide — Vertex AI docs](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/image/img-gen-prompt-guide) | 2026-09-17 |
| s5 | [Is Nano Banana Pro a Low-Level Vision All-Rounder? — arXiv 2512.15110](https://arxiv.org/pdf/2512.15110) (PDF exceeded fetch limit; read via search summary only) | 2026-09-17 |
| s6 | [Nano Banana Pro prompting guide — fal](https://fal.ai/learn/tools/nano-banana-pro-prompting-guide) | 2026-09-17 |
| s7 | [Prompt design strategies — Gemini API docs](https://ai.google.dev/gemini-api/docs/prompting-strategies) | 2026-09-17 |
| s8 | [Scale Your Instructions: … Self-Adaptive Attention Scaling — arXiv 2507.16240](https://arxiv.org/pdf/2507.16240) | 2026-09-17 |
| s9 | [Generate and edit videos with Gemini Omni Flash — Gemini API docs](https://ai.google.dev/gemini-api/docs/omni) | 2026-09-17 |
| s10 | [`gemini-omni-flash-api` agent skill (Google)](https://www.ui-skills.com/skills/google-gemini/gemini-omni-flash-api) · [mirror](https://mcpservers.org/agent-skills/google-gemini/gemini-skills/gemini-omni-flash-api) | 2026-09-17 |
| s11 | [Veo — Gemini API docs](https://ai.google.dev/gemini-api/docs/veo) | 2026-09-17 |
| s12 | [ComplexBench-Edit — arXiv 2506.12830](https://arxiv.org/html/2506.12830) | 2026-09-17 |
| s13 | [EdiVal-Agent — arXiv 2509.13399](https://arxiv.org/pdf/2509.13399) | 2026-09-17 |
| s14 | [I2EBench2.0 — arXiv 2606.15570](https://arxiv.org/abs/2606.15570) | 2026-09-17 |
| s15 | [HYPE-EDIT-1 — arXiv 2602.00105](https://arxiv.org/abs/2602.00105) | 2026-09-17 |
| s16 | [VIPE — visual-prompt-engineering.github.io](https://visual-prompt-engineering.github.io/) (arXiv 2607.25537) | 2026-09-17 |
| s17 | Local design gallery: `http://127.0.0.1:8766/index.html` and `http://127.0.0.1:8766/design-brief.md` | 2026-09-17 |

In-repo sources (measured, not fetched): `experiments.md` 2026-09-08 "Stage 1: the information
ablation"; `scripts/natural_alt/google_client.py` docstrings (JPEG-only output, `edit`-task
aspect rejection, 10 s upload cap, region restriction); `scripts/natural_alt/edit_prompts.py`
module docstring (the v2 grammar and its banned vocabularies);
`scripts/natural_alt/generic_theme.py` (`prompt_first` / `prompt_video`, `DETAIL_LEVEL`,
`gate_first`); `docs/natural-domain-variants-contract.md` (hue/props constraints);
`scripts/natural_alt/judge.py` (VIPE listwise filter rubric).

The design gallery [s17] supplies the *order* the plate prompt's per-element detail should
follow — "recognizable subtype and proportions; construction features; material response;
limited use marks; reason for the arrangement; surface and a few context props; lighting and
task visibility" — and its own warning that "the first visible differences should survive at
the delivered 960 × 640 size. Microscopic scratches cannot substitute for silhouette, moulding
or hardware." That is a direct constraint on how the 300-word budget is spent: buy silhouette
and construction, not micro-texture.
