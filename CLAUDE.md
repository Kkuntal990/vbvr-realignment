# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in
this repository.

> **Status:** run log in [`experiments.md`](experiments.md) — ⚠ entries dated before
> 2026-08-03 carry pre-re-score numbers and are **stale**; read
> `/outputs/eval/*.results.log` and the per-sample JSONs under
> `/outputs/tools/VBVR-EvalKit/evaluation_results/<run>/` instead. **Compute, never
> estimate.**
>
> **VBVR-Bench Overall:** base 0.3026 → full-FT 0.5791 → **LoRA r32 0.5866** → A14B
> dual-LoRA **0.6261**. The best result we have is **eval-time 32B plan text with zero
> retraining: 0.6212**. The family-clustered noise band is **±0.04** — a delta smaller
> than that is not a result.

## What this project is

`vbvr-realignment` (formerly `think-gen`; folder + GitHub repo renamed 2026-09-01) is the
**dataset side** of a research programme on **video reasoning** that uses a **video
generation model (WAN)** as the reasoning substrate. Data is the **VBVR dataset**
(arXiv:2602.20159). The programme's other half — **VLM→WAN conditioning**, the founding
idea adapted from arXiv:2603.22281 — was split into its own repo,
**`../think-gen-conditioning`** (GitHub `Kkuntal990/think-gen-conditioning`), on the same
date. The two repos share the cluster, the `/outputs` PVC, the VBVR data and the EvalKit
harness, and nothing else.

The work was organised into **three components**; the numbering is kept because the docs,
the run log and the memory files use it. Establish which one a task belongs to before
changing anything.

| # | Component | Status |
|---|---|---|
| 1 | **VLM→WAN conditioning** — a VLM's reasoning output conditions WAN | **moved to `../think-gen-conditioning`**; hidden-state route closed (negative), perception-text arm open |
| 2 | **Training-prompt revision** — rewrite dataset prompts to teach reasoning, not transcription | reorg A/B **inside the noise band**; additive de-leak v3→v5 built, 12 families confirmed de-leaked |
| 3 | **VBVR-Natural** — transfer the 500-sample VBVR bench into natural visual domains | **active build** (on the `natural-*` branches) |

### Component 1 — VLM→WAN conditioning (moved)

Lives in **`../think-gen-conditioning`** — its `main` is the former
`experiment/vlm-wan-conditioning` branch of this repo (that branch, its worktree, docs,
memories and Claude/Codex conversations were moved out on 2026-09-01; the branch no longer
exists here or on GitHub). **Do not do conditioning work here.** The two results the dataset
work still leans on: **injecting VLM hidden states is a measured dead end** (Run A 0.5350 <
plain LoRA 0.5866, with a demonstrably healthy connector), and the best VBVR number in the
programme is **eval-time 32B plan text with zero retraining, 0.6212**. Anything that trains
or evaluates a *conditioned* WAN belongs in that repo; anything that changes the *data* WAN
is trained or evaluated on belongs here. Shared-PVC rule: that repo stages its source to
`/outputs/think-gen-vlmcond-src`; this repo stages to `/outputs/think-gen-src`
(`launch_vbvr_eval.sh --src-dir <isolated>` when two evals run at once).

### Component 2 — Training-prompt revision

VBVR prompts often leak the answer (they narrate dynamics, script the procedure, or
state the outcome), so the model learns transcription instead of reasoning. This axis
rewrites them.

**The goal — read this before selecting any family.** The objective is a model that
**reasons better in general** after training on the revised corpus: reads the first
frame and works the problem. It is **not** to raise the score on the families we happen
to edit. Those are different objectives and they pull in opposite directions.

**So the endpoint is Out-of-Domain, not In-Domain.** The 50 OOD bench families are never
trained on, so they are the only evidence that revised prompts taught *transferable*
reasoning rather than a new family-specific pattern. An In-Domain gain on edited families
is equally consistent with the model just learning the new prompt style — it is not the
result we want, and on its own it is not evidence of reasoning.

**Consequences for family selection, which supersede any earlier ranking:**

- Select by **leak severity × share of the training corpus**, not by In-Domain bench
  headroom. A family whose prompts hand over the answer for 1,000 training clips matters
  even if its own bench score is saturated or it has no bench samples at all.
- **Not being in VBVR-Bench does not disqualify a family.** 6 of the 18 untouched
  Pure_Reasoning generators (G-12, G-14, G-17, G-32, G-132, O-8) have no bench samples;
  they still contribute training clips, and the endpoint is OOD transfer, not their own score.
- Coverage across *reasoning types* beats depth on any one family — generalization is the
  target, so the revision must span the leak, not chase a number.
