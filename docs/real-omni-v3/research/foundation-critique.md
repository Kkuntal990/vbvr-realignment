# Foundation critique — what is missing or wrong before the per-family planning phase

**Role:** completeness critic. This document records defects only. Where the foundation work is
good I say so once, in a sentence, and move on.

**Method:** every claim below was computed or read out of the tree on 2026-09-17 at `HEAD =
632bdd5`. Code paths are `scripts/natural_alt/` unless stated. Counts over the setting library
and the family map were computed, not quoted from the documents being criticised.

**One-line verdict:** the research is strong on *content* and weak on *currency and
enforcement*. The rulebook is accurate about the gates it covers and stale about the pipeline it
is meant to govern; the setting library is genuinely diverse in scene and rigidly uniform in
form; the colour layer is named, never measured; and the allocation that already exists on disk
violates the library's own exclusion rule 14 times and spends 48 of 300 slots on families the
mechanics map itself calls abstract-only.

---

## 1. Does the rulebook cover every constraint in the code?

**No. It is stale by construction, and the stale part is precisely the part this campaign is
about.**

`gates-rulebook.md` opens: *"Authoritative as of commit `9980427`, read from the code on
2026-09-17."* `HEAD` is **14 commits past `9980427`**, and those 14 commits are the ones that
built the VIPE detail channels, the linter, the allocator and the packet generator:

```
4f1d07b bench500 v3: three VIPE-grade stagings per family, (item, variant) sharding, 5-key pool
81ed756 bench500_packets: one planning packet per family
515e3e7 bench500_allocate: a private pool of settings per family, so 300 stagings never collide
08706dd bench500_lint: enforce diversity on the SCENE, not the name, before any spend
453ff3e props are NOT free: correct the claim, and hold the linter to the real budget
5d6f7e9 prompt_first: bracket the lock, per the measured prompting research
86fb74f nb500-v3: three draws per staging, now that the Omni API is free for this campaign
6835c9d prompt_first: say a repeated element ONCE
b9ebb72 the lock now forbids a hollow replacement
4183fad validate: flag one element whose bound tracks differ wildly in size
bdb8f4e two more template fixes, and the linter prices only what the author wrote
632bdd5 spec: record the four measured failure modes from the first live v3 plates
```

Verification that the gap is real, not cosmetic:

```
$ git show 9980427:scripts/natural_alt/generic_theme.py | grep -c "setting:\|DETAIL_LEVEL\|props:"
0
```

### 1.1 Six spec fields exist in the code and appear in NO document

The rulebook's §2.1/§2.2 are titled *"Every spec field: type, requiredness, consumer"*. They are
not. `bench500.py:401-405` and `bench500.py:268` read six fields the table omits:

| field | read at | what it does | in any research doc? |
|---|---|---|---|
| `setting` | `bench500.py:401` → `generic_theme.py:1240-1241` | appended to the scene clause of `prompt_first` at level `rich` | **no** |
| `lighting` | `bench500.py:402` → `1247-1248` | its own sentence in `prompt_first`; **`bench500_lint` makes it an ERROR to omit** | **no** |
| `props` | `bench500.py:403` → `1242-1246` | rendered as *"Add only these background details…"*; linter requires 3–5 | **no** |
| `style` | `Staging.style` → `1249-1250` | one clause on photographic character | **no** |
| `motion_detail` | `bench500.py:405` → `prompt_video` | a second sentence for Omni | model-prompting-limits only |
| `elements[].detail` | `bench500.py:268, 278, 354` → `1273-1274` | the per-object construction/material/use-mark clause | **no** |

**This inverts the rulebook's headline rule.** RULE 1.1 says *"all per-object construction
detail must live in `elements[].real`"* and *"all setting/background/context-prop detail must
live in `scene` and `ground`"*. Both are wrong at `HEAD`: `real` is now deliberately a **short
identity phrase** (it is the noun `short_name` feeds to the ground-removal prompt) and `detail`
carries the character. A planner who follows RULE 1.1 writes long `real` strings, corrupts
`prompt_ground`, and trips the linter's `element-detail` ERROR on every element.

