# The variant-spec rulebook (code-derived)

**Authoritative as of commit `9980427`, read from the code on 2026-09-17.** Every number and
every behaviour below was read out of the runner, not out of a design doc. Where
`docs/natural-domain-variants-contract.md` disagrees with this file, **this file wins** —
the divergences are called out in §12.

Audience: a family-planning agent writing ONE variant spec for ONE VBVR-Bench family, to be
run on all five of that family's samples × 3 seeds through
`scripts/natural_alt/bench500.py`.

Files cited: `scripts/natural_alt/` unless stated otherwise.

---

## 1. What actually happens to your spec (the pipeline)

`bench500.main` loads the registry, `bench500.bind` resolves your elements to *this sample's*
abstract tracks, and `generic_theme.run_staging` executes six steps
(`generic_theme.py:1524-1674`):

| # | Step | Code | Your spec's role |
|---|---|---|---|
| 1 | **Bind** elements to abstract tracks by hue / motion class | `bench500.py:227-379` | `hue`, `hue_tol`, `match`, `min_area`, `kind` |
| 2 | **First plate** — Nano Banana Pro edits the abstract first frame; `m=5` candidates; hard hue/position gate; listwise VIPE judge among passers | `generic_theme.py:1300-1349`, gate `1247-1297`, judge `judge.py:89-117` | `prompt_first` = `camera`+`scene`+`ground_abstract`+`ground`+every `abstract`/`real`+`bans` |
| 3 | **Ground plate** — Nano Banana removes the movers, validated; OpenCV inpaint fallback | `generic_theme.py:1396-1451` | `prompt_ground` = `short_name(real)` of every mover/exiter/vanisher |
| 4 | **Final plate** — built **deterministically**: each mover's sprite cut from the first plate and pasted at the abstract displacement; trail sprites stamped; beams and marks drawn | `generic_theme.py:1454-1478, 1150-1179, 808-820, 855-862` | `sprite`, `hue` (mark), `kind` |
| 5 | **Omni Flash** — the abstract clip + 1 s hold as motion guide, `<FIRST_FRAME>`/`<LAST_FRAME>` = the plates, `task="edit"`, `n` draws | `generic_theme.py:1609-1635` | `prompt_video` = `scene` + `motion` **only** |
| 6 | **Gates** — `score_clip.score(..., mode="trajectory")` per draw; then `beam_check` / `mark_check` if the spec has those kinds; then the realism judge orders the passers | `generic_theme.py:1636-1673`, `score_clip.py:61-218` | — |

### RULE 1.1 — Only three strings ever reach an image model, and only two reach the video model.

* Nano Banana Pro sees: `camera`, `scene`, `ground_abstract`, `ground`, every element's
  `abstract` and `real`, and `bans` (`generic_theme.py:1185-1206`).
* Omni Flash sees: `scene` and `motion` — **nothing else**
  (`generic_theme.py:1234-1241`). It never sees `bans`, never sees any element's `real`,
  never sees `camera`.
* The realism judge sees `scene` (`judge.py:135-160`).

**Consequence for VIPE-grade detail:** all per-object construction detail must live in
`elements[].real`; all setting/background/context-prop detail must live in `scene` and
`ground`. Detail placed anywhere else (`domain_tag`, `answer_preserved_by`, `risks`) is
dead text that no model will ever read.

### RULE 1.2 — `scene` is the only description Omni gets, so it must stand alone.

`prompt_video` renders as: `Edit this video so it looks like the photographs: <FIRST_FRAME>
is the scene, {scene}, at the first frame and <LAST_FRAME> is the same scene at the last
frame. {motion} Keep everything else the same.` Write `scene` so it reads grammatically
inside that sentence (a noun phrase, no leading capital needed, no trailing full stop).

---

## 2. Every spec field: type, requiredness, consumer

Registry shape (`bench500.py:596-597`): `{"<FAMILY>": {"chosen": {<spec>}, ...}, ...}`.
Ideation shape (`bench500_validate.py:89-92`): `{"family": "...", "variants": [<spec>, ...]}`.
`family` is injected by the loader; `key` is read off `chosen`.

### 2.1 Top-level fields

| field | type | required | read at | what the code does with it |
|---|---|---|---|---|
| `key` | str, snake_case, unique across the registry | **YES** (`KeyError`) | `bench500.py:597, 366` | `Staging.key`; recorded as `item.json["variant"]`; used in log lines and (single-family runs only) as the output directory name. Not in any prompt. |
| `scene` | str, one sentence | **YES** (`KeyError`) | `bench500.py:367` | **In `prompt_first` (2nd sentence), in `prompt_video`, and in the realism judge.** The highest-leverage string in the spec. |
| `camera` | str | **YES** (`KeyError`) | `bench500.py:368` | Slotted into `prompt_first`: `"a realistic photograph taken {camera}, without changing the camera perspective"` (`generic_theme.py:1188`). Free text; nothing validates it. |
| `ground_abstract` | str | **YES** (`KeyError`) | `bench500.py:369` | `prompt_first`: `"Replace {ground_abstract} with {ground}."` Must name what the abstract frame actually shows (usually "the plain white background"). |
| `ground` | str | **YES** (`KeyError`) | `bench500.py:370` | Same sentence. The only place the background material/setting is specified to the editor. |
| `elements` | list of objects | **YES** (`KeyError`) | `bench500.py:254` | See §2.2. |
| `motion` | str, one positive sentence | **YES** (`KeyError`) | `bench500.py:372` | The whole of the video instruction after the scene clause. |
| `bans` | str | optional, default `"hands, people, labels or text"` | `bench500.py:373` | `prompt_first` closing sentence: `"No other objects, {bans}. Keep every object at exactly the same position, size and count as in the source. Do not add anything else."` (`generic_theme.py:1202-1205`). **Not sent to Omni.** |
| `aspect_image` | str or null | optional | `bench500.py:374` | Nano Banana `aspect_ratio`. **Leave null** → derived from the sample's own frame shape (`sample_aspects`, `bench500.py:215-224`: portrait→`3:4`, landscape→`3:2`, square→`1:1`). |
| `aspect_video` | str or null | optional | `bench500.py:375` | Omni aspect. **Leave null.** Only `"16:9"` and `"9:16"` are legal (`google_client.py:55, 588-589`); anything else raises `ValueError`, which the draw loop treats as non-retryable (`generic_theme.py:1629-1630`) — **all draws for all five samples die instantly.** |
| `layout` | `null` or `"dark_walls"` | optional | `bench500.py:377` | Only the exact string `"dark_walls"` does anything (`generic_theme.py:1568`); any other value is silently ignored. See RULE 7.1. |
| `domain_tag` | str | optional | `bench500_validate.py:59` | **IGNORED by the runner.** Report-only; use it for cross-family diversity bookkeeping. |
| `feasibility` | `"high"`/`"medium"`/`"low"` | optional | `bench500_validate.py:60` | **IGNORED by the runner.** Report-only. |
| `answer_preserved_by` | str | optional | — | **IGNORED by all code.** Human review only. Still write it: it is how a reviewer checks RULE 10.1. |
| `risks` | list of str | optional | — | **IGNORED by all code.** Human review only. |
| `family` | str | injected by the loader — **do not set** | `bench500.py:597` | — |
| `ignore_tracks` | — | **do not set** | `bench500.py:376` | Derived: every abstract track no element bound. |