- Prior headroom-ranked target tables (`docs/prompt-redesign-v2.md` "High-impact families
  first") are **retained only as a measurability annotation**, not as the selection rule.

**Where it stands.** `May-apple/VBVR-Reorganized` rewrote 27,719 of our 100k prompts
(59% of Pure_Reasoning, 0% of Instruction_Following). A byte-identical LoRA trained on
them scored **0.5927 vs 0.5866** on matched prompts — **+0.0061, inside the ±0.04
clustered noise band, i.e. not significant.** Additionally **71–112 of the 500 reorg
bench prompts describe a different instance than the video being scored**, so that eval
arm is broken and must be repaired before it is quoted.

**What is next.** An automated leak audit of the **18 Pure_Reasoning generators reorg
never touched** (the grid-pathfinding, graph-navigation and rotation blocks — precisely
our worst families). The audit unit is the **template, not the clip**: ~3,800 distinct
templates cover 100k clips, so a first pass is ~100 LLM calls.

**MEASURED 2026-08-17 — the leak is real, and reorg did not remove it.** Two probes, both
CPU/GPU-cheap, both reproducible (`scripts/probe/blind_solvability.py`,
`k8s/job-blind-probe.yaml`; results in `outputs/analysis/{pr_leak_capacity,blind_probe_v2}.json`):

1. **Leak capacity** (CPU-only, all 47 PR families): bits of instance information the prompt
   carries = entropy over distinct prompts within a family. **The reorg rewrite changed this
   by 0.00 bits in 27 of 29 revised families** (only O-23 −5.71 and O-13 −1.43 moved). It
   rewrote *wording*, not the instance parameters. This alone explains why the A/B was null.
2. **Blind solvability** (Qwen3-VL-8B, 4-way forced choice over final frames, 60/family,
   chance 0.25): **validated by zero-bit controls landing at 0.261** (G-131 0.233,
   G-133 0.217) — when the prompt carries no instance information, blind accuracy is at
   chance, as it must be.

   Confirmed leaks (95% CI lower bound above chance): **O-7 0.867**, **O-12 0.750**,
   **O-1 0.633**, **G-18 0.517**, **O-13 0.500**, **O-75 0.433**, **O-53 0.417**.
   At chance: O-8, and (uninterpretable, candidate frames near-identical) O-18, O-19.
   Not interpretable: O-52 (25% parse coverage).

   **Five of the seven confirmed leaks — O-7, O-12, O-1, O-13, O-75 — are families reorg
   already "revised".** Revised families mean blind 0.519 vs untouched 0.408. The
   sighted−blind gap is small everywhere (≈+0.10), i.e. these tasks are largely solvable
   from text as written.

   **Use the cheap metric to rank:** bits correlates **r = +0.68** with measured blind
   accuracy, so leak capacity ranks all 47 PR families for free — reserve the GPU probe for
   confirming the top of that list.

   Probe caveats that bound any re-run: report accuracy over **parsed** replies with
   coverage (scoring unparsable as wrong drove O-18/O-52 below the chance floor at
   `max_tokens=640`; 2048 fixed it), **balance the correct option across positions** (the
   model favours A and D), and **skip families whose candidate final frames are
   near-identical** (`distractor_distance < 2`) — they floor at chance for reasons unrelated
   to leakage.

**FIELD RECOVERY + LEGIBILITY, measured 2026-08-17 — the rewrite is now specified.**

- **Fields are recoverable without generator metadata.** `scripts/data/recover_prompt_fields.py`
  aligns a family's prompts token-by-token (whitespace kept, so a rejoin is byte-exact); any
  varying position is a slot. **100% byte-exact round-trip; 34/47 families on a single
  template** (the other 13 need the same alignment per token-count group). This clears the P0
  blocker — a field-level rewrite is buildable in place. **20 of 47 PR families have ZERO
  slots** (constant prompt): nothing per-clip to remove there, ever.
- **Which fields may be deleted** — `scripts/probe/first_frame_legibility.py` masks each slot
  and asks which of 4 real vocabulary values belongs in the blank, with and without the first
  frame. Verdicts in `outputs/analysis/prompt_edit_list.json`:

  | class | n | meaning | action |
  |---|---|---|---|
  | **FRAME_REDUNDANT** | 7 | high sighted, low blind, not repeated in text | **DELETE** — the frame carries it |
  | **SELF_REDUNDANT** | 19 | value appears **elsewhere in the same prompt** (93% repeat rate) | delete the duplicate; costs nothing |
  | **NEEDED** | 11 | unique in prompt AND unreadable from the frame (3% repeat) | **KEEP** — deleting breaks the task |
  | UNRELIABLE | 6 | parse coverage <0.8 (O-52) | re-probe |

- **The finding that changes the plan: O-1 and O-18 cannot be fixed by prompt surgery.**
  O-1's four RGB slots score 0.20–0.40 sighted and O-18's refractive index 0.20 — those values
  are *not* in the frame, so deleting them makes the task unsolvable even though they are what
  makes the prompt blind-solvable. Same for **O-53's clock time** (sighted 0.48 — a VLM cannot
  reliably read a clock face). These families need a **generator change that renders the value
  visibly**, i.e. Workstream 2, not a prompt edit. Do not delete a leaked field without its
  legibility verdict.
- Note the three redundancy types are distinct: *frame* redundancy (in the image), *self*
  redundancy (stated twice in one prompt — the single largest category), and *needed* inputs.
  Only the first two are safely removable.

**SCOPE RULE (owner, 2026-08-19): never edit a family VBVR-Reorganized already rewrote.**
Reorg is a human-verified rewrite; our work is strictly ADDITIVE, filling only the families the
human pass never reached. This is enforced in code — `apply_prompt_edits.py` diffs reorg against
the original and refuses any family reorg touched. O-7 (blind 0.867), O-13 and O-29 cleared the
evidence bar and were dropped for this reason alone.

**A SECOND NECESSARY CONDITION (owner, 2026-08-19): legible-from-frame is NOT sufficient.**
A field that does REFERENTIAL work stays even when the probe finds it redundant. O-8 names its
shapes as "A (trapezoid)" / "C (heart)"; the frame renders no A/B/C letters, so those
parentheticals are what bind each symbol to a shape in the picture, and deleting one also breaks
the parallel construction. O-8 was reverted for this reason after review. Before deleting a
cleared field, ask whether it is *describing* the scene or *labelling* it.

**REORG-V4 BUILT 2026-08-21 — `/outputs/vbvr-v4/Wan2.2-TI2V-5B/metadata.csv`, 16 families /
16,000 prompts.** v3's 11 plus G-1, G-12, G-25, G-40, O-36. **9 of 16 are confirmed de-leaks**
under the two-draw paired A/B; the rest are harmless housekeeping on families that were not
leaking. Mean paired blind delta for the new pair: **G-1 −0.283, G-25 −0.242** (sighted held at
−0.017 / +0.103). G-12 and G-40 read no change — G-12's blind was already measured at chance
(0.224 in the sweep, 0.220 in the A/B, a rare stable family). O-36 is UNRELIABLE at 0.72 parse
coverage but referentially safe (every block moves, so the colour selects nothing) and was kept.

