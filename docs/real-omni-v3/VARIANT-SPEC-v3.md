# Variant spec v3 — the VIPE-grade, three-stagings-per-family contract

This supersedes the field list in [`docs/natural-domain-variants-contract.md`](../natural-domain-variants-contract.md)
for the v3 campaign. **Everything in that document about gates, element kinds, hue binding and
`match` values still holds unchanged** — read it first; this document only adds the detail fields
and the three-variant structure on top of it.

Written 2026-09-17 against the code at `scripts/natural_alt/{bench500,generic_theme,google_client}.py`.

## Why v3 exists

The owner's verdict on the previous Omni videos: *"there were not enough variations in background or
objects and details."* Two separate defects, and v3 fixes both separately:

| Defect | v1/v2 | v3 |
|---|---|---|
| **Too little detail per video** | The prompt carried one sentence of scene, one phrase of ground and one phrase per object — about 60 words. Objects were "a purple cardboard parcel". | A VIPE-order prompt carrying object subtype and proportions, construction features, material response, location-specific use marks, context props, lighting and photographic style. |
| **Too little variation across videos** | One staging per family. All five samples of a family shared one background and one object set. | **Three genuinely different stagings per family**, so a family's five samples are re-staged three ways and no two families share a domain. 100 × 3 = 300 pairwise-distinct domains. |

Omni's API has **no seed parameter** (`google_client.UNSUPPORTED_VIDEO_KNOBS`). "Three seeds"
therefore means three *stagings*, not three samples of one staging — which is the stronger reading
anyway, because it is the one that adds variation.

## Registry shape

`outputs/analysis/natural_variants_v3.json`:

```json
{
  "G-8": {
    "family": "G-8",
    "variants": [ {"variant": "A", ...}, {"variant": "B", ...}, {"variant": "C", ...} ]
  }
}
```

`bench500.load_specs` also reads the v1 `{"chosen": {...}}` shape (as variant A), so an old registry
keeps working. **Variant keys must be unique within a family** — they name the output directory.

Per-family ideation files, which `bench500_validate.py --ideation <dir>` dry-binds before any spend,
are `<dir>/<FAMILY>.json` = `{"family": "G-8", "variants": [...]}`.

Output layout is now per variant:

```
<out>/<family>/<sample>/            prompt.txt, abstract_sheet.jpg, the upscaled abstract (shared)
<out>/<family>/<sample>/<key>/      plates, prompt_first.txt, prompt_video.txt, spec.json,
                                    draw_0/omni.mp4 + .score.json + sheet.jpg, selection.json
```

The unit of work is the **(item, variant) pair** — 500 × 3 = 1500 — and shards are taken over that
list, so a shard's load is even and each of the five API keys carries the same share.

## Fields

Everything from the v1 contract, plus:

| field | type | reaches | what it is |
|---|---|---|---|
| `variant` | `"A"`/`"B"`/`"C"` | record | which of the family's three stagings |
| `setting` | str | first-plate prompt | the room or outdoor surround **beyond** the working surface, appended to `scene` |
| `lighting` | str | first-plate prompt | a full sentence: named source, direction, quality, and what it reveals about the materials |
| `props` | list[str] | first-plate prompt | 3–6 context objects, **each with where it sits**, e.g. `"a folded apron at the far left edge"` |
| `style` | str | first-plate prompt | one sentence on the photographic character |
| `motion_detail` | str | video prompt | at most ONE extra sentence on *how* the motion happens |
| `elements[].detail` | str | first-plate prompt | that object's construction features, material response and use marks |

`elements[].real` stays a **short identity phrase** — it is also the noun the ground-removal prompt
uses (`generic_theme.short_name` cuts it at the first comma). Put the character in `detail`, not in
`real`.

### How they compose

`generic_theme.prompt_first(sp, level)` builds, in this order (the design brief's order: subtype and
proportions → construction → material → use marks → reason for the arrangement → surface and props →
lighting → task visibility):

1. camera and "without changing the camera perspective or moving anything"
2. `scene`, then `setting`
3. `ground_abstract` → `ground`
4. per element: `Replace <abstract> with <real>, of exactly the same size, position and shape.` then `detail`
5. props, as *"Add only these background details, all of them well clear of the objects above, touching none of them and overlapping none of them: …"*
6. `lighting`
7. `style`
8. **the preserve clause, LAST** — same position, size, shape, colour, count; add nothing else

`DETAIL_LEVEL = "rich"` is the default; `"thin"` reproduces the pre-2026-09-17 prompt exactly, and is
kept as the A/B arm so the *cost* of detail (does a longer prompt make Nano Banana move things?) is
measured rather than assumed. A spec with no v3 fields produces a byte-identical prompt at both
levels.