Ideation-file-level fields `task_summary`, `answer_type`, `stageable`, `why_not` are read by
nothing in `scripts/` — they are notes for the reviewer.

### 2.2 Element fields

| field | type | required | read at | what the code does with it |
|---|---|---|---|---|
| `abstract` | str | **YES** (`KeyError`, `bench500.py:260,266,333`) | binding + prompt | How the DIAGRAM shows it — exact shape, colour, place. Goes into `prompt_first` as `"Replace {abstract} with {real}…"` or `"Remove {abstract} entirely…"`. **Also used as the listing-order key** (`bench500.py:361-362`), so it must be unique within the spec — two elements with byte-identical `abstract` collide in that dict. |
| `real` | str | **YES** (`KeyError`) | prompt | What it becomes. The ONLY per-object detail channel. Also truncated by `short_name` for the ground-removal prompt (RULE 6.3). |
| `kind` | str, default `"static"` | optional (`.get`) | everywhere | One of `mover`, `static`, `annotation`, `exiter`, `vanisher`, `trail`, `beam`, `mark`. **Any other string is treated as `static` for binding priority (order 9) and as "replace me" in the prompt** — there is no validation, so a typo silently degrades to a static. |
| `hue` | int 0–179 or null | optional | `bench500.py:256` | For every kind except `mark`: the abstract OpenCV hue to bind on. For `mark`: **not a binding hue at all** — it is the OpenCV hue the answer stroke is DRAWN in (`bench500.py:258-260`, `generic_theme.py:91, 1592`). |
| `hue_tol` | number or null | optional, default 12 | `bench500.py:269` | Half-width in OpenCV hue units. Falsy values (`0`) fall back to 12. |
| `match` | str or null | optional, default `"largest"` | `bench500.py:257, 280` | See §5. |
| `min_area` | int (px at 1024) or null | optional | `bench500.py:272` | Scaled by `scale**2` and used as a floor on `max(track.areas)` when selecting candidates. Default 0 when `hue` is set, **400 when `hue` is null**. Falsy (`0`) falls back to the default. |
| `sprite` | str or null | **required for `trail`** | `bench500.py:260,266,333` | Nano Banana prompt for one trail marker photographed alone on white (`generic_theme.py:1123-1147`). |

---

## 3. The first-plate gate (`gate_first`, `generic_theme.py:1247-1297`)

This is the only gate that can kill an item before a single video is generated. Failing it
costs the whole item (`PLATE_FAIL`) — there is no retry beyond the `m` candidates.

### 3.1 Which elements are gated

Gated = bound to a track **and** `by_id[track].first_frame == 0` **and**
`kind not in ("beam", "trail", "annotation")` (`generic_theme.py:1266-1272`). So
`mover`, `static`, `vanisher`, `exiter` with a bound track are gated. `mark` has no track
and is never gated here.

### 3.2 HARD (each gated element must pass; any failure ⇒ candidate rejected)

For each gated element, with `A = max(track.areas)` and `scale = min(h,w)/1024`:

| constraint | value | line |
|---|---|---|
| hue window (half-width) | `HUE_TOL // 2` = **±12** OpenCV hue units about `hue_of(track.bgr)` | `generic_theme.py:57, 750` |
| saturation floor (tried in a ladder, first floor that yields any blob wins) | **S > 35**, then **S > 70**, then **S > 110** | `generic_theme.py:59, 761, 773-777` |
| value floor | **V > 50** | `generic_theme.py:750` |
| minimum blob area | `max(100, 0.25 × A)` px | `generic_theme.py:1277` |
| maximum blob area | `6.0 × A` px (`MAX_AREA_FACTOR`) — a bigger blob is "the ground", not the object | `generic_theme.py:60, 1280` |
| position tolerance | nearest qualifying blob centre within **60 px at 1024** (`POSITION_TOL_PX × scale`) of the track's frame-0 centroid | `generic_theme.py:56, 1257, 1282-1283` |
| morphology applied before blobbing | OPEN 5×5 then CLOSE 15×15 | `generic_theme.py:751-752` |

If **no** blob of the element's hue exists in the size window, `d = inf` and the candidate is
rejected.

### 3.3 ADVISORY (reported, never rejects)

`saturated_blobs` / `expected_max` / `extra` (`generic_theme.py:1288-1296`). The count of
S > 90 blobs of each gated hue at least `max(300, 0.5 × smallest_object_area)` px is
recorded and `extra = max(0, n_sat - n_tracked)` — but `report["ok"]` is only ever `&=`'d
with the per-element position check (`generic_theme.py:1286`). The docstring's "no
disc-sized extra blob" is **stale**; the comment at `1293-1295` says why it was demoted.
The *listwise judge* (`judge.py:50-58`, VIPE's rubric: spatial layout, element count,
element correspondence) is what now penalises extras, and it only reorders passers.

### 3.4 Candidate handling

`m = 5` candidates by default (`bench500.py:566`). Every candidate is resized to the
abstract frame size before gating (`generic_theme.py:1327-1329`). Verdicts:
`PLATE_ERROR` (every candidate raised an API error), `PLATE_FAIL` (candidates returned but
none passed the gate), `OK`.