Also undocumented and consequential:

- **`LOCK_CLAUSE` and `EDGE_CLAUSE`** (`generic_theme.py:1201-1214`) are injected into every
  prompt, ~60 structural words the author does not write and must not duplicate.
- **`prompt_first` de-duplicates elements** on `(kind, abstract, real, detail)`
  (`generic_theme.py:1261-1267`), so an `each`/`still`/`moving` set renders ONE clause. The
  rulebook's PROHIBITION 13 ("duplicate `abstract` strings collide") is now only half the story:
  identical text is the *intended* spelling for a hue-agnostic set.
- **`DETAIL_LEVEL = "rich"`** is a module constant with a `"thin"` A/B arm. Nothing states which
  arm ships.

### 1.2 `bench500_lint.py` is a 649-line blocking gate that no document mentions

`grep -c bench500_lint docs/real-omni-v3/research/*.md` → **0**. It returns exit 1 on any
ERROR. Its ERROR-level rules, none of which appear in the rulebook's §13 pre-submission
checklist:

| rule | bar | level |
|---|---|---|
| `banned-term` | 31 literal terms from the prior campaign (`drafting`, `desk lamp`, `whiteboard`, `showroom`, …) | ERROR |
| `banned-treatment` | `projected`, `projection`, `ar overlay`, `status lighting`, `holograph` | ERROR |
| `banned-construction` | `printed decal`, `flat printed`, `printed graphic` | ERROR |
| `lighting-missing` | a `lighting` string is mandatory | ERROR |
| `props-count` | exactly 3–5 props | ERROR |
| `prop-position` | every prop names a position word | ERROR |
| `prop-colour` | a prop naming any of 17 saturated colour words | ERROR |
| `prop-motion` | a prop naming any of 23 motion words (`steam`, `dripping`, `flickering`…) | ERROR |
| `element-detail` | every shown element has a `detail` clause | ERROR |
| `element-construction` | that clause names one of 55 construction words | ERROR |
| `image-prompt-words` | authored words **> 400** | ERROR |
| `video-prompt-words` | **> 120** | ERROR |
| `video-pixels` | `\d+\s*(px\|pixel)` in the video prompt | ERROR |
| `domain-tag-unique` | a `domain_tag` used twice | ERROR |
| `surface-cap` | > 2 stagings on the same surface noun | ERROR |
| `generic-container-cap` | 11 terms capped at **1 staging each** (`workbench`, `workshop`, …) | ERROR |
| `material-cap` | any one of 17 material words in **> 30** stagings | ERROR |
| `archetype-quota` | floors per 300: outdoor 40, domestic_food 30, sport_play 20, street_transport 20, retail_industrial 20 | ERROR |

A planner writing to the rulebook will fail most of these on the first run.

### 1.3 Five more code rules no document captures

**(a) Omni accepts no seed.** `google_client.py:62-69`:

```python
UNSUPPORTED_VIDEO_KNOBS = ("seed", "negative_prompt", "temperature", "top_p",
                           "system_instruction", "stop_sequences")
```

passing one raises `ValueError` with *"Passing it would change nothing while looking like a
controlled variable."* The task frames the campaign as **"3 seeds"**; the rulebook's own
audience line says *"all five of that family's samples × 3 seeds"*. **There are no seeds.**
"3 seeds" can only mean `--draws 3` — three *uncontrolled* samples from the same prompt.
Nothing in the foundation says this, and the difference matters: three draws are not a
reproducible triplet and cannot be re-generated identically after a rejection.

**(b) A completed REJECT is cached and never retried.** `bench500.py:567-571`:

```python
if prev.get("complete") and not (skip_video and prev.get("verdict") != "PLATES_ONLY"):
    return prev
```