The **video** prompt stays short on purpose. The plates already carry appearance — they are supplied
as `<FIRST_FRAME>` and `<LAST_FRAME>` — and the abstract clip carries the motion. `motion_detail` adds
the one thing neither plate can show: how the thing moves (a wheel turning, a tile tipping onto its
neighbour).

## Rules the detail fields must obey

These come from the gates, not from taste. The first four are the ones that will actually bite.

1. **Props are NOT free — the prop budget has six conditions.** An earlier draft of this document
   claimed static props cost nothing because `gate_objects` measures extras as change against the
   clip's own frame 0, outside the motion tube. That claim is **refuted**: the shipped configuration
   runs `score_clip` in `trajectory` mode, where that extra-blob count is never read at all
   (`score_clip.py:107-124`), so props survive it *vacuously* — and eleven other mechanisms do reject
   on props. They are enumerated as P1–P11 in
   [`research/gates-rulebook.md`](research/gates-rulebook.md) §9.2, with line citations: colour
   collision at the end, track theft, seed poisoning, lingering, sprite contamination,
   ground-removal failure, occlusion, `dark_walls` erasure, mark spill, plate-gate confusion, and
   motion. A prop is safe **only if all six of these hold**:

   1. motionless for the whole clip and present from frame 0 — no steam, no running water, no
      swinging lamp, no travelling reflection;
   2. **dark.** See the measured correction below — "make it neutral" is wrong, and was the
      cause of the only video rejection in the smoke;
   3. outside the motion tube: > 40 px at 1024 from any pixel the abstract clip ever changes,
      **≥ 90 px from every mover's start**, **≥ 80 px from every tracked end position**, and off
      every vanisher's last footprint;
   4. not of the `mark` hue, if the spec has a mark;
   5. neutral or dark under `layout: "dark_walls"`, or declared as a bound `static`;
   6. touching and overlapping nothing tracked (the exclusion zone is the object's abstract mask
      dilated 17×17, because that is what seeds the colour clustering).

2. **Prefer detail ON an object to detail BESIDE it.** Subtype, proportions, construction features,
   material response and use marks all live inside the element's own clause and cost nothing at any
   gate, provided hue, size and position are preserved. That is where the character belongs; props
   are the smaller, riskier half of the budget. Cap them at 3–5.
3. **Props sit outside the task envelope.** Never on the motion path, never bridging a stopping gap,
   never over a cell the task uses, never occluding an object the gates must find.
4. **Detail may not change geometry.** `gate_first` requires every tracked object to have a blob of its
   own hue within 60 px (at 1024) of its abstract centroid, and no blob larger than 6× its abstract
   area. So: no rims, no haloes, no bases, no shadows *described as part of the object*, nothing that
   makes the silhouette bigger or moves its centroid. "A rolled rim, slightly dented on one side" is
   fine. "Sitting in a shallow wooden cradle" is not.
5. **Use marks are location-specific.** Wear at the handle, compression at the contact face, flour at
   the board's edge, dust in the grille. Never blanket scratches, uniform grime or "well-used".
6. **The hue is not negotiable.** Every tracked element keeps its abstract hue. Choose object subtypes
   that *plausibly exist* in that saturated colour; a detail clause that implies a different colour
   ("aged to a deep brown") fails the plate gate.
7. **Lighting must not recolour a tracked object.** A warm tungsten wash that pulls a green object
   toward yellow breaks the 50-Lab colour bar in `score_clip`. Say where the light comes from and what
   it reveals; do not tint the scene.
8. **Still no text, digits, hands, people or faces** — and now also: no prop that is a label, a sign, a
   screen, a printed chart or a ruler.

## Measured failure modes — from the first live v3 plates, 2026-09-17

Two runs on G-8/00000 against the real API, before any of this shipped. Both defects are
geometric rather than aesthetic, and both are now handled in the template — but a spec can
still walk into them, so check yours.