- **O-30 was REVERTED**, and the reasoning generalises: parse coverage 0.72 made both its
  numbers uninterpretable, its sighted arm fell 0.148 (a hair under the damage flag), and the
  referential read was borderline going in — dropping the book colour leaves "Place each book",
  readable as every book INCLUDING the shelved ones. **An uninterpretable measurement is not a
  licence to ship a weakened reference.**
- **Running dose: 2,760 leak-clip equivalents = 2.76% of the corpus** (clips x how far blind
  actually fell). The "16 families / 16% of rows" framing overstates the delivered effect ~6x.

**REORG-V5 BUILT 2026-08-21 — `/outputs/vbvr-v5/Wan2.2-TI2V-5B/metadata.csv`, 26 families /
26,000 prompts (v4's 16 plus the 10 untouched-pool selections: G-39, O-37, O-34, G-143,
G-163, G-49, G-50, G-27, O-4, O-55).** Owner approved all 10, including O-55's relative
respec (verified 1000/1000: every clip is exactly a 180° rotation at constant elevation, so
"rotate 180° keeping elevation" is well-posed by construction despite the angles failing
frame legibility). G-163 is the first CONST_REWRITES entry — the only constant-prompt family
with a REPLICATED disclosure reading (+0.400/+0.424 across two draws). G-27 deletes the
layout clause ONLY ('LG'/'Beijing'/'Apr' are the instruction and stay). Verified: 99,958
rows, keys identical, changes confined to the 26 intended families, zero skips/defects, max
906 chars. **Acceptance `blind-ab-v5` (arm A = v4, arm B = v5) has a LIVE unchanged-prompt
control for the first time** — G-14, G-6, G-2 ride along byte-identical and must read 0.000.
Build notes: the fields index had to be regenerated `--all-classes` (the 47-family PR-only
index silently excludes IF families from PHRASE_EDITS), and phrase replacements may now be
callables (G-49/G-50 singular/plural). Report: `edit_report_v5.json`.

**DRAW 1 REPORTED 2026-08-21 (`blind_ab_v5.json`) — and the LIVE CONTROL READ NON-ZERO ON
BYTE-IDENTICAL PROMPTS: G-14 −0.133, G-2 −0.067, G-6 +0.017.** vLLM continuous batching is
not run-to-run deterministic (the arms batch different prompt sets; a 2048-token thinking
chain amplifies one numeric flip into a different letter), so **even a paired single draw
carries ~±0.13 non-prompt noise at n=60** — G-14 was labeled DE_LEAKED with zero text
changed. The two-draw protocol is mandatory for paired deltas too; `blind-ab-v5-rep` (seed
20260822) is the replicate. Draw-1 reads: **G-49 −0.217 and O-34 −0.217 de-leaked beyond
the control band** (G-49's shape count was expected to be G-138-class null — wrong again:
nothing upstream predicts); G-39 −0.117 / G-50 −0.100 / O-37 −0.100 marginal, awaiting the
replicate; G-143/O-4/G-27 no change; **O-55 blind 0.000 with sighted +0.117** (angles never
helped a blind reader; the relative respec is harmless cleanup and the sighted arm
improved). O-37's sighted −0.156 flag is the G-18-class artifact — verified 24/24 first
frames contain a lit light, so the colour is frame-visible in training. **G-27's blind
stays 0.93–0.97 after the edit**: its leak lives in the table-type word and the 'LG'-style
labels that ARE the instruction — intrinsically text-solvable, generator-side fix only.
**G-163 is an open owner call**: blind chance→chance as expected, sighted −0.300 = the
disclosure being removed a third time (+0.400/+0.424/0.300), flagged TASK_DAMAGED by a rule
written for slot deletions; goal==minimal means the instrument cannot prove the short
prompt poses the task, only the semantic read does. **OWNER DECISION 2026-08-21: KEEP —
all 10 v5 families ship as built.** v5 is the current dataset.