`complete=True` is written for `REJECT` as well as `ACCEPT` (`bench500.py:623-625`). Re-running
the shard with more draws, a fixed spec, or a different key is a **no-op** until the
`item.json` files are deleted. The docstring's *"everything is idempotent, so a killed shard
resumes for free"* is true and is not the whole truth. `ERROR` records omit `complete` and do
retry; `BIND_FAIL`, `PLATE_FAIL` and `LAYOUT_FAIL` are sticky.

**(c) The registry has two shapes and `variant` is a real field.** `bench500.py:531-537`:

```python
variants = v.get("variants") or ([v["chosen"]] if v.get("chosen") else [])
vid = spec.get("variant") or "ABCDEFGH"[k]
```

The rulebook documents only `{"<FAMILY>": {"chosen": {...}}}` and never mentions `variant` or
`--variants A B C`. Since the campaign is **three variants per family**, the undocumented form
is the one that will actually be used.

**(d) `key` is always the output directory, and uniqueness is per-family only.** The rulebook
says `key` is the directory name *"(single-family runs only)"*. `bench500.py:563` is
unconditional: `out = sample_dir / spec["key"]`. So `key` must be a filesystem-safe path
segment for every run. Conversely the rulebook demands `key` be *"unique across the registry"*;
the code checks only within one family (`bench500.py:539-541`). One of the two statements is
over-strict and the other under-specified, and neither is the code.

**(e) One process holds one key for its whole life.** `google_client.py:163-200`: the key is
chosen by `GOOGLE_KEY_INDEX`/`JOB_COMPLETION_INDEX` **modulo pool size**, not round-robin,
because Google pins a saved interaction to its creating key. With 5 keys this means **≤5
independent rates**, and a resumed shard must keep its index or it cannot poll its own
in-flight interactions. Nothing in the research covers throughput, quota, 429 handling or
shard→key mapping: `grep -c "quota\|429\|shard\|key pool\|concurren"` over `gates-rulebook.md`
returns **0** for every term.

### 1.4 Where the rulebook IS right

§3 (first-plate gate), §5 (binding), §8 (clip gates) and §9 (prop budget) were spot-checked
against `score_clip.py:40-56, 100-145`, `gate_track.py`, `gate_objects.py` and
`generic_theme.py:1247-1297` and are accurate, including the subtle RULE 8.1 (in the shipped
`mode="trajectory"` the `gate_objects` verdict and `gate_track.BARS` are inert). **The problem
is coverage, not correctness.** §12 "Where the old contract doc is stale" needs a sibling
section about itself.

### 1.5 One contradiction between two research documents

`gates-rulebook.md` RULE 9.3.2 / PROHIBITION 4: keep the ground and every prop **≥ 25 OpenCV
hue units** from every tracked hue. `pilot-failure-lessons.md` §5 DO: **"≥ 12 hue units"**.
Three occurrences of 12, one of 25. The code's mechanical floor is ±12 (`gate_first`'s
`HUE_TOL // 2`, `generic_theme.py:57`); 25 is a safety margin. Both are defensible; neither
document says which is binding, so 300 stagings will be written to whichever one the planner
read last.

---

## 2. Is the setting library genuinely diverse?

**Content: yes, convincingly. Form: no — the six authors share an unstated numeric template.**

### 2.1 Content diversity is real

Computed over all 360 entries against `bench500_lint`'s own archetype word lists (floors are
per 300 stagings):

| archetype | linter floor | library supply |
|---|---|---|
| outdoor | 40 | **233** |
| domestic_food | 30 | 50 |
| sport_play | 20 | 83 |
| street_transport | 20 | 165 |
| retail_industrial | 20 | 71 |
| matches no archetype | — | 34 / 360 |

Surface nouns in the `surface` field: `board` 10, `table` 5, `tray` 4, `panel` 2, `counter` 2,
`bench` 1, `mat` 1 — against the prior campaign's *table 39% / desk 23%*. Only 4 of 360 entries
contain any `BANNED`/`BANNED_TREATMENT` term (`projected` ×3, `projection` ×1, all OPTICS).

