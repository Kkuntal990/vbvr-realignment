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

## Round 3 — continuing the stalled review session, 2026-09-23
61 of 77 families shipped; 16 outstanding (80 samples). Gallery: artifact FBANWeBWci3bDi8TEoL98f.

| family | owner's feedback | status |
|---|---|---|
| O-12 | earlier render was good — replace the lids with proper objects (pepper grinder / containers) and follow the abstract motion trajectory properly | in progress |
| O-13 | new render preview is good but lacks 3D and photorealistic detail | queued |
| O-14 | earlier render was good but lacks detail for destination/directions; shapes must match the abstract while being realistic objects | queued |
| O-18 | both the new and earlier render are bad. Use a sensible refraction setting — a torch / light beam entering a fish tank and refracting — and show the angle as the VBVR video does | queued |
| O-46 | earlier render was good but destination markings are missing and the shapes differ from the abstract. Use cookies in matching shapes and colours | in progress |
| O-52 | traffic signals in a realistic road setting; the countdown timer shown below the signal on a small screen | in progress |
| O-56 | earlier render good but small details missing/inaccurate; replace pan lids with real kitchen containers and follow what the abstract video does | queued |
| O-58 | earlier render good but objects must match the abstract shapes closely, and the camera needs to be closer | queued |
| O-59 | same as O-58: objects matched closely to the abstract shapes, camera closer | queued |
| O-60 | same as O-58: objects matched closely to the abstract shapes, camera closer | queued |
| O-61 | new rendering frames look good — follow the abstract video motion and changes closely and replicate them in the natural setting | queued |
| O-62 | follow the changed instruction (vertical ball drop, clear drop height, no horizontal drift) | queued |

## Round 3 complete — 2026-09-23: xvreason/vbvr-natural-2500 at 100/100 families, 500 videos

The 16 families the stalled session left queued, all shipped:

| family | final staging |
|---|---|
| O-12 | spice grinders; the dropped x-motion restored |
| O-13 | cutting dies 0.97 tall with knurling, bench props, key + rim light |
| O-14 | real cut linen + pattern weights under the projection, bold arrows, taped DESTINATION |
| O-18 | worked optics sheet on a desk: inked rays, per-sample theta label (55/76/41/20/44, read off the source frames, shown frames 0-12), pen drawing the refracted ray from `red_annotations` |
| O-46 | flat iced biscuits; destinations as routed trays with labels |
| O-52 | countdown head 1.45x, digit 0.86, brighter |
| O-56 | glazed stoneware canisters with turned wooden lids |
| O-58/59/60 | bevel 10mm -> 3.5mm, biscuits 1.55x vs native spacing, camera 44 deg |
| O-61 | shipped as the owner approved it |
| O-62 | ball falling past a graduated post, on the vertical plane |
| O-64/65 | iced biscuits cut to the recorded animal-face silhouettes, labelled destinations |
| O-75 | three glass tubes replaying `fluid_columns` |
| O-85 | rigid plates turning by the recorded 77 deg |

### Lessons worth keeping
- Vertical-plane tasks (a fall, fluid columns) need canvas-y -> world-z, a lift onto the floor,
  and a head-on camera; `aim()` frames the ground plane and targets z~0.
- The fish tank never converged; the water body rendered at the floor however it was built.
  The worksheet staging replaced it and is closer to what the abstract actually is.
- Blender's default text font fills the theta glyph wrongly; load NotoSansMath from Blender's
  own datafiles/fonts so the cluster has it too.
- `stage()` must glob review_*.py — a hand-kept list of 12 dropped the builders for 5 families.
- make_cards.py MANUAL mixes dict(...) and {...} entries; never find a block's end by counting
  only parentheses (it broke the file once; repaired by hand, parse-validated before writing).
- An A10 node threw CUDA "illegal address" on one O-18 sample; a single-unit retry fixed it.

### Gallery swap + metadata defect found, 2026-09-23
- Main gallery (WXU6Chzkb2dMnJcJ5CBGgt v44): the 80 round-3 clips re-encoded from the shipped
  video.mp4 (sha-checked against metadata.csv) into their existing c/<slot>.mp4 paths; cards
  retitled and tagged "round 3 shipped". Outstanding page (FBANWeBWci3bDi8TEoL98f v3) now shows
  abstract / replaced / shipped for sample 00000 of each of the 16 families.
- DEFECT in the round-3 uploads (upload_revised.py): `prompt` is empty for 50 rows (O-46, O-56,
  O-58, O-59, O-60, O-61, O-62, O-64, O-65, O-85) and describes the pre-round-3 staging for
  O-12/O-13/O-14/O-18; `cohort` is blank for all 80 rows. Cause: the uploader reads
  `natural_prompt` from the frozen input.json instead of the render, and never writes `cohort`.
  Not yet fixed on the Hub.

