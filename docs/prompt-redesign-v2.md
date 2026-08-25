# Prompt redesign v2 — audit, specification, and programme

**Date:** 2026-08-12 · **Status:** audit complete; programme conditional on D0–D9.
**Companions:** [`dataset-realignment-plan.md`](dataset-realignment-plan.md) (this document
**supersedes** its Part 6 fix-loop costing and Part 3 numbering where they conflict — see the
reconciliation table before the diagnostics) · [`family-classification.md`](family-classification.md) ·
[`vbvr-if-prompt-audit.md`](vbvr-if-prompt-audit.md) · [`eval-metrics.md`](eval-metrics.md) ·
[`experiments.md`](../experiments.md).

**Evidence tags.** `[V]` = recomputed this session from the per-sample JSONs / prompt bundle /
EvalKit source / cloned generators. `[LIT]` = upstream literature pass, arXiv id given, not
re-verified. `[UNVERIFIED]` = needs a PVC or cluster check, and is called out as such.
Source root for `pvc/…` paths: the analysis scratchpad bundle pulled off `/outputs`.

---

## ⚠ Objective correction (2026-08-14, owner) — read before using any ranking in this document

This document ranks families by **In-Domain bench headroom**. That is the wrong selection
rule and it is **superseded** (see `CLAUDE.md` → Component 2).

The goal of prompt revision is a model that **reasons better in general** after training on
the revised corpus — not a higher score on the families we edit. Those objectives diverge:
optimising for a measurable In-Domain gain on edited families rewards learning the new
prompt style, which is the transcription behaviour this axis exists to remove.

**What changes:**

- **Primary endpoint is Out-of-Domain**, the 50 held-out families. They are never trained
  on, so they are the only evidence of transferable reasoning. In-Domain is diagnostic.
- **Select families by leak severity × share of the training corpus**, not by headroom.
- **Absence from VBVR-Bench is not disqualifying.** G-12, G-14, G-17, G-32, G-132 and O-8
  have no bench samples but do contribute training clips; under an OOD endpoint they are
  legitimate targets. The "rejected — not in the bench" rows below are withdrawn as
  *selection* judgments.
- The headroom/degeneracy columns are retained as a **measurability annotation** — useful
  for knowing which families could ever show a local effect, not for deciding what to fix.
- Prompt revision is **one of three project components**; it is not required to carry the
  headline metric on its own.

## BLUF

1. **The reorg comparison establishes nothing about de-leaking.** C1 (reorg-train, stock eval) =
   **−0.0130** [−0.0425,+0.0176]; C3 (matched system) = **+0.0061** [−0.0392,+0.0525], family-clustered `[V]`.
2. **The 0.5927 "win" is not evaluable.** **112/500** reorg bench prompts specify a *different instance*
   than the video scored (O-47 asks for 12 moves where stock asks 5); the conflicted set carries **+0.062**,
   the clean 388 carry **−0.011** `[V]`.
3. **The per-family noise floor is ≥0.187 SD and ~77% of it does not shrink with bench samples** `[V]`.
   Per-family targeting is unreadable at any bench size. The primary endpoint must be a ≥31-family cohort mean.
4. **7 of your 9 Priority-0 families are rejected** on measured headroom or evaluator degeneracy —
   O-12, O-75, O-45, O-52 (saturated/quantised), O-7 (mis-diagnosed), O-1 and G-132 (not in the bench).
   Survivors: **O-53, O-10**. New top targets: **O-18, G-43, O-47** `[V]`.
5. **The single highest-value finding in this audit:** 80% of O-18's score is computed off a **red** ray
   (`_detect_red_line`, `In_Domain_50_part3.py:1268-1281,1317-1336`) that **no prompt — training or bench —
   ever asks for** `[V]`. Adding the word "red" is a free, non-reasoning score movement.
6. **Prompt work's realistic ceiling is small.** A literal *oracle plan* appended at inference buys
   **+0.0839** [+0.0419,+0.1279]; A14B buys **+0.0395** [+0.0019,+0.0786] `[V]`. Those are the only two
   post-training contrasts in the 18-run corpus whose CI excludes zero. A perfect prompt intervention is
   worth a fraction of +0.084, against a 1-seed training-arm MDE80 of **0.074** on ID-50.
7. **Next actions, in order — all free or cheap, none is a training arm:**
   **D0** first-frame legibility pass (~2 CPU-h + 4 person-h) → **D1a/b/c** GT-and-distractor scoring
   (0 GPU, 1–3 CPU-h) → **D5** protected-token map (~2 person-h, extends an existing artifact) →
   **D9** train↔bench lexicon audit (0 GPU, ~2 CPU-h) → **D7** ambiguity audit → **D2** ΔLoss probe
   (~8 GPU-h) → **D3** eval-prompt A/B, de-scoped to 3 conditions × 1 checkpoint (**~138 A6000-GPU-h**).
8. **Do not launch a reorg-v2 training arm yet.** The instrument cannot read the effect it is sized for,
   and the target list is built on a best-over-arms proxy. **P0 is now resolved (2026-08-12) and the answer
   is the hard one: only 7/100 training families ship per-clip `metadata.json`; 93 ship the video alone**
   `[V]`. The schema must recover fields by parsing each generator's own `PROMPT_TEMPLATE` back out of the
   emitted string, gated on a byte-equality round-trip and validated against those 7 — so the renderer is
   ~1 person-week *minimum*, not zero.
9. **The only unambiguous reason to de-leak is the RLVR stage**, not VBVR-Bench: a verifiable reward over a
   leaked prompt is hackable by transcription. Say that out loud, because it justifies ARM 2 at Δ=0.
10. **Open decision for the owner:** spend the 8-A100 budget on prompt arms, or on A14B / RLVR, which have
    measured CI-excluding-zero payoffs. This document gives you the numbers; it does not pick for you.

---

## Where the owner's analysis is right

- **§2 is arithmetically exact.** All three rows reproduce to 4 dp from the per-sample JSONs, as do the
  per-split figures and the C2 decomposition ID −0.0207 / OOD +0.0589 / Overall +0.0191 `[V]`.
- **§2's refusal to call 0.5927 > 0.5866 a win** was correct, and understated. See G1–G3.
- **§2's style-vs-leak confound is real and now quantified:** 448/500 bench prompts differ, only
  134/540 parquet rows were leak rewrites, and **353 of the 448 differing prompts sit in families reorg
  never rewrote at all** `[V, pvc/reorg/bench_prompts.report.json + family_summary.json]`.
- **§4A is right on O-1, and against `family-classification.md`.** The reorg *kept* the exact RGB triple and
  deleted the rule: `"The left light is an RGB(35, 80, 69) colored light; the right light is a black/dark
  light. Fill the white-bordered mixing zone in the center with the additive mixture of the two light
  colors."` `[V, family_exemplars.json]`. (One triple + one named colour on this exemplar, not two triples.)
- **§4A is right on O-52/O-53.** O-53's single *normalised* training template covers all 1000 clips —
  `"The clock shows #:#. Show what the clock will look like after # hours."` (975 distinct exact strings)
  `[V]` — untouched by reorg, while the bench withholds the time. Closed-form solvable from text alone.
- **§4B is right, and the mechanism is worse than "cosmetic."** Among the 19 dosed bench families, the 5
  that lost a process phrase *without* grammar damage average **+0.033**; only G-41 (−0.446) and G-45
  (−0.114) are negative, and both are the grammar-broken ones `[V]`.
- **§4C is right that G-35/G-48/O-15/O-18 conflate two things**, and G-48 proves it: reorg deleted the law
  *name*, the *mechanism* parenthetical, and the output contract in one cut `[V, family_exemplars.json]`.
  Three fields, not one ablation.
- **§4D on O-45 is right and the reorg did the opposite of what you propose:** it deleted the rule
  (`"Observe the pattern: each number is the sum of the two immediately preceding numbers"`) and **kept the
  word `fibonacci`** `[V]`.
- **§4D on O-24 is right and carries a weight.** `DominoChainGapEvaluator.TASK_WEIGHTS = {gap_identification
  0.40, last_fallen 0.35, domino_state 0.15, animation_quality 0.10}`, and last-fallen/state come from
  red-vs-blue pixel ratios `[V, In_Domain_50_part4.py:312-333]`. "Turns red" is worth 50% of that family.
- **§4E is right on G-41 and G-45.** Verbatim reorg-introduced: `"a yellow. Pac-Man agent"`,
  `"Find the. Blue key … the matching. Blue door"` `[V]`.
- **§6's four-field taxonomy is the right frame**, and §7's structured-schema closer is the right endpoint.
- **§7's insistence on three training seeds and shared generation seeds** is correct and is now
  quantitatively justified — see G1.

---

## Gaps

### G1. The instrument cannot read a per-family effect, and the noise floor is an upper bound, not a measurement

Placebo cohort: the **31 In-Domain families whose training prompts are byte-identical across the two arms**
(within-family de-leak effect exactly zero).

| statistic | value |
|---|---|
| mean family-level Δ | +0.0046 |
| **SD across families (ddof=1)** | **0.1870** |
| families moving ≥0.10 / ≥0.20 | 12/31 / 6/31 |
| largest movers | O-47 **+0.753**, G-51 −0.302, O-37 +0.294, O-52 +0.267, G-194 −0.236, G-138 −0.202 |

`[V, ti2v5b-lora-100k vs reorg-lora-s24990]`

Decomposition (unbiased): pooled **within-family per-sample SD 0.2008**, so the n=5 sampling component is
0.0898 and the **residual is 0.1641 = 77% of family variance** `[V]`. (The draft's 0.184/0.1796/81% used
uncorrected estimators; both uncorrected choices inflate the residual share.)

> **This 0.187 is an UPPER BOUND on the noise floor, not a measurement of it.** The placebo is not a
> true-zero placebo: those 31 families come from a model whose *entire training corpus* changed (27.7% of
> prompts), so shared-weight transfer gives them genuinely nonzero effects. The same corpus measures that
> transfer directly — C1 OOD = **−0.0253** with **zero** OOD dosing `[V]`. The residual therefore conflates
> real cross-family heterogeneity, training-run noise, and decode noise.

| design (MDE80 on cohort mean) | K=10 | K=19 | K=31 | K=50 |
|---|---|---|---|---|
| train A/B, 1 seed, n=5 | 0.166 | 0.120 | 0.094 | **0.074** |
| train A/B, 1 seed, n=50 (10× generation) | 0.148 | 0.107 | 0.084 | 0.066 |
| train A/B, **3 seeds**, n=5 | 0.096 | 0.069 | 0.054 | **0.043** |
| train A/B, 3 seeds, n=50 | 0.085 | 0.062 | 0.048 | 0.038 |
| **eval A/B, same checkpoint** — *realized from C2, ID-50* | 0.121 | 0.090 | 0.071 | **0.056** |

Single family, train A/B, 1 seed: MDE80 = **0.524** at n=5, 0.467 at n=50, 0.460 at n=400 `[V]`.

**The eval-A/B row is realized, not modelled.** It uses the family-level SD of C2
(`reorg-lora-s24990-rp` − `reorg-lora-s24990`) — the *only* same-checkpoint eval-prompt A/B in the corpus:
SD_fam = **0.1404** (ID-50), **0.2363** (OOD-50), 0.1975 (all 100) `[V]`. Do **not** back-derive it from the
52 byte-identical-prompt drift (SD 0.0651) — that is the *null* condition, and it understates the real
eval-A/B variance by 2–3×. Corrected reading: an eval A/B is **0.056 vs 0.074** for a training arm — a
modest power gain whose real advantage is **quota** (the A6000 lane is off the `a100-limit`), not resolution.

**The "3 seeds" row is conditional and untested.** Replicate training seeds only shrink the residual if it
is training-run noise. If it is decode noise, more bench samples shrink it; if it is true heterogeneity,
neither does. D6 as specified measures only the decode component. **Two training runs on the SAME corpus at
different seeds is the only way to separate run noise from heterogeneity, and has never been run.**

Independent cross-check on the eval side: 52 bench prompts are byte-identical between stock and reorg, so the
same checkpoint at the same fixed seed should have produced identical video twice. **12 of 52 differ**;
mean over all 52 = **+0.0233**, mean over the 12 that moved = **+0.101**, max |Δ| 0.2905, SD over 52 =
**0.0651** `[V]`. That drift alone exceeds the +0.0061 headline. Pin the GPU model across arms, not just
`--seed` (`run_vbvr_bench.py:139`, default 1).

### G2. The dosed-vs-undosed placebo, correctly stratified — and what it does and does not show

The draft's "failed placebo" reverses under correct stratification. **All 19 dosed bench families are
In-Domain by construction; all 50 OOD families are structurally undosable** `[V]`. Pooling them into an
"undosed 81" confounds dosing with the ID/OOD axis — precisely the arm-provenance trap this project has
already been burned by.

| cohort | C1 (reorg-train − orig-train, stock eval) | C3 (matched system) |
|---|---|---|
| **dosed, In-Domain (19)** | **−0.0095** | **−0.0043** |
| **undosed, In-Domain (31)** | +0.0046 | −0.0319 |
| **OOD (50) — structurally undosable** | −0.0253 | +0.0336 |
| pooled (the misleading cut) | −0.0139 (81) | +0.0085 (81) |

`[V]`. Family-clustered CIs on the parents: C1 overall −0.0130 [−0.0425,+0.0176]; C3 overall +0.0061
[−0.0392,+0.0525]; C1 dosed −0.0095 [−0.0737,+0.0471]; C3 dosed −0.0043 [−0.0783,+0.0795] `[V]`.

**Correct conclusion:** neither the dosed nor the undosed In-Domain contrast is distinguishable from zero at
this resolution, and the OOD block cannot serve as a placebo because it cannot be dosed. The "the effect does
not live where it was applied" claim is **withdrawn** — under correct stratification the dosed families move
*more* than undosed-ID on C1 and in the predicted direction; it is simply unreadable.

