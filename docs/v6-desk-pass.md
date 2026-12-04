# v6 desk pass — the reasoning-prompt checklist over all 100 families (2026-09-10)

Applies `docs/reasoning-prompt-checklist.md` (D0 pre-screen, gates A1–A6, form B1–B5) to the
**v6** prompts (sha `9049cdac…`). Machine-readable results: `outputs/analysis/deskpass_v6/`
(`deskpass_v6_gates.json` one row per family with the deciding span per failing gate;
`v7_candidates.json`; `deskpass_agent_results.json` the 9 workflow-produced rows; the brief).
Page: the "v6 Desk Pass" artifact. Method: 9 rows from the workflow's gate agents before the
session cap, 91 by hand from the same packets; the adversarial referee layer has NOT run yet
(resume `wf_1b504a5e-9be` from cache when the cap lifts).

## Tally
| verdict | n | families |
|---|---|---|
| ALREADY_GOOD | 19 | G-13 G-14 G-15 G-16 G-17 G-18 G-31 G-32 G-35 G-44 G-48 G-131 O-10 O-15 O-16 O-17 O-19 O-47 O-83 |
| NO_REASONING_TO_INDUCE (D0 ≤ 1) | 53 | the rest |
| NEEDS_EDIT | 20 (+ O-1 restoration only) | G-12 G-27 G-45 G-46 G-51 G-133 G-134 O-4 O-7 O-8 O-12 O-13 O-14 O-21 O-23 O-24 O-29 O-31 O-45 O-75 |
| GENERATOR_CHANGE | 5 | G-11 (GT degenerate) O-1 (RGB values not frame-legible) O-18 (angle/index illegible) O-44 (action space false) O-52 (yellow-phase ambiguity) |
| UNVERIFIED | 3 | G-41 (max-cost constraint) G-165 (speeds) O-53 (B15 vs legibility) |

Gate failures: A5 18 · A4 17 (10 are unverified path tie-breaks) · A6 7 · A3 5 · A2 4 · A1 1.
**Families that change state on "is reasoning possible":** O-7, O-12, O-75 (A6), G-12,
G-51 (A4), O-24 (A5), O-45 (owner). O-1 cannot: its RGB triples are the leak and are measured
NOT frame-legible (sighted 0.2–0.4), so only its process clause is restored. Everything else in v7 is hygiene or restoration.

## Measured findings
- **G-45 broken in 1000/1000 rows** — `"Find the. Blue key … matching. Blue door."` (reorg
  stripped the colour and left the period) AND "showing the complete movement process step by
  step" deleted. In-Domain bench family.
- **O-7 broken in 998/1000 rows** — `"a unknown trapezoid becomes a unknown trapezoid"` (reorg's
  RGB→name mapping failed); the 2 working rows state the answer (blind 0.867). O-1: 894 rows keep
  RGB(…) triples in text, 106 rows read "black/dark" ("an RGB" is correct — an earlier article
  count was a scan false positive). G-27: 422 article defects ("a inventory" 373, "a order" 25,
  "a expense" 24; "a usage" is correct).
- **Reorg deleted task-process / invariant / stopping clauses (100% → 0% of rows) in 12
  families**: G-45, G-46, G-133, G-134, O-1, O-4 (v5), O-8 (v6), O-23, O-24, O-29, O-31,
  O-87 (outcome — correctly removed). v6 restored five others (G-35, G-41, G-48, G-131, O-15).
- **G-12 tie-break (local generator source):** legs render horizontal-first then vertical; equal-
  cost reward orders take the first found; no uniqueness filter → GT is one of several shortest
  paths; the leg convention is stateable as a 0-bit clause. Nine other path families unverified.
- **O-53 B15 conflicts with measurement:** the time was NEEDED on two legibility draws (sighted
  0.61 / 0.48); v6 deleted it. The sighted arm of blind_ab v5→v6 must confirm solvability.
- **O-8 B16 wording is wrong:** "at position C" names the given slot; the answer goes at "?".
- **Generators are gone from GitHub** (VBVR-DataFactory: 0 public repos; all URLs 404); only 5
  local clones (2026-02-16). See memory `think-gen-generators-taken-down`.