**REPLICATE REPORTED (`blind_ab_v5_rep.json`, seed 20260822): 4 of the 10 are CONFIRMED
de-leaks on two-draw means — G-49 −0.208, G-39 −0.200, G-50 −0.175, O-34 −0.175** (sighted
held in every case; O-37's draw-1 sighted flag did not replicate). **The control floor
finding: a byte-identical control's two-draw mean reached −0.120** (G-2 −0.067/−0.173 —
draw 2 alone labeled an untouched family DE_LEAKED), so the −0.10 DE_LEAKED bar is BELOW
the instrument's control floor: **call nothing confirmed under a two-draw mean of ~−0.15.**
O-37 (−0.117) is therefore suggestive-only, and v3/v4's G-146 (−0.117) is retroactively
demoted to suggestive — those runs' control was vacuous and could not see this floor.
Confirmed project dose ≈ 3,400 leak-clip equivalents ≈ 3.4% of corpus (v3/v4 eight
confirmed families + v5's four).

**REORG-V3 BUILT 2026-08-20 — `/outputs/vbvr-v3/Wan2.2-TI2V-5B/metadata.csv`.** **11,000 prompts
across 11 families** (G-18, G-16, G-137, G-138, G-146, G-162, G-19, G-22, G-30, O-25, O-3);
the other 88,958 rows are byte-identical to reorg. Supersedes v2 (G-18 alone, 1,000 prompts).
Review page: the `prompt-edits-v3` artifact. Report: `outputs/analysis/edit_report_v3.json`.

- **The 41-family legibility sweep** (`k8s/job-legibility-eligible.yaml`, results in
  `outputs/analysis/legibility_eligible.json`) covered every reorg-untouched family with at
  least one instance-varying slot — 10 PR + 31 IF, 88 field-slot pairs. Verdicts: 38
  REDUNDANT / 20 GUESSABLE / 14 NEEDED / 16 UNRELIABLE. **16 families cleared the strict bar,
  11 survived the referential check.**
- **Five cleared families were REFUSED**, and this is the second necessary condition doing its
  job: G-2 ("swap the **2nd** and 5th objects"), G-34 ("in the color order: **blue - brown -
  cyan - green**") and G-4 ("identify all **yellow objects**") each had a value the probe
  correctly found on screen but which IS the instruction — nothing in the frame says which
  pair to swap, in what order, or which colour to mark. O-53's clock time read 0.609 here
  against 0.476 in the earlier sweep, both straddling the bar. O-8 stays reverted.
- **G-16 blind read 0.500 in one draw and 0.217 in another — the "confirmed leak" claim is
  WITHDRAWN.** Same instrument, same prompts, two draws sharing 3 of 60 items, 95% CIs that do
  not overlap ([0.373, 0.627] vs [0.112, 0.321]). At 5.10 bits it sat under the old
  `--min-bits 7.0` rule and was never measured, which is still a reason to probe the tail —
  but its leak status is unresolved. G-43 reads 0.433 in its single draw; its field measured
  NEEDED regardless, so it cannot be fixed by deletion — generator change or nothing.

**⚠ THE BLIND PROBE'S PER-FAMILY NUMBER IS UNSTABLE ACROSS ITEM DRAWS — measured 2026-08-20.**
Its binomial SE (~0.065 at n=60) badly understates the real uncertainty, because the dominant
variance is WHICH DISTRACTORS were drawn, not sampling within a fixed item set. Demonstrated on
G-16 above; G-18 by contrast reproduced (0.517 → 0.567). **Every single-draw number in the leak
table below is therefore provisional**, including O-7 0.867 / O-12 0.750 / O-1 0.633 / O-13
0.500 / O-75 0.433 / O-53 0.417. Before quoting one as a result, repeat the draw or fix the
item set. This does NOT touch `blind_ab` deltas, which are paired on identical items — the
paired design is now empirically necessary, not merely prudent.
- **O-52 is out of scope for this instrument.** Parse coverage failed at 640, 2048 AND 3072
  thinking tokens (0.57/0.43 at 3072). Stop retrying it.
- **Apply edits as PHRASE rules, not slot edits, whenever template dominance is below 1.0.**
  Token alignment recovers one variant at a time: G-16 at 0.55 dominance and G-30 at 0.82
  would have left 451 and 180 rows unrewritten. Every rule must match or the row is skipped
  and counted — which is how 232 G-137 rows (an enumeration missing "triangle") and 184 G-30
  rows ("a horizontal bar chart" is two words) were caught before shipping.
- **Verified:** 99,958 rows, identical keys, changes confined to the 11 intended families,
  zero rows skipped, zero new defects, **500 pre-existing defects repaired** (G-137's
  "a ellipse" ×350, G-30's article ×150), max 906 chars.
- **G-146 and O-3 are marginal** and flagged as such on the review page (0.68 sighted against a
  0.60 bar; blind 0.435 against 0.45, at n=25 where SE ≈ 0.10). Applied because they cleared
  the bar set *before* the run — dropping them after seeing the numbers is post-hoc selection.
Built by `scripts/data/apply_prompt_edits.py`; report in `outputs/analysis/edit_report.json`.
Review page (frames + prompt history): the `prompt-edits` artifact.

- **Grouped masking was required first.** Masking one occurrence of a repeated value lets a
  blind reader copy it from the other (blind hit 1.000 on those slots), so frame legibility
  was unmeasurable for the five worst-leaking families. Masking **all** occurrences dropped
  blind to 0.12–0.52 and cleared **13 slots** under a strict bar (sighted ≥0.60, blind ≤0.45,
  gap ≥0.30, coverage ≥0.80). `--use-groups` on the legibility probe.
- **Edits are substitutions, never deletions.** Deleting a token from "a filled {0} first
  becomes" yields "a filled first becomes" — reorg's exact defect class. Two further traps
  the validator caught: slot values **carry trailing punctuation** (`arrow;`, `k=2.85.`), so a
  naive replacement welds sentences together; and removing an adjective strands the article
  ("a end square"). Both are handled; the article fix also repaired **1,438 pre-existing
  `a unknown` defects** in O-7.
- **The validator refuses bad rewrites rather than shipping them.** G-16 was dropped outright
  (three colours listed against two recovered slots, 3 template variants at 55% dominance —
  alignment untrustworthy). O-75 slots 24/28 cleared but have no safe generic replacement in
  a 28-slot measurement list; left untouched.
- **Verified:** 99,958 rows, identical keys, changes confined to the 5 intended families, zero
  new defects, max 915 chars (well inside the 512-token umT5 budget).
**ACCEPTANCE TEST PASSED FOR 7 OF THE 11 EDITED FAMILIES — 2026-08-20, two independent draws**
(`outputs/analysis/blind_ab.json`, `blind_ab_rep.json`; seeds 20260817 / 20260821). Mean paired
blind delta, before → after: **O-25 −0.533, G-137 −0.442, G-19 −0.367, G-18 −0.317, G-22 −0.292,
G-30 −0.167, G-146 −0.117**, with the sighted arm holding in every case (−0.03 to +0.12, except
G-18 at −0.138). Per-family deltas agree across draws to within 0.000–0.150. The other four —
G-16, O-3, G-138, G-162 — show **no de-leak; their prompts were not leaking in these draws**, so
those edits are harmless housekeeping, not fixes. Say so; do not present 11 edits as 11 wins.

- **G-18's first-draw TASK_DAMAGED flag was a threshold artifact.** It read DE_LEAKED on the
  second draw, and the frame was checked directly: exactly one square contains the agent, so
  "the start square (containing a circular agent)" stays unambiguous and the task is well-posed.
  The sighted drop is the probe's forced-choice format losing a candidate-matching shortcut that
  has no analogue in training, where WAN generates from a first frame with no candidate set.
  **`sighted_delta <= -0.15` is a flag to inspect the frame, not a verdict.**
- **The unchanged-prompt control was VACUOUS in both runs** — the edit touches 100% of each
  edited family's rows, so no within-family byte-identical subset exists and `control_delta` is
  set to 0.000 by construction, which is not evidence. Given this control is what caught the
  reorg GPU artifact, a control that silently degenerates to a constant is worse than none.
  **Add unedited families to any future acceptance run so it is live.**
- **The acceptance test must be PAIRED, not a re-run** — `scripts/probe/blind_ab.py`,
  `k8s/job-blind-ab.yaml`. Re-running the standard probe against new metadata reseeds its
  sampling and compares different clips with different distractors: the same class of error
  that made the reorg OOD "+0.059" a hardware artifact. blind_ab holds clips, candidate
  frames, positions, seed and model load fixed and swaps ONLY the prompt text. Four arms —
  blind_a/blind_b and sighted_a/sighted_b; the sighted arm is the guard (if it falls with the
  blind arm the rewrite removed the TASK, not the leak), and byte-identical rows are carried
  as an unchanged-prompt control that must read 0.000. **Until it reports, v3 is an
  unvalidated rewrite, not a result.**

**CONSTANT-PROMPT FAMILIES NEED A DIFFERENT INSTRUMENT — `scripts/probe/constant_prompt_disclosure.py`.**
30 of the 71 reorg-untouched families emit a byte-identical prompt for all 1,000 clips: 0 bits,
blind solvability at chance by construction, no slots to mask. Three arms, first frame present
in all of them: `minimal` (no task text) → `goal` (a goal-only rewrite, recorded in the report)
→ `full` (the shipped prompt). `spec_value = goal − minimal` is legitimate; **`disclosure =
full − goal` is the removable part** — the text doing the reasoning for the model.

- **The first run was invalid and its numbers must not be quoted.** The `minimal` arm scored
  **0.83–1.00 on 12 of 21 families**: with a 60-clip distractor pool the nearest sibling scene
  is still visibly different, so the right final frame was picked by matching static content
  and there was no headroom left for the prompt. `spec_value` came out *negative* almost
  everywhere, which is the signature. Fixed with a 300-clip pool, a recorded `first_frame_gap`
  validity column, and a hard **CEILING** verdict at `minimal ≥ 0.70`.
- **The rewrite pass needs 8192 thinking tokens.** At 2048 it failed on 27 of 30 families —
  including G-51, whose entire prompt is 39 characters — and each fallback silently made
  `goal == full`. Parse the WHOLE reply (a truncated thinking block never closes `</think>`),
  take the LAST marker match, anchor the rewrite to its own line, and abort if more than a
  third of families fall back. **This is the 512/640-token cap failing a third time.**
- Families whose prompt is already goal-only get a byte-identical override on purpose — they
  are null controls, so `outputs/analysis/goal_overrides.json` is honoured over the
  "identical means failed" heuristic.

**VERDICT ON THE CONSTANT-PROMPT ROUTE (2026-08-20): the discriminator is the wall, and a
deeper pool does not fix it.** Raising the distractor pool 60 → 300 moved the mean minimal arm
by **−0.015** (0.753 → 0.738) and left the ceiling count unchanged at **12/18** matched
families. The ceiling is intrinsic to drawing distractors from OTHER CLIPS: a randomly
generated scene has no near-twin at any pool depth, so the correct final frame stays
identifiable by scene matching. Final tally over 25 families: 13 CEILING, 5 UNRELIABLE, 7
interpretable — and **3 of those 7 are internally incoherent**, with a goal-only arm scoring
*below* the no-prompt floor (`spec_value` negative), which a goal-preserving rewrite cannot
legitimately do. Net actionable output: **G-163 discloses (+0.400, coherent)**; O-38, G-199 and
G-132 read clean/null. Everything else is unmeasured, not measured-and-null.

**What the constant-prompt families actually need** is a discriminator built from
*counterfactual outcomes of the SAME first frame* — render the same initial scene under a wrong
rule and use that as the distractor. That is a generator build, not a probe parameter, and the
VBVR generators are public (150 MIT repos, see `docs/dataset-realignment-plan.md`). Do not
spend more GPU hours tuning this probe's sampling; it has been tuned twice and the second
attempt is a measured negative. Results: `outputs/analysis/const_disclosure_v2.json`
(v1 is invalid — see above — and is retained only as the before-picture for the pool comparison).

**GOAL-ARM RECHECK (2026-08-21, `const_disclosure_recheck.json`, n=60, fresh draw) settles
the four non-CEILING DISCLOSING families.** **G-163 is confirmed on a second independent
draw: disclosure +0.424** (was +0.400) with goal == minimal — the only replicated
constant-prompt rewrite target; its hand goal arm is the shipping candidate. **G-13 is
NULL** — its v2 "+0.19" was entirely an auto goal arm that misplaced the agent and stated
no task; repaired, min/goal/full read 0.41/0.37/0.36. **G-8 is CLEAN** (spec +0.10,
disc −0.12). **G-32 is UNMEASURABLE by this instrument**: the same hand-authored goal text
scored 0.25 below the no-prompt floor on both draws — prompted, the model attempts path
reasoning and fails; unprompted it scene-matches. Do not read a disclosure number for G-32
or its sibling G-31.

**How to measure it — non-negotiable, all learned the hard way (2026-08-14).**

1. **Check the intervention directly, before any training.** "The prompt leaks the answer"
   is a property of the prompt set: measure **blind solvability** (answer the task from the
   prompt alone, no first frame) before vs after revision. Hundreds of samples per family,
   tight error bars, no training, no run-to-run noise. This is the only part of the claim
   that is cleanly measurable, and it must be shown first.
2. **Primary endpoint = OOD mean**, family-clustered bootstrap over the 50 OOD families.
   In-Domain is a secondary/diagnostic read, never the headline.
3. **Both arms must be generated on the SAME GPU type.** Identical prompt + seed +
   checkpoint on H100 vs A100 moves a sample's score by up to **0.29**, and produced a
   spurious **+0.06 OOD "effect"** in the reorg comparison. Pass `--gpu-type` explicitly
   and record it.
4. **Carry an unchanged-prompt control subset.** Samples whose prompt is byte-identical
   across arms must score **exactly 0.000** difference. When that control read +0.060 it
   invalidated the entire OOD result. It costs nothing and it is the only check that
   catches generation artifacts.
5. **Pin the EvalKit version** (SHA + `cv2`/`numpy`) in the results JSON. A one-line scorer
   change moved the headline +0.0162, 2.7× the effect being interpreted.
6. **Know the resolution before running.** Per-family training-run noise is **±14 pp**
   (measured on families whose data never changed). MDE80 ≈ **4.4 pp** over 100 families,
   **5.6 pp** on OOD-50. A revision touching a handful of families cannot clear that bar —
   so revise **at scale** (all leaking PR families) or expect an unreadable result.

Docs: `docs/dataset-realignment-plan.md` Part 6 (audit design),
`docs/vbvr-prompt-leak-comparison.md`, `docs/prompt-redesign-v2.md`. Skill:
`vbvr-prompt-redesign-v2`. Code: `scripts/data/prepare_vbvr_reorg.py`.

### Component 3 — VBVR-Natural (active)

Transfer the **500-sample VBVR bench into natural visual domains** — same reasoning
problem, same latent state, same answer, re-staged in a domain WAN's pretraining covers
(billiards instead of an abstract bouncing dot; a hedge maze instead of a grid). Each
natural item is an **item-matched twin** of its abstract original, which is what makes
the set an instrument rather than just more test data.

**Where it stands.** The Blender renderer
(`scripts/themes/render_real_variants_blender.py`) covers **14 families**, reconstructing
paths, reflections, refraction rays, maze solutions and topple angles **analytically from
the stored latent state** — so answer preservation is by construction, never estimated
from pixels. The original five: **G-12** (collection/navigation), **O-15**
(collision/bouncing), **O-17** (subtractive colour), **O-18** (refraction), **O-39**
(path planning). Plus **eight Out-of-Domain annotation families** — G-167, G-218, O-65,
G-147, G-161, G-168, G-169, G-217 — and **O-24 dominoes**, the first side-view family and
the first whose answer is a physical outcome.

**The framing correction that governs family choice: of the original five, only O-39 is an
OOD bench family.** G-12 and O-17 are not bench families at all; O-15 and O-18 are
In-Domain. The endpoint is the OOD mean, so 4 of those 5 cannot move it. The eight
annotation families are all OOD and each clip twins an actual bench item. O-24 is
In-Domain — it buys domain variety and a physical answer type, not endpoint movement.

**Where the latent state comes from**, in descending order of trust: the generator repo (5
families — only those were ever mirrored); the bench's own `metadata.json` (G-167, G-218,
O-65); or a parse of the abstract frames that is **verified by round trip**
(`scripts/themes/recover_bench_state.py`) — recompute the answer from the parsed state and
compare it to where the generator drew its own marker. That catches a parse which finds the
shapes but mis-ranks them, which pixel similarity would not. Measured **0.00–1.60 px** for
G-217/G-168/G-161/G-169 against a 25 px rejection bar; G-147 is checked by answer identity
because a triangle's centroid is not its marker's centre.

**Verification, on the grader's own detectors** (`scripts/themes/verify_annotation_families.py`):
105 annotation clips at **max 2.86 px / mean 1.15 px** against EvalKit's 30 px bar; O-24
**20/20** two independent ways (manifest physics, and per-domino first-vs-final change
detection that needs no segmentation). Three rules learned the hard way, all reusable:

- **Verify through the codec.** A marker ring at tube = 0.17× radius is ~6 px wide and
  h264 chroma subsampling **severs the loop** — red pixel count barely moves (1005 vs 977)
  but the contour area EvalKit scores collapses from 4059 to slivers of 340/270. An
  uncompressed probe passed it 5/5. Judge on `first_frame.png`/`final_frame.png`, which are
  extracted from the encoded mp4, never on `probe_*.png`.
- **Red-keyed detectors survive natural staging; "any saturated pixel" detectors cannot.**
  O-65's gate fails two opposite ways — a saturated ground becomes the largest contour, and
  a genuinely neutral one over-segments each figure into head/ears/muzzle. Read its answer
  from `key_points_pixels`, and anchor to the instrument's own floor (the stock detector
  finds only 4 of 5 animals in its own abstract GT).
- **Audit materials by measurement, not by name** (`scripts/themes/audit_material_hazards.py`).
  `Fabric054` is an 83%-red tartan and put a decoy under G-161; `Wood067` measures V=55 and
  renders near-black — a dark albedo cannot be rescued by `tint`, which multiplies.

**Selection bias, named by the owner 2026-08-30.** Ranking families by *evaluator
transferability* silently selects for one visual form: a static scene whose answer is a
drawn annotation. Eight families built that way had no motion at all. Balance measurability
against domain variety.

Renders are structurally correct; realism is still asserted rather than measured.

The later VACE smoke uses `Wan2.2-VACE-Fun-A14B` on 10 matched families × 5 natural
first-frame variants. It improves surface realism but often changes identity, colour,
geometry, or static scene content. A fail-closed construction gate now lives at
`scripts/themes/gate_natural_transfer.py`; its first diagnostic reads **2 ACCEPT / 13
REVIEW / 35 REJECT** over those 50 clips. Only rigid-object semantic adapters (`O-15`,
`O-32`, `O-62`) exist so far; unsupported semantics remain `UNMEASURABLE`, never pass.
The JSON/HTML audit and rendering redesign are documented in
`docs/natural-domain-quality-gate.md`. This gate is pre-EvalKit validation and does not
change the benchmark's reasoning criteria.

**Scope reality, corrected by measurement 2026-08-28 — the themeable set is 22 families /
110 items, not 34 / 170.** The larger figure counted names from
`docs/family-classification.md` that are not bench families at all: 16 of the 38 do not
appear in the bench, G-12, O-17 and O-8 among them. Worse for the endpoint, **21 of the 22
survivors are In-Domain**, so the themeable set as classified cannot move the OOD mean —
which is why the OOD annotation families above matter more than their visual monotony
suggests. Ship intrinsically abstract families as abstract-only negative controls, and
re-adjudicate Group D on a *feasibility* axis before freezing scope.

**Unfinished:** realism (measured, not asserted); matched natural GT videos; a
natural-domain EvalKit detection layer (criteria and weights **unchanged**) and its
validation battery; then the paired runs. **First close two gaps:** no T3 predicted-null
family (add `O-8`) and no recolour control arm — without both, a uniform shift cannot be
told from a pipeline artifact.

Plan + survey: [`docs/natural-domain-transfer-plan.md`](docs/natural-domain-transfer-plan.md) ·
`docs/natural-domain-quality-gate.md` · `docs/family-classification.md` ·
`docs/dataset-realignment-plan.md`.

## Metric

The headline number is **VBVR-Bench `mean_score`** (In-Domain / Out-of-Domain / Overall)
from the authors' rule-based **VBVR-EvalKit** — *not* FVD/VBench, which are supplementary.
`run_evaluation.py` passes `task_specific_only=True`, so **only the task-specific rule
score reaches our `mean_score`**; the 5-dimension blend (first-frame 0.15 / final-frame
0.35 / temporal 0.15 / visual 0.10 / task 0.25) is a path we do not use. See
[`docs/eval-metrics.md`](docs/eval-metrics.md).

Two traps, both burnt us: EvalKit's ceiling is **~0.92, not 1.0** (feeding GT back scores
0.9214), and **86 of 100 evaluators hardcode colour** — exactly what Component 3 must work
around. Scores are **not comparable across visual domains**; anchor each to its own floor
and ceiling.