## Round 4 — owner feedback, 2026-09-24 (gallery = Hub; nothing uploaded yet)
Gallery WXU6Chzkb2dMnJcJ5CBGgt now mirrors xvreason/vbvr-natural-2500 (315 clips swapped to the
Hub's other-author versions, 180 already matched); round-4 revisions are tagged and say the Hub
still holds the previous version. Hub index fixed in c5703bf57ad0 (README/manifest said 420/84;
the repo held 500/100 — the round-3 uploader never updated them, nor cohort or meta/*.jsonl).

| family | feedback | fix | status |
|---|---|---|---|
| G-136 | 3D rings intersect physically | flat marking-tape loops (`tape_loop`), second loop over the first | in gallery |
| G-140 | hanging canvas painting | `wall_canvas`: studio wall, picture light, brush paints outline along the source trace | in gallery |
| G-15-S1 | starts inside a wall; unidentifiable end object | grid capped inside the room (`max_span` 17; it was 42 units); start/goal as floor tape | in gallery |
| G-15-S3 | good; mark the destination | `waypoint_style="tape"` only (not on the Hub: one staging per family) | in gallery |
| G-16 | robot drives into target objects | tape marks for start/stops/goal, `max_span` 17 | in gallery |
| G-160 | numbers hidden | front displays facing camera, crowded scales shrink, ring grows only to clear the scale | in gallery |
| G-168 | highlight turns square | `expanding_ring` from per-frame centre/size; objects from `initial_objects` | rendered, HELD: Hub commit 772219bb54 is the co-author's upload |
| G-169 | ropes unclear, highlight inconsistent | `rope_lines`: 3-strand twisted ropes, second over first; paint ring per frame | in gallery |
| G-174 | toy cars | NOT DONE — the Hub's G-174 is another author's; owner rule: don't replace their clips | dropped |

### Lessons
- `cluster.py submit` never re-staged: two families silently re-rendered with the previous
  round's code and were swapped into the gallery. submit now always stages first.
- The tracker can record the red annotation as an object (G-168, G-169): it became a pink slab
  or a grey sign and even drove the camera calibration. Static families take `initial_objects`.
- Coplanar lawn slab + mow stripes rendered black once the camera came close; stripes now 2 mm proud.
- Static scenes (G-136) run at 1–6% GPU: two unique frames, minutes of CPU scene build on a
  1-CPU pod. Below the Nautilus 40% guideline — batch them into one pod or render on CPU.

### Ownership check (owner rule: never revise a family the co-author committed)
All Hub commits read "Zane-QIU" (shared org token), so authorship is read from each file's last
commit: 236b4540c9 "Add 50 revised clips from the owner review" is this session's upload (G-136,
G-140, G-15, G-16, G-160, G-169 — safe). G-168's last commit is 772219bb54 "Upload current
selected natural videos (380/500)", the co-author's uploader, even though the clip is a pilot-real
render: held. G-174 (dd51d0d1cb, owner-review source) is the co-author's in commit and content.

### Round 4 uploaded — 2026-09-24 (scripts/pilot_real/replace_revised.py, ownership-checked)
G-136 2ddec83050d5 · G-140 4e5c3d055802 · G-15 3376c426517c · G-160 0366e452ddd4 · G-169 f5f5601adf46 ·
G-16 6785bc1f1fa3; metadata 1fd9c4c248af then 6e146c0dfbd0. 500 rows / 100 families kept; all
30 Hub hashes equal the local renders. Prompts rewritten for the new scenes; G-160's no longer
lists the readings (text-solvable). G-16 was re-rendered first: its station numerals were the
solution's visiting order (`input_audit.cell_path`), absent from the source — an answer leak,
now off (`stop_numbers=False`). G-168 rendered but held (co-author's commit); G-174 not touched.
- G-168 uploaded 2026-09-24 with the owner's explicit approval (co-author commit 772219bb54 replaced):
  6500ab7607b2 + metadata 64344f25bc7d. The circle is a ring from its first frame (verified on
  full-res crops, all 5 samples); the square-then-circle the owner saw was the replaced Hub version.
  replace_revised.py gained --owner-approved=<families>; the ownership check stays on otherwise.
- G-168 REVERTED 2026-09-24 at the owner's request (fed0b00980e9): videos, meta/G-168.jsonl and the
  five rows restored byte-for-byte from 6e146c0dfbd0 — the co-author's upload. Verified: rows,
  LFS hashes and meta identical; no other family differs. Gallery cards back to that version.
  The round-4 render stays local only (outputs/pilot-real-20260921/videos/G-168-S1). Note the
  co-author's G-168 paths are videos/G-168/<s>/selected/, not revised/ — always use the row's `video`.
  Standing rule: a family the co-author uploaded stays theirs, even with the owner's per-family OK.
- Round-3 prompts fixed 2026-09-24 (7de47ca29a5f, scripts/pilot_real/fix_round3_prompts.py): scene
  sentence + source task verbatim for the 80 rows of the 16 round-3 families; ownership checked
  from each video's last commit title. Only those rows' `prompt` changed; zero empty prompts remain.
- The session scratchpad was purged mid-round (lost the local gallery mirror and swap scripts).
  The gallery page's working copy now lives at outputs/pilot-real-20260921/gallery/index.html,
  rebuilt from the live artifact; every card's prompt synced to Hub 7de47ca29a5f (110 updated).
- 2026-09-25: prompts/v1 won (owner decision in the prompts session; tag natural-prompts-v2 @ 8fe736e).
  This track no longer writes prompts: fix_round3_prompts.py is disabled and the uploaders go
  through prompt_guard.py (patched by the prompts session). Gallery synced to Hub 18b9cc7 with
  scripts/pilot_real/gallery_sync.py: 82 clips re-encoded from the Hub (other sessions re-rendered
  18 families since fed0b00, e.g. G-160 00000/00001, O-2, G-193, O-10, O-12), all prompts = HEAD;
  0 cards differ from HEAD.