---

## 4. The layout gate (`dark_walls` only)

Applies only when `layout == "dark_walls"` (`generic_theme.py:1568-1575`).

* Dark mask = `V < 80`, opened 5×5 (`generic_theme.py:1000-1004`).
* The chosen plate is rebuilt on the abstract's exact dark mask from its own textures
  (`rebuild_dark_layout`, `generic_theme.py:1016-1067`), then polished once by Nano Banana.
* **HARD: wall-mask IoU ≥ 0.90** against the abstract for at least one of
  {rebuilt, polished}; otherwise `LAYOUT_FAIL` and the item dies (`generic_theme.py:63,
  1108-1119`).
* Known wart: the polish prompt is hard-coded and literally says *"keeping every wall, the
  floor, **the token and the flag**"* (`generic_theme.py:1092-1095`) — O-39 language that
  will be sent for every `dark_walls` family. Do not rely on the polish; the rebuilt plate
  is the one that must clear IoU.
* `rebuild_dark_layout` **inpaints away every saturated pixel** (S > 60 and V > 60) in the
  floor pass (`generic_theme.py:1030-1034`) and then re-pastes only the `static` elements
  that are bound to a track. **In a `dark_walls` family, any coloured background prop that
  is not a bound `static` element is destroyed.**

---

## 5. Binding (`bench500.bind`, `bench500.py:227-379`)

### 5.1 Binding order is by KIND, not by listing order

`order = {"beam": 0, "trail": 1, "vanisher": 2, "mover": 3, "annotation": 4, "exiter": 5}`,
everything else 9 (`bench500.py:253-254`). Each track binds to **at most one** element
(`bound` set, `bench500.py:278, 332-334`). A generic `still`/`each` static therefore can
never steal the tracks a mover or vanisher needs.

### 5.2 The five hue-agnostic match values, and when each must be used

Use `hue: null` + one of these **whenever the family's colours change from sample to
sample** (check all five samples' `tracks[].hue` in
`outputs/analysis/bench500_abstract_summary/<FAMILY>.json`). Candidate pool for all of
them: tracks not already bound, with `max(areas) ≥ min_area` (default **400 px at 1024**).

| `match` | selects | line | use when |
|---|---|---|---|
| `moving` | **every** track alive at frame 0 whose centroid path ≥ `STATIC_PATH_PX` = 40 px at 1024, largest first — one Element per track | `bench500.py:282-285` | several interchangeable movers whose colours vary (sort/place/collect families) |
| `largest_moving` | the single largest such track | `bench500.py:286-289` | exactly one agent/ball, colour varies per sample |
| `still` | **every** track alive at frame 0 that does **not** move | `bench500.py:290-294` | targets, pads, outlines, obstacles whose colours vary |
| `vanishing` | every track whose `last_frame < n_frames - 1`, earliest birth first, with re-tracked fragments within 80 px at 1024 of an already-chosen vanisher absorbed and silenced | `bench500.py:295-316` | the odd-one-out that sinks / is eaten / is removed |
| `late` | the **earliest-born** track born after frame 0 becomes the representative Element; **all** late candidates are marked bound (so the gates ignore them individually) | `bench500.py:323-327` | trails, path dots, an answer mark drawn stroke by stroke |

Hue-ful matches (require `hue`): `largest` (default; largest track of that hue alive at
frame 0, falling back to any track of that hue), `each` (one Element per track of that hue
alive at frame 0), `late`, `any` (largest of the hue; **all** tracks of the hue bound and
silenced — this is the beam match). `moving`/`largest_moving`/`still`/`vanishing` also work
with a `hue` set: the hue simply pre-filters the candidate pool
(`bench500.py:273-279`).

### RULE 5.3 — `hue: null` with `match` `null`/`largest`/`each`/`any` means UNTRACKED SCENERY.

`bench500.py:265-268` short-circuits: the Element gets `track = None`, is never gated, never
removed, never pasted. This is the correct spelling for a table, a wall, a pencil outline,
a grid of lines, an exiter panel. It is **not** a way to bind "the largest object whatever
its colour" — that spelling silently produces scenery.

### RULE 5.4 — A `mover`, `vanisher`, `trail` or `beam` that binds nothing kills the item.

`bench500.py:345-346` records it in `report["missing"]`; `run_item` then writes
`verdict = "BIND_FAIL"` and returns without any API call (`bench500.py:516-522`). A
`static`/`annotation`/`exiter` that binds nothing is silently dropped to nothing.

**Every variant MUST be dry-bound on all five samples before submission:**
`python scripts/natural_alt/bench500_validate.py --ideation outputs/analysis/<dir>`
(`bench500_validate.py:37-67`). A variant is `ok` only when `missing` is empty on all five.

### RULE 5.5 — Unbound tracks are silently ignored by the gates, and that is a trap.

Every abstract track no element claims is added to `ignore_tracks`
(`bench500.py:347-359`) and skipped by `gate_objects` and `gate_track`. So a forgotten
object costs you no gate failure — but Nano Banana was never told to stage it, and the
deterministic final plate never moves it, so the video is simply wrong. The validator's
`unbound_moving` column (large moving tracks bound to nothing,
`bench500.py:360`) must read `[]`.

### RULE 5.6 — Read the hues from the summary, never guess.

`hue` is compared against `track.hue`, the abstract component's own mean OpenCV hue
(`bench500.py:210-212`, `abstract_state.hue_distance`). Reference points: red ≈ 0/179,
orange ≈ 15, yellow ≈ 30, green ≈ 60, cyan ≈ 90, blue ≈ 120, magenta ≈ 150. Bind by hue
**only** when the same hue is present in all five samples' track rows.

### RULE 5.7 — `hue_tol` must be tightened when two abstract hues are within 18.

The abstract tracker itself merges components within `HUE_TOL = 18`
(`abstract_state.py:44`), so e.g. an orange-20 agent standing on a yellow-30 cell is ONE
component to it. Where the summary shows two hues < 18 apart, set `hue_tol: 5` (or less) on
both elements and verify with the validator that the bound track ids differ across all five
samples.

---

## 6. Element kinds — legality and gating, one by one

### 6.1 `mover`

* **Required to bind** (RULE 5.4).
* First plate: `"Replace {abstract} with {real}, of exactly the same size, position and shape."`
  (`generic_theme.py:1198-1201`). Gated by §3.
