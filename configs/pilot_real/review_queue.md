# Owner review queue — 2026-09-22

Feedback given family by family on the 103-design gallery
(https://claude.ai/artifact/WXU6Chzkb2dMnJcJ5CBGgt). Each entry records the owner's
words, what the cause turned out to be, and the change made.

| family | owner's feedback | cause | status |
|---|---|---|---|
| G-13 | camera too far, mover hard to follow; marked squares + destination missing | **cells silently dropped** (`bind_extras` needed `bbox`/`grid_bounds`, G-13 has neither) + mover drawn at 1.0% of frame width | lattice + stations built; staging still reads abstract — **needs another pass** |
| G-15 | no markers; moving object too small | same cause as G-13 | same fix applied; unreviewed |
| G-16 | object small and unclear; no markers (tape / rings / loops are fine) | same cause as G-13 | same fix applied; marker rings added; unreviewed |
| G-136 | very unclear; wants two real overlapping loops on a table with scattered LEGO/toys, mark the items inside the overlap | **187 scattered `points` never rendered** — nothing consumed them; regions were extruded as filled slabs that buried the answer | loops + scatter built (187 items, 2 hoops); unreviewed |
| G-147 | weird circles; wants kitchen containers (salt/pepper, sprinklers) | shapes staged as abstract lids | new `cruets` kit: shape class maps 1:1 to container type, so "which differs" survives |
| G-167 | completely wrong — polygon not visible, marker not appearing | the quad is staged from the `blocks` kit, so its four *differing* edge lengths become a featureless slab; the answer mark (annotation, 25 frames) has nothing to sit on | **not started** |
| G-160 | no natural scenario at all; replace with weights on a weighing scale, not squares with numbers | family carries only `numbers` (4 numerals, no objects); nothing stages them as a scene | **not started** |
| G-18 | entire scene unclear, too zoomed out; start and destination need clear marks | 13-degree camera; endpoints were dropped; fallback mover only 10 source pixels | close elevated shot, labeled open floor bays and detailed plate trolley implemented; render QA pending |
| G-189 | too zoomed out; random circles/marks should be real objects such as LEGO | fabric scraps replaced points; parallel guides omitted; annotation growth discarded | close-up LEGO assembly bench, parallel aluminum guides and per-frame line growth implemented; render QA pending |

## Standing instruction
No abstract shapes anywhere — triangles, circles and squares are always replaced by a
real object that fits the setting.

## The root cause worth remembering
Seven families record `cells` as bare row/col indices with no `grid_bounds` and no
per-cell `bbox`, so every cell was dropped and their markers never reached the render:
G-13, G-15, G-16, G-18 (start/stops/destination) and G-45, G-47, O-39 (maze walls).
`lattice()` in `render_any.py` now recovers the geometry and refuses to draw when it
cannot confirm it against the agent's own start position. The stop numerals are not in
the state but `input_audit.cell_path` gives the visit order, which is what lets a
natural staging label stations 1..n without inventing an answer.
Mazes (G-45/G-47/O-39) still need wall staging — not attempted yet.

## Round 1 re-render — job `pilot-real-fix-r4` + `r5`, 2026-09-23

50 samples across 10 designs, 10 workers, 13 min. Published to the gallery as
versions 36–39; only these designs' slots were replaced, so every other verdict stands.

| design | evidence from its own render report |
|---|---|
| G-13-S1 | 65 lattice parts (was 0); mover 2.604u vs 0.41u |
| G-15-S1 | 59 parts, lattice recovered |
| G-15-S3 | 59 parts, mover 0.713u — same 6.2% of frame width as S1, on an 11.5u bench |
| G-16-S1 | 65 parts, lattice recovered |
| G-136-S1 | 187 scattered items + 2 hoops (was 0) |
| G-147-S1 | cruets kit, 1.556u containers |
| G-160-S1 | 56 parts — four platform scales, replacing four LCD panels |
| G-167-S1 | 5 parts — polygon + 4 banded edges |
| G-169-S1 | 2 rope tubes (was 0 — the lines were never built) |
| G-174-S1 | 1 ring left, down from 6: the 5 duplicates that caused the merging |

### Lesson for the next round
Cluster units are `[design, family, sample]`, not `[family, sample]`. Submitting the
two-element form crashes every worker on the unpack and the job clears itself out,
which looks exactly like an external deletion. Three jobs were lost to this.
A family that backs two designs (G-15 -> G-15-S1 and G-15-S3) needs the card change
applied to BOTH, or one design silently keeps the old staging.
ETA for a 50-sample batch is ~13 min, not 9: pod setup runs ~6 min, not 3.

## Round 2 — canvas painting, job `pilot-real-canvas-r1`, 2026-09-23

Owner said "G40"; no such family exists in the 103. The two abstract-shape families are
G-140 (outline the topmost overlapping shape) and G-240 (add borders to the unbordered
shapes) — owner confirmed BOTH. Published as gallery version 40.

| design | built |
|---|---|
| G-140-S1 | art_studio, 4 painted forms + 3 canvas parts; list order IS painter's order (its last object is the one `top_rgb` names topmost), so occlusion is reproduced not reinvented |
| G-240-S1 | art_studio, 136 parts — the borders paint on segment by segment following the recorded `border_alpha` ramp |

### Fourth silent drop found
`border_alpha` (G-240) animates the answer over 105 frames and nothing consumed it.
That makes four payloads the binder ignored: `cells`, `points`, `segments`,
`border_alpha`.

### Cross-session hazard
69 of 103 designs carry `review_scene` and route through `review_closeups`, bypassing
the generic binder entirely — work from the peer session. A card-level `layout` change
does NOTHING for those designs. G-240 was one; its `review_scene` was cleared so the
canvas layout could run, which changes what the OTHER session renders for G-240 too.
`make_cards.py` still has duplicate MANUAL keys for G-3-S1 and O-22-S1 (not ours);
the later definition silently wins.