## Stack

**DiffSynth-Studio** is the only de facto WAN trainer (LoRA + full FT, ZeRO, FP8, offload).
`ms-swift` and `verl` **cannot** train WAN — LLM/MLLM-only; ms-swift stays right for the
*VLM* side. Baseline **Wan2.2-TI2V-5B** full-FT/LoRA (fits full FT on 4×A100-80GB, and is
the VideoRLVR RL base); **Wan2.2-A14B** is LoRA-only under this budget. RL later via
DanceGRPO / VeRL-Omni. Details: [`docs/wan-stack-research.md`](docs/wan-stack-research.md) ·
[`docs/wan2.2-architecture.md`](docs/wan2.2-architecture.md).

## Cluster & infra (Nautilus)

**Namespace `svcl-self-improve`** — every `kubectl` command needs `-n svcl-self-improve`.

### Storage

PVC **`think-gen-outputs-pvc`** (`rook-cephfs`, RWX, 5000Gi) at **`/outputs`**:

- `/outputs/models/<model>/` — HF-prefetched WAN weights, loaded via `--model_paths`
  (**never** a runtime modelscope pull: ~1.5 MB/s and ranks deadlock on its cache lock).
- `/outputs/vbvr/` — train clips `<gen>/<task>/<sample>/ground_truth.mp4`;
  `Wan2.2-TI2V-5B/metadata.csv` is the balanced 100k (**`video,prompt`**; ~5% of prompts
  contain newlines → parse with a real CSV reader, never `cut`).