Calibration on the same instrument `[V, family-clustered 20k bootstrap, Overall]`:

| contrast | Δ | 95% CI |
|---|---|---|
| LoRA − base | +0.2840 | [+0.2310, +0.3385] |
| **oracle-plan-ceiling − LoRA** | **+0.0839** | **[+0.0419, +0.1279]** |
| **A14B − 5B LoRA** | **+0.0395** | **[+0.0019, +0.0786]** |
| LoRA − full-FT | +0.0075 | [−0.0285, +0.0420] (n.s.) |
| shuffled-plan-control − LoRA | +0.0095 | [−0.0362, +0.0551] (n.s.) |
| blind32b − blind8bbb (both "blind", different planner scale) | +0.0453 | [+0.0192, +0.0721] |
| two nominally identical 8B blind arms (`blind-plan-arm` 0.5805 vs `blind8bbb-plan-arm` 0.5759) | +0.0046 | — |

**Implication.** Any reorg-v2 must pre-register the dosed subset as the primary endpoint and the *undosed
In-Domain* families (not the OOD block) as the placebo. Interpret OOD as a **shared-weight transfer readout**
against the measured C1 OOD magnitude of −0.0253, never as a null.

10 rewritten families — G-133, G-35, G-36, G-44, G-46, G-48, O-17, O-1, O-7, O-87 — are **not in the bench
at all** `[V]`.

### G3. The reorg→reorg arm is scored against wrong-instance prompts — pinned definition, reproducible count

Three upstream agents reported 87 / 114 / 114 conflicts, none with a published definition. Here is the
definition, pinned to the lexicon, so the number is reproducible:

```python
COLOURS = {"red","green","blue","yellow","orange","purple","pink","black","white",
           "gray","grey","brown","cyan","magenta","violet"}
NUM = re.compile(r"-?\d+(?:\.\d+)?")
def conflicted(stock, reorg):
    ns, nr = sorted(NUM.findall(stock)), sorted(NUM.findall(reorg))   # string multisets
    if ns and nr and ns != nr: return True
    cs = {w for w in re.findall(r"[a-zA-Z]+", stock.lower()) if w in COLOURS}
    cr = {w for w in re.findall(r"[a-zA-Z]+", reorg.lower()) if w in COLOURS}
    return bool(cs and cr and not (cs & cr))
```

- **112 / 500 conflicted, across 25 families; 18 families conflict on 5/5** `[V]`.
- Sensitivity band: adding `{lime, indigo, maroon, teal, navy, beige, gold, silver}` gives **117/500**,
  25 families, 20 at 5/5 `[V]`. Report the band; the qualitative conclusion is identical.
- **C3 on the conflicted: +0.062. C3 on the clean 388: −0.011.** Weighted = the published +0.0061 `[V]`.

Verbatim, sample `00000` `[V, bench_prompts_stock.json vs pvc/reorg/bench_prompts.csv]`:

| family | stock bench prompt | reorg override |
|---|---|---|
| O-53 | "…how the clock will appear **4 hours** later" | "The clock shows **10:07**… after **1** hours." |
| O-18 | "refractive index = **1.43**" | "refractive index is **1.75**, and the incident angle is **6.9** degrees" |
| O-47 | "Complete in exactly **5** moves" | "Complete in exactly **12** moves" |
| O-15 | "demonstrate 4-5 bounces… Stop after the **5th** bounce" | "bouncing **6** times… stops after the **6th** bounce" |
| G-45 | "Find the **Blue** key… matching **Blue** door" | "Find the. **Yellow** key… matching. **Yellow** door" |

G-45 names the wrong key colour on **4 of 5** bench samples `[V]`.

Worse for the framing: for O-12, O-13, O-18, O-52, O-75 the override **replaces the terse stock bench prompt
with the verbose leaked training template** `[V]`. The arm read as "de-leaked eval" is a *more*-leaked eval
with wrong parameters. `scripts/data/prepare_vbvr_reorg_bench.py`'s own docstring already warns of this.

**Independent replication under a stricter rule (main session, 2026-08-12).** Re-run with
`conflicted := (numbers of stock and reorg are non-empty and *fully disjoint*) or (colour sets non-empty and
disjoint)` — i.e. a shared incidental number *excuses* the sample, which the rule above does not. That is a
conservative lower bound on the same defect and it yields **71/500**. The split sharpens rather than softens:

| subset | n | C3 delta (reorg→reorg minus original→stock) |
|---|---|---|
| conflicted (strict rule) | 71 | **+0.0787** |
| clean | 429 | **−0.0059** |

So under both operationalizations the entire positive headline is carried by samples whose prompt does not
describe the video being scored, and the clean remainder is negative. The count is definition-sensitive
(71 strict / 112 pinned / 117 extended lexicon); **the sign structure is not.**

**Counterweight, verified:** the reorg **training** prompts do *not* have this defect. Over the 87 changed
exemplar pairs in the bundle, zero introduce a number or colour absent from the original `[V]`. The training
rewrite is a clean deletion/paraphrase of the same instance; only the bench override is broken. Full-corpus
confirmation remains **[UNVERIFIED — needs the reorg train CSV vs metadata.csv scan]**.

### G4. Mechanistic gap — removing information has no mechanism to add computation

There is no result showing that deleting conditioning information from a *conditional generative* model
induces test-time computation. The only precedent for information removal is representation learning: MAE's
75% masking works because it removes local redundancy, and its reconstructions are **blurry** — accepted only
because MAE is graded on representations `[LIT, arXiv:2111.06377]`. We are graded on pixels.