* Ground plate: its track is in `removed` → Nano Banana is asked to delete it; the removal
  is **validated** (no blob of the mover's hue, area ≥ `max(100, 0.25×A)`, within
  **90 px at 1024** of where it stood) or the code falls back to OpenCV inpaint
  (`generic_theme.py:1425-1449`).
* Final plate: `mover_sprite` cuts it — first by plate-vs-ground change (blob within
  90 px at 1024 of the abstract start, area ≥ `max(100, 0.15×A)`), else by hue blob in
  `[max(100, 0.25×A), 6×A]` — and pastes it displaced by exactly
  `centroid[last_frame] - centroid[first_frame]` (`generic_theme.py:1352-1393, 1454-1478`).
  A mover whose track ends before the clip with `centroids[-1] is None` is **omitted** from
  the final plate (it left the frame).
* Clip gates: fully measured (§8).

### 6.2 `static`

* Optional binding. **A bound static is measured by the track gate exactly like a mover**,
  minus the speed check: `found_frac`, `frame0_px`, `end_px`, `colour_shift_lab`,
  `settle_px`, waypoints, reversals and `static_drift_px ≤ 80 px at 1024` all apply
  (§8.3). A static that the model nudges 100 px fails the item.
* An unbound static (`hue: null`, no match) is pure prompt text.

### 6.3 `exiter` — MUST be untracked

`prompt_ground` names it for removal (`generic_theme.py:1211`) but `run_staging` builds
`removed` from `kind in ("mover", "vanisher")` only (`generic_theme.py:1546-1550`), so a
**tracked** exiter is not in the inpaint fallback mask and survives into the ground and
final plates — i.e. the answer frame shows an object that should have left.

**RULE: write every `exiter` as `hue: null`, `match: null`.** Its abstract track (if the
tracker sees it at all) then lands in `ignore_tracks` and nothing judges it.

### 6.4 `vanisher`

* **Required to bind.** Present in the first plate (gated, but only if its track is alive at
  frame 0 — a re-ID'd sinking object born mid-clip is skipped by
  `generic_theme.py:1266-1272`).
* Removed from the ground plate and **absent from the final plate**.
* Clip gates: its colour group's `expected` at the end is 0 unless it exits at the frame
  edge, so **any blob of its colour at the end ≥ half its reference area rejects the draw**
  (`gate_track.py:624-708`, `score_clip.py:129-134`). It is also checked for `lingering` in
  the object gate's tail (`score_clip.py:136-140`).

### 6.5 `annotation`

* First plate: `"Remove {abstract} entirely, leaving the surface plain there."`
  (`generic_theme.py:1193-1194`).
* If it binds a track, that track id is added to `ignore` (`generic_theme.py:1551`); if it
  binds nothing, the track lands in `ignore` anyway as unbound. Either way the gates never
  see it.
* Use it for arrows, rulers, `g=8.3` labels, legends — anything that is instruction, not
  scene. If deleting it makes the task unsolvable, it is **not** an annotation: it must
  become a physical mark in the scene (a tape measure, a chalk line) staged as a `static`.

### 6.6 `trail`

* **Required to bind** (`match: "late"`).
* Absent from the first plate (`generic_theme.py:1195-1196`) and from the ground-removal
  prompt.
* Final plate: a Nano Banana photograph of `sprite` on plain white is cut **by the
  representative track's hue** (`hue_blobs(img, hue_of(bgr), 500)`, i.e. S > 35, V > 50,
  ±12 hue, ≥ 500 px) and its contour filled; the cut-out is scaled to
  `2·sqrt(max_area/π)·1.1` and stamped at the **last** centroid of **every** late-born track
  within ±12 hue of the representative (`generic_theme.py:1123-1179, 780-791, 1598`).
* **RULE: `sprite` must produce a large, strongly saturated blob of exactly the abstract
  marker's hue on white.** If `hue_blobs` finds nothing, the code logs a warning and
  **silently ships a final plate with no trail at all** (`generic_theme.py:1595-1597`) —
  the answer frame is then wrong and every draw will still be scored against it.
* Clip gates: the many identical markers are normally skipped as
  *"shares its colour with N other object(s)"* (`gate_track.py:822-841`).

### 6.7 `beam`

* **Required to bind** (`match: "any"`).
* Removed from the first plate by prompt (`generic_theme.py:1193-1194`) and **never asked
  of Nano Banana** — it is drawn deterministically as a glow along the abstract's hue mask
  on both overlay plates (`draw_beam`, `generic_theme.py:808-820`).
* Every track of the beam's hue is added to `ignore` (`generic_theme.py:1556-1557`), so the
  motion gates never see it.
* **`beam_check`** (`generic_theme.py:955-997`) measures the clip's **last frame** against
  the abstract's final frame: the largest connected blob within ±12 hue of the abstract
  beam, at **V ≥ 220 with no saturation floor**, fitted by SVD.
  * **HARD: angle within `BEAM_ANGLE_TOL = 2.0°`** of the abstract ray
    (`generic_theme.py:64, 990`).
  * **HARD: far end within `BEAM_END_TOL_PX = 80 px at 1024`** (`generic_theme.py:66, 993`).
  * **HARD: the beam must be present** — `beam_measure` returning None is a rejection.
* **RULE: a `beam`'s `real` must describe a near-white-cored emissive ray** (a laser core, a
  lit fibre). `V ≥ 220` is the measurement floor; a merely "red glow" in a fluorescent block
  reads as the block, not the beam (the comment at `generic_theme.py:929-932` records that
  exact 66° error).

### 6.8 `mark`

* No track, never bound, never "missing" (`bench500.py:258-264`). `hue` = the OpenCV hue of
  the **natural stroke** to draw.
* Absent from the first plate.
* Final plate: `mark_mask` (`generic_theme.py:830-852`) = pixels whose summed |BGR| change
  between the abstract first and final frames exceeds 45, **minus** the start and end
  footprints (radius `sqrt(max_area/π)·1.3 + 6`) of tracks that were alive at frame 0 **and
  moved ≥ 20 px at 1024**, opened 3×3 and dilated to a `MARK_STROKE_PX = 14 px at 1024`
  stroke. `draw_mark` paints that mask in `hue_to_bgr(hue)` (S=230, V=235).
