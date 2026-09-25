# Re-seed domain constraints — derived from the 2026-09-15 gate measurements

The first 5 domains per family produced 2,390 videos; 109 samples ended with **no acceptable
candidate**. This document turns the *measured* reasons into hard constraints for the three
replacement domains (indices 5, 6, 7). Every rule below is a threshold the gate actually
applies, not a style preference — a domain that violates one will fail again.

## What actually failed, measured

Across all five candidates of the 109 zero-candidate samples:

| gate | failing instances | what the gate measures | threshold |
|---|---:|---|---|
| visibility | 291 | answer-mark legibility in a 256 px view | fraction of frames ≥ 0.95 |
| colour | 269 | ΔE00 between rendered and recovered track colour | ≤ 18 |
| placement | 261 | centroid error of each gated layer | ≤ ~2 % of frame width |
| presence | 133 | agreement with the recovered presence mask | ≥ 0.98 |
| silhouette | 67 | IoU against the recovered outline | ≥ 0.75 |
| stability | 16 | drift of layers the state says are static | ≤ 0.02 |

**Diagnostic that decides whether a new domain can help.** For each sample we compared the
measured value across its five domains. Presence has a **median relative spread of 0.00 —
identical in 89 % of samples**: five unrelated worlds cannot coincidentally produce the same
number, so presence failures are a plan/instrument defect and a new domain will not move them.
Colour, by contrast, spreads 0.78 and is identical in only 12 % — it is strongly
domain-controlled. Visibility (0.44) is partly controllable; placement (0.22, identical in
32 %) mostly is not.

Author the new domains anyway, but know which lever you are pulling: **colour and visibility are
what a domain choice actually fixes.**

## Hard constraints for every new domain

### 1. Ground must be far from every answer mark in lightness AND low in chroma

The visibility gate divides the mark into cells and needs, per cell, `ΔL* ≥ 8` against the
neighbouring ground and `chroma ΔE00 ≥ 25`, on ≥ 95 % of frames. Measured failures sat at
ΔL\* ≈ 5.9 and ΔE00 ≈ 24.5 — just under, every time.

- Ground lightness must be **L\* < 30 (dark) or L\* > 75 (pale)**. **Never mid-grey L\* 40–60**
  — that band is what failed, because coloured answer marks sit there too.
- Ground chroma must be **< 10**: near-neutral. A coloured ground drags ΔE00 toward the mark.
- If the family's answer marks span many hues (stars, rings, coloured tokens), the ground must
  be neutral dark — that is the only choice far from all of them at once.

### 2. Ground texture must be finer than the thinnest answer mark

G-5 failed on mid-grey gravel whose grain was the same scale as a star's arm. State the grain
explicitly as **fine, uniform, and sub-resolution inside the play area**. No gravel, no coarse
weave, no plank seams, no tile grout, no printed grid where a mark must read.

### 3. Answer-bearing elements: matte, unvarnished, neutral light

The colour gate compares rendered hue to the hue recovered from the abstract clip, tolerance
ΔE00 ≤ 18; failures ran to a median of 27.7.

- Answer-bearing materials: **matte to satin, zero metallic, no clear coat, no varnish, no
  translucency**. A gloss highlight blows lightness; a tint shifts hue.
- Lighting must be **neutral white** for any family whose answer depends on colour. No warm
  tungsten, no sodium street light, no neon, no coloured gel, no strong sunset. Warm pendant
  light is a measured cause of hue drift.
- No coloured bounce: keep the ground and surrounding set desaturated.

### 4. Flat movers, top-down camera

Placement error is partly parallax: a tall object viewed from above has its visible top face
offset from the footprint the gate compares against.

- Answer-bearing movers must be **flat or low** — `height_rule: flat` wherever the element
  allows.
- **Use the family's declared `view`.** If the card says `top_down`, all three new domains are
  top_down. Do not introduce an oblique camera into a top-down family: it shears the play area
  and was measured as the worst candidate every time it appeared.

### 5. Nothing inside the play area but the answer

Presence and silhouette failures come from things the gate did not expect.

- **No set dressing inside the play area.** Dressing lives strictly outside it.
- No overhanging props, no glass or acrylic covers, no cast shadows from off-stage objects
  crossing the play area, no reflections — measured as large drifting dark ellipses crowding
  answer marks in one domain.