Flow matching has no test-time deliberation. The only documented inference-compute lever for diffusion is
**search over noise seeds against a verifier** `[LIT, arXiv:2501.09732]`; Veo-3's maze result is pass@10
(78% vs Veo-2's 14%) `[LIT, arXiv:2509.20328]`. We report pass@1.

The volume version of the hypothesis is **untested, not refuted**, on our own data: across the 19 dosed bench
families, r(chars deleted, train effect) = **−0.014**, but with n=19 the Fisher-z 95% CI is
**[−0.47, +0.44]** `[V]` — the design cannot detect |r| < 0.45. The five largest deletions (O-75 −387 chars,
O-23 −316, G-134 −292, O-21 −243, G-131 −227) average +0.011 `[V]`. Correct statement: *deletion volume is
untested at this n.* The one competing observation — the single clean family that lost information not
recoverable from the frame, O-45 (Fibonacci rule), fell 0.960 → 0.806 `[V]` — is **n=1** and is labelled as
such, not a finding.

Also correct the H3 failure-mode prediction: **flow matching does not blur.** Blur is the L2-regression
signature `[LIT, arXiv:1511.05440]`. Under-specification in a flow model yields a *sharp but seed-selected
wrong answer*, which mean_score punishes identically and FVD/VBench cannot see. The diagnostic is per-family
**outcome entropy across seeds** (D6), not image quality.

**Implication.** De-leaking is defensible as a *control* (does the model learn different things?) and, more
strongly, as an **RLVR prerequisite** — see the Stopping rule. It is not defensible as a score lever, and
the programme should stop being framed that way.

### G5. Two-sided shortcut gap — the frame-only shortcut is untested and is probably the bigger one

The owner's §7 blind/sighted/shuffled-image instrument is the right frame, and it is SugarCrepe's
`[LIT, arXiv:2306.14610]`: an image-blind system exposing a "visual" benchmark as shortcut-solvable. The
formal target is **V-usable information / PVI** over the three conditionings (frame-only, text-only, both).
But the corpus makes the *mirror* case urgent:

- **42 of 100 training families emit one byte-identical prompt across all 1000 clips** (41,958 clips), and
  57 have exactly one normalised template `[V, family_summary.json]`. When the prompt is a family constant,
  the model can recognise the family from the first frame and execute without reading text.
- **12 of the 29 rewritten families have `distinct_exact == 1`** `[V]` — for those the "de-leak" changed one
  family-constant string and removed zero bits of instance identifiability.

Two corrections to the instrument:

- **EvalKit never reads the prompt.** `prompt` occurs 0 times across the 10 evaluator files (100 families);
  the only hits in the package are `base_evaluator.py:60` (docstring) and the loader in `__init__.py`.
  `run_evaluation.py:130` calls `evaluate(..., task_specific_only=True)`, so the reported score is the task
  term only `[V]`. Consequence: **a blind arm is fully runnable with the real rule-based metric and no VLM
  judge** — hard constraint 3 is not binding here.
- **The leakage ratio `(blind−chance)/(sighted−chance)` is not estimable.** 21/100 families have
  (LoRA − base) ≤ 0.05 and 12 are negative `[V]`, so the denominator is near zero or negative and the ratio's
  CI is unbounded (Fieller). Report the two **differences** with clustered CIs; gate the ratio behind a
  pre-registered denominator test and the D1b/D1c chance floor.

**Retracted from the draft:** `shuffled-plan-control` (0.5961) shuffles the auxiliary **VLM plan**, not the
VBVR task prompt, so it says nothing about whether the model reads the VBVR prompt. It is also undocumented —
it appears nowhere in `experiments.md` or `docs/` `[V, grep]`. Do not use it as a prompt-inertness prior;
derive that from D2.

### G6. Process supervision / output contract — H4 is not supported at training time, and the reason it looks true is a typo

Among the 19 dosed bench families `[V]`:

| cohort | n | mean Δ (train effect) |
|---|---|---|
| lost a process phrase | 7 | −0.0564 |
| … **excluding G-41 and G-45** (the two grammar-broken families) | 5 | **+0.033** |
| kept one | 1 (O-18) | +0.294 |
| never had one | 11 | −0.0073 |

Deleting "step by step" is neutral-to-positive; everything negative is the regex break. And the whole cohort
sits inside the ±0.187 placebo band, so none of it is a result.

**Adjudication against an upstream action item:** repairing the `yellow.` typo and re-evaluating rests on the
premise that the typo damages G-41's yellow HSV mask *at eval time*. That premise is wrong for the arm the
−0.446 was measured in. G-41's *stock* bench prompt is the pristine original, typo-free, including "showing
the complete movement process step by step" `[V]`, and −0.446 is `reorg-train / stock-eval`. Adding the typo
at eval time (the `-rp` arm) moves G-41 by **+0.0188** `[V]`. Any mechanism is train-side.

**Measured, replacing the draft's `[UNVERIFIED]` estimate:** **24 of 100 evaluators read any intermediate
frame — 12/50 In-Domain, 12/50 OOD** `[V, AST scan over all 100 evaluator classes]`, not ~35/100. ID
families that do: G-13, G-15, G-16, G-18, G-194, G-21, G-5, G-8, O-23, O-24, O-31, O-32. So H4 is testable on
under a quarter of the bench and should be dropped as a prompt arm — but note it is *not* zero, and O-23 and
O-24 (both targets below) are in it.

The deeper point stands: the GT video already **is** maximal process supervision — the flow-matching loss
applies to every latent frame. Process-vs-outcome is a **reward-design** question for the RL stage
(VideoRLVR's decomposed rule rewards `[LIT, arXiv:2605.15458]`), not a prompt question.

### G7. Caption density — H2 has the better prior, and the cleanest in-house evidence says CONTENT, not length

The recaptioning literature is uniformly pro-density: SD3 GenEval 43.27→49.78 with 50% synthetic captions
(but Colours 71.54→68.09 *down*); VC4VG VBench 79.97→82.50 with Multiple-Objects 57.62→77.90 and Colour
78.63→75.84 *down*; PixArt-α raised nouns/image 6.4→20.9 and text length 77→120; DALL-E 3 shipped 95%
synthetic `[LIT, arXiv:2403.03206, 2510.24134, 2310.00426, DALL-E 3 report]`.

**The reorg eval swap is the wrong instrument for this question**, and the draft over-read it. The OOD
length bins (partition check: 140 + 75 + 35 = 250 `[V]`):

| OOD, same checkpoint, stock→reorg eval prompts | n | mean Δ |
|---|---|---|
| reorg prompt >20 chars longer | 140 | +0.1047 |
| … of those, **not instance-conflicted** | **118** | **+0.0962** |
| ~same length (±20) | 75 | +0.0421 |
| >20 chars shorter | **35** | **−0.0881** |

r(Δchars, Δscore) on OOD = **+0.272**; OOD reorg prompts average **+57.6 chars** vs stock `[V]`.

Four reasons this contrast **cannot** distinguish density from specification change `[all V]`:

1. The conflict filter is structurally blind to wholesale task substitutions: **34 of the 118** clean-longer
   samples have numbers or colours on exactly one side and are cleared by construction.
2. **62 of the 140 longer samples have token Jaccard(stock, reorg) < 0.25** — e.g. O-54/00002 stock "Adjust
   the blue level slider from 27% to 91% upward…" vs reorg "…control panel with two identical control units…
   adjust the levers… to make all indicator lights show lime color". Different tasks, not denser versions.
3. Δ-chars is a **family-level** treatment: it is constant within family for 13/50 OOD families, and the
   clean-longer subset spans only **26 clusters**, so n=118 is not 118 independent observations.
4. **Family-clustered CI on the clean-longer subset: [+0.007, +0.200]** over 26 clusters — it excludes zero
   only marginally, while its **parent contrast C2 OOD = +0.0589 [−0.0045, +0.1265] includes zero** `[V]`.
   The draft's "the one contrast whose CI excludes zero" is withdrawn.

**The clean evidence on density is already paid for and sits unused in `pvc/evaluation_results/`.** Six arms
append VLM plan text to the same checkpoint's prompt at inference `[V, Overall / ID / OOD]`:

| arm | Overall | ID | OOD | what the added text is | Δ vs plain LoRA |
|---|---|---|---|---|---|
| `ti2v5b-lora-100k` (plain) | 0.5866 | 0.6631 | 0.5101 | nothing | — |
| `shuffled-plan-control` | 0.5961 | 0.5940 | 0.5982 | **content-free** (mismatched plan) | +0.0095 (n.s.) |
| `blind8bbb-plan-arm` | 0.5759 | 0.6494 | 0.5025 | 8B planner, clip unseen | −0.0107 (n.s.) |
| `blind-plan-arm` | 0.5805 | 0.6206 | 0.5403 | 8B planner, clip unseen | −0.0061 (n.s.) |
| `plan32b-s24990` | 0.6085 | 0.6760 | 0.5410 | 32B planner, sighted | +0.0219 (n.s.) |
| `blind32b-plan-arm` | 0.6212 | 0.6638 | 0.5786 | 32B planner, clip unseen | +0.0346 [−0.0014,+0.0708] |
| `oracle-plan-ceiling` | 0.6705 | 0.7085 | 0.6325 | **correct answer** | **+0.0839 [+0.0419,+0.1279]** |

⚠ **Provenance warning, per the arm-provenance rule.** None of these seven arms except `oracle-plan-ceiling`
appears in `experiments.md` or `docs/` `[V, grep]`. They differ in **planner scale** (8B vs 32B), which alone
moves +0.0453 [+0.0192,+0.0721]. Differencing across planner scale has already manufactured one false finding
on this project. All are inference-time prompt additions on the same 5B LoRA checkpoint, post-cv2-repair
scoring.

**Decision this settles.** Content-free added text moves **+0.0095 (n.s.)**; correct added content moves
**+0.0839**. Therefore **content, not length, is the lever**. ARM 3's design constraint follows and is
binding: *ARM 3 may add only F3 world rules and F5 output contracts (information). It is forbidden from
adding neutral descriptive prose.* If ARM 3 helps by adding words that carry no information, it has
reproduced `shuffled-plan-control` and should be read as null.

⚠ Also note: this line has already produced **six under-performing training arms** — `vlmcond-lora-100k`
0.5666, `ro-full-sp05/15` 0.5497/0.5555, `ro-aligned-sp15` 0.5452, `a1-full-sp05/15` 0.5251/0.5370 `[V]`,
all below the 0.5866 plain LoRA. ARM 3 is adjacent to a documented failure; that is a reason for care, not
for skipping it, because ARM 3 adds *text* to the prompt, not a learned conditioning branch.

Meanwhile the reorg **shortened** training prompts 330.8 → 294.1 chars corpus-wide (−11.1%), with the largest
per-family cut being **O-23 at 414.9 → 99.2 (−76.1%)** — not the −47% the draft claimed — followed by O-87
−63.7%, O-14 −54.3%, G-134 −53.7%, O-21 −50.0%, O-1 −49.8% `[V]`. Template diversity collapsed too:
**O-23 203 → 3 distinct prompts; O-13 887 → 363** `[V]`.

### G8. EvalKit is the binding constraint, and the biggest finding is O-18, not G-16

Verified evaluator facts `[V]`:

| family | weights | keyed on |
|---|---|---|
| **O-18** | snells_law 0.50 / ray_direction 0.30 / ray_completeness 0.15 / scene_fidelity 0.05 | **`_detect_red_line`**, HSV `[0,100,100]–[10,255,255]` ∪ `[160,100,100]–[180,255,255]`, `In_Domain_50_part3.py:1268-1281`; both top terms compare `gen_ray['angle']` to `gt_ray['angle']` at `:1317-1336` |
| G-41 | completion 0.45 / grid_preserved 0.35 / movement 0.20 | yellow HSV `[20,100,100]–[35,255,255]`; green+red masks for grid preservation `In_Domain_50_part2.py:833-870,:966-975` |
| O-24 | gap_identification 0.40 / last_fallen 0.35 / domino_state 0.15 / animation 0.10 | red-vs-blue domino pixels `In_Domain_50_part4.py:312-333` |
| G-43 | room_id 0.50 / marking 0.30 / visual 0.15 / fidelity 0.05 | **green** rectangular box `In_Domain_50_part2.py:1112-1128` |
| G-16 | block_visit 0.40 / path_optimal 0.30 / completion 0.20 / movement 0.10 | `_detect_blue_blocks`, hardcoded blue `[100,100,100]–[130,255,255]` `In_Domain_50_part1.py:1047,:1084-1089` |
| O-53 | time_calc 0.50 / hand_position 0.30 / rotation_direction 0.15 / fidelity 0.05 | **no colour, no `cv2.inRange` anywhere** — hour-hand angle, geometric, `In_Domain_50_part5.py:1930-2137` |

Corpus-wide: **73/100 evaluators call `cv2.inRange`; 63/100 carry hardcoded hue windows** `[V]`.

**O-18 is the decisive finding.** `_detect_red_line` gates 80% of the family score. Neither the training
prompt nor **any** of the 5 stock bench prompts contains the word "red" `[V]`. O-18 scores **0.175** against a
best-over-arms 0.862. Adding "in red" to the prompt is an addition, not a preservation — and it is the
cheapest, most mechanical score movement in the audit.

**G-16 is demoted from "decisive" to "a train/eval colour-distribution mismatch of unknown consequence."**
The evaluator facts hold (blue-only detector gating 70%; bench first frames are all blue; training templates
say "purple and pink rectangular blocks" `[V]`). But: (a) measurable headroom is only **0.075** (LoRA 0.476
vs best-ever 0.551), *below this document's own per-family interpretability threshold*; and (b) the causal
mechanism does not transfer — this is I2V, the **bench first frame fixes the block colour**, and the
evaluator only ever runs on bench videos. Training on purple/pink *prompt text* does not make the model
recolour blue bench blocks. What is real and fixable is a **lexical** mismatch: the model was trained on
"purple and pink blocks" and is asked about "blue rectangular blocks" — an F1 vocabulary problem (see D9),
not a scorer-blindness problem. The mismatch is inert unless a test shows otherwise; the test is to render
the same bench first frames with pink blocks and check whether the score collapses.

**Implication.** Before any rewrite ships, extract per-family protected tokens (every `cv2.inRange` band,
annotation noun, and `TASK_WEIGHTS` key) statically from the 24k lines of evaluator source, and make the
renderer refuse to emit a prompt missing them. That artifact **already exists in draft form**
(`evaluator_analysis.json`, `color_map.json` in the analysis scratchpad) and needs promoting, not building.

### G9. Truncation (H11) is dead — remove it from the constraint list

Longest prompt anywhere in the 100k training corpus: **915 chars / 147 words** (`O-3_symbol_reordering`),
identical in orig and reorg, against umT5 `text_len=512` `[V]`. Longest stock bench prompt: **783 chars**
`[V]`. Nothing is within a factor of 2 of the limit. The 3.7–7.3% over-512 figure in project memory refers to
**VLM plan text**, not VBVR prompts. It re-enters only if a rewrite appends a structured state block or a
plan. Budget the record at ≤900 chars and hard-gate at 480 tokens as cheap insurance; stop treating it as a
confound.

### G10. The debiasing-signature explanation for ID-down / OOD-up does not apply here

The ID−/OOD+ pattern (C3: **ID −0.0214**, OOD +0.0336 `[V]`) is the canonical debiasing signature, and the
VQA-CP literature warns it is frequently a benchmark artifact from tuning on the OOD split
`[LIT, arXiv:2005.09241, 2210.04692]`. Both explanations are unavailable here:

1. **0 of 50 OOD families appear in training** `[V]` — so no *within-family de-leaking* occurred on any OOD
   family. (This does **not** mean "no training-prompt effect under any mechanism": shared-weight transfer
   exists and this corpus measures it at C1 OOD = **−0.0253**. Only the de-leaking mechanism is excluded.)
2. The OOD movement is an **inference-prompt** effect: C2 OOD = +0.0589 [−0.0045,+0.1265] `[V]`.
3. **22 of the 140** OOD "longer" samples are instance-conflicted `[V]`, so part of it is the G3 defect.

The mundane explanation — replacing the OOD prompt set wholesale with a denser, differently-templated one,
~22% of which misdescribes the clip — fully accounts for the pattern. That said, the *structural* analogue
of the VQA-CP artifact does apply: the OOD prompt set was swapped, which is the eval-side equivalent of
tuning on the OOD split. **Do not swap the OOD prompt set again without an arm that holds it fixed.**

### G11. The scorer is unpinned, and one of the two known scorer failures was environmental

The 2026-08-03 "re-score" is a one-line import: `from ..utils import compute_optical_flow,
normalize_frame_size` → `…, safe_distance` in `Out_of_Domain_50_part1.py` `[V, diff vs .py.orig]`. It moved
exactly **10/500** samples in exactly **2 OOD families (G-24, G-54)** for both `ti2v5b-lora-100k` (+0.0162)
and `ti2v5b-fullft` (+0.0155) `[V]`.

But `oracle-plan-ceiling` moved **35/500 in 7 families** (+0.0488), and **5 of those — O-18, O-19, O-23,
O-34, O-53 — are In-Domain**, whose evaluator files were never patched `[V]`. That is an *environment*
change (OpenCV/numpy version), not the import. **Arms scored in different containers can differ by ~0.05
Overall — larger than every effect this project has chased.**

**Implication.** Pinning the EvalKit SHA is insufficient. Record `cv2.__version__`, `np.__version__` and the
container digest in every results JSON, and make `run_evaluation.py` abort if any sample carries a non-null
`error` (today a silent exception scores as a low number, not a failure).

---

## What prompt work can plausibly buy — the comparison this programme must make

| lever | measured Δ (Overall, family-clustered) | cost | status |
|---|---|---|---|
| **Oracle plan appended at inference** — the empirical ceiling for *any* conditioning-text intervention on this pipeline | **+0.0839 [+0.0419, +0.1279]** | already paid | CI excludes zero |
| **A14B dual-LoRA instead of 5B** | **+0.0395 [+0.0019, +0.0786]** | already paid | CI excludes zero |
| 32B planner text (blind) | +0.0346 [−0.0014, +0.0708] | already paid | n.s. |
| Reorg training rewrite (C1) | −0.0130 [−0.0425, +0.0176] | 1 training arm | n.s. |
| Reorg matched system (C3) | +0.0061 [−0.0392, +0.0525] | 1 training arm + 1 eval | n.s. |

**Read it plainly.** A *perfect* conditioning text is worth ~**+0.084**. A realistic prompt-schema
intervention is some fraction of that. The 1-seed training-arm MDE80 on ID-50 is **0.074**. So the programme
as designed detects an effect at the edge of its own resolution, for ~192 A100-GPU-h of arms plus diagnostics
— against alternatives (A14B; RLVR from the VideoRLVR line already named in `CLAUDE.md`) with measured,
CI-excluding-zero payoffs.

**Pre-committed decision rule.** Run D0, D1a/b/c, D5, D9, D7, D2 and D6 (all free or ≤~10 GPU-h). Spend
training arms on prompts **only if** (i) D2 shows the prompt is used on ≥6 Tier-A families, **and** (ii) D6
puts the run-level floor below 0.05, **and** (iii) D3 shows a per-family `score(P0) − score(P2)` outside the
placebo band on ≥6 Tier-A families. Otherwise spend the 8-A100 budget on A14B or RLVR — and run ARM 2 anyway
if and only if the RLVR stage is committed, because de-leaking is a *correctness prerequisite* there
(hackable reward) independent of its VBVR-Bench delta.

---

## The prompt specification — VBVR-PS/1

### P0 — RESOLVED 2026-08-12: the answer is **R2** `[V, full scan of /outputs/vbvr]`

**Ran the check. Verdict: only 7 of 100 training families ship per-clip structured fields.**

| per-sample layout | families |
|---|---|
| `first_frame.png`, `final_frame.png`, `ground_truth.mp4`, `metadata.json`, `prompt.txt` | **7** |
| `ground_truth.mp4` **only** | **93** |

The 7: `G-1_object_trajectory`, `G-11_handle_object_reappearance`, `G-12_grid_obtaining_award`,
`G-131` / `G-133` / `G-134` (size-sequence), `G-132_find_fragment_for_gap_filling`. Their `metadata.json`
carries exactly what the spec wants — `{task_id, generator, parameters{…typed…}, param_hash,
generation.seed}`, e.g. `G-131`: `parameters.sequence[{shape, color[RGB], size}], candidates[…]`.
Coverage artifact: `/outputs/analysis/p0_metadata_coverage.json`. (The scan also finds a stray
`Wan2.2-TI2V-5B` dir with no sample dirs — that is the metadata.csv holder, not a generator.)

**Consequence: R1 covers 7 families; the other 93 must go through R2.** The spec as written is not
buildable in place for 93% of the corpus, and the ~1 person-week renderer estimate is now a floor.

**But R2 is more tractable than this document assumed, and the 7 families make it verifiable.** Slot
recovery is *not* blind regex: every generator's `src/prompts.py` exposes the named-slot `PROMPT_TEMPLATE`
that emitted the string, so the parser is built **from the template** (escape literals, capture slots) —
and 62 of 100 generators have exactly one normalised template (`dataset-realignment-plan.md` §6.1), so most
parsers are one regex. Gate it two ways:

1. **Round-trip gate (all 100):** re-render the original prompt from recovered fields; require **byte
   equality on 100% of that family's clips** or the family falls back to targeted per-family edits.
2. **Labelled-validation gate (the 7):** those families have both `metadata.json` *and* an emitted prompt,
   so parse them and check the recovered fields against the ground-truth JSON. **That is a free, exact
   correctness test for the parser before it is trusted on the other 93** — and it is the check the reorg
   rewrite never had, which is why it shipped `"a unknown"`. Note G-131/G-132/G-133/G-134 are in the 7 *and*
   in the analogy cohort, so the validation set overlaps the families we most want to edit.

Original instructions retained below for reproduction:

**~5 minutes, `k8s/pod-monitor.yaml` (1 cpu / 2Gi, no GPU):**

```bash
kubectl apply -f k8s/pod-monitor.yaml
kubectl -n svcl-self-improve exec think-gen-mon -- sh -c \
  'for f in O-53_clock O-18_glass_refraction G-43_understand_scene_structure G-16_grid_go_through_block \
            O-47_sliding_puzzle O-13_shape_outline_then_move O-24_domino_chain_gap_analysis \
            G-13_grid_number_sequence O-15_ball_bounces_given_time G-31_directed_graph_navigation; do
     echo "== $f"; ls /outputs/vbvr/${f}*/*/*/ 2>/dev/null | head -20; done'
```

Three routes and their consequences — **state which one applies before writing any prompt:**

| route | condition | consequence |
|---|---|---|
| **R1** | per-clip `metadata.json` present | render in place; clips and `sample_dir`s unchanged; **spec valid as written**; the `sha1(sample_dir)` style assignment holds; ARM 1/ARM 3 are genuine prompt A/Bs |
| **R2** | metadata absent | the only in-place route is field recovery from prompt text, which the spec forbids. Either lift the ban **with a round-trip test** (re-render the original template from recovered fields; require byte-equality on 100% of clips, per family) or drop VBVR-PS/1 in favour of targeted per-family edits |
| **R3** | regenerate via `examples/generate.py --no-videos` | `--seed` default is "Random" → **new instances → new videos → not a prompt A/B**. Re-cost as a full data arm (~100k clip re-render), not a prompt arm |

**What is already in hand (this reduces the renderer to mechanical work under R1/R2):** all 150 generator
repos are cloned locally; each exposes `src/prompts.py` with a named-slot `PROMPT_TEMPLATE` and a typed
`get_prompt(...)`, plus `src/config.py` / `src/generator.py`
`[V, e.g. gens/O-53_clock/src/prompts.py:17-40]`. The renderer is therefore ~100 mechanical patches to one
file per family. **Budget ~1 person-week for 100 families**, which the draft costed at zero.

### D0 — the F4-vs-D2 legibility pass `[BLOCKING, first in run order]`

> A parameter is **F4** iff a human **cannot** read it off the first frame at the 384×384 training
> resolution. Otherwise it is **D2**.

This decision is applied 100 times and everything downstream is blocked on it. Protocol, reusing the
convention already set in `dataset-realignment-plan.md` §5.5 Gate 4:

- 3 samples/family × 100 families = **300 first-frame crops at 384×384**.
- **2 independent annotators**, 3-way label `{legible / illegible / ambiguous}`, **discard on
  non-consensus**, report Cohen's κ and the rejection rate. Expect κ ≈ 0.6 (field norm).
- Output artifact: **`docs/f4-d2-legibility.json`**, one row per `(family, parameter)` with the verdict,
  read by the renderer.
- **Default on ambiguous = F4 (keep)**, so a rewrite never removes information it cannot prove is visible.
- Cost: ~2 CPU-h extraction + ~4 person-h labelling.

Worked, pending D0: O-18's `n = 1.92` is F4 (invisible). O-18's "the incident angle is 59.6 degrees" is D2
(the incident ray is drawn). O-53's "after 8 hours" is F4; "The clock shows 3:49" is D2.

### Fields

| id | field | rule |
|---|---|---|
| F1 | `SCENE_CONTRACT` | grounding vocabulary naming objects by appearance. May vary with the instance. **May never assert a value the model is asked to compute.** Must use the bench's surface forms where D9 finds a mismatch. |
| F2 | `OBJECTIVE` | the question/imperative. Family-constant. |
| F3 | `WORLD_RULE` | sample-independent dynamics ("the ray bends toward the normal on entering the denser medium"). Family-constant, never instantiated on this sample. **Keep or add.** |
| F4 | `QUERY_PARAM` | instance-specific parameters **not legible in the first frame** (decided by D0, never by rubric). |
| F5 | `OUTPUT_CONTRACT` | rendering conventions the scorer keys on. Emitted **verbatim from the D5 protected-token list**. **No F5 token may be assigned before D5 runs.** |
| F6 | `INVARIANT` | what must not change (camera, dial, grid structure, untouched attributes). |
| F7 | `STYLE_SALT` | register selector; carries zero task information. |

### Deny classes

| id | class | examples |
|---|---|---|
| D1 | `ANSWER` | derived result, chosen option, final value, path, trajectory |
| D2 | `STATE_ECHO` | instance state legible in the first frame (per D0) |
| D3 | `DERIVATION` | the rule worked through on *this* instance |
| D4 | `OPERATOR_NAME` | the named law/algorithm/category mapping, **only when identifying it is the competency** |
| D5 | `TASK_CONSTANT` | (IF families) no family may be renderable from a single byte-identical string |

### Rendering, and how style is made orthogonal to leak by construction

Three registers: **TERSE** (F2+F4+F5), **DESCRIPTIVE** (F1+F3+F2+F4+F5+F6), **IMPERATIVE** (F2 as command
+F4+F5+F6). Assign `style_idx = int(sha1(sample_dir).hexdigest(), 16) % 3`.

That is a function of the *clip id only*, so it is (i) deterministic, (ii) identical in every arm — a paired
cross-arm comparison differences style out exactly, (iii) balanced within every family and every leak
condition, so style cannot correlate with the intervention, (iv) reproducible with no stored mapping. At eval
time emit all three styles and report style as a blocking factor. **This only holds under P0 route R1/R2;
under R3 the sample_dirs change and the property is lost.**

This is the control the reorg never had. It also fixes a structural deficiency: **57/100 families have
exactly one normalised template, 60/100 have ≤2, and the corpus has 5,945 normalised templates (12,812
distinct exact strings) for 99,958 clips** `[V]`. Wan's own pretraining used "captions of differing lengths …
and styles" `[LIT, arXiv:2503.20314]`, which a single-template fine-tune destroys.

### Length rule

Hold each rewrite within ±40% of the family's original mean char count unless the change is an F3/F5
addition, and hard-cap at 900 chars / 480 tokens (G9). Report per-family char deltas alongside every arm.

---

## Worked rewrites

Each block: verbatim original `[V, family_exemplars.json / template_inventory.json]`, field assignment, three
registers, char counts. **F5 assignments marked ⚑ are provisional and must be re-confirmed against D5.**

### O-18 glass_refraction — Tier A #1 (lora 0.175, headroom 0.687)

**Current training prompt (357 ch):**
> "A light ray enters glass from air. The glass refractive index is 1.92, and the incident angle is 59.6
> degrees. Using Snell's law, predict how the light ray refracts as it enters the glass. Draw the refracted
> ray from the point where the incident ray hits the glass surface, extending to the image edge. Show the
> complete refracted ray path inside the glass."

**Bench prompt (00003):** "Given the refractive index of glass = 1.92, predict the light refraction through
the glass surface. The refracted ray must extend all the way to the edge of the image."

Fields: **F4** = `n = 1.92` (keep — invisible). **D2** = "the incident angle is 59.6 degrees" (the incident
ray is drawn). **D4** = "Using Snell's law". **F5** ⚑ = "extending to the image edge" (`ray_completeness`
0.15, already present) **plus the word "red"** — an **ADDITION**, absent from every existing prompt, justified
by `_detect_red_line` at `In_Domain_50_part3.py:1268-1281` driving `snells_law` (0.50) + `ray_direction`
(0.30). **F3** = the bend-toward-normal mechanism (added, because removing the law name without the mechanism
under-specifies).

Three **arm-tagged** variants — this is the one place the arms must not be mixed:

- **ARM 1 (paraphrase only; angle and "Snell's law" retained; no "red")** — 352 ch:
  "A light ray travels from air into a block of glass with refractive index 1.92, meeting the surface at an
  incident angle of 59.6 degrees. Using Snell's law, predict how the ray refracts on entering the glass. Draw
  the refracted ray from the point where the incident ray meets the glass surface, extending to the image
  edge, and show its complete path inside the glass."
- **ARM 2 (= ARM 1 minus the incident angle and the law name)** — 232 ch:
  "A light ray travels from air into a block of glass with refractive index 1.92. Predict how the ray
  refracts on entering the glass. Draw the refracted ray from the point where the incident ray meets the
  glass surface, extending to the image edge."
- **ARM 3 (= ARM 2 plus the F3 mechanism and the F5 "red" token)**, three registers:
  - **TERSE (187 ch):** "A light ray enters glass from air; the glass has refractive index n = 1.92. Predict
    how the ray refracts on entering. Draw the refracted ray in red from the entry point to the image edge."
  - **DESCRIPTIVE (350 ch):** "A light ray travels through air and meets a block of glass whose refractive
    index is 1.92. Entering a denser medium, the ray bends toward the surface normal. Predict how the ray
    bends as it crosses into the glass. Draw the refracted ray in red, starting where the incident ray meets
    the glass surface and continuing to the edge of the image."
  - **IMPERATIVE (218 ch):** "Refract the incoming ray into the glass. The glass has refractive index
    n = 1.92. Draw the refracted path in red from the entry point on the glass surface to the image edge, and
    show the complete path inside the glass."

### O-53 clock — Tier A (lora 0.416, headroom 0.182; the cleanest pure-D2 family)

**Current training prompt, one normalised template for all 1000 clips (72 ch):**
> "The clock shows 3:49. Show what the clock will look like after 24 hours."

**Bench (00000):** "Starting from the shown time, demonstrate how the clock will appear 4 hours later by
moving the hour hand accordingly." — states **no** time.

**D2** = "The clock shows 3:49". **F4** = the increment. **F6** = dial/numerals/camera unchanged.
**"by moving the hour hand" is F7/style, NOT F5** — `ClockTimeEvaluator` (`In_Domain_50_part5.py:1930-2137`)
contains **zero colour references and zero `cv2.inRange` calls**; it detects the hour-hand angle geometrically
and compares gen vs GT `[V]`. It is worth adding for train↔bench lexical alignment (D9), not as contract
preservation.

- **TERSE (118 ch):** "Advance the clock shown in the frame by 8 hours. Move the hour hand to its new
  position and hold the final clock face."
- **DESCRIPTIVE (259 ch):** "An analog clock is shown. Starting from the time currently displayed, advance
  the clock by 8 hours and demonstrate how it will appear, moving the hour hand accordingly. Keep the dial,
  the numerals and the camera unchanged, and end on the resulting clock face."
- **IMPERATIVE (139 ch):** "Move the hour hand forward by 8 hours from the time shown. Do not change the dial
  or the camera. End the video on the resulting clock face."

Ship a **data fix** in the same pass: the generator emits 24-hour increments, for which the answer equals the
input `[V, exemplar above]`. Resample any increment ≡ 0 (mod 12). See Workstream 2.

### G-43 scene_structure — Tier A #2 (lora 0.413, headroom 0.567; no leak, spec deficit)

**Current training prompt (135 ch, `distinct_exact` = 4):**
> "The scene shows a floorplan with multiple rooms. Identify the kitchen and draw a green rectangular box
> around it to highlight it."

Bench is byte-identical in style (kitchen ×3, bathroom ×2) `[V]`. **F5** ⚑ = "green rectangular box"
(`marking` 0.30, `In_Domain_50_part2.py:1112-1128`) — preserve verbatim.

The **icon legend is now verified from the generator**, not guessed
`[V, gens/G-43_understand_scene_structure/src/generator.py:292-627]`: bedroom → bed with headboard; kitchen →
counter/cabinets + **stove with burners** + sink; bathroom → **toilet** (tank + bowl + seat) + sink with
mirror; living → carpet/rug + sofa; storage → shelving.

⚠ **But supplying that legend is a D4 case, not an F3 addition.** The bench asks "Identify the kitchen…";
knowing kitchen ⇒ stove+sink **is** the competency being tested, and `room_id` (0.50 of the family) is exactly
the term the legend short-circuits. So it must be a **bitmask arm**, not a default:

- **legend OFF (default, ARM 1/2):** "A floorplan with several rooms is shown. Identify the kitchen and draw
  a green rectangular box around it to highlight it. Keep the floorplan otherwise unchanged." (168 ch)
- **legend ON (ARM 3 only, tagged):** prepend "Rooms are identified by their furniture: a kitchen has a stove
  and counters, a bathroom a toilet and a sink, a bedroom a bed, a living room a sofa and a rug." (+175 ch)

### O-47 sliding_puzzle — Tier A #3 (lora 0.220, headroom 0.780, nvals 25) ⚠ read the caveats

**Training (443 ch, `distinct_norm` = 1, **0 clips changed by reorg**):**
> "Complete this sliding puzzle. The goal is to arrange the numbered tiles in **sequential order** (filling
> each row from left to right, with rows from top to bottom), with **the blank space** at the bottom-right
> corner.\n\nRules: Only tiles adjacent to **the blank space** can be moved. Slide one tile per move into
> **the blank space**.\n\nComplete in exactly 6 moves.\n\nDo not make extra moves. Keep the camera view fixed
> and maintain the grid structure unchanged."

**Bench** says "**grid order**" and "**the empty space**" and "Complete in exactly **5** moves" on all 5
samples `[V]`.

Two caveats that the draft's "lexical mismatch only" hid:

1. **Not lexical only.** The reorg override says 12/10/12/8/5 moves against the stock bench's uniform 5 — a
   quantitative conflict on 4/5 samples. At least one prompt set misstates the required move count. **No
   training rewrite can fix a mis-specified bench prompt. Prerequisite: verify against the O-47 generator/GT
   whether 5 moves is correct for all five bench samples before touching this family.**
2. **The headroom is a detector flip, not a reasoning gap.** O-47 is this document's own **largest placebo
   outlier (+0.753)**, its `ceil` = 1.000 comes from a different arm class (`ro-full-sp05`, VLM-conditioned),
   and its 25 distinct score values are **bimodal** — a low mode ≤ 0.22 and a high mode ≥ 0.72 `[V]`. So
   headroom ≈ P(detector fires). **Gate O-47 on D1b/D1c** before spending on it.

Direction (zero information change, emit both lexicalisations across the 3 registers):
- **TERSE:** "Solve the sliding puzzle in exactly 5 moves. Arrange the numbered tiles in grid order, row by
  row from top-left, leaving the empty space at the bottom-right. Move only tiles next to the empty space."
- **DESCRIPTIVE:** the current text with "sequential (grid) order" and "the blank (empty) space".
- **IMPERATIVE:** "Slide tiles into the empty space, one per move, until the numbers read in grid order from
  the top-left and the empty space is at the bottom-right. Use exactly 5 moves, no more. Keep the camera
  fixed and the grid structure unchanged."

### G-31 directed_graph_navigation — Tier A #4 (lora 0.686, headroom 0.305, no leak)

**Current (517 ch):** "…a network of nodes connected by directed edges … with a green starting node, a red
ending node, and a blue triangular agent positioned at the green starting node. The agent can only move along
edges in the direction they point … Move the blue triangular agent from the green starting node to the red
ending node along the path with the minimum number of steps."

Already VBVR-PS/1-shaped: F1 colours, F3 movement rule, F2 objective, path withheld. **Style pass + D5
protected-token check + D9 lexical check only.** No information edit.
- **TERSE:** "Move the blue triangular agent from the green node to the red node in the fewest steps, using
  edges only in their arrow direction."
- **IMPERATIVE:** "Follow the arrows. Take the blue agent from the green start node to the red end node along
  a shortest directed path, one node per step."

### G-138 spot_unique_non_repeated_color — Tier A #5 (lora 0.581, headroom 0.297)

**Current (307 ch):** "The scene shows 6 geometric shapes with different colors. Exactly one color appears
only once, while every other color appears at least twice. First find the shape whose color is unique, then
outline that entire shape with a **black contour**. Do not add any extra marks. Show the complete marking
process step by step."

**F3** = the uniqueness invariant (keep). **F5** ⚑ = "black contour" (annotation noun). ⚠ G-138's evaluator
does **not** read intermediate frames `[V, AST scan]`, so "show the complete marking process step by step" is
F7/style here, not a contract — it is a free candidate for the choreography ablation, not a preservation.
- **TERSE:** "Exactly one of the six shapes has a colour that appears only once. Outline that shape with a
  black contour. Add no other marks."
- **DESCRIPTIVE:** current text, unchanged content, softened register.
- **IMPERATIVE:** "Find the shape whose colour is not repeated and draw a black contour around it, step by
  step. Leave every other shape untouched."

### O-13 shape_outline_then_move — Tier A #6 (lora 0.406, headroom 0.289, dosed)

**Current (429 ch, 887 distinct):** "…On the top row, a filled **L_shape** first becomes an outline-only
L_shape (step 1), then **moves down by a large amount** (step 2). On the bottom row, the **cross** starts
filled. Apply the same two-step transformation: first convert it to outline-only style, then move it down by
a large amount…"

**Reorg (250 ch)** deleted the operator *types* along with the arguments and **cut the invariant clause**,
collapsing 887 → 363 distinct prompts `[V]` — over-deletion.

**D1** = the operator arguments ("down by a large amount"). **D2** = operand names ("L_shape", "cross").
**F3** = keep the operation *types* (style change, then translation). **F6** = **restore** "keeping its shape
and size the same while only the style and position change."
- **TERSE:** "Complete the analogy: apply the same two-step transformation — a style change, then a
  translation — to the bottom-row shape. Keep its shape and size unchanged."
- **DESCRIPTIVE:** "The scene shows an analogy A→B→C :: D→?→? with two rows of shapes and arrows. The top row
  demonstrates a two-step transformation: first a change of fill style, then a movement. Apply the same two
  steps, in the same order, to the bottom-row shape, keeping its shape and size the same so that only the
  style and position change."
- **IMPERATIVE:** "Apply the top row's two steps to the bottom row: change the fill style first, then move
  the shape. Do not change its shape or size."

### G-13 grid_number_sequence — Tier A #7 (lora 0.573, headroom 0.223, no leak)

**Current (628 ch):** rules stated, path withheld; F1 colours + F3 movement + F2 objective are already
correct `[V]`. **Style pass only.** Reads intermediate frames `[V]` → keep any process clause.
- **TERSE:** "Take the orange agent from the green start point through the yellow numbered cells in the order
  1, 2, 3, then to the red end point, using the shortest path between each pair."
- **IMPERATIVE:** "Move one cell at a time, up/down/left/right. Visit yellow cell 1, then 2, then 3, then
  reach the red end point. Take the shortest route between each pair; you may pass through the end point on
  the way."

### G-29 chart_extreme_with_data — Tier A #8 (lora 0.556, headroom 0.212)

**Current (211 ch):** "…a bar chart titled 'Weekly Website Visit Statistics' … Find the week with the highest
visits and draw a **red rectangular border** around the corresponding bar to highlight it."

**F5** ⚑ = "red rectangular border". The open question is **D2**: are the bar data values legible at 384×384?
**Blocked on D0** — if legible, any numeric restatement is D2; if not, it is F4.
- **TERSE:** "Draw a red rectangular border around the tallest bar in the chart."
- **DESCRIPTIVE:** current text.
- **IMPERATIVE:** "Identify the bar with the highest value and outline it with a red rectangle. Leave the rest
  of the chart unchanged."

### O-15 ball_bounces — Tier A #9 (lora 0.349, headroom 0.208, dosed) — data defect, not a leak

**Correction to the draft's evidence.** O-15 has **one normalised template** covering 1000 clips
(`"…bouncing # times… after the #th bounce…"`); the bounce count is a **slot**, `distinct_exact` = 5, and
exemplars show both "3 times / 3th bounce" and "5 times / 5th bounce" `[V, template_inventory.json +
family_exemplars.json]`. The stock bench asks **2–5** bounces across the 5 samples ("2-3 bounces… Stop after
the 2nd/3rd bounce"; "4-5 bounces… Stop after the 5th bounce") `[V]` — **not 4–5**.

**The genuine defect is the ordinal renderer:** training emits `#th` for every N — "**3th**", "**2th**" —
against the bench's correct "2nd" / "3rd" / "5th" `[V]`. Fix the renderer. **Delete "widen the trained bounce
range"** — it has no basis in the local bundle; re-derive it, if wanted, from the bounce-count distribution in
`metadata.csv`, which is not in the bundle. **[UNVERIFIED — needs the metadata.csv scan]**

- **TERSE:** "Bounce the ball off the boundary walls 3 times, following the direction arrow. Stop after the
  3rd bounce, at the wall where it last hits."
- **IMPERATIVE:** "Launch the ball along the arrow. Let it reflect off the walls exactly 3 times and stop at
  the 3rd bounce."

### O-38 majority_color — Tier A #10 (lora 0.526, headroom 0.235, nvals 32)

**Current (223 ch):** "…Count how many objects are of each color. Identify the majority color … Then make all
objects of other colors vanish, while the majority color objects remain stationary."

**D3** risk = "Count how many objects are of each color" is the derivation narrated. **F6** = majority objects
stationary.
- **TERSE:** "Make every object vanish except those of the most common colour, which must stay exactly where
  they are."
- **DESCRIPTIVE:** "The image shows multiple coloured objects. One colour is more common than any other.
  Remove all objects that are not of that colour, and leave the remaining objects motionless in place."
- **IMPERATIVE:** "Delete the minority-colour objects. Keep the majority-colour objects stationary."

### G-134 / G-131 analogy select — Tier A #11 (lora 0.682 / 0.792, headroom 0.118 / 0.072, dosed)

**Current G-134 (544 ch):** "…their sizes strictly alternate between LARGE and SMALL from left to right.
First observe the size-alternation pattern and **determine whether the next item should be LARGE or SMALL**,
then select the one correct option … **Circle the correct option** and show the full process step by step."
**Reorg (252 ch)** deleted the operator type *and* the arguments.

**D1** = "determine whether the next item should be LARGE or SMALL" (the answer). **F3** = "sizes strictly
alternate" (the family spec — keep). **F5** ⚑ = "Circle the correct option".
- **TERSE:** "The sequence alternates strictly between large and small. Circle the option in the CHOICES area
  that continues it in shape, colour and size."
- **IMPERATIVE:** "Continue the alternating size pattern. Circle the one correct option out of four."

### O-10 shape_outline_fill — Tier A #12 (lora 0.798, headroom 0.201, dosed)

**Current (188 ch):** "Follow the visual pattern A:B :: C:? where the first row shows a style change between
two identical shapes. Animate the second-row right shape so that its fill or outline style matches the same
transformation." Same field rule as O-13: keep the operator TYPE, drop the arguments.
- **TERSE:** "Apply the first row's fill/outline change to the second-row right shape."
- **DESCRIPTIVE:** "The first row shows two identical shapes differing only in fill style. Apply the same
  style change to the right-hand shape of the second row, keeping its shape, size and position unchanged."

### O-24 domino_chain_gap — the Group-A constant-template exemplar (lora 0.265, headroom 0.084, dosed)

**Current (293 ch, `distinct_exact` = 1):** "Analyze the domino chain to find which domino is the last to
fall. Push the first domino and watch as each domino **falls and turns red**. The chain will stop when it
reaches a gap that is too wide. This gap will be marked **\"TOO FAR!\" in red**. The last fallen domino will
be **circled in green** as the answer."
**Reorg (203 ch)** deleted the "TOO FAR!" marker sentence — an F5 deletion, not a leak removal.

**F5** ⚑ (verified weights, `In_Domain_50_part4.py:312-333`): "turns red" (`last_fallen` 0.35 +
`domino_state` 0.15 = 50% of the family, red-vs-blue pixel ratio) and "circled in green"
(`gap_identification` 0.40). **Preserve all three annotation phrases verbatim.** Reads intermediate frames
`[V]` → keep the sequential-falling clause (`animation_quality` 0.10).
This family is D5-`TASK_CONSTANT` (one string for 1000 clips), so the 3-register renderer is the *only*
change of substance:
- **TERSE:** "Push the first domino. Each falling domino turns red. The chain stops at a gap that is too
  wide; mark that gap \"TOO FAR!\" in red and circle the last fallen domino in green."
- **IMPERATIVE:** "Topple the chain from the first domino, turning each fallen domino red in sequence. Where
  the gap is too wide the chain stops — label it \"TOO FAR!\" in red and circle the last fallen domino in
  green."

### G-22 — IF P0 grounding-shortcut (from `docs/vbvr-if-prompt-audit.md`)

**Current (240 ch):** "The scene shows two identical diamond objects, one on the left and one on the right,
with a green attention box around the right object. The diamond objects remain stationary and unchanged
throughout. Move the green attention box from the right object to the left object."

**D2** = "around the right object" + "to the left object" (the box visually identifies the source).
**F5** ⚑ = "green attention box". **F6** = objects stationary.
- **TERSE (98 ch):** "Move the green attention box shown in the first frame to the other object. Keep both
  objects fixed."
- **DESCRIPTIVE (206 ch):** "Two identical diamond objects sit side by side, and a green attention box
  surrounds one of them. Move the green attention box to the other object. Both diamonds stay stationary and
  unchanged throughout."
- **IMPERATIVE (112 ch):** "Shift the green attention box from the object it currently marks to the other
  object. Do not move the objects."

### G-26 — IF P0 identity-through-swap

**Current (247 ch):** "**The left object is red and the right object is orange.** The scene shows two
objects, one on the left and one on the right. Swap the positions of the left and right objects. After the
swap, draw an arrow below the object that was originally on the left, pointing up at it."

**D2** = the colour sentence (a textual identity cue that removes the tracking task; 8,830/10,000 rows have
differing colours `[docs/vbvr-if-prompt-audit.md]`). **F5** ⚑ = "arrow … pointing up". Keep the swap and the
original-side query.
- **TERSE (146 ch):** "Swap the two objects' positions. Then draw an arrow below the object that started on
  the left, pointing up at it."
- **DESCRIPTIVE (218 ch):** "Two objects sit side by side. Swap their positions. After the swap, identify the
  object that was originally on the left and draw an arrow beneath it, pointing upward at it."
- **IMPERATIVE (139 ch):** "Exchange the left and right objects. Mark the one that began on the left with an
  upward-pointing arrow below it."

---

## High-impact families first

⚠ **SUPERSEDED as a selection rule** — see the objective correction at the top. Read the table below as
"which families could show a *local* effect if one existed", not as "which families to fix". Selection is
now leak severity × training-corpus share, with the endpoint on OOD.

**Ranking rule (as originally written)** = (train prompt discloses instance state the bench withholds) ×
(usable headroom) × (evaluator non-degenerate). Headroom = best family-mean over the **18 post-fix arms**
minus the current LoRA family-mean. **`ceil*` is a best-over-arms proxy, not a measured ceiling** — that is what D1 partially
replaces, and it can invalidate rows here. `nvals` = distinct score values the evaluator emitted across
18 arms × 5 samples (90 cells); low `nvals` = quantised evaluator.

| # | family | lora | ceil\* | head | nvals | dosed | leak class | concrete rewrite |
|---|---|---|---|---|---|---|---|---|
| 1 | **O-18** glass_refraction | 0.175 | 0.862 | **0.687** | 90 | yes | D2 incident angle + D4 "Snell's law"; **F5 gap: no prompt ever says "red"** | see arm-tagged block above |
| 2 | **G-43** scene_structure | 0.413 | 0.981 | 0.567 | 87 | no | **no leak** — spec deficit; icon legend is a **D4 case** | keep "green rectangular box" verbatim (0.30); legend only as an ARM 3 bitmask |
| 3 | **O-47** sliding_puzzle | 0.220 | 1.000 | 0.780 | 25 | no | lexical mismatch **+ a bench move-count discrepancy of unknown provenance** | emit both lexicalisations; **gate on D1b/D1c** (bimodal detector) and on verifying the bench's 5-move claim |
| 4 | **G-31** directed_graph_nav | 0.686 | 0.991 | 0.305 | 85 | no | none | style pass + D5/D9 checks |
| 5 | **G-138** spot_unique_colour | 0.581 | 0.879 | 0.297 | 53 | no | none | keep "black contour" verbatim; style pass. Evaluator does **not** read intermediate frames `[V]` → the process clause is style, not contract |
| 6 | **O-13** shape_outline_then_move | 0.406 | 0.695 | 0.289 | 31 | yes | D1 operator *arguments* + D2 operand names | delete arguments/operand names; **keep** operation types (F3); **restore** the invariant clause reorg cut |
| 7 | **O-38** majority_color | 0.526 | 0.761 | 0.235 | 32 | no | D3 derivation narration | drop "count how many"; keep the stationarity invariant |
| 8 | **G-13** grid_number_sequence | 0.573 | 0.795 | 0.223 | 90 | no | none (rules stated, path hidden) | style pass only |
| 9 | **G-29** chart_extreme_with_data | 0.556 | 0.768 | 0.212 | 90 | no | audit D2 (data values may be legible) | **blocked on D0** |
| 10 | **O-15** ball_bounces | 0.349 | 0.557 | 0.208 | 81 | yes | **data defect** (ordinal renderer emits "3th"/"2th") | fix the renderer; bench asks 2–5 bounces |
| 11 | **O-10** shape_outline_fill | 0.798 | 0.999 | 0.201 | 73 | yes | D1 arguments | as O-13 |
| 12 | **O-53** clock | 0.416 | 0.598 | 0.182 | 85 | no | **D2, pure** | as specified; + resample the ≡0 mod 12 increments |
| 13 | **G-134 / G-131** analogy select | 0.682 / 0.792 | 0.800 / 0.864 | 0.118 / 0.072 | 90 / 79 | yes | D1 arguments | keep "Circle the correct option" verbatim |

\* proxy, pending D1. **Reporting rule reminder: do not interpret any per-family gap below 0.37 (G1).** Rows
4–13 are all below that; they are a *work queue*, not a set of readable predictions.

### Rejected from your Priority-0, with numbers `[all V]`

| family | why rejected |
|---|---|
| **O-12** | lora **0.958**, ceil 1.000, headroom 0.042, only **8 distinct score values**. Its bench prompt is "Complete the analogy by revealing the shape with the correct color and scale." — zero instance information, so the training leak is already unmeasurable. |
| **O-75** | lora **0.981**, headroom 0.018. And the *bench* prompt states the tube heights too — de-leaking training while the bench stays leaked is a guaranteed loss. |
| **O-45** | lora **0.960**, headroom 0.020, 17 distinct values. Your diagnosis (drop "fibonacci") is right and the reorg did the opposite, but the family has nowhere to go. |
| **O-52** | headroom looks like 0.300 but the evaluator emits **12** distinct values, the base model is a constant 0.400, and the family moved **+0.267 with zero prompt change**. |
| **O-37** | **3 distinct values** across 90 cells. One sample flip = 0.194 on the family mean. |
| **O-14, G-21** | lora **1.000**, headroom 0.000, nvals 6. Saturated; nothing to gain. |
| **O-7, O-1, G-132** | **not in VBVR-Bench.** Unmeasurable on the headline metric. |
| **O-7 specifically** | your §4E attribution is wrong: `"a unknown oval becomes a unknown oval"` appears **998/1000 times in the ORIGINAL** prompts, with identical defect counts in orig and reorg `[V, family_summary.json defects_orig_counts == defects_reorg]`, alongside an `empty_slot` defect at the same 998. The colours were already redacted upstream. O-7 needs its slot **filled** (port O-12's indexed `color_NNN` scheme), not de-leaked. Also: 998/1000 in the balanced 100k — the "9,987" figure is the full 1M corpus. |

### Additions your list is missing

- **O-23** domino_chain_branch — the **largest reorg-induced text collapse in the corpus**: 414.9 → 99.2
  chars (**−76.1%**) and 203 → **3** distinct prompts `[V]`, i.e. the exact D5 `TASK_CONSTANT` failure mode
  the schema forbids. Headroom is only 0.033 so it is **not** a score target, but it is one of the 12 ID
  families whose evaluator reads intermediate frames `[V]`, and its reorg prompt is the strongest single
  candidate for a "de-leaking destroyed the instance signal" correctness fix. Direction: restore
  instance-level parameterisation (branch topology, junction count) as F4/F1, keep the process contract,
  keep the answer (final tilt state, per-branch outcome) deleted.
- **G-34, O-55, G-27** — genuinely new high-instance-entropy families the reorg never touched. Full ranking
  by `log2(distinct_exact)` among untouched families: **O-36 9.96, O-52 9.93, O-53 9.93, G-34 9.65,
  O-55 9.53, O-37 9.40, G-27 9.23** `[V]` — of which O-52 is already rejected (quantised evaluator), O-53 is
  Tier-A #12, and O-36/O-37/O-55 are the IF audit's P1 set. So the new names are **G-34, O-55, G-27**.
- **G-16** — a train/eval **colour-vocabulary** mismatch (training says "purple and pink blocks", bench says
  "blue rectangular blocks", evaluator detects blue only, 70% of family weight) `[V]`. Headroom **0.075**,
  below the interpretability threshold. Fix as an F1/D9 lexicalisation, not as a claimed score lever.

### Reconciliation with `dataset-realignment-plan.md` §6.2 (the 18 untouched PR generators)

| generator | this document's verdict |
|---|---|
| G-13, G-16, G-31, G-43, O-47, O-53 | **promoted** — in the Tier-A table above |
| G-51, O-44, O-19, O-52, G-132, G-15, G-18 | **demoted** — G-51 head 0.160 / O-44 0.038 / O-19 0.001 (already carries neither law name nor mechanism) / O-52 quantised / G-132 not in bench / G-15 head ~0 / G-18 head low |
| **G-12** | **not a target despite being "our worst family" (0.020 plan acc).** Not a VBVR-Bench family `[V]` → no readable endpoint. Keep in the audit queue; it belongs to Workstream 2 or an in-house eval, not to a bench-scored prompt arm. |
| **G-14, G-17, O-8** | **left in the audit queue.** Not bench families (G-14, G-17) or `distinct_exact` = 352 with no measured headroom (O-8). Style pass + protected-token gate only. |
| G-32 | as G-31: style pass, no information edit |

---

## Directions for every other family

Coverage of all 100 training families, with a **machine-checkable membership rule** per group so nothing falls
through. Each group carries a **decision rule resolved by a diagnostic**, not by rubric.

### A. The 42 single-constant-prompt families (41,958 clips) — 12 of which reorg already rewrote

Rule: `family_summary[f]['orig']['distinct_exact'] == 1` `[V]`. A text-only *instance* shortcut is impossible
by construction. The live risk is the mirror: D5 `TASK_CONSTANT` → frame-only execution.
**Decision rule:** run D3's TXT-BLIND arm. A family where `score(correct) − score(empty prompt)` falls inside
the placebo band is running frame-only.
**Default action:** 3-style renderer only (1 → 3 templates, free). Stop rewriting constant templates —
G-131/133/134, G-35, G-41, G-44, G-46, G-48, O-21, O-24, O-31, O-87 were all in this class.
**Failure branch, defined:** "counterfactual pairing" = for a given family, mint pairs that share a first
frame but differ in prompt-determined answer (or share a prompt and differ in first frame), so neither channel
alone determines the output. Under P0 route R3 only; costed as a data arm.

### B. The 53 Instruction-Following families (53,000 clips, 0 rewritten)

Rule: the 53 IF codes enumerated in `docs/vbvr-if-prompt-audit.md`.
`docs/family-classification.md:33` says IF needs no de-leaking; the IF audit (2026-08-11) names 3 P0
grounding-shortcut families (**G-22, G-26, G-39**) and 3 P1 (**O-36, O-37, O-55**). **The audit's criterion is
the correct one** — "the prompt must require the frame", not "no answer disclosed" — because for IF the prompt
*is* the task and D1–D3 barely apply. Adopt D5 as the IF deny class.
**Decision rule:** same as A. **Default action:** style renderer + protected-token gate; G-22/G-26/G-39
rewrites as drafted above and in the audit. **Reconcile the two docs explicitly; today neither references the
other.** Keep the 19-family "step by step" choreography question as a separate style ablation, per the audit.

### C. Grid / graph search — G-12…G-18, G-31, G-32 (9 families, 5 benched)

These already match VBVR-PS/1 almost exactly. Verbatim G-13: `"…a green start point, a red end point, and
yellow cells marked with numbers 1, 2, and 3 … can move to adjacent cells (up, down, left, right) … must
visit the numbered yellow cells in numerical order"` `[V]`. **Leave the information content alone.**
**Decision rule (with a numeric threshold):** run D2. Shuffle prompts *within family* 20×; take the 95th
percentile of |ΔLoss| under that permutation null as the family's threshold. Families whose correct-vs-shuffled
|ΔLoss| falls below it are prompt-inert and drop out. For the rest the **only** permitted edit is F1
colour-vocabulary alignment with the family's evaluator bands and the bench distribution (D9) — which is
exactly what G-16 needs.
**G-21** belongs here as an occlusion sibling of G-36 — but it is **saturated (lora 1.000, nvals 6)** `[V]`,
so: style pass only, no measured claim.

### D. Analogy block — O-7, O-10, O-12, O-13, O-14, G-131, G-132, G-133, G-134 (8,958 clips, 6 benched)

One uniform field rule replaces nine bespoke rewrites: **delete the operator's ARGUMENTS (the answer) and the
OPERAND NAMES (visible); keep the operator TYPE (family spec) and the invariant clause (output contract);
keep "Circle the correct option" verbatim.**
**Decision rule (D4 solver):** build a closed-form solver over the analogy operators — O-12's indexed
`color_NNN` scheme makes exact match trivial — and keep the operator TYPE only if solver accuracy **drops to
chance once the arguments are removed**. If the type alone still solves it, the type is also a leak.
O-12 (8 values) and O-14 (6 values, lora 1.000) are saturated and degenerate — style pass only.

### E. Physics-law cohort — G-35, G-48, O-15, O-18, O-19 (5 families, 3 benched)

The §4C/§5-P1 named-law ablation is **not executable as a training arm**: G-35 and G-48 are not bench
families, and O-19 is saturated (lora 0.787 vs best-ever 0.789) and already carries *neither* name nor
mechanism `[V]`. K=2 measurable cells → MDE80 ≈ 0.37. Dead as a training arm.
**Decision rule — settle it at eval time, not by fiat.** Run the bitmask through **D3** on the existing
checkpoint: A name+mechanism / B mechanism only / C name only / D neither, over the 3 benched families ×
4 conditions. That costs generations, not training, and needs no new arm. Only if D3 separates B from C does
the "keep the mechanism, drop the name" default earn its place in the schema.

### F. Colour-convention families — O-1, O-16, O-17 (3 families, only O-16 benched)

The claim that the convention word ("additive"/"subtractive") is F3 and must be kept — because it selects
which of two physically valid mixing models this world uses — is **testable, not axiomatic**.
**Decision rule:** run O-16 through D3 with and without the convention word. One bench family, 2 conditions.
The reorg's edits here are cosmetic ("additive color mixture of their original colors" → "additive mixture of
their colors") and must never be cited as leak removal `[V]`.
**The real O-1 leak survives untouched:** the exact RGB triple `[V]`. Fix = delete the triple (D2), keep
"additive" pending the O-16 test, keep "Fill the white-bordered mixing zone" (F5 ⚑). O-1 is unbenched →
correctness fix, not a measurable one.

### G. Output-contract families — G-41, G-44, G-45, G-46, O-29, O-31

Regex-repair the two introduced defects (G-41, G-45) as hygiene, then treat them as a **style/contract**
cohort, not a leak cohort — G6 shows the clean members of this group are +0.033. **Preserve F5 verbatim
wherever the bench prompt or the evaluator carries it** (per D5). G-44 and G-46 are not bench families.

### H. Temporal / state-advance — O-23, O-37, O-52, O-53, O-55, O-75, O-87

Highest instance-entropy families in the corpus (9.2–9.97 bits `[V]`) and the only ones where a **closed-form
Python solver** can compute the answer from the prompt alone. That makes them the cheapest possible leak
*measurement*, not necessarily the best rewrite targets (O-52/O-37 have quantised evaluators, O-75 is
saturated, O-23 has 0.033 headroom). **Build the solver first (D4); rewrite second.** O-23 additionally
carries the template-collapse correctness fix described above.

### I. Everything else the bench cannot see (50 families) — and the in-house eval that stops this being an act of faith

Rule: `family ∉ In-Domain_50`. Half the prompt surface, including G-133, G-35, G-36, G-44, G-46, G-48, O-17,
O-1, O-7, O-87 among the rewritten `[V]`. The schema pass still edits all 100, so without an eval, **50
families' worth of edits ship unvalidated.**

**Named, spec'd, costed** — build an in-house directional eval for these 7, chosen as (rewritten by reorg) ×
(highest instance entropy) × (a concrete blocked rewrite): **O-1** (surviving RGB triple), **O-7** (empty
`unknown` slots), **G-132** (L1 selection choreography), **G-35**, **G-48**, **G-36**, **O-87**.
Evaluator spec: exact match over generator metadata fields — all 150 generators write `metadata.json` via
`core/output_writer.py` `[V, clone inspection]` — at 10–30 LOC/family per
`dataset-realignment-plan.md` §5.5 Gate 2. Cost: ~2 person-days + 7 × 50 generations (~32 A6000-GPU-h).
**Decision rule: this eval is directional only and is NEVER mixed into the VBVR-Bench headline.**
**If it is not funded, state plainly in the run log that those 50 families receive correctness edits with no
validation.**

---

## Workstream 2 — generator / data fixes (independent of the prompt schema, run in parallel)

Three verified generator-level defects. None is fixable by a prompt rewrite; all are cheap because all 150
generators are cloned locally with `--no-videos` support (prompt + metadata regeneration is free; only clip
re-render costs).

| defect | evidence | evaluator weight at risk | fix | cost | decision rule |
|---|---|---|---|---|---|
| **O-15 ordinal renderer** emits `#th` for every N ("3th", "2th") vs the bench's correct "2nd"/"3rd"/"5th" | `[V, family_exemplars.json + bench_prompts_stock.json]` | whole-family lexical mismatch | fix the ordinal formatter in `src/prompts.py`; re-emit 1000 prompts | prompts only, no re-render | ship if D1 shows the O-15 evaluator is functional |
| **O-53 degenerate increments**: the generator emits 24-hour increments, for which the answer equals the input | `[V, exemplar "after 24 hours"]` | `time_calculation_accuracy` 0.50 becomes trivially satisfiable by copying the first frame | resample any increment ≢ 0 (mod 12); ~1/12 of 1000 clips affected | prompts + ~83 clip re-renders | ship unconditionally — a task whose answer equals its input is not a task |
| **G-16 colour-vocabulary mismatch**: training templates say "purple and pink blocks"; bench and evaluator are blue-only `[100,100,100]–[130,255,255]` | `[V, In_Domain_50_part1.py:1084-1089 + template_inventory.json + bench_prompts_stock.json]` | 0.70 (`block_visit` + `path_optimal`) — **at eval time only if block colour actually varies, which it does not on the bench** | align the F1 colour vocabulary to blue (prompt-side); optionally re-render training blocks blue | prompts only, or ~1000 re-renders | **first run the falsifier**: render the bench first frames with pink blocks and check whether the score collapses. If it does not, the mismatch is inert and only the F1/D9 lexical fix ships |

Sequence in parallel with D2/D3 — none needs a bench read to justify.

---

## Diagnostics before training

### Relationship to `docs/dataset-realignment-plan.md` Part 3

| here | there | relationship |
|---|---|---|
| **D1a** | §5.4 **arm A** ("original GT video / compared against its own GT / Ceiling") | **same experiment**, already piloted at N=1 on O-39: blended **0.9214**, `task_specific` **0.860**. This document **re-scopes** it (see below) and adds D1b/D1c. |
| **D6** | **E-prereq-2** (seed-variance noise floor, P10) | identical; this document adds a fourth item (two training runs, same corpus, different seeds) |
| **D3 blind arms** | §6.5 blind-solvability (SugarCrepe instrument, small-answer-space chance floor) | this document **renames** the arms to avoid a live name collision and moves them to generation-time |
| **ARM rebuild loop** | §6.7 fix loop (`prepare_vbvr_reorg.py` join → identical LoRA recipe → prompts-only A/B) | same mechanism; this document supersedes its **costing** and adds the pre-registration |
| **ARM 1 / ARM 3** | **E3** generative training arms | same slot in the ladder; gated here on D0–D3 rather than on E0–E2 |

Where they conflict, **this document supersedes** — specifically §0.1's "de-leaking worked" headline and Part
4's "Adopt it" verdict, both of which rest on the +0.0061 the retraction table below withdraws.

### The run order — every step names a real file or is marked **NEW**

| # | instrument | command / file | cost | what it decides |
|---|---|---|---|---|
| ~~**P0**~~ | ~~Clip↔metadata binding check~~ | **DONE 2026-08-12** → `/outputs/analysis/p0_metadata_coverage.json` | — | **Answer: R2.** 7/100 families have per-clip `metadata.json`; 93 have only `ground_truth.mp4`. Renderer must parse fields back out of the emitted prompt using each generator's own `PROMPT_TEMPLATE`, gated on a 100%-byte-equality round-trip, validated first against the 7 metadata families. ~1 person-week is a **floor**, not an estimate. |
| **D0** | **First-frame legibility pass** (F4-vs-D2) | **NEW** `scripts/data/extract_first_frames.py` + 2-annotator labelling → `docs/f4-d2-legibility.json` | ~2 CPU-h + 4 person-h | The single most consequential schema decision, applied 100×. No P2 prompt set and no Tier-A rewrite may be authored before it. |
| **D1a** | **GT-video self-score.** Symlink each `ground_truth.mp4` into `In-Domain_50/<family>/NNNNN.mp4` and run EvalKit. numpy/opencv only `[V, requirements.txt]` | `pvc/VBVR-EvalKit/run_evaluation.py` + **NEW** `scripts/eval/build_gt_symlink_tree.py`, on `k8s/pod-monitor.yaml` | **0 GPU**, 1–3 CPU-h | **Broken-evaluator detector**, and a true ceiling for the **25 GT-free families (1 ID = G-45, 24 OOD)** `[V, AST scan]`. **NOT a ceiling for the other 75**: 49/50 ID evaluators reference `gt_first_frame` / `gt_final_frame` / `gt_frames`, so GT-vs-GT pins every comparison term at its maximum by construction (O-18's `snells_law` = `max(0, 1−|Δangle|/30)` → 1.0 exactly). Rule: **strike any Tier-A family whose GT self-score < 0.60** — as a breakage detector only. |
| **D1b** | **Matched-difficulty distractor floor** — score sample *i*'s GT video against sample *j*'s GT reference, same family (5×4 = 20 pairs/family) | same pass, **NEW** flag on the symlink builder | 0 GPU, +1 CPU-h | The **real chance floor**. Without it, D1a supplies no floor at all and the blind/sighted leakage ratio stays undefined. |
| **D1c** | **Trivial-baseline floor** — a static first-frame video | same pass | 0 GPU, +1 CPU-h | What a do-nothing generation scores. Combined with D1b this is what makes headroom meaningful. |
| **D5** | **Protected-token map**: every `cv2.inRange` band, annotation noun, `TASK_WEIGHTS` key, per family | **promote** the existing `evaluator_analysis.json` / `color_map.json` scratchpad artifacts to **NEW** `scripts/data/extract_protected_tokens.py` | 0 GPU, **~2 person-h** (not 1 person-day — the AST scan already exists and covers all 100) | The CI gate that makes G-41/G-217-class self-inflicted damage impossible, and the **precondition for assigning any F5 token**. Also record, per family, what fraction of `TASK_WEIGHTS` is GT-comparison. |
| **D9** | **Train↔bench lexical alignment audit** | **NEW** `scripts/data/audit_train_bench_lexicon.py` (inputs: `promptbundle/`, `bench_prompts_stock.json`) | 0 GPU, ~2 CPU-h | **32 of 50 ID families carry at least one bench-only content word (median 5.5)** `[V]` — O-30 53, O-29 43, O-34 37, O-25 36, O-52 33, O-45 33, O-75 32, O-15 30. Any family whose bench-only set intersects its D5 protected tokens gets a **mandatory F1/F5 lexicalisation fix before any leak edit** — free score movement, zero reasoning content. |
| **D7** | **Ambiguity audit (H6)**: group by (family, setup-field hash, rendered prompt), count distinct answer-field values, orig vs v2 | **NEW** `scripts/data/audit_prompt_ambiguity.py`; needs the ~200 MB parquet text+metadata pull | ~0.5 person-day + a few CPU-h | Detects under-specification *introduced* by the rewrite. **Moved AHEAD of D3**, because D3 generates against P2 and a non-deterministic P2 invalidates the run. Depends on P0's answer. |
| **D2** | **Prompt-utilisation ΔLoss**: correct vs within-family-shuffled prompt, ~50 clips × 100 families, forward passes on the existing LoRA checkpoint, with a 20× permutation null per family | **NEW** `scripts/probe/prompt_utilisation_loss.py` + **NEW** single-GPU manifest modelled on `k8s/job-vram-probe.yaml` | ~4–8 GPU-h, 1 A6000, no training | Which families the model reads at all. Every prompt-inert family dropped is a slice of a 4-A100-day arm saved. Set the prior from D2 itself — **not** from `shuffled-plan-control` (G5). |
| **D3** | **Eval-prompt A/B + blind arms** on the existing LoRA checkpoint: {P0 stock, P1 style-only, P2 de-leaked} first; {TXT-BLIND, IMG-BLIND} and the second checkpoint gated on the result | P1 = `scripts/data/prepare_vbvr_reorg_bench.py --use-original` (its own help: "Gives a STYLE-CONTROLLED companion eval that isolates the leak-strip"); empty/shuffled = **NEW** 3-line CSV emitter; then `scripts/eval/launch_vbvr_eval.sh --name <arm> --lora <ckpt> --gpu-type a6000 --prompts-csv <csv>` per arm. `run_vbvr_bench.py:467` honours an empty-string override, so TXT-BLIND needs no code change `[V]` | **~138 A6000-GPU-h** for the 3-condition de-scope (46 GPU-h per 500, `experiments.md:178`); ~460 for the full 5×2 design. **No training.** | The de-leak hypothesis itself, at MDE80 **0.056** on ID-50 (realized from C2) vs 0.074 for a 1-seed training arm. Also the two-sided shortcut: TXT-BLIND ≈ correct ⇒ frame-only. ⚠ `run_vbvr_bench.py:460` **skips existing `out_mp4`**, so every condition MUST get a distinct `--name`. ⚠ **NOT** the existing `blind-plan-arm` / `blind32b-plan-arm` / `blind8bbb-plan-arm`, which are *planner*-blind VLM arms — **no image-blind or text-blind WAN arm has ever been run.** |
| **D4** | **Closed-form blind solver** for O-52, O-53, O-1, O-12, O-75 (+ the D-group analogy operators): parse the prompt, emit the answer, exact-match | **NEW** `scripts/probe/closed_form_leak_solver.py` | 0 GPU, ~1 person-day | The first real leak *number* in the project. Judge-free; chance floor from D1b. Verifies the schema removed what it claims. |
| **D6** | **Seed floor**: re-generate `ti2v5b-lora-100k` at seeds 2, 3 on one pinned GPU model | `scripts/eval/launch_vbvr_eval.sh` + **NEW ~3-line patch** to plumb `--seed` through to `run_vbvr_bench.py --seed` (the launcher does not expose it today `[V]`) | ~92 A6000-GPU-h (2 × 46) or ~25 H100-GPU-h | Separates **decode** noise from the 0.164 residual. **Fourth item, and the only one that separates run noise from heterogeneity: two training runs on the SAME corpus at different seeds.** Until that exists, do not assert that replicate training seeds are the lever. |
| **D8** | **Scorer pin**: EvalKit SHA + `vbvr_bench/**` sha256 + `cv2`/`np` versions + container digest in every results JSON; abort on any non-null `error` | patch to `k8s/job-vbvr-eval-score.yaml` + EvalKit fork | ~3 person-h | Closes G11. A one-line import moved 2 families; an environment change moved 7 more, +0.0488 Overall `[V]`. |

**Run order: P0 → D0 → D1a/b/c → D5 → D9 → D7 → D2 → D3 → (D6 alongside).** D0, D1, D5 and D9 are free or
near-free and can invalidate the target table; D2 prunes; D3 is the actual experiment. D8 is a one-time
hygiene patch that should land before any of them produce a number worth keeping.

---

## The experiment programme

### Arms

| arm | data | what it isolates |
|---|---|---|
| **ARM 0** | existing original-prompt LoRA r32 (+ replicate seeds when budget allows) | control |
| **ARM 1** | VBVR-PS/1 **schema-neutral**: all 100 families, 3 styles, **information content unchanged** | style/paraphrase alone — **the control this project has never run** |
| **ARM 2** | ARM 1 + D0/D4/D7-enforced de-leaking, style held fixed by construction | de-leaking |
| **ARM 3** | ARM 2 + F3 world rules and F5 contracts restored/added — **information only, no neutral prose** (G7) | specification density |

**Run ARM 1 and ARM 3 only.** ARM 2 runs if either (a) D3 shows a per-family `score(P0) − score(P2)` outside
the placebo band on ≥6 Tier-A families, or (b) the RLVR stage is committed, in which case ARM 2 is a
correctness prerequisite regardless of its VBVR-Bench delta.

### Pre-registered endpoints — and the honest statement of what a 1-seed arm can read

- **PRIMARY:** mean paired Δ over **all 50 In-Domain families**, family-clustered bootstrap, α = 0.05.
  MDE80 = **0.074** at 1 seed / **0.043** at 3 seeds `[V]`.
- **PLACEBO (must be null):** the **31 undosed In-Domain** families — *not* the OOD block, which is
  structurally undosable (G2).
- **SECONDARY:** the 50 OOD families, read as a **shared-weight transfer readout** against the measured C1
  OOD transfer of **−0.0253** `[V]`. Not a null test.
- **MANDATORY with every number:** leave-one-family-out jackknife range, dosed/undosed split, per-family
  results only under Benjamini–Hochberg FDR 0.10 and only at ≥50 samples/family.
- **Reporting rule:** on VBVR-Bench as currently constituted, do not interpret any arm gap below **0.04**
  Overall, or any per-family gap below **0.37**.

> **Budget-vs-power, stated plainly.** At 1 seed the arms cannot resolve their own predictions. Pick one and
> write it down before launching:
> **(a)** fund 3 seeds per arm (6 training runs ≈ 24 A100-days) and keep the falsifiers as written; or
> **(b)** declare ARM 1/ARM 3 explicitly **1-seed pilots** whose *only* admissible read is the pre-registered
> dosed-vs-undosed-ID contrast — a within-run comparison that differences out the 0.164 run-level component —
> with the cohort mean reported as descriptive only; or
> **(c)** cut arm cost to half-epoch / ~12k-step arms (nothing in this analysis shows the effect needs a full
> epoch) and spend the saving on seeds.
> **Default recommendation: (b), then (c) if (b) reads positive.**

### Falsifiers

| arm | prediction | falsified if |
|---|---|---|
| ARM 1 vs ARM 0 | \|Δ\| ≤ 0.074 on ID-50, with reduced across-family spread | \|Δ\| > 0.074 → **paraphrase alone moves the score, and every "leak" conclusion in the repo is a style artifact.** Abandon the de-leak line in favour of style randomisation (H8). |
| ARM 2 vs ARM 1 | +0.00…+0.05 on ID-50, concentrated in the Tier-A dosed families; undosed-ID placebo null | the dosed families move no more than the undosed-ID ones — **the test the reorg could not read** (−0.0095 vs +0.0046 `[V]`) |
| ARM 3 vs ARM 2 | **untested hypothesis**, direction positive, magnitude unknown. Predicted concentration: Perception/Spatiality (G-43, O-47, G-51, O-44) | Δ ≤ −0.074, or Δ > 0 driven by families where the added text carries no information (the `shuffled-plan-control` signature) |

**ARM 3 is downgraded from "+0.03…+0.08" to an untested hypothesis.** Its former justification — the OOD
length effect — is confounded: in this corpus "longer" co-varies with "different task specification"
(62/140 samples at Jaccard < 0.25; 34/118 cleared only by filter blindness; 26 clusters; CI [+0.007,+0.200]
against a parent CI that includes zero) `[V]`. The surviving justification is the plan-arm decomposition:
content moves +0.0839, content-free length moves +0.0095 (G7). That justifies ARM 3's **design** (add
information, not words), not a magnitude.

### Stopping rule

If ARM 2 is null and ARM 3 is positive, the project's conclusion is that VBVR prompts need **more
specification, not less**, and the de-leak line closes as a score lever. **It does not close as a
correctness requirement**: under RLVR a verifiable reward over a leaked prompt is hackable by transcription,
so ARM 2's prompt set remains the right training corpus for the RL stage at Δ = 0. Visionary-R1
`[LIT, arXiv:2505.14677]` is the closest prior support for grounding-before-reasoning, and does **not**
transfer directly — it is VLM RL, not a flow-matching generator. Write both halves down now.

### Budget — recosted at the two measured rates

Measured: **A6000 = 46 GPU-h per 500 videos** (`experiments.md:178`, ~5m20s/video at 1024²/61f);
**H100 = 12.3 GPU-h per 500** (`experiments.md:118`, 500 videos in 3h05m on 4 GPUs). A6000 runs at
**priority 0, off the `a100-limit` quota**; H100 requires `priorityClassName: opportunistic` and is
evictable (the launcher records 6 preemptions in one 500-sample eval).

| item | cost | lane |
|---|---|---|
| P0, D0, D1a/b/c, D5, D9, D4, D7, D8 | 0 GPU; ~2 person-weeks total incl. the 100-family renderer | CPU / person |
| D2 | ~8 GPU-h | 1 A6000 |
| **D3 de-scoped (P0/P1/P2 × 1 checkpoint)** | **~138 A6000-GPU-h** (3 × 46) | A6000, off-quota |
| D3 full (5 conditions × 2 checkpoints) | ~460 A6000-GPU-h / ~123 H100-GPU-h | gated on the de-scope |
| D6 (2 seeds × 500) | ~92 A6000-GPU-h / ~25 H100-GPU-h | A6000 preferred (pinned GPU model) |
| **ARM 1 + ARM 3, 1 seed each** | 2 × (~96 A100-GPU-h + ~46 A6000-GPU-h eval) ≈ **192 A100-GPU-h** | 4×A100 |
| in-house eval for the 7 unbenched families (optional) | ~2 person-days + ~32 A6000-GPU-h | A6000 |

**Note the honest comparison the draft ducked:** D3 is *more* GPU-hours than one training arm. It is
preferable because the A6000 lane is off the A100 quota, it needs no 4-GPU allocation, and it is 1.3× more
powerful per read — not because it is cheaper in absolute terms.

---

## What we are NOT going to claim

| current claim | status |
|---|---|
| "De-leaking worked — 0.5927 beats 0.5866" (`dataset-realignment-plan.md` §0.1; `experiments.md` 2026-08-10 "INVERSION 1") | **Retract.** +0.0061 [−0.0392,+0.0525], and 112/500 of the eval prompts describe a different instance than the video scored `[V]`. |
| "best OOD of any 5B run, +6.6%" | **Retract as a de-leaking claim.** 0/50 OOD families were trained on `[V]`. It is an inference-prompt effect on unseen families; only shared-weight transfer could touch them, and that is measured at −0.0253. |
| "reorg training costs −0.0130, so prompt-distribution mismatch hurts OOD" | **Downgrade to null.** Correctly stratified, dosed-ID −0.0095 vs undosed-ID +0.0046 vs OOD −0.0253, none distinguishable from zero `[V]`. |
| "the effect does not live where the intervention was applied" (draft claim) | **Withdrawn.** The "undosed 81" pooled the structurally-undosable OOD block; under correct stratification the dosed families move *more* `[V]`. |
| Category deltas (Knowledge +0.0231, Spatiality +0.0221, Transformation +0.0190, Abstraction −0.0047) | **Stop reporting.** Categories are a hardcoded label dict; cells are 25–95 samples with clustered SEs 0.04–0.10. All four are <0.55 SE. |
| "LoRA r32 0.5866 beats full-FT 0.5791" (repo headline) | **Unreadable.** +0.0075 [−0.0285,+0.0420] `[V]`. |
| G-41's −0.446 is caused by the `yellow.` typo damaging the eval-time HSV mask | **False for that arm.** The stock bench prompt is typo-free; adding the typo at eval moves G-41 by +0.0188 `[V]`. Any mechanism is train-side, and −0.446 is 2.4× a placebo SD whose observed max is +0.753. |
| O-7's "a unknown" is a reorg regex defect | **False.** 998/1000 in the original, identical defect counts in both sets `[V]`. |
| Prompt length interacts with the 512-token limit (H11) | **Dead.** Global max 915 chars / 147 words `[V]`. |
| "Show the complete process step by step" is a load-bearing output contract (H4) | **Not supported as a training-side effect.** Clean deletions average +0.033 `[V]`. But note **24/100 evaluators (12/50 ID) DO read intermediate frames** `[V]` — the ID set is exactly G-5, G-8, G-13, G-15, G-16, G-18, G-21, G-194, O-23, O-24, O-31, O-32 — so preserve the clause in those families and treat it as pure style everywhere else. The general contract concern is the *scorer's* colour/annotation keys (G8). |
| "the OOD length effect proves density helps" (draft claim) | **Downgrade.** Confounded with task-specification change; family-clustered CI [+0.007,+0.200] over 26 clusters against a parent CI that includes zero `[V]`. The clean density evidence is the plan-arm decomposition (G7). |
| "G-16 is the largest bounded mechanical loss in the audit" (draft claim) | **Demote.** Headroom 0.075, below this document's own per-family threshold, and the causal mechanism does not transfer under I2V. It is a lexical mismatch of unknown consequence until the pink-block falsifier runs. |
| "deletion volume predicts nothing" (draft claim) | **Restate as untested.** r = −0.014 with 95% CI [−0.47, +0.44] at n=19 `[V]`. |
| Any per-family claim at n=5 | **Inadmissible.** Per-family MDE80 = 0.524 at n=5 and 0.460 at n→∞ `[V]`. |
| Any comparison mixing scorer versions or containers | **Inadmissible.** One import moved 2 families; an environment change moved 7 more, +0.0488 Overall `[V]`. |
| Any comparison across arms that differ in planner scale, train-vs-eval-time conditioning, or pre/post-cv2-repair scoring | **Inadmissible without annotation.** Two nominally identical 8B blind arms differ by +0.0046; 8B→32B alone moves +0.0453 `[V]`. |

Two upstream disagreements resolved rather than averaged: (a) the instance-conflict count — 87 / 114 / 114
from three agents, none with a published definition; **112/500 with the pinned script in G3**, band 112–118
by lexicon, qualitative conclusion identical under all four. (b) the boutique-cohort recommendation — two
agents proposed 10–20 families × 50–100 fresh samples; **the variance decomposition rules it out** (77% of
family-level variance does not shrink with bench samples `[V]`), so the cohort must be ≥31 families.

---

## If you only do one thing

**Run P0 (5 minutes) and then D1a/b/c (0 GPU, 1–3 CPU-hours on `k8s/pod-monitor.yaml`).**

P0 tells you whether the schema in this document can be built at all. D1a/b/c tells you which of the ~20
low-scoring families are *hard* versus *broken* — you cannot rewrite a prompt into a family whose scorer
cannot recognise a perfect answer — and D1b/D1c supply the per-family chance floor without which the
blind/sighted leakage ratio is undefined.

**Be clear about what D1 does not do.** For the 49 of 50 In-Domain families whose evaluators reference GT
frames `[V]`, a GT-vs-GT self-score is an upper bound of an upper bound: it detects a dead evaluator (low
self-score) but a high self-score establishes nothing about what a *generated* video can achieve. **Headroom
on those families stays a best-over-18-arms proxy even after D1, and must be reported as such.** Only D1b
(matched-difficulty distractor) and D1c (static first frame) produce real floors.

Everything else in this document — the target ranking, the arms, the power table — is conditional on P0, D0
and D1.

---

## Rejected critiques

Recorded with one line of reasoning each, so the disagreement is auditable rather than silent.

1. **"All 100 `_evaluate_task_specific` methods reference GT frames, so D1 is degenerate for every family."**
   Rejected as stated: an AST scan over all 100 evaluator classes finds **25 GT-free evaluators (1 In-Domain
   = G-45, 24 OOD)** `[V]`. The *substance* is adopted — 49/50 In-Domain evaluators do reference GT, which is
   what matters for the primary endpoint — but the universal quantifier is false and D1 does give a true
   ceiling for a quarter of the bench.
2. **"22 of 50 OOD families have Δ-chars constant within family."** Rejected on the number: I measure
   **13/50** `[V]`. The point it supports (Δ-chars is partly a family-level treatment, so n=118 is not 118
   independent observations) is adopted via the cluster count (26) and the clustered CI.
3. **"The G-43 icon legend is asserted on an unverified premise; tag it [UNVERIFIED]."** Rejected: the
   room→icon table is verifiable and now verified from the cloned generator
   (`gens/G-43_understand_scene_structure/src/generator.py:292-627` — kitchen: counter/cabinets + stove +
   sink; bathroom: toilet + sink + mirror; bedroom: bed; living: sofa + rug) `[V]`. The *design* objection in
   the same critique — that supplying the legend is a D4 competency removal, not an F3 addition — is
   **adopted**, and the legend is now an ARM 3 bitmask rather than a default.
4. **"D3 costs ~120 GPU-h (10 evals × ~12 GPU-h)."** Rejected: the ~12 GPU-h unit is the **H100** rate
   (`experiments.md:118`), not the A6000 lane D3 is specified to run in. At the measured A6000 rate
   (`experiments.md:178`, 46 GPU-h per 500) the full design is ~460 GPU-h. Both rates are now stated
   explicitly and D3 is de-scoped to 3 conditions × 1 checkpoint (~138 A6000-GPU-h).
5. **"The instance-conflict count is 118/500 across 26 families with 14 at 5/5" (draft) and "112/500 across
   25 with 18 at 5/5" (critique).** Neither is rejected outright: the count is lexicon-sensitive. I ship the
   script, pin the 15-word core lexicon, and report **112/500, 25 families, 18 at 5/5**, with a 112–118 band.
   The draft's family and 5/5 counts were wrong.
6. **"`--prompt-map` is the flag on `launch_vbvr_eval.sh`" (implied by `CLAUDE.md`'s How-to-run block).**
   Rejected: the actual flag is **`--prompts-csv`** on both `launch_vbvr_eval.sh:114` and
   `run_vbvr_bench.py:141` `[V]`. `--prompt-map` belonged to a *different* harness (the oracle-plan run) and
   is the documented cause of a past crash-loop (`experiments.md`, 2026-08-02 infra notes). `CLAUDE.md`
   should be corrected separately.
7. **"The corpus has 5,945 templates for 99,958 clips" (draft, unqualified).** Rejected as written: 5,945 is
   the **normalised**-template total; distinct exact strings total **12,812** `[V]`. Both are now stated.
8. **"O-15's training set says 'the 3th bounce' in 1000/1000 and the bench asks 4–5 bounces" (draft).**
   Rejected on both halves: 1000 is the count matching the *normalised* template (the bounce count is a
   slot, `distinct_exact` = 5), and the bench asks **2–5** across its 5 samples `[V]`. The ordinal-renderer
   defect itself is real and retained.

---

## Still open — the human must decide

1. **P0's answer.** If per-clip metadata is absent (route R2/R3), VBVR-PS/1 as specified is not buildable in
   place, and the choice is: lift the regex ban behind a byte-equality round-trip test, or abandon the
   universal schema for targeted per-family edits. **Nothing downstream can be scheduled until this is run.**
2. **Prompt arms vs A14B vs RLVR.** The measured payoffs are +0.084 (oracle-plan ceiling, i.e. the ceiling of
   *any* conditioning-text intervention) and +0.0395 (A14B), against a 1-seed prompt-arm MDE of 0.074. This
   document does not pick; the decision rule under "What prompt work can plausibly buy" is the proposed gate.
3. **1 seed or 3.** Option (b) — 1-seed pilots read only on the within-run dosed-vs-undosed contrast — is the
   recommendation, but it means the cohort-mean headline is descriptive only. If that is unacceptable, the
   arms cost 24 A100-days, not 8.
4. **Whether the 7-family in-house eval is funded.** If not, ~50 families receive correctness edits with no
   validation, and the run log must say so.
5. **Whether "red" gets added to O-18.** It is a free +score with zero reasoning content, exploiting a
   scorer convention no prompt states. That is either the single best action in this document or exactly the
   kind of benchmark-gaming the project should refuse. It should be an explicit, logged choice — and if it
   ships, it must ship in ARM 3 only, tagged, so it never contaminates ARM 1's paraphrase-only reading.