## v7 candidates (tiered; all substitutions; none deletes a process clause)
1. **Defect repair:** G-45, O-7, O-8, G-27.
2. **Restoration (principle 2):** G-46, G-133, G-134, O-1 (process clause; the RGB leak needs a
   generator change), O-4, O-13, O-14, O-21 (owner), O-23 (process clause only), O-24 (stop rule +
   "TOO FAR!"), O-29 (+ numbers, owner), O-31.
3. **Well-posedness (ADD):** G-12 leg convention; G-51 "The colors repeat in a fixed cycle." (owner).
4. **Leak/echo removal:** O-12 (transformation narrative + color_NNN IDs), O-75 (levels list →
   "as shown"), O-45 (rule-type name; owner; n=1 prior cost).

## Run order
1. Owner sign-off: O-8, O-21, O-29, G-51, O-45, O-53, O-12, O-75.
2. Build v7 with `apply_review_edits_v6.py` + `scripts/data/review_edits_v7/*.json` (tiers 1–2 first).
3. Resume the referee workflow from cache.
4. `blind_ab` A=v6 B=v7, two draws, live controls (G-2, G-14, G-34, G-26, O-19), sighted arm as guard; O-53 rides along.
5. Recover the leg convention for the 9 unverified path families by tracking the agent in GT videos.

## v7 BUILT AND PUBLISHED (2026-09-10)
All 21 rule files (`scripts/data/review_edits_v7/`) passed the engine (extended with
`allow_unchanged_rows` for the G-27 hygiene fix): **99,958 rows, 20,380 changed, 21 families, 0
refused, 0 new defects, max 666 chars; sha `11a7a6b8d34bbc28b16e62e3b1128ce9d47a251c6982918428f8e5b511dfe434`.**
Owner approved all eight owner-call items on 2026-09-10 ("make the fixes and re-upload"). Local
`outputs/v7/{metadata.csv,edit_report_v7.json,hf/}`; PVC `/outputs/vbvr-v7/Wan2.2-TI2V-5B/metadata.csv`;
HF `Kkuntal990/vbvr-thinkgen` + `xvreason/vbvr-thinkgen`: `main` = tag `v7`, `v6` and `v5` tags kept
(revert = `hf download <repo> metadata.csv --repo-type dataset --revision v6`). Not yet measured:
`blind_ab` A=v6 B=v7 and the training A/B. O-53's B15 (v6) still needs the sighted-arm check.

## 2026-10-06 — open items closed; v8 candidate
The seven GENERATOR_CHANGE / UNVERIFIED rows and the unverified tie-breaks were settled against
the per-clip generator parameters in VBVR's `metadata.parquet` (all 100 families) and, for the
grid routes, by tracking the agent in the GT clips. The referee layer ran over all 100 families
(`outputs/analysis/referee_v8/referee_findings.json`, one decision per family).

| family | desk pass | outcome |
|---|---|---|
| O-52 | GENERATOR_CHANGE | prompt fix: yellow turns red, switch at 0 (3,179 / 3,179 lights) |
| O-44 | GENERATOR_CHANGE | prompt repair: 90-degree rule false (2,489 / 2,499), goal is one closed loop |
| G-41 | UNVERIFIED | prompt fix: no cell twice (1000 / 1000); 4-28 route ties remain |
| O-53 | UNVERIFIED | reviewer's deletion stands: answer needs frame + offset only |
| G-165 | UNVERIFIED | no edit: answer is the image centre in every clip |
| O-18, G-11, O-1 | GENERATOR_CHANGE | no edit; reviewer approved; values not in the frame / task is leave-and-return |
| G-18 | A4 unverified | prompt fix: horizontal first (286 / 286) |
| G-13 G-14 G-15 G-17 G-31 G-32 | A4 unverified | measured, not stateable: generator search order |

v8 candidate = v7 + `scripts/data/review_edits_v8/` (12 families, 8,651 prompts, sha `681ab1c3…`);
details and the full referee tally in `experiments.md` (2026-10-06). Not published.
