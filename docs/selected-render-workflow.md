# User-selected Blender rendering workflow

The user chooses a design code from the family review gallery. Render **every one of the five source examples** for that family, adapting the description to each sample's actual colors, object counts, predicates and endpoints. Preserve the chosen design's functional objects and coherent setting. Publish completed results in a separate rendered-results gallery with original and natural prompts and explicit fidelity notes for feedback.

2026-09-21: user expanded the request to every family's first-ranked design: 100 designs × 5 examples = 500 videos. Retain three earlier alternatives (G-3-06, G-8-S3, G-15-S3), an additional 15. The other explicit selections are rank1 and are deduplicated.

Authoritative request queue: `outputs/selected-renders-20260921/requests.json`.
Render outputs: `/outputs/selected-renders-20260921/videos/<design>/<sample>` in PVC `think-gen-outputs-pvc`.
All Blender work runs on Nautilus context `nautilus`, namespace `svcl-self-improve`; no A100, no GPU >48GiB; start with low CPU requests and monitor utilization. No local Blender.

A queue entry does not mean a scene is implemented or rendered. Each scene must pass source-input checks, cluster preview review, complete video decoding and semantic review. Do not substitute an old low-quality campaign output or a generic polygon scene to count an entry complete.

Main scene implementations: `scripts/selected_renders/`. Isolated immutable bundle hashes pin cluster jobs. Separate contributors own scene_a/b/c modules; only root submits jobs and updates Sites. Original benchmark and prior render outputs remain untouched.

## Parallel execution, September 21

Frozen scene implementations and native input recovery are complete for all100 families; agents record 460 audited sample hashes in readiness-a/b/c.json, and root audit covers40. Preview review is required independently of input audits.

Pipeline fix: Blender progress logs now stay on node-local storage until completion. A20-frame production render averaged80.8% GPU usage, versus long shared-storage logging stalls before. Workers request1CPU,1536Mi RAM, one permitted GPU; limits1CPU/1843Mi. All probes/full videos are1280-square Cycles96samples. Use absolute /usr/bin/ffmpeg and ffprobe to avoid the bundled Conda codec build. Frame count and complete decode are checked before complete.json.

As of the 07:46 PDT checkpoint: all 100 family prototypes passed review and all 515 requested videos have been submitted across finite Indexed Jobs (selected-full-r2 through r12; r1 was superseded after encoding repair). 474 current encoded outputs are downloaded; 446 exact video hashes have passed sampled visual review plus input/semantic checks. Remaining corrective holds are explicit in outputs/selected-renders-20260921/holds.json. Count encoded, reviewed and published outputs separately.

Current bundles are frozen in bundle.json and individual k8s/selected-renders manifests. Additional supported GPUs include GTX1080/1080Ti/Titan Pascal; runtime and affinity still reject every A100 and all >48GiB devices. patternlab.calit2.optiputer.net is excluded after container startup failures; k8s-chase-ci-03.calit2.optiputer.net after a lost-GPU device-plugin admission failure. Never infer free capacity from node allocatable counts.

QA: fetch_probes.py validates the bundle hash before retaining pilot contacts. fetch_review.py downloads/checks MP4 SHA256, decodes actual frames and stamps qa_contact_version=2; do not rely on stale JPEGs. Agent reviews-a/b/c.json are exact-hash approvals; merge only matching current downloaded artifacts. collect_gallery.py publishes only matching approvals and excludes holds. Natural-prompt and fidelity override exports replace stale render metadata without rerendering pixels.

Gallery: https://vbvr-family-design-review.kokatekuntal.chatgpt.site/renders. Site project appgprj_6aaef24491b081919669d4d68d898afc, nested repo apps/family-review, private owner audience preserved. Version3 had5 reviewed videos; version4 has265 and is building through deployment appgdep_6ab141989e6081919e44a0f61fad5fe8. Local237MB archive uploads timed out twice after60seconds; version4 uses remote build from pushed commit5d4f99fac6f04629a3c7d5a7ea3de248b7f72768. Do not claim new results live before deployment success. Original idea-gallery route preserved.

## Iteration, September 21 (evening)