* **`mark_check`** on the clip's last frame (`generic_theme.py:865-922`): natural mask =
  ±12 hue, **S > 60, V > 60**, dilated 9×9.
  * **HARD: `cover ≥ MARK_COVER_MIN = 0.5`** — at least half the abstract mark's pixels are
    under the natural stroke.
  * **HARD: `spill ≤ MARK_SPILL_MAX = 3.0`** — natural pixels of that hue outside the
    25×25-dilated abstract mark, as a multiple of the mark's area.
  * **HARD: the abstract must have a mark at all** — an empty `ref` is an automatic fail
    (`generic_theme.py:890-893`).
* **RULE: the mark hue must be absent from the rest of the scene.** `spill` counts *every*
  pixel of that hue anywhere in the frame. Choose a hue ≥ 12 units from every object hue in
  **all five samples** and from the ground, and ban it in `bans`.

### RULE 6.9 — `beam` and `mark` are the only kinds that can pass an UNMEASURABLE clip.

When a spec contains a `beam` or a `mark`, `run_staging` re-derives the verdict as
`sc["verdict"] in ("ACCEPT", "UNMEASURABLE") and not own_reasons` combined with the
end-state checks (`generic_theme.py:1638-1659`). **For every other family, a clip whose
track gate reports no measurable object is `UNMEASURABLE`, which is never a pass**
(`gate_track.py:156-162`, `score_clip.py:105-106`). A family whose only objects are thin
lines, or whose objects are all unseparable from the ground by colour, will REJECT 100 % of
draws — so it must be staged with a `beam`/`mark`, or not at all.

---

## 7. Structure, layout and aspect

### RULE 7.1 — Dark-on-light static structure ⇒ `layout: "dark_walls"`.

Mazes, grids, walls, boards with drawn outlines. Nano Banana simplified a 15×15 maze to
IoU 0.72; the rebuild pass is what fixes it. Cost: §4's saturated-pixel inpaint destroys
unbound coloured props, and the polish prompt is O-39-specific.

### RULE 7.2 — Leave `aspect_image` and `aspect_video` null.

See §2.1. A non-null `aspect_video` outside `{"16:9", "9:16"}` is a fatal, non-retryable
error for every draw of every sample.

---

## 8. The clip gates — what actually rejects a draw

`score_clip.score` is called with the default `mode="trajectory"`
(`generic_theme.py:1636`, `score_clip.py:66`).

### RULE 8.1 — In trajectory mode, `gate_objects`'s verdict and `gate_track`'s `BARS` are NOT applied.

Read `score_clip.py:125-204`. The `else` branch never consults `obj.verdict` and never
consults `trk.verdict` (except for `UNMEASURABLE` at line 105). Concretely:

* `gate_objects`' **extra-blob**, **missing**, and **count** checks contribute **nothing** in
  the default mode — they only reject under `mode="strict"` (`score_clip.py:107-124`).
* `obj.hold` (silhouette XOR ≤ 0.30, area ratio within ±0.20) is recorded as a **note only**
  (`score_clip.py:174-178`).
* `gate_track.BARS` (`mean_px` 40, `max_px` 80, `frame0_px` 30, `end_px` 40, `flip_tol` 1,
  `found_frac` 0.8, `colour_shift_lab` 50 — `gate_track.py:97-105`) set each object's `ok`
  flag but that flag is only read in strict mode. `mean_px`/`max_px` are **notes**
  (`score_clip.py:170-173`).

### 8.2 The bars that DO reject (all HARD)

| check | bar | where | line |
|---|---|---|---|
| duplicated/added object of a tracked colour, last frame | `found ≤ allowed` (`allowed = objects of that colour alive at the end + those that exited at the frame edge`) | `end_colour_counts` | `gate_track.py:624-708`; `score_clip.py:129-134` |
| a vanished object still present at the end | `lingering` empty in the tail frames | object gate, tail only | `gate_objects.py:323-332`; `score_clip.py:136-140` |
| presence | `found_frac ≥ 0.30` | `TRAJECTORY["found_frac"]` | `score_clip.py:47, 143-145` |
| starts where the plate put it | `frame0_px ≤ 60 px at 1024` | `LENIENT["frame0_px"]` | `score_clip.py:53, 146-150` |
| ends where the abstract ends | `end_px ≤ 60 px at 1024` | `LENIENT["end_px"]` | `score_clip.py:54, 151-152` |
| object colour drift from the plate | `colour_shift_lab ≤ 50` | `LENIENT` | `score_clip.py:56, 153-154` |
| still moving at the end | `settle_px ≤ 25 px` over the last `SETTLE_FRAMES = 6` frames | `LENIENT["hold_drift_px"]` | `score_clip.py:57, 155-160`; `gate_track.py:67, 937-944` |
| trajectory shape | **every** abstract waypoint (start + each reversal + end) visited **in order**, each within `WAYPOINT_R = 160 px at 1024` | `TRAJECTORY` | `score_clip.py:183-190`; `gate_track.py:77-81, 369-407` |
| no teleport (movers only) | `speed_ratio ≤ 4.0` (peak natural speed ÷ peak abstract speed, abstract floored at 4 px/frame) | `TRAJECTORY` | `score_clip.py:193-196`; `gate_track.py:65, 986` |
| abstract-static object wandering | `static_drift_px ≤ 80 px at 1024` | `STATIC_DRIFT_BAR` | `score_clip.py:197-199`; `gate_track.py:73` |
| no jitter | `flips_video ≤ flips_abstract + 2` (a reversal = an axis retracing ≥ 40 px at 1024, ≥ 3 frames apart) | `TRAJECTORY["extra_reversals"]` | `score_clip.py:200-203`; `gate_track.py:64, 74, 308-366` |

`hold_drift_px > 25` alone is a **note** ("arrives late, then settles"), not a rejection
(`score_clip.py:161-169`).

### 8.3 Which objects get measured at all

`gate_track.gate` (`gate_track.py:752-847`) drops a track before measuring when any of:

* `max(areas) < 60` px, or alive for `< 3` frames (`gate_track.py:753-759`);
* it is in `ignore_tracks` (unbound, annotation, or beam-hue);
* **thin**: the abstract mask's smaller bbox side `< 14` px or its fill ratio `< 0.35`
  (`is_thin`, `gate_track.py:505-513`);