- `/outputs/vbvr-bench/` — the 500-sample eval set · `/outputs/checkpoints/<run>/` ·
  `/outputs/eval/<run>/` · `/outputs/tools/VBVR-EvalKit/` · `/outputs/think-gen-src/`.

Secrets present in-namespace: `hf-token`, `wandb-api-key`, `openai-api-key`,
`ghcr-secret`.

### GPU scheduling

- **A100** — request `nvidia.com/a100`, **priority 0 / NO `priorityClassName`**, pin
  `nodeAffinity nvidia.com/gpu.product = NVIDIA-A100-SXM4-80GB` (**SXM4 only, no PCIe**).
- **H100** — the one exception: `priorityClassName: opportunistic` **(H100 only, never
  elsewhere)** + `nvidia.com/h100` + `NVIDIA-H100-80GB-HBM3`.
- **Eval/inference** — generic `nvidia.com/gpu` on A6000/A40/L40S; outside the A100
  quota, schedules easily.
- **NEVER add `tolerations:`** (admin policy 2026-06-26) — tolerating `nautilus.io/issue`
  lands pods on broken nodes. Target nodes via affinity.
- **NEVER kill a running 4×A100 job to test a config change** (owner rule). We have an
  effective 8-A100 budget and cannot preempt at priority 0; use the sibling
  `k8s/job-wan-ti2v-5b-test.yaml` on the other 4 GPUs. Likewise **never kill training
  pods to test resume logic** — validate on organic failures; monitors are observe-only.