A blind sample of 20 (seed 20260917) gave: a tidal oyster-trestle mudflat, a dry-dock hull, a
wetland reedbed survey, a cattery in plan, a vertical farm rack, a seafront shuffleboard court,
a dog-agility field, a chocolatier's marble slab, a pier festoon at dusk, a bookbinder's sewing
frame, a soapmaker's curing shelf, a supermarket aisle at night. **That is not one scene wearing
360 names.** The prior campaign's failure mode has been fixed.

### 2.2 But every entry is the same shape

| catalogue | n | `construction_features` count | `use_marks` count | `props` count |
|---|---|---|---|---|
| contact | 60 | {4: 59, 5: 1} | **{3: 60}** | {4: 60} |
| optics | 60 | {4: 60} | **{3: 60}** | {4: 60} |
| place | 60 | {5: 60} | **{3: 60}** | {4: 60} |
| read | 60 | {5: 60} | **{3: 60}** | {4: 60} |
| route | 60 | {5: 60} | **{3: 60}** | {5: 60} |
| select | 60 | {5: 60} | **{3: 60}** | {4: 60} |

**360 of 360 entries have exactly three use marks.** 359 of 360 have exactly four or five
construction features. Field presence is 100% uniform across all 33 keys — not one entry omits
or adds a field. 302/360 quote a millimetre dimension; 180/360 carry a literal `Wear:` clause
inside the surface sentence; the lighting sentence opens `bright overcast` 24 times and
`neutral 5000…` 16 times.

This is a *different* monotony from the prior campaign's, and it is the one that will reach the
model. Three hundred prompts built by transcription from these entries will be 300 instances of
one sentence machine: same clause count, same clause order, same cadence. The owner's complaint
was "not enough variation in background or objects and details" — the backgrounds and objects
now vary; the **rhetoric** does not, and the linter has no rule that can see it (it counts
terms, never shape).

**Verdict: diverse in substance, templated in form. Fix by varying the shape, not by adding
entries** — let some objects earn two construction features and some seven, let some lighting
sentences be four words, and drop the obligatory `Wear:` clause from half of them.

### 2.3 The library is written above the budget it must fit

Summing the fields a spec actually transcribes (`surface`, `surround`, `lighting`,
`object_class`, `construction_features`, `materials`, `use_marks`, `props`):

```
min 281   median 360   mean 358   max 476  words
351/360 settings exceed 300 words   (the linter's stated target)
 25/360 settings exceed 400 words   (the linter's hard ERROR cap)
```

The cap in `bench500_lint.py:294` is `TARGET_IMAGE_WORDS = (200, 400)` on **authored words
only** (structural clauses subtracted). So the median library entry, transcribed faithfully and
before a single `abstract`/`motion`/`ground` string is written, is already at the ceiling. Add
the per-element budget — `DETAIL_WORDS_MAX = 55`, and **35 of 100 families have >10 median
abstract tracks**, 12 have >30 — and a four-distinct-element family spends 220 words on detail
alone.

**Nobody costed the library against the linter.** These two artefacts were produced in the same
session and are mutually infeasible as written. Either the cap rises or the library needs a
"compressed" rendition per entry.

### 2.4 The material caps are already blown

`MATERIAL_CAP = 30` per 300 stagings, counted on `text_of` (which includes `setting`,
`lighting`, `style`, `props`, `elements[].detail`). Counted over the library:

| material word | settings / 360 | projected over 300 draws | cap |
|---|---|---|---|
| steel | 128 | ~107 | 30 |
| rubber | 95 | ~79 | 30 |
| glass | 63 | ~53 | 30 |
| stone | 50 | ~42 | 30 |
| stainless | 47 | ~39 | 30 |
| concrete | 47 | ~39 | 30 |
| plastic | 46 | ~38 | 30 |
| brass | 39 | ~33 | 30 |
| aluminium | 35 | ~29 | 30 |