* it is a **fragment**: born after frame 0 within 40 px at 1024 of an already-live track
  (`gate_track.py:574-593`);
* **not separable from its ground by colour**: no colour cluster in the plate around its mask
  sits ≥ `SAME_COLOUR_LAB = 15` Lab from the ground plate's colour there
  (`seed_colour`, `gate_track.py:179-247`);
* **shares its colour with another measurable object** (< 15 Lab) while both are solidly
  present in the same frame (`gate_track.py:816-841`);
* born mid-clip and not alive at the end ("transient").

If that leaves **zero** objects, `verdict = UNMEASURABLE` (RULE 6.9).

### 8.4 How an object is re-found in the clip (why colour design matters)

`video_tracks` (`gate_track.py:440-502`) blobs a per-pixel Lab mask within
`COLOUR_TOL_LAB = 32` of the seed (OPEN 5×5, CLOSE 12 px at 1024), keeps blobs ≥
`MIN_BLOB_AREA = 250 px at 1024`, and picks the minimum of
`cost = ΔLab + 0.1·Δpx(at 1024) − 0.0005·area`, subject to `area ≤ 6× the first-found area`
and a jump cap of `60 px at 1024 + 4 × abstract peak speed per elapsed frame`.

**Consequence: a large region of near-identical colour beats a small correct object.** The
`−0.0005·area` term gives a 20 000 px prop a 10-point advantage — enough to outrank a 10-Lab
colour error. This is the single biggest reason props must not share a mover's colour.

---

## 9. Background props and scene detail — what is actually free

### RULE 9.1 — The claim *"static background props are free, because extras are measured as change against the clip's own frame 0 outside the motion tube"* is **REFUTED as stated**.

The mechanism it describes is real but **it is not the operative gate**, and the conclusion
does not follow.

*What is true.* `gate_objects` does compute extras exactly that way:
`outside = changed(vf, v_frames[0]) & ~tube` with `tube = dilate(dynamic_union(a_frames),
TUBE_DILATE_PX = 40 px at 1024, widened by the measured plate footprint halo)`, blobs
≥ `EXTRA_MIN_AREA = 400 px at 1024`, with a 12 px frame-edge margin
(`gate_objects.py:49-64, 263-300, 155-194`). A prop present and unchanging from frame 0 does
produce no change there.

*Why the conclusion is wrong.*

1. **That count never rejects anything in the shipped configuration.** `score_clip` runs in
   `trajectory` mode and the extra-blob count is read only under `mode="strict"`
   (`score_clip.py:107-124`). So "extras are measured against frame 0" is not the reason
   props survive — props survive that particular check *vacuously*.
2. **Four other gates do reject on props**, none of which uses frame 0 or the tube. See §9.2.
3. **The first-plate gate runs before any of this** and has its own hue/size/position rules
   (§3), plus the listwise judge scoring element count.

### 9.2 Every place a background prop can still kill an item

| # | failure | mechanism | line |
|---|---|---|---|
| P1 | **Colour collision at the end.** A prop within `SAME_COLOUR_LAB = 15` Lab of a tracked object's seed, ≥ half that object's reference area, in the clip's last frame, and **> 80 px at 1024 from every tracked end position**, is counted as an extra object of that colour: `found > allowed` ⇒ REJECT. | `end_colour_counts` | `gate_track.py:624-708`; `score_clip.py:129-134` |
| P2 | **Track theft.** A prop within `COLOUR_TOL_LAB = 32` Lab of a tracked object, large, and reachable under the jump cap, can win the per-frame cost (the `−0.0005·area` bonus) and drag `frame0_px` / waypoints / `end_px` past their bars. | `video_tracks` | `gate_track.py:480-501` |
| P3 | **Seed poisoning.** The seed is clustered from the plate colours inside the object's mask **dilated 17×17**; a prop touching or overlapping an object contaminates the k-means, and if no cluster is ≥ 15 Lab from the ground the object is dropped as *not separable* — which can push the family to `UNMEASURABLE`. | `seed_colour` | `gate_track.py:179-247, 786-810` |
| P4 | **Lingering.** A prop occupying the last footprint of a vanished object makes the object read as "still present at the end". | object gate tail | `gate_objects.py:323-332`; `score_clip.py:136-140` |
| P5 | **Sprite contamination.** A prop within `90 px at 1024` of a mover's start position that differs between the first and ground plates merges into the mover's change-blob and is **pasted into the final plate at the mover's end position** — the answer frame is then wrong for all draws. | `mover_sprite(..., ground)` | `generic_theme.py:1352-1393` |
| P6 | **Ground-removal failure.** A prop of a mover's hue within `90 px at 1024` of the mover's start makes the validated removal read "unclean" and forces the cruder OpenCV inpaint fallback. | `make_ground_plate` | `generic_theme.py:1425-1442` |
| P7 | **Occlusion.** A prop inside the motion tube can hide a mover; `found_frac < 0.30` ⇒ REJECT, and waypoint hits are lost. | | `score_clip.py:143-145` |
| P8 | **`dark_walls` erasure.** Under `layout: "dark_walls"` every saturated pixel that is not a bound `static` is inpainted out of the rebuilt plate. | `rebuild_dark_layout` | `generic_theme.py:1030-1034` |
| P9 | **Mark spill.** Any pixel of the mark's hue anywhere in the frame counts toward `spill ≤ 3.0`. | `mark_check` | `generic_theme.py:904` |
| P10 | **Plate-gate confusion.** A prop of a tracked element's hue, in the size window `[max(100,0.25A), 6A]`, nearer the abstract centroid than the real object, can make a *wrong* plate pass §3; conversely, a prop that swallows the object into one blob > `6A` makes a *correct* plate fail. | `gate_first` / `object_blobs` | `generic_theme.py:764-777, 1273-1287` |
| P11 | **A prop that MOVES is not static.** Anything that animates — steam, a swinging pendant lamp, a reflection that travels, a person's shadow — is outside the frame-0 argument entirely, and in strict-mode re-runs or manual review it is an extra object. It also inflates `changed()` everywhere. | | `gate_objects.py:293-300` |

### RULE 9.3 — The prop budget, stated positively

