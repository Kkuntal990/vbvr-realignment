# VBVR-Natural on the Google pipeline — notes per family

Branch `natural-alt-ff`, 2026-09-07 → 09-09. Owner-supervised, one step at a time. Models:
Nano Banana Pro (`gemini-3-pro-image`) for plates, Omni Flash (`gemini-omni-1.1-flash`) for
video. Outputs under `/tmp/omni_steps/<family>/`; code under `scripts/natural_alt/`
(`o17_themes.py`, `o15_theme.py`, `o39_theme.py`, shared helpers in `o17_themes.py`,
`google_client.py`).

## The method (common to every family)

1. **Latent state** from the VBVR metadata and the abstract frames: positions, sizes, colours,
   the track or path, and the per-frame timing. Ground truth, never estimated from pixels.
2. **Plates** from Nano Banana Pro, element by element (VIPE template: "replace X with Y, of
   exactly the same size, position and shape … do not add anything else"). Every candidate is
   **measured** before use: expected objects near their abstract centres, exact object count
   per hue, nothing left of annotations, structure preserved where there is structure. A
   realism pass on the accepted plate is re-gated the same way. A ground plate (mover removed)
   is validated for leftovers of the mover's own hue only.
3. **Motion made exact before any video model sees it.** Large legible movers: the abstract clip
   is the guide plus a deterministically built final plate. Small or fast movers: a
   **photographic composite** (the plate's own object along the abstract track, wall contacts
   snapped to the plate's real edges, heading applied, contact shadow baked in) is the guide.
4. **Omni edits the guide**, plates referenced as `<IMAGE_REF_n>`, prompt states input roles,
   the physics, and "keep everything else the same". Output is **measured** against the guide
   (centre error over time, extra-object count per frame, end state). Where Omni still invents
   objects, **enforcement** keeps its pixels only in a halo around the real mover, per frame,
   and only in frames where that halo holds exactly one object.

Two rules hold across families: Omni respects geometry only when the moving object is large in
the input; and Omni adds objects even when told to change nothing, so the composite must be the
authority and the generative model is confined to what it is good at.

Costs: Nano Banana ≈ $0.13 per plate, Omni ≈ $0.60 per 6 s clip. Omni refuses jobs for long
stretches ("high demand" 500s; spurious 401s; 403 `permission_denied`) then accepts several
within a minute; every runner is idempotent (plates and clips cached), so wrap it in a retry
loop.

---

## O-17 — colour mixing (two discs slide together and merge)

**Owner decisions.** The merged colour follows the **physics of the staging**, not the
abstract's teal (VBVR's formula is neither additive nor subtractive). Plate positions need only
be close; the video must follow the abstract. Only translucent media or light can mix — the
old variant list's floats, stones and mats were wrong.

**Stagings built (4).** Stage spotlights on a black floor (additive: pale orange-pink); coloured
glass filters on a light panel and tinted sunglass lenses on white tile (subtractive: deep red);
modelling-clay discs on a wooden table (pigment: mean colour).

**Recipe that measured correct (V3).** First plate in two passes (substitution → "change only
the flat discs into lit pools, keep everything else"); final plate **built** from the first
(discs cut out, moved to the abstract end centre, colour mixed by regime); guide = abstract clip
+ 1 s hold on the last frame; Omni with both plates referenced. End state (320,568) vs target
(316,567), area 1.02× one disc. Without the hold the pools ended offset (V2); with a
physics-corrected additive guide instead of the abstract clip the merged pool ballooned ×2.6
(V1) — the abstract clip is the better guide here because the discs are large (237 px).

**Gate lessons.** Nano Banana drew a **third sunglass lens** and the position-only gate passed
it → exact-count check. The geometric ground fill (rotated plate) breaks structured grounds
(tile grout) → ground plate from a Nano Banana removal pass, validated to zero leftover blobs of
the removed object's hue.

**Open (owner, 2026-09-09): the clay must mix like real clay.** Today the two discs slide,
stack briefly, and the end disc is a recolour; real clay presses in, deforms, marbles, then
blends into one lump. This is deformation, which the composite cannot supply, so the merge
phase must be generated. Proposed fix: keep the abstract-clip guide for positions, add a
**third reference** — a Nano Banana plate of the half-merged state (two lumps pressed together,
marbled seam) built from the first plate — and time the prompt: `[0–2.4 s] slide;
[2.4–4.2 s] press together, deform and marble as in <IMAGE_REF_1>; [4.2–6 s] one blended lump
as in <IMAGE_REF_2>`. Gate the result on end-state count/position as before; the marbling
itself is judged by eye.

**Also open.** Red-orange + salmon gives a muddy mix in every regime; if input colour pairs may
be chosen, cyan + yellow (subtractive → green) or red + green light (additive → yellow) make the
answer unmistakable.

---

## O-15 — ball rebounding off walls (six rebounds, stops at a wall)

**Staging.** Outdoor dek-hockey rink from above, green street-hockey ball. Realism pass added
rink markings (red centre line, blue lines, face-off circles), sponsor banners, a player gate,
benches outside — nothing on the floor the ball could hit.

**What failed.** Abstract clip + first/final plates: mean path error 415 px, start position
wrong, rebounds invented. Six keyframe plates at every wall contact with timed clauses: 364 px —
references act as style anchors only. A 60 px ball on a white field is not legible enough for
Omni to track.

**What worked.** Photographic composite as the guide (the plate's ball sprite along the abstract
track, contacts snapped to the plate's board edge) + Omni polish owning only spin/blur: mean
28–30 px, all samples within 60 px, end exact. Omni's own "contact shadow" came out **detached**
under the resting ball (ball read as airborne) → the shadow is baked into the composite and
declared final in the prompt.

**Gate lessons.** Per-hue gates are mandatory on a rink (the yellow kick-plate and the red/blue
markings are large saturated blobs); the arrow check counts only orange within 150 px of the
ball; the ball sprite is its green pixels (hue ≥ 45, eroded 2 px), not a padded circle, because
a circle carried a piece of the boards along.

**Open.** Realism of the ball itself is fine (owner: "ball is fine"). Not yet run: the paired
motion-fidelity gate (`gate_motion` / CoTracker) on the final clip.

---

## O-39 — maze path (the only OOD bench family of the five)

**Staging.** Formal hedge maze from above. The abstract's 88 yellow markers appearing one per
frame become the **mown stripe** a white robotic lawnmower leaves as it drives from its green
charging pad to the red flag — a physical cause for "markers appearing". Same cells, same
per-frame timing, mower turned to its heading.

**v1 → v2 after owner review** ("other mowers coming into frame; grass should be longer; cut
should be a line, not circles"): long uncut grass via a Nano Banana edit on the accepted plate
(re-gated); the cut is now the **continuous stripe swept by the mower's width** with the mower
moving smoothly along the path (linear fit to the reveal count); enforcement is a tight halo
**and** per-frame acceptance only when Omni's halo holds exactly one mower (82 polished / 30
fell back). Final: **0 of 112 frames with more than one white object** (v1 had 7; the raw polish
82 of 168).

**Gate lessons.** Brightness cannot separate hedge from grass here (V 82 vs 78); **texture can**
(Laplacian std 111 vs 55) — the structure gate checks all 114 wall cells are hedge and no
solution cell is blocked. Nano Banana **relocated the charging pad** while removing the mower →
the ground plate is the first plate with the mower inpainted from its own pad; the removal pass
only locates the footprint. The generic ground prompt ("remove the two round coloured objects")
would have removed the pad and the flag → per-family instruction.

**Open (owner, 2026-09-09): the mower does not look real.** Three causes, in order of weight:
(1) it is a ~40 px rigid cutout rotated in-plane — no wheels turning, no body shading change
with heading, no shadow; (2) the enforced clip alternates between Omni-rendered frames (82) and
composite frames (30), so the mower's look flickers; (3) at 15×15 cells a robot mower is tiny
at 720p. Proposed fix: (a) change the mover to something that fills the path width and is
legible from above — a **ride-on mower** or a **groundskeeper pushing a mower** — its stripe
is then the full path width, which also matches the abstract's cell-wide markers; (b) render
the mover's sprite from a Nano Banana plate that already includes its shadow, and cut sprite +
shadow together; (c) stop mixing renders: either the composite everywhere, or Omni for the
mover in **every** frame with the per-frame check downgraded to a reject-and-retry of the whole
clip. Also cosmetic: the inpainted charging pad reads as a flat teal square.

---

## O-18 — refraction (beam enters a medium and bends) — not started on this recipe

Earlier sprite composite (A2) drew a fat blurred pink bar. On this recipe the beam is an
**appearing thin object**, like the mown trail: composite the refracted segment growing along
the analytic ray on the abstract's schedule from a Nano Banana plate of the lit beam, and let
Omni own only glow/scatter. Physical caveat carried from the memory: a laser beam is invisible
in clear air unless the air is fogged — the staging must justify the visible beam (fog tank,
milky water, smoke).

## G-12 — collection / navigation (robot collects parcels, ends at the dock) — not started

Hardest of the five: a mover **plus disappearing objects**. Composite route: the robot sprite
along the track with heading; each parcel removed from the ground at its collection frame
(needs a ground plate per parcel state or an inpaint of each parcel). Omni's re-instating of a
collected parcel (measured 09-06) is exactly the failure enforcement handles: composite wins
wherever an object ever existed. Not a bench family — build only if the set needs domain
variety.

---

## Standing rules learned the hard way

- Measure every plate before spending on video; the two defects that reached video (extra lens,
  relocated pad) were the ones no gate covered yet.
- Never let the generative model own positions of small objects; never let it own the shadow.
- Per-hue counts, not all-colour counts; texture, not brightness, for structure.
- Physical cause for every appearing object; physics for every mixed colour.
- Log the per-frame object count of the final clip, not a sampled one — 7 bad frames hid in a
  sample of 28.
