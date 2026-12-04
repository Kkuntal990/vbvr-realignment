# Quality gate 1 — A100 checkpoint campaign (pre-registered 2026-11-27)

Written **before** any automatic score or reviewer label was read. Changes after that point are
recorded as amendments with a timestamp, never edited in place.

**Scope.** Abstract twins generated so far by the first two campaign checkpoints:
`wan-vbvr-step6252` (108 videos) and `ltx-vbvr-step6252` (63 videos), run
`outputs/natural-ckpt-campaign-a100-20261126`, gate folder `gate1/`. Natural domains
(Blender/photoreal) are out of scope for gate 1; they are scored by the natural adapters
and get their own gate once real correct predictions exist.

**Question.** (a) Is the generation + scoring pipeline sound? (b) Do the automatic scores
agree with careful visual inspection of the same videos?

## What the literature does (checked 2026-11-27, primary full texts)

| Source | Validation unit | Result | Limit for us |
|---|---|---|---|
| VBVR, arXiv:2602.20159v4 §4.2, Fig. 3, App. C.2 | model win ratios, 9 models, pairwise + 1–5 Likert | Spearman ID 0.9333, OOD 0.9833 | model-level only; says nothing per item |
| VBVR-Pro, arXiv:2608.26105v2 §3.3, Fig. 6, App. D.1 | per instance, 100 tasks × 28 model pairs, 10 raters per pair | scorer per-vote agreement > 0.60 vs human ceiling 0.77; GPT-5.5 0.54, Gemini-3.1-Pro 0.52; score ≤ 0.5 = failure | run on VBVR-Pro-Bench data, not the VBVR-Bench items our `hybrid` backend scores |
| local `VBVR-EvalKit-natural/vbvr_pro_bench/VALIDATION.md` | GT / static / wrong-instance controls, 5 per task | 73 tasks use the Pro scorer, 27 keep v1 (9 because Pro accepted wrong answers on v1 data) | controls on references, never on generated videos |
| V-ReasonBench, arXiv:2511.16668v1 §4.3 | binary pass/fail, 120 videos per task, 6 examiners | 97.09 % accuracy | no inter-rater agreement |
| WorldReasonBench, arXiv:2605.10434v1 §4.3, App. H | ≥ 2 raters per video, identity hidden, order shuffled | Krippendorff α 0.744; stratified 300-item audit κ 0.78 | QA metrics, not task rules |
| VideoPhy, arXiv:2406.03520v2 §3.2 | 3 raters, majority vote, binary | rater agreement 70–75 % | physics judgments are subjective |
| T2VHE, arXiv:2406.08845v4 Table 2 | rater training study | untrained raters α ≈ 0 | rubric + training matter |

Conclusion: **no published study validates per-item scores on our data.** VBVR's alignment
is model-level; VBVR-Pro's item-level study covers different data; VLM judges agree with
humans less than the Pro scorer does and are inconsistent across re-runs (Pro §3.1). The gate
therefore measures item-level agreement directly, and treats AI reviewers as candidate
labels anchored by an owner spot-check, not as ground truth.

## Part A — pipeline soundness (deterministic)

1. **Generation.** Count failed generations (records not `ready` after completion).
   Pass: 0 failures that are not an in-progress item.
2. **Scorer format control.** Each item's reference is scored at native geometry (`self`)
   and re-encoded exactly as a generated video arrives (`campaign_format`: 384², 24 fps,
   8n+1 frames by the campaign duration policy, H.264 CRF 18). Pass: per item
   `|campaign_format − self| ≤ 0.10` for ≥ 90 % of items under `hybrid`, and no family whose
   `campaign_format` mean falls > 0.15 below `self`. A failing family is a pipeline/format
   defect for that family, reported and excluded from model claims until fixed.
3. **Discrimination controls.** `frozen` and `next_instance` scored as in `VALIDATION.md`.
   Report the margin `self − max(frozen, next_instance)` per family (screening only, n ≤ 5).
4. **Score anchor (sanity range, not equality).** Report `hybrid` and `v1` means for the
   Wan items, beside our earlier A14B dual-LoRA (`a14b-vbvr-100k`, v1 0.6261 on all 500) on the
   same items where available. Differences expected: other checkpoint (xvreason 200K),
   prompts-r1, 384² letterbox, duration policy. Investigate if the Wan mean falls below the
   untrained base TI2V-5B (0.3026).

## Part B — scorer vs blind visual review

**Packets** (`scripts/eval/quality_gate_packets.py`): one sheet per video — INPUT first
frame, REFERENCE final, GENERATED final; 8 reference frames; 16 generated frames in order;
prompt; the video files for extra frames on demand. Random packet ids, shuffled order, no
score, no configuration name. **Hidden controls** (sourced: T2V-CompBench puts GT videos in
the human set): 8 `campaign_format` references (expected correct) and 4 `frozen`
(expected incorrect) are mixed in as attention checks.