`workshop` — a `CAP_ONE` term, cap **1** — appears in 12 settings. Faithful transcription
therefore throws `material-cap` and `generic-container-cap` ERRORs and blocks the run. This is
not hypothetical; it is arithmetic on the two files as they stand.

---

## 3. Is the colour-carrier constraint solved or hand-waved?

**Half solved. The question "can this domain carry hue H on a tracked object" is answered
per-entry with a named physical carrier, and 140 of 360 entries honestly null at least one hue.
That is real work. Three necessary conditions are missing, and each is checkable.**

### 3.1 There is not one measured colour anywhere in the library

```
hex colour codes in setting-library-v1.json : 0
OpenCV hue values                           : 0 (4 incidental mentions of the word)
```

The gates compare **OpenCV hue at ±12** (`generic_theme.py:57, 750`) against the abstract
track's own hue. The library speaks only in colour *names*. `answer-preservation-traps.md` T15
states the correct rule in its own words — ***"audit by measurement, not by name, because names
lie"***, citing the measured `Fabric054` 83%-red tartan and `Wood067` at V=55 — and the setting
library is entirely by name. **The library violates the trap catalogue written beside it.**

### 3.2 Hue 1 — cyan: the name drifts off the hue

Of the 253 entries declaring a cyan carrier, the carrier phrase says:

| word used | count |
|---|---|
| turquoise | **130** |
| cyan | 99 |
| teal | 12 |
| **no cyan-family word at all** | **9** |
| aqua | 3 |

Five sampled carriers: PLACE-25 *"a turquoise item — moulded polymer covers it honestly"*;
SELECT-50 *"a turquoise bookcloth"*; CONTACT-58 *"a turquoise-dyed float block"*; PLACE-46 *"a
turquoise sheet exists in some ranges; name it explicitly"*; **ROUTE-16 *"purple-blue flags
marking reclaimed water, the closest documented cyan in the code"***.

ROUTE-16 is a straightforward error: purple-blue is OpenCV ~125–140, i.e. blue/magenta, not
cyan 81–99. It will bind to the wrong track or miss `gate_first`'s ±12 window entirely. The
audit's headline *"cyan 253/360 = 70%"* is therefore an upper bound on a **word**, not on a
hue, and 130 of the 253 rest on "turquoise", which straddles the cyan/green boundary and needs
an actual value before it can be trusted.

### 3.3 Hue 2 — magenta: mostly honest, 15 unnamed

233/273 say "magenta", 15 "pink", 10 "fuchsia", **15 name no magenta-family colour at all**.
Two of the five sampled are physically weak for the gate rather than for the eye: CONTACT-53
*"a hibiscus or acidified butterfly-pea juice"* is a **translucent liquid** whose apparent hue
and saturation depend on depth and backlight — `gate_track.seed_colour` needs a stable cluster
≥15 Lab from the ground, and `colour_shift_lab ≤ 50` must hold across the clip. OPTICS-07 *"a
pink-magenta lacquered lamp"* is an **emissive source**, which is `BANNED_TREATMENT` territory
(an answer realised as light) and reads at low S / high V, the opposite of what
`abstract_state.object_mask` (S>60, V>60) and `gate_first`'s saturation ladder want.

### 3.4 Hue 3 — red: declared 349/360, and the declaration is free