A background prop is safe **iff all of the following hold**:

1. It is **motionless** for the entire clip and present from frame 0.
2. Its colour is **≥ 15 Lab from every tracked object's seed colour**, and ideally ≥ 32 Lab
   (outside `COLOUR_TOL_LAB`) so it cannot even enter a mask. In practice: give it a hue
   **≥ 25 OpenCV units** from every tracked hue in all five samples, or make it
   desaturated/neutral (S < 35) — the abstract tracker only ever tracks S > 60 objects, so a
   neutral prop can never collide with one.
3. It is **outside the motion tube** — i.e. more than ~40 px at 1024 from any pixel the
   abstract clip ever changes — and, specifically, **≥ 90 px at 1024 from every mover's
   start position**, **≥ 80 px at 1024 from every tracked object's end position**, and off
   every vanisher's last footprint.
4. It is **not** of the mark's hue (if the spec has a `mark`).
5. Under `layout: "dark_walls"` it is **neutral or dark**, or it is declared as a bound
   `static` element.
6. It does not touch or overlap any tracked object (17×17 dilation of the object's abstract
   mask is the exclusion zone for seed purity).

Props satisfying all six are genuinely free, and they are where VIPE-grade setting detail
belongs: put them in `scene` and in `ground`, describing where they sit ("at the side of the
frame", "along the top edge, clear of the action"), never in the path.

### RULE 9.4 — Detail that is *on* an object is safer than detail *beside* it.

The design reference (`http://127.0.0.1:8766/design-brief.md`) orders object description as:
**recognizable subtype and proportions → construction features → material response →
limited use marks → reason for the arrangement → surface and a few context props →
lighting and task visibility.** The first five of those live inside `elements[].real` and
cost nothing at any gate, provided the object's overall hue, size and position are
preserved. Prefer them to added props.

The brief's own constraints that map onto our gates: *"keep context props outside the
contact path"* (= our RULE 9.3.3), *"avoid decorative changes that reveal the stopping
position"* and *"illuminated screens reacting before contact"* (= our RULE 10.2), *"the
first visible differences should survive at the delivered 960 × 640 size"* (= our RULE
10.3), and *"keep the reasoning prompt separate from the art direction"* — in our pipeline
the reasoning prompt is the untouched VBVR `prompt.txt`; your spec is art direction only.

---

## 10. Hard prohibitions

Each is either enforced by code (cited) or is a standing owner/contract rule that a
reviewer will reject on.

**PROHIBITION 1 — No text, digits, letters, numerals, barcodes or legends anywhere.**
Enforced only by the `bans` sentence in `prompt_first` (`generic_theme.py:1202-1205`) — so
it is on you to write `bans` strongly and to re-express any numeric/lettered instruction as
a **countable physical feature** (dice pips for 1/2/3, tape-measure ticks for 5 m/10 m).
The answer must never require reading text.

**PROHIBITION 2 — No thin drawn lines as objects.** An abstract object whose smaller bbox
side is `< 14` px or whose mask fills `< 0.35` of its bbox is skipped by the track gate
(`gate_track.py:89-90, 505-513`), and enough such skips ⇒ `UNMEASURABLE` ⇒ permanent
REJECT. Rays must be `beam`; borders must be a physical edge (a rail, a groove, a kerb) —
and Nano Banana cannot place a line to the pixel anyway.

**PROHIBITION 3 — No grey, black or white movers / vanishers / trails / beams.**
`abstract_state.object_mask` keys on `S > 60 and V > 60` (`abstract_state.py:40-41,
140-152`), so a neutral object has **no abstract track at all** → nothing to bind →
`BIND_FAIL` (RULE 5.4). Neutral is only legal for untracked scenery and for `exiter`s.

**PROHIBITION 4 — The ground must not share a hue with any tracked element.**
Two independent failures: `object_blobs` merges object and ground into one blob > `6 × A`
and the plate gate rejects (`generic_theme.py:764-777, 1280`), and `seed_colour` finds no
cluster ≥ 15 Lab from the ground and drops the object as *not separable*
(`gate_track.py:201-247`). Keep the ground **≥ 25 OpenCV hue units** from every tracked hue
in all five samples, or neutral.

**PROHIBITION 5 — Two tracked objects must not share a colour unless the family needs
them to.** Objects within 15 Lab of each other that are solidly present in the same frame
are both skipped (`gate_track.py:816-841`) and are pooled into one `end_counts` group
(`gate_track.py:644-651`). `each`/`moving`/`still` sets of same-hue siblings are a
deliberate exception (they are skipped, and the object gate carries them); a *mover* sharing
a colour with a *static* is not.

**PROHIBITION 6 — Do not change any tracked element's hue.** `real` must restate the hue
("a **purple** cardboard parcel of the same purple"). The gates track by colour end to end;
a hue change fails §3, then §8.2's `colour_shift_lab ≤ 50`, then `end_counts`.

**PROHIBITION 7 — Do not change any element's size, position, shape or count.**
`prompt_first` already says "of exactly the same size, position and shape" and "Keep every
object at exactly the same position, size and count as in the source"
(`generic_theme.py:1198-1205`); the final plate is built from the abstract's own
displacements, so any deviation is scored as error.

**PROHIBITION 8 — No object below ~250 px at 1024 in the natural clip.** `MIN_BLOB_AREA`
(`gate_track.py:60`). A 20 px abstract token has no viable natural staging.

**PROHIBITION 9 — Never let the natural domain change the answer.** If billiard physics,
buoyancy, pigment mixing or friction would give a different outcome than the abstract clip
shows, the variant is wrong regardless of what the gates say (the gates compare against the
abstract, so they will simply reject every draw). State the reason it holds in
`answer_preserved_by`.

**PROHIBITION 10 — Nothing in the scene may disclose the answer.** No drawn path, no tyre
marks, no highlighted destination, no lit indicator that fires before the event, no prop
whose placement marks the stopping point. The scene must pose the problem, not solve it.

**PROHIBITION 11 — No hands, people, faces, or animals acting.** Standing `bans` default;
also a moving agent is an extra tracked object.

**PROHIBITION 12 — Aspect and layout enums.** `aspect_video ∈ {null, "16:9", "9:16"}`
(`google_client.py:55, 588-589`); `layout ∈ {null, "dark_walls"}`
(`generic_theme.py:1568`).