**Rubric** (per packet, judged from what is visible):

- `outcome`: `correct` (the final state solves the task the prompt states — same answer as
  the reference, or another answer the task clearly permits), `partial` (some required
  sub-goals met, the final answer not), `incorrect`, `unjudgeable` (frames insufficient).
- `process`: `valid` / `violation` (a rule broken on the way: through a wall, objects
  vanish/duplicate/teleport, wrong order where order matters) / `unclear`.
- `first_frame_preserved`: yes / no. `visual`: clean / minor / major artifacts.
- `confidence`: high / medium / low; `note`: ≤ 30 words citing frame indices.
- **Label used for agreement:** `success = outcome == correct and process != violation`.

**Raters.** Two independent blind Claude reviewer agents (A, B) per packet, different
batches and orders (sourced: ≥ 2 raters, WorldReasonBench App. H; VideoPhy). Disagreements
go to a third blind adjudication pass (sourced: add raters, do not drop items). The owner
reviews a stratified 30-packet subset (15 consensus-success / 15 consensus-failure,
near-threshold scores oversampled) to measure AI-reviewer vs human agreement.

**Metrics** (per configuration, and split by scorer origin: Pro-scored vs v1-scored tasks):

- inter-reviewer Cohen's κ on `success` (the ceiling; sourced: VBVR-Pro, WorldReasonBench);
- scorer vs consensus at the **pre-registered threshold τ = 0.5** (`hybrid` score > 0.5 =
  success; sourced: VBVR-Pro App. D.1): accuracy, κ, false-accept rate, false-reject rate;
- threshold-free ROC-AUC of the continuous score against consensus `success`;
- Spearman between score and the ordinal outcome (incorrect 0 / partial 1 / correct 2);
- hidden-control accuracy of each reviewer.

**Pass criteria (gate 1).**

1. Part A passes (or failing families are named and excluded).
2. Reviewer attention controls ≥ 11/12 for each reviewer, and inter-reviewer κ ≥ 0.6.
3. Scorer vs consensus κ ≥ 0.6 (VBVR-Pro's scorer is > 0.60 per vote against a 0.77 human
   ceiling), **and** false-accept rate ≤ 10 % of consensus failures (most generations fail;
   a lenient scorer would inflate every checkpoint).
4. AI-consensus vs owner agreement ≥ 0.8 on the 30-packet subset; below that, the AI labels
   are not trusted and the gate is re-read on owner labels.

Every family with a false accept or false reject is listed with its packet for inspection.
Per-family counts here are ≤ 5 items: **screening, not a verdict** on a family.

## Known pitfalls handled

- Model-level ρ is not item-level validity (VBVR) → item-level κ/AUC.
- Pro scorers can accept wrong answers on v1 data (`VALIDATION.md`) → report Pro-scored and
  v1-scored tasks separately; false accepts listed.
- VLM judges are inconsistent and miss subtle failures (VBVR-Pro §3.1, App. B.5) → two
  independent reviewers + adjudication + owner anchor; agents never override the owner.
- Right answer by a wrong process (V-ReasonBench §5.4, VBVR §5.3) → `process` label.
- Raters may know the scorer → reviewers see neither score nor configuration; the
  adjudicator does not read scores until labels are frozen.

## Amendment 1 (2026-11-27, after labels were frozen, before the owner check)

- Labels frozen by sha256 (`gate1/review/labels.frozen.sha256`) **before** any score was read.
  3 A/B disagreements adjudicated blind to scores (04f0d7d1 correct, ae173104 partial,
  c8ce24e9 correct; `review/adjudication.jsonl`).
- v1 scoring was split into its own run (`scores-v1/`, controls `self` + models only) because
  the shared machine was overloaded; hybrid scoring resumed from cache. No score changed.
- Owner subset (30): 15 consensus-success / 15 consensus-failure as planned, additionally
  stratified by scorer agreement — all 4 false rejects, 11 true accepts, 10 false accepts
  (3 "correct answer, process violation", 7 others), 5 true rejects with the highest scores
  below τ (`owner-check/selection-strata.json`). Page: claude.ai artifact "Blind Video Check".

## Results (2026-11-27) — gate 1 FAILS as pre-registered