- Nothing may occlude an answer mark at any frame.

### 6. Static means static

- No wind, no rippling water, no flowing liquid, no flicker, no moving light, no drifting
  camera, no rolling shutter. The camera is locked.
- Only the elements the state says move may move.

## Distinctness

Each new domain needs a `key` unused by the 644 already in
`configs/bench500/domain_registry.json`, and a world that is not a re-dress of one of the
family's existing five. Changing the venue but keeping the mechanism ("warehouse floor robots"
→ "factory floor robots") is not a new domain. Change the *mechanism* that moves the objects.

## Shape of what you write

Three objects per family, appended as indices 5, 6 and 7, each with exactly the keys the
existing domains use: `index`, `key`, `world`, `world_category`, `setting`, `camera`,
`lighting`, `ground`, `element_map`, `structure_map`, `dressing`, `affordance`,
`answer_preservation`, `distinct_from`.

`element_map` must cover **every element** in the family card's `elements`, carrying the same
`element` ids, an `archetype` from the 20-archetype vocabulary, a `colour_rule` (`keep_hue` for
anything answer-bearing) and a `height_rule`. `answer_preservation` must say, in one sentence,
why the recovered answer survives in this world. `affordance` must say what physically moves
the objects — a mechanism, not a wish.

Keep each domain compact: a few hundred bytes per field at most. Long cards blew the output cap
on the first pass.

---

# MEASURED OUTCOME (2026-09-16, first 68 of 109 samples)

The constraints above were followed and they moved every contrast measure in the intended
direction. **They still do not produce passing videos, and the reason is arithmetic.**

| measure | old (5 domains) | new (3 domains) |
|---|---:|---:|
| mark ΔL* vs ground, median | 18.63 | 20.88 |
| …clearing the 8.0 bar | 75 % | 78 % |
| mark ΔE00 vs ground, median | 24.67 | 27.74 |
| …clearing the 25.0 bar | 49 % | 55 % |

**The compounding is the wall.** The visibility gate takes the *minimum* over gated layers, so
every answer-bearing mark must clear, and a candidate carries a median of **6** marks (mean 7.5,
max 42). At 49 % per mark a 6-mark candidate passes ~1.4 % of the time; at 55 %, ~2.8 %.
Measured directly: **34 of 136 candidates (25 %) have every mark clearing both bars**, and the
median candidate clears **half** its marks.

To pass most samples, per-mark clearing has to reach ~95 %. A ground-and-material change buys
single-digit points. **Compute the compounding before commissioning a pass like this one** — the
per-mark direction was right and the required magnitude was off by a wide margin.

## Three findings that redirect the work

1. **Colour and visibility trade against each other.** G-136/00000: all five original domains
   failed colour at 23–32 (bar 20); new domains 5 and 6 clear it at 19.7 and 16.5 — and then
   fail visibility, where original domain 3 had passed at 1.00. Going dark fixed hue fidelity
   and cost mark contrast. G-43's author predicted exactly this: a family with a near-black and
   a near-white mark on one ground has no single ground lightness that clears both gates.
   **"Always go dark" is too blunt; the ground must be chosen per family from its own mark
   palette.**
2. **Some card fields are not reaching the renderer.** The constraints asked for desaturated
   grounds and fine texture; measured scene saturation rose 0.44 → 0.54 and ground texture
   energy rose 36.6 → 42.0. Part of the saturation rise is intended (matte pigment beats washed
   out translucent film), but the texture rise is contrary to instruction — those hints are
   being overridden downstream.
3. **Placement is confirmed dead to staging.** G-136/00000 reads 8.7/22 px in six of its eight
   domains, identical to three significant figures across six unrelated worlds.

## What actually moves the number

Not another domain pass. Two code changes, both testable against the 2,390 videos already
rendered, at zero render cost:

* **Mark presentation** — give thin answer marks an outline, halo or backing plate so contrast
  stops depending on whatever ground sits under them. This is the only lever that takes per-mark
  clearing from ~55 % toward the ~95 % the compounding demands.
* **Plan geometry** — fix whatever puts layers tens of pixels off their recovered footprint,
  which no world can compensate for.