- Preemptible ⇒ checkpoint often and support resume
  (`THINKGEN_RESUME_MODE=bitexact`, 11G exclude-frozen state).

### Job launch idiom

Base image `pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel`. Each job: `apt-get install -y
git ffmpeg libgl1` (**the image has no `git`**) → clone + `pip install -e`
DiffSynth-Studio → `pip install deepspeed librosa` → `pip install -e
/outputs/think-gen-src` → load local weights via `--model_paths` → train/generate, teeing
to the PVC. Use `set -e` **and `set -o pipefail`** or a failed command hidden behind
`| tee` reports success. Config via `${VAR:-default}`; deploy `kubectl apply -f k8s/…`.

think-gen is **staged on the PVC, not cloned in-pod** (private repo, no in-pod git auth).
Re-stage after any code change:

```bash
git -C <repo> archive --format=tar HEAD | kubectl exec -i think-gen-jupyter \
  -n svcl-self-improve -- sh -c \
  'rm -rf /outputs/think-gen-src && mkdir -p /outputs/think-gen-src && tar -x -C /outputs/think-gen-src'
```

Training reads clips from **node-local NVMe** (`/localdata/vbvr`, staged at startup):
cephfs collapses on per-step random reads of 100k tiny clips. Train square
(`HEIGHT=WIDTH=384`, `NUM_FRAMES=209` — an upper cap, so every clip trains at native
length); **eval generates at each bench sample's native resolution and GT frame count**
(`HEIGHT=WIDTH=NUM_FRAMES=0`). Never reuse 480×832/49 — it crops and stretches.