| criterion | required | measured | verdict |
|---|---|---|---|
| generation failures | 0 | 0 of 510 (4 in-progress records only) | pass |
| `campaign_format` within 0.10 of `self` (hybrid) | ≥ 90 % of items | 96/138 = **69.6 %**; 16 families drop > 0.15 (G-223, O-13, O-49 to ≈ 0) | **fail** |
| reviewer attention controls | ≥ 11/12 each | A 12/12, B 12/12 | pass |
| inter-reviewer κ (success) | ≥ 0.6 | **0.954** (raw 98.2 %, n = 171) — same model twice, so correlated | pass |
| scorer vs consensus κ at τ = 0.5 | ≥ 0.6 | **0.33** (Pro-scored tasks 0.43, v1-scored 0.07) | **fail** |
| false-accept rate | ≤ 10 % | **44.9 %** (57/127; Pro-scored 38.9 %, v1-scored 59.5 %) | **fail** |
| false-reject rate | — | 9.1 % (4/44; all in format-defect families G-194, G-223) | — |
| ROC-AUC, score vs consensus | — | **0.861** (Pro 0.874) | — |
| owner vs AI consensus | ≥ 0.8 | pending | — |

Means (hybrid, task-specific): wan-vbvr-step6252 **0.587** (n 108) vs consensus-success
**32 %** (35/108); ltx-vbvr-step6252 **0.479** (n 63) vs **14 %** (9/63).

**Reading.** The scorer ranks videos well (AUC 0.86) but its 0–1 score is partial credit, not
a pass/fail: 57 consensus failures score above 0.5. Decomposed from the reviewer notes:
~10 have the right answer with a process violation (definition question for the owner);
~15 are path / multi-step tasks given near-full credit for detours or out-of-order visits
(G-13 0.997, G-16 0.995, G-31, G-41, G-240, O-11, O-46, O-34); ~30 are wrong answers scored
high, concentrated in families whose own controls already showed low margin (O-56, O-60,
G-136, G-160, O-23, O-24, O-85, O-5, O-54, O-52) plus O-39 (maze with no path drawn: 0.92,
0.76, 0.73). Separately, our 384² / 24 fps output format lowers the reference's own score in
16 families — a scoring-pipeline defect, not a model effect (the earlier A14B eval generated
at native geometry). Consequences: mean task scores overstate solved rates; checkpoint
comparisons (ranking) are better supported than absolute "solved" claims; format-defect
families must be fixed or excluded before any score is quoted.

## Amendment 2 (2026-11-27) — diagnosis and exploratory fixes (post hoc; must be confirmed on fresh videos)

**Anchor (v1 scorer, same items):** wan-vbvr-step6252 **0.675** vs our earlier A14B 100K dual-LoRA
**0.594** on the same 108 items (per-item Spearman 0.51); ltx-vbvr-step6252 0.607 vs 0.660 on its 63.
Reference ceiling on these items 0.928. No sign of a broken generation pipeline.

**Format defect, diagnosed** (references of the 16 failing families, four variants,
`scratchpad/gate1-format-diag`): 13 families lose score from the **384 px resolution**
(native resolution at 24 fps scores like `self`), 3 from the **24 fps / 8n+1 resampling**
(G-5, O-15, O-62). Re-encoding a 384² / 24 fps video back to the reference geometry, frame
rate and frame count before scoring (`quality_gate_score.py --native-view`, data access only)
restores 11 of 16 (O-49 0.004 → 1.000, O-59 0.16 → 1.00, O-13 0.016 → 0.89) but hurts two
others (G-25 −0.26, O-85 −0.16). Choosing the view **per family from the reference controls
only** (`gate1/view-choice.json`, 45 families native) gives 122/138 = **88.4 %** within 0.10
(still < 90 %). **Format-limited at 384² under either view: G-13, G-194, G-223, G-9, O-24** —
exclude from score claims until perception is adapted.

**Scorer vs blind review by threshold** (best view per family; consensus labels unchanged):

| τ (score ≥ τ = pass) | κ, strict success | false-accept | false-reject | κ, answer only |
|---|---|---|---|---|
| 0.5 (pre-registered) | 0.35 | 42.5 % | 9.1 % | 0.47 |
| 0.7 | 0.55 | 24.4 % | 9.1 % | 0.65 |
| 0.8 | 0.64 | 15.7 % | 13.6 % | 0.65 |
| 0.85 | 0.64 | 13.4 % | 18.2 % | 0.66 |
| 0.9 | 0.62 | 7.9 % | 31.8 % | 0.59 |

Excluding the 5 format-limited families raises every κ by ~0.04–0.09 (τ 0.85, answer only:
κ 0.72, false-accept 9.5 %, false-reject 18.4 %). Reading: the 0–1 task score is partial
credit; a pass threshold near **0.85** matches careful visual review at κ ≈ 0.65–0.72. This
threshold was chosen after seeing the labels, so it is a **hypothesis for gate 2**, not a
result. Proposed gate 2 (pre-registered here): fresh abstract videos from the next
checkpoints, same blind protocol; primary metric stays the VBVR mean task score (comparable
with the literature), secondary "solved rate" = share with hybrid score ≥ 0.85 under the
per-family view, format-limited families excluded; pass if κ ≥ 0.6 and false-accept ≤ 15 %.
The owner's 30 labels decide whether "correct answer, rule broken on the way" counts as solved.