| # | What happened | Why it kills the item | What you must do |
|---|---|---|---|
| 1 | **Filled shapes came back hollow.** Every abstract shape became a frame or ring of the right colour around a background-coloured middle. | `gate_first` looks for a blob of the object's own hue at least **a quarter of its abstract area**. A rim is nowhere near that: the green rectangle returned `inf` on 3 of 3 candidates. | The template now forbids it globally (`LOCK_CLAUSE`). Do not undo it in your detail clause. |
| 2 | **An open container is the same trap, worded differently.** "A seed tray holding compost level with the cell tops" renders as a coloured rim around a compost-coloured interior — I wrote that clause myself and it cost three more candidates. | Same blob rule. The interior *is* the ground. | Choose an object that is **solid and opaque in plan view** — a bar, a tile, a block, a disc, a cut shape. If you must use a vessel, say its inside is the same colour and opaque from above. The linter warns on every container noun. |
| 3 | **"Filling the whole frame" was not enough.** The model built a raised seed bed with a timber surround and a concrete floor visible around it. | The abstract background is plain white **edge to edge**; a border is an added object and shrinks every tracked blob. | Handled by `EDGE_CLAUSE`. Write `ground` as the material, not as a piece of furniture that could have an edge. |
| 4 | **One generic element swallowed a marker.** `match: "still"` bound three shapes of 10–18k px *and* an 816 px red star sitting on one of them — a 27× area spread — and the plate came back with no star, 239 px out. | One phrase cannot be true of both. A marker is not an instance of the generic noun. | Set `min_area` on the generic element to exclude the small ones, and give the marker **its own element**. `bench500_validate.py` reports the spread per element. |
| 5 | **A stack of kraft paper was counted as a second pale-green soap bar**, and it is the only thing that rejected an otherwise perfect clip — tracking 0.4–2.0 px, 100% presence, zero drift, the right final state. | `end_colour_counts` masks the last frame at `COLOUR_TOL_LAB = 32` per pixel and counts any blob ≥ half the object's own area. The paper measured **28.3** from the bar's seed at 60,353 px. | Make props **dark**. See below — this inverts the rule I had written. |

### 5 in full, because it inverts the obvious rule

Measured Lab (OpenCV uint8) in the smoke's final frame, distance to the pale-green bar's seed:

| element | L\* a\* b\* | distance | counted? |
|---|---|---|---|
| the pale-green bar (tracked) | 85.5, −16, +17 | — | — |
| **kraft paper stack** | 77.3, **+3**, **+17** | **28.3** | **yes — 60,353 px** |
| hemp twine ball | 47.8, +1, +12 | 97.6 | no (under the area floor) |
| galvanised sieve | 47.5, −2, +1 | 99.3 | no |
| compost ground | 11.8, 0, +2 | 189.3 | no |

The bar and the paper share `b*` exactly and differ by 8 in `L*`; the entire separation is 19
units of `a*`. **Making the prop more neutral makes it worse** — a perfectly neutral grey at the
bar's own lightness measures **23.3**, further inside the tolerance than the kraft paper was.

The abstract palette is pastel, so most tracked objects are pale, and **lightness is the
protective axis, not hue purity**. For a neutral prop, minimum distance over all five tracked
objects in that scene by prop lightness: L\* 90 → 26, L\* 71 → 32, L\* 55 → 44, **L\* 31 → 71**.

> **The rule.** Every prop's median Lab must sit **≥ 64 units** from *every* tracked object's
> seed — not just the one it resembles. Under 32 is an automatic reject; 32–64 is a review band.
> For pale tracked objects that means the prop must be **dark**. Kraft, unbleached paper, raw
> wood, hessian, calico, pale stone, bright galvanised metal are disqualified by construction,
> however "muted" they look. A light prop survives only if it is strongly *chromatic*, and then
> it must be checked against all five tracked objects, not one.
>
> **Second, independent lever: size.** The counting floor is half the tracked object's own area,
> so a prop whose contiguous same-colour footprint stays under ~0.4× the *smallest* tracked
> object's area can never be counted whatever its colour. That is what saved the twine ball.

Two corrections to earlier drafts of this document, both from that measurement: the operative
threshold is **`COLOUR_TOL_LAB = 32`**, the per-pixel tolerance in `colour_mask` — not
`SAME_COLOUR_LAB = 15`, which only groups seeds and never fired. And the defect was already
present in **`plate_first.png`**; the plate gates simply do not run `end_colour_counts`, so the
video was blamed for a staging fault.

## What makes three stagings actually different

From the design brief, and enforced in review: **four props on the same tabletop are not four
backgrounds.** Two stagings of one family differ only if they differ in **all four** of:

- active object class (not a repaint: a domino and a differently-coloured domino are one class)
- working surface
- room or outdoor surround
- the human activity that explains why the arrangement exists

A practical check: could someone name the three activities from three unlabelled first frames?

Across families, `domain_tag` must be globally unique — no two of the 300 stagings share one, and none
reuses a domain from the used ledger (`outputs/analysis/natural_variants_used.json`) or from the prior
campaign's overused list.

## Cost

At the list prices recorded in `docs/natural-omni-family-notes.md` — Nano Banana Pro ≈ $0.13 per plate
call, Omni Flash ≈ $0.65 per 720p clip — one (item, variant) unit costs about `candidates × 0.13`
(+ ground plate, + any sprite) `+ draws × 0.65`. At 5 candidates and 1 draw that is ≈ $1.43, so the
1500-unit campaign is ≈ **$2.1k**; at 4 candidates ≈ $1.9k. `bench500_status.py` tallies the actual
file counts.