Review console for the 514 rendered clips: the private artifact
https://claude.ai/artifact/KV7PGo9nSuMLVtuLHEnDhd (768² transcodes of every video, per-sample
Keep / Re-render / Drop + note, per-family re-render brief; feedback persists in the artifact db).
Owner feedback given in chat is recorded in `outputs/selected-renders-20260921/rerender-queue.json`
via `scripts/selected_renders/rerender_queue.py add <family> "<instruction>"`. Nothing is
re-rendered unless it is in that queue; the queue, not the artifact db, is authoritative for the
next pass.

## real-object pilot, September 21 (evening)

Owner verdict on the 514 clips: backgrounds carry no realistic detail (a "harbor" has nothing
that reads as a harbor) and task objects are still primitives. Reference for the target quality:
seven videos the owner sent, byte-identical to `outputs/design-previews-20260916/videos/{A1,A3,
A5,A7,A10,B2,B10}/video.mp4`. The measured difference from the 514 is threefold — perspective
camera at ~50 deg elevation vs orthographic top-down, a dressed world beyond the work surface vs
one frame-filling slab, and modelled objects vs the source polygon extruded.

Pilot: `scripts/pilot_real/render_pilot.py` (five families, each a real setting with modelled
objects and an oblique perspective camera) driven on the cluster by
`scripts/pilot_real/cluster.py` — same frozen-bundle/Indexed-Job shape as
`scripts/selected_renders/cluster.py`, outputs under `/outputs/pilot-real-20260921/<mode>/`.
Every recovered track is replayed unchanged from
`outputs/selected-renders-20260921/input/<family>/<sample>/input.json`; only the staging differs.
The render report records `camera.matrix_world`, lens, sensor width, elevation and per-object
heights, which is what a later EvalKit rectification pass needs.

Stagings: G-3 bakery back-of-house (loaves in colour-coded paper cradles, racks/oven/chalkboard),
O-15 pool hall (8-ball on a cushioned practice table), O-22 container terminal (gantry crane
moving corrugated containers), G-206 carpenter's shop (birdhouses whose front profile is the
source polygon; a laser ring marks the pentagon), G-158 plumbing bench (threaded collars with
real through-bores vs solid end caps; red marker rings).

Three defects the local probes caught, fixed before the cluster run: `render_designs.lathe()`
caps its profile, so a tube read as a solid disc (G-158 needed a real `annulus`); the O-15 cue lay
across the play area; a source-scale billiard ball is 1/31 of the table and unreadable, so the
ball alone is scaled (its recovered track is untouched). Rendering is cluster-only from now on
(owner, 2026-09-21).

## Porting all 103 designs (owner approved the pilot, 2026-09-21)

The five hand-built pilot scenes became a kit so the remaining 98 need a card, not a scene:

- `scripts/pilot_real/stage.py` — 20 **environments** (a dressed place: floor, walls, work
  surface, furniture, working props, lighting, an oblique camera preset) built from shared
  structure helpers plus one prop pack per setting.
- `scripts/pilot_real/kits.py` — 28 **object kits** mapping the source element's shape class
  to a real object of that footprint (a `disc` becomes a cake tin, a billiard ball or a pipe
  collar depending on the kit). Every open form is built from `annulus`, never a lathe tube,
  because `render_designs.lathe()` caps its profile — the bug that made G-158's hollow
  fittings read solid in the 514.
- `scripts/pilot_real/render_any.py` — the generic binder. It reads the recovered objects and
  replays position, footprint, colour and per-frame presence exactly as recorded, whichever
  of the extractors' field spellings a family uses (`visible` / `alpha` / `birth`+`death`),
  classifies each element's shape from its polygon when the extractor did not record one,
  and draws the recovered annotation (`annotation`, `red_annotations` or `markers`) as a real
  mark. It decides nothing about the task.
- `configs/pilot_real/cards.json` — one card per design: environment, kit, camera elevation,
  mark style. Drafted by `scripts/pilot_real/make_cards.py` from the title the 2026-09-21
  design review already chose, with reviewed corrections pinned in its `MANUAL` table so a
  re-run never undoes one. The five pilot designs keep `scene:` and stay on their hand-built
  scenes.

Camera elevation is per family, not global: ~38° for tabletop work, ~20° where the answer
lives in a vertical plane (birdhouse fronts, a shirt placket, a climbing wall), ~13° for
stacking seen from the side, ~52° for dense plans (grids, mazes, routes).

Cluster units are now `[design, family, sample]`; the driver runs the hand-built scene when
a card names one and the generic binder otherwise.