**PROHIBITION 13 — Duplicate `abstract` strings within one spec.** They collide in the
listing-order dict (`bench500.py:361`). Every element's `abstract` must be unique.

**PROHIBITION 14 — Domain reuse.** Every family gets a `domain_tag` different from every
other family's and from every entry in `outputs/analysis/natural_variants_used.json`. No two
billiard tables, no two kitchen counters.

---

## 11. Writing rules for the four prompt strings

**RULE 11.1 — `real` must begin with a short bare noun phrase, before the first comma.**
`short_name` splits `real` on the first of `,`, `" of the same"`, `" of exactly"` and uses
the head for the ground-removal prompt (`generic_theme.py:1228-1231`). `"a purple cardboard
parcel, sealed with green tape, scuffed at one corner…"` → `"a purple cardboard parcel"`. A
`real` that opens with a subordinate clause produces a nonsense removal prompt.

**RULE 11.2 — Order the detail in `real` as the design brief does.** Subtype and
proportions → construction features (seams, bevels, recesses, fasteners, grain direction) →
material response (satin gloss, translucency, matte tooth) → restrained use marks → then,
and only then, the invariant restatement *"of exactly the same size, position and shape, in
the same <colour>"*. Keep the colour word explicit.

**RULE 11.3 — `abstract` must describe the DIAGRAM, unambiguously, per sample.** Shape +
colour + position ("the purple square with a thin green border below it"). For
hue-agnostic bindings write it generically and pluralised ("each solid coloured shape on
the left"), because the same string is re-used for every bound track.

**RULE 11.4 — `ground` must say "filling the whole frame"** (or the equivalent) so the
editor does not leave the abstract's white margin.

**RULE 11.5 — `motion` is ONE positive sentence, present tense, naming what moves, along
what path, and where it stops; then what does not move.** Never "do not", never a camera
instruction, never a word about the task's answer beyond what `<LAST_FRAME>` already shows.
Mentioning `<LAST_FRAME>` is conventional (both tags are already inserted by
`prompt_video`), and the object nouns must match the `real` heads so Omni can bind them.

**RULE 11.6 — `bans` is a comma list appended after "No other objects,".** Write it as the
domain's own invitations: for a warehouse, *"shelving, racks, totes, pallets, forklifts,
extra robots, cables, printed digits, barcodes, arrows, drawn paths or tyre marks"*. Always
retain *"hands, people, labels or text"*.

**RULE 11.7 — Detail must survive 960 × 640.** Omni returns 720p and the guide is padded;
silhouette, moulding, hardware and material contrast read at that size, micro-scratches do
not (design brief, *Prompt construction*).

---

## 12. Where the old contract doc is stale

`docs/natural-domain-variants-contract.md` is broadly right but differs in four places that
matter:

1. It says the trajectory gate requires *"ends within 60 px … colour within 50 Lab"* — true —
   but omits that `gate_track.BARS` (mean 40 / max 80 / frame0 30 / end 40 / flips ±1 /
   found 0.8) are **inert** in the shipped mode (RULE 8.1).
2. It implies the first-plate gate rejects extra objects ("and no disc-sized extra blob" in
   `generic_theme`'s own module docstring). It does not — advisory only (RULE 3.3).
3. Its element table lists `exiter` `match` as "null" without saying **why** it must be
   null; a tracked exiter is a silent answer-frame defect (RULE 6.3).
4. It does not state that `domain_tag`, `feasibility`, `answer_preserved_by` and `risks`
   never reach a model (RULE 1.1), nor that `bans` never reaches Omni.

---

## 13. Pre-submission checklist (all must be YES)

1. `key` unique; `domain_tag` unused by any other family and absent from
   `natural_variants_used.json`.
2. All six required top-level fields present (`key`, `scene`, `camera`, `ground_abstract`,
   `ground`, `elements`, `motion`) — a missing one is a `KeyError` at load, not a graceful
   skip.
3. `aspect_image`, `aspect_video` null; `layout` null or `"dark_walls"`.
4. Every element has `abstract` and `real`; every `abstract` string unique; every `trail`
   has `sprite`; every `mark` has `hue`; every `exiter` has `hue: null, match: null`.
5. Hues read from `outputs/analysis/bench500_abstract_summary/<FAMILY>.json`, verified
   present in **all five** samples; `hue_tol` tightened wherever two abstract hues are < 18
   apart.
6. Ground hue ≥ 25 units from every tracked hue; no two tracked objects within 15 Lab
   unless they are a deliberate same-hue set.
7. `bench500_validate.py` reports `ok` for this variant: `missing` empty on all five
   samples **and** `unbound_moving` empty on all five.
8. All five sample prompts read; the elements express the **family's rule**, not sample
   00000's instance.
9. Every mover/vanisher/trail/beam is saturated (S > 60 in the abstract) and ≥ ~250 px at
   1024 in the natural staging.
10. Context props pass all six conditions of RULE 9.3, and are described as sitting clear of
    the action.
11. No text/digits anywhere; the answer readable without reading anything.
12. `answer_preserved_by` states, in one sentence, why the natural physics gives the
    abstract's answer.

---

## 14. Verdict glossary (what you will see in `item.json`)

| verdict | meaning | written at |
|---|---|---|
| `BIND_FAIL` | a `mover`/`vanisher`/`trail`/`beam` found no track on this sample | `bench500.py:517` |
| `PLATE_ERROR` | every first-plate candidate raised an API error | `generic_theme.py:1343` |
| `PLATE_FAIL` | candidates returned, none passed `gate_first` | `generic_theme.py:1343` |
| `LAYOUT_FAIL` | `dark_walls` rebuild + polish both under IoU 0.90 | `generic_theme.py:1573` |
| `PLATES_ONLY` | `--skip-video` run | `generic_theme.py:1606` |
| `ACCEPT` | ≥ 1 draw passed every gate; `best.mp4` written | `generic_theme.py:1670` |
| `REJECT` | draws generated, none passed | `generic_theme.py:1672` |
| `ERROR` | unhandled exception for the item | `bench500.py:630` |
| per-draw `UNMEASURABLE` | the track gate could measure no object; never a pass outside beam/mark families | `gate_track.py:158-162` |