Sampled carriers are all sound (*"a red-anodised puck"*, *"a red plant livery"*, *"a red flag,
the archetype"*). The problem is what 349/360 implies: **220 of 360 entries null nothing at
all** — 61% of the library asserts it can honestly carry every one of seven hues on a tracked
object. That is a strong claim made 220 times with no evidence beyond the authoring agent's
assertion, and a hue field where 97% of the answers are "yes" is not a filter.

### 3.5 The missing condition: the carrier is never checked against the GROUND

The gates do not ask "can this object be red". They ask whether the object's hue is separable
from the surface it sits on — `object_blobs` merges object and ground into one blob > `6 × A`
and `seed_colour` drops an object with no cluster ≥15 Lab from the ground plate
(PROHIBITION 4). **No setting records its surface hue in any machine-readable field**, and
`colour_carriers` never says "…except here, where the surface is already that colour".

Counted: **113 (setting, hue) pairs declare a hue CARRIED while that setting's own `surface`
prose names the same colour family.** That is an upper bound — some matches are a painted line,
not the dominant ground — but it is 113 desk checks that nobody has done, and at least one is a
confirmed collision:

> **CONTACT-21 "Snooker club bed"** — surface: *"worsted wool cloth stretched over slate, in
> tournament blue rather than the usual green"*. `colour_carriers`: green → *"the snooker
> green"*, blue → *"the snooker blue"*. A blue ball on blue cloth fails `seed_colour`
> separability and merges in `object_blobs`.

That the authors *can* get this right is shown by ROUTE-27 (reedbed), which honestly nulls
green because the surround is a uniform dark reed mass. The rule was known and applied
inconsistently.

**Verdict: hand-waved on three axes** — no measured hue, no saturation/value check, no ground
contrast check. Fix cheaply: add `surface_hue_opencv` and `carrier_hue_opencv` integers per
entry and reject any pair closer than 25.

---

## 4. Which families should be ABSTRACT-ONLY or HIGH-RISK before we spend money?

The map already flags **16 abstract-only-risk** families. The problems are (a) the list is
incomplete, and (b) **the list is being ignored by the allocation that already exists.**

### 4.1 The allocation spends 48 slots on families the map says not to stage

`docs/real-omni-v3/allocation.json` stats: `families 100, settings_assigned 264,
settings_leftover 96, families_short 35`. All **16** abstract-only-risk families
(`G-31 G-51 G-131 G-134 G-135 G-193 G-247 O-9 O-10 O-11 O-12 O-13 O-14 O-45 O-49 O-56`) have
been allocated three settings each — **48 of 300 slots, 16% of the campaign** — while 35 real
families run short and **96 settings sit unused**.

Worst case: **O-56**, whose own `staging_note` reads *"Raven 3×3 matrix; the matrix IS the
abstraction — the designated negative control."* It has been allocated three natural stagings.
Staging the designated negative control destroys the control, which is the one thing that lets
a uniform shift be told from a pipeline artifact.

### 4.2 Whole classes are abstract-only, and the library audit does not know it

Cross-tabulating `mechanic_class × natural_staging_difficulty`:

| class | families | difficulty split | what the setting-library audit says |
|---|---|---|---|
| **sequence-pattern** | 8 | **8/8 abstract-only-risk** | "pass" — 63 settings for 24 slots |
| **appearance-transform** | 7 | **6/7 abstract-only-risk**, 1 hard | **"FAIL (−6)"; ~6 new settings recommended** |
| **set-edit** | 7 | **7/7 hard** | "pass" — 101 settings for 21 slots |
| **geometry-drawing** | 11 | **10/11 hard** | co-owner of the largest deficit (−24) |
| optics | 2 | 2/2 hard | "FAIL (−3)" |

**The two foundation documents point the repair budget in opposite directions.** The audit's §4.4
recommends authoring ~45 new settings, six of them for `appearance-transform` — a class the
mechanics map says is 6/7 abstract-only. Meanwhile 24 slots of "passing" supply are reserved for
`sequence-pattern`, which is 8/8 abstract-only. Deciding scope first would free roughly **72
slots** (48 abstract-only + 24 sequence-pattern) and turn the audit's certified 48-slot Hall
deficiency into a surplus without authoring a single new setting.

### 4.3 Families the map under-rates, from its own measured columns

**`O-53` (clock) — flagged `easy`, should be ABSTRACT-ONLY.** Measured: `tracks {min 0, max 0,
median 0}`. The map's own caveat says 0 tracks means "no saturated colour". By RULE 5.4 every
`mover`/`vanisher`/`trail`/`beam` therefore `BIND_FAIL`s on all five samples, before an API
call. The answer is an hour-hand angle — a thin line, which PROHIBITION 2 skips (`is_thin`:
smaller bbox side <14 px or fill <0.35) and which drives `UNMEASURABLE`. It can only be a
`mark` family, and the project's own history says a VLM cannot read a clock face. `easy` is
indefensible.

**`O-52` (traffic light) — flagged `easy`, should be HIGH-RISK.** `staging_note`: *"colour IS
the answer, so signal colour semantics are untouchable."* That is in direct tension with the
whole colour-carrier layer, PROHIBITION 6 (never change a tracked hue) and the ground-contrast
rule: the two hues are fixed at red and green by the task, so no setting may recolour them and
the ground must clear both.

**`O-55` (rotation) — flagged `easy`, should be HIGH-RISK.** `tracks {min 253, max 429, median
347}`, `moving` median 308, `late_born` median 184. `gate_first` ANDs a hue/size/position check
over **every** gated element, and a `still`/`moving` match binds one Element per track. Hundreds
of sub-250 px pieces collide with PROHIBITION 8 (`MIN_BLOB_AREA = 250 px at 1024`). The note
calls it *"the strongest pretrained prior in the bench"* — that is an argument about the model,
not about whether our binder and gates can carry 347 tracks.

**`O-49` (87 tracks), `O-64` (74), `G-43` (64), `O-24` (64), `O-21` (58), `O-22` (51)** — the
same track-count pressure at lower severity. 12 of 100 families exceed 30 median tracks.

**43 families are `VARYING` with no hue present in all five samples**, so a hue-keyed bind is
illegal for all of them and every element must use `moving`/`largest_moving`/`still`/
`vanishing`/`late`. The rulebook states the rule (§5.2); no document lists the 43 families it
applies to, and getting it wrong yields `BIND_FAIL` on three of five samples rather than a
clean error.

**21 families are static scenes whose answer is a late-born mark** (`objects_moving` median 0,
`late_born` > 0). By RULE 6.9 these pass only as `mark`/`beam` families; anything else is
`UNMEASURABLE` on 100% of draws. Both `beam` families (O-18, O-19) are also the class with 3
usable domains for 6 slots.

### 4.4 Recommended pre-spend classification

- **ABSTRACT-ONLY (17):** the map's 16, plus **O-53**. Drop from the allocation; keep as
  negative controls. Frees 51 slots.
- **HIGH-RISK, pilot before scale (9):** `O-52` (colour is the answer), `O-55`, `O-49`, `O-64`,
  `G-43`, `O-24`, `O-21`, `O-22` (track-count and min-blob pressure), plus `O-19` (1 compatible
  setting in the whole library — see `unplaced`).
- **The 35 `families_short` entries in `allocation.json`** need their pools filled from the 96
  leftovers before any planning begins, or three variants cannot be written.

---

## 5. What would make the per-family planning phase fail? Top 5 risks

**R1 — The planner writes to the rulebook and every spec fails the linter.**
The rulebook is the document a planning agent will read; it predates `setting`, `lighting`,
`props`, `style`, `detail` and the entire linter. A spec written to RULE 1.1 has no `lighting`
(ERROR), no `props` (ERROR: 0 not in 3–5), no `element.detail` (ERROR per element), and long
`real` strings that corrupt `prompt_ground`. **This fails 100% of specs and is the single
highest-probability failure.** *Fix: re-derive the rulebook at `HEAD` and fold the linter's rule
table into §13, before any family is planned.*

**R2 — The library and the linter are mutually infeasible, and nobody has run one against the
other.** Median setting prose is 360 words against a 400-word hard cap that must also absorb
`abstract`, `motion`, `ground` and 55 words × n elements; `steel` appears in 128/360 against a
30-staging cap; `workshop` in 12 against a cap of 1. A planner transcribing faithfully is
blocked; a planner trimming to fit is silently deleting the VIPE detail the campaign exists to
add. *Fix: run `bench500_lint --ideation` over ten hand-built specs drawn from real library
entries and reconcile the caps before scaling. This costs no API spend and is the cheapest
de-risking available.*

**R3 — Scope is unresolved, and it is decided by two documents that disagree.** 48 of 300 slots
are allocated to abstract-only families (O-56, the designated negative control, among them);
the audit's repair plan funds `appearance-transform`, which is 6/7 abstract-only; `sequence-
pattern` holds 24 slots and is 8/8 abstract-only. Planning family-by-family against this will
produce 72 slots of work that should not have been done and will still hit the certified 48-slot
deficiency in `optics`, `geometry-drawing` and `annotation-marking`. *Fix: freeze the
ABSTRACT-ONLY list first; re-run `bench500_allocate` against the reduced family set.*

**R4 — Colour is specified by name and enforced by hue, with no bridge.** Zero measured colours
in 360 settings; 113 (setting, hue) pairs where the carrier collides with the setting's own
surface prose; cyan carried 130× by the word "turquoise" and once by "purple-blue". The failure
is not visible at planning time and not visible at lint time — it appears as `PLATE_FAIL` (no
blob of the element's hue in the size window, `generic_theme.py:1273-1287`) or as
`UNMEASURABLE` (`seed_colour` finds no cluster ≥15 Lab from the ground), i.e. **after the money
is spent**. *Fix: add integer OpenCV hue fields for carrier and surface, reject pairs <25 apart,
and make `bench500_validate`'s dry-bind check the ground/element hue distance it already has the
data for.*

**R5 — The shipped allocation already breaks the library's own uniqueness rule, and nothing
enforces it.** The audit defines `exclusion_group` as *"a campaign may use AT MOST ONE member of
a group across all 300 stagings"*. `allocation.json` violates it in **14 groups**:

```
XG-10 x3  G-174/PLACE-05, G-167/SELECT-11, O-58/READ-05   (same T-nut ply climbing wall)
XG-13 x2  O-10/OPTICS-13, O-10/OPTICS-49                  (SAME FAMILY, two "variants", one domain)
XG-01 x2  G-41/ROUTE-17,  G-51/READ-57                    (same lane-closure cone taper)
XG-02, XG-04, XG-06, XG-07, XG-08, XG-09, XG-14, XG-15, AG-04, AG-05, AG-08 x2 each
```

`XG-13` is the worst: two of family **O-10**'s three supposedly distinct variants are the same
limewashed brick wall with a hanging rail, described near-verbatim. `bench500_lint`'s
`domain-tag-unique` cannot catch any of these — the audit itself warns that *"a tag check is not
a duplicate check"* — and no other check exists. The campaign would ship, be reviewed, and
reproduce the owner's original complaint in miniature. *Fix: a corpus rule in `bench500_lint`
that reads `exclusion_group` from the library and errors on a second member; re-run the
allocator with the constraint.*

---

## 6. Smaller defects worth fixing while the above is open

- `generic_theme.py:1092-1095`: the `dark_walls` polish prompt is hard-coded O-39 language
  (*"keeping every wall, the floor, the token and the flag"*) and will be sent verbatim for
  every `dark_walls` family. The rulebook flags it as a "known wart"; it is a one-line fix.
- The audit certifies a ceiling of **252/300** fillable slots; the shipped allocator reports
  **264**. Neither document reconciles the two, so the true ceiling is unknown.
- `O-19` has **1** compatible setting in `allocation.json` (`n_compatible 3`, `got 1`). It
  cannot have three distinct variants under any assignment.
- 9 of 253 cyan carriers and 15 of 273 magenta carriers contain no colour word at all — they
  should be nulled, not counted toward coverage.
- Ideation-file fields `task_summary`, `answer_type`, `stageable`, `why_not` and spec fields
  `domain_tag`, `feasibility`, `answer_preserved_by`, `risks` reach no model. The rulebook says
  so for four of them; a planner should be told for all eight, because they are where an agent
  naturally puts its best writing.