### Helper pods

- `k8s/pod-monitor.yaml` (**`think-gen-mon`**, 1 CPU / 2Gi, **no GPU**) — monitoring,
  counting, PVC reads. Use this for `ls`/`cat`/`wc`; never a GPU pod.
- `k8s/jupyter-dev.yaml` (`think-gen-jupyter`, one A6000) — data prep, staging, model
  prefetch, video decode. **Delete when idle.** Use `kubectl exec -i` when piping a
  heredoc to `python -`, or stdin is silently dropped.
- Bare pods are capped at 16 cores / 32 GB by the Nautilus admission webhook (Jobs exempt).

## How to run

```bash
# Local dev
uv sync --extra dev
ruff format src tests scripts && ruff check src tests scripts
uv run pytest tests -v

# Cluster (namespace svcl-self-improve)
kubectl apply -f k8s/job-wan-ti2v-5b-lora.yaml       # 4xA100, VBVR LoRA r32
scripts/eval/launch_vbvr_eval.sh --name <run> [--dit PATH | --lora PATH] \
    [--gpu-type a6000|gpu48|a100|h100] [--shards N] [--prompt-map CSV]
```

One-time bootstrap (PVC, helper pod, source staging, HF weight prefetch, VBVR download,
balanced 100k `metadata.csv`) lives in the **`cluster-setup`** skill. Training-run health
watching lives in **`/monitor-think-gen-training`** (observe-only).

Training defaults: lr 1e-5, 1 epoch (~25k steps on 100k / 4 GPU), `dataset_repeat 1`,
**per-GPU batch fixed at 1** in DiffSynth (scale via `GRAD_ACCUM`), **ZeRO-2** (ZeRO-3
resume is broken), `SAVE_STEPS=500` + clean-resume, `--dataset_num_workers 8` with spawn
context, CPU 24 / mem 64Gi (the loader is ffmpeg-decode-bound, not compute-bound).

## Conventions

- `uv` + `ruff` + `pytest`; all settings in `pyproject.toml`. Run `ruff format` then
  `ruff check` over `src/ tests/ scripts/`.
- `k8s/` manifests · `scripts/` helpers · `docs/` deep dives · `experiments.md` run log.
  Tracking differs by branch: on `main`, `.gitignore` ignores `CLAUDE.md` and `.claude/`,
  only the six baseline docs are committed and the dataset docs are local, untracked
  copies of what the `natural-*` branches commit; the `natural-*` branches add
  `AGENTS.md` and `docs/` to `.gitignore` yet keep `CLAUDE.md`, `AGENTS.md` and `docs/`
  force-tracked and committed.
- Imports stdlib → third-party → local, alphabetised. Type hints on every param and
  return. Google-style docstrings. `snake_case` / `PascalCase` / `UPPER_SNAKE_CASE`.
  `logging.getLogger(__name__)`. Entry points end with `if __name__ == "__main__":`.
  `@dataclass` for structured results, with `to_dict()`.
- **After each run, append to `experiments.md`**: final metrics, what worked / what
  failed with root cause, artifacts (output dir, wandb run, k8s YAML, commit). Note only
  diffs from the prior run's config.
- **Before comparing two runs, annotate provenance** — planner scale, train-vs-eval-time
  intervention, pre/post-cv2-repair scoring. Differencing arms that differ in more than
  the intervention has already manufactured one false finding here.

## Sibling repos

- **`../think-gen-conditioning`** — the VLM→WAN conditioning half of this programme (see
  Component 1 above). Same cluster / PVC / data / EvalKit; separate code, docs, run log and
  memory. GitHub: `Kkuntal990/think-gen-conditioning`.
- `../vlm-self-reflection` (SFT, ms-swift) and `../vlm-self-reflection-RL` (GRPO) — useful
  precedent for the VLM side and cluster mechanics, but WAN is a flow-matching diffusion
  DiT so the training loop and toolkit differ entirely. This repo is **not** part of their
  SFT→RL pipeline.
- Worktrees of this repo: `../think-gen-natural-alt` (branch `natural-alt-route`) and
  `../think-gen-natural-domain-gates` (branch `natural-domain-gates`); their `outputs/` and
  `.venv` are symlinks into this checkout. (Folder names predate the rename.)
