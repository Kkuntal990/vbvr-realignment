# Validating an automatic evaluation pipeline: literature for the natural gate (2026-11-29)

**Scope.** This report covers how published work checks an automatic scorer or AI judge against humans, and which of those methods fit the VBVR-Natural gate. It reuses `docs/video-reasoning-literature-review.md` (cutoff 2026-10-15), `docs/analysis/evalkit-natural-2026-10-23/literature-synthesis-pass1.md`, `docs/analysis/evalkit-natural-2026-10-26/reviewer-bias-audit.md` and the gate 1 record `docs/analysis/quality-gate-2026-11-27.md`.

**Already in project notes, so not repeated here:**
- the items listed as covered in the brief (VBVR, VBVR-Pro, V-ReasonBench, WorldReasonBench, VideoPhy, T2VHE);
- VBench-2.0, VideoPhy-2, VGI-Bench, PhyGround, Physics-IQ Verified, Gen-ViRe and MME-CoF (no human-agreement figures), VideoThinkBench, VIPER;
- GenEval 2 drift, Stutz, Plank, the sparse-overlap paper, *Agreement Without Alignment*;
- the zero-error binomial bound of 59 negatives.

**Verification.** Every number below was read in the primary full text, extracted from the arXiv PDF with `pdftotext` (version noted in each row), unless the row says otherwise. Depth markers:
- *abstract* = only the abstract was checked;
- **PARTLY VERIFIED** = only a secondary quotation was read;
- **UNVERIFIED** = not checked.

None of these results was reproduced locally. The "our arithmetic" figures come from `scratchpad/scripts/ci.py`, built on the gate 1 counts. They are illustrations, not literature.

## (a) Source table

| Source (version, location) | Validation unit | Method | Items × raters | Reported numbers | Limit for us |
|---|---|---|---|---|---|
| **MT-Bench**, arXiv:2306.05685v4 §3.3–3.4, Tables 2, 4, 5 | pairwise votes, per question | GPT-4 judge vs expert votes; agreement = P(random judge pair agrees); position-swap test | 80 Qs × 6 models; 58 experts; ~3K votes | Agreement without ties: GPT-4–human 85% vs human–human 81%. GPT-4 position consistency 65.0% (Claude-v1 23.8%). Math judging failures: default 14/20, CoT 6/20, reference-guided 3/20. Self-enhancement +10% (GPT-4), +25% (Claude-v1), called inconclusive | Raw agreement, not chance-corrected; text and preferences. Reference-guided judging helps, but judges were "misled by the provided answers" |
| **Judging the Judges**, arXiv:2406.12624v6 §3–4, App. I–J | per answer, binary correct | 13 judges vs 3 humans; Scott's π vs % agreement | 400 TriviaQA Qs (bootstrap-checked) × 3 humans | Human π 96.2 ± 1.07. Judges with π > 80 give scores within ≤ 5 points of human scores; judges with > 90% agreement can still differ by > 10 points. Llama-3-8B: π 59 at > 80% agreement. Well-aligned judges make more false positives than false negatives (lenient) | Easy, unambiguous QA. The leniency direction matches our false-accept problem |
| **PoLL / juries**, arXiv:2404.18796v2 Tables 1–2, §4.3, App. A.3 | per answer (QA); system ranking (Arena-Hard) | 3 judges from 3 families (Command R, Haiku, GPT-3.5); max vote / average pool | KILT QA, 1–3 professional annotators per item; 9 systems on Arena-Hard | Cohen's κ, PoLL vs GPT-4: NQ 0.763 vs 0.627, TQA 0.906 vs 0.841, HPQA 0.867 vs 0.830 (Haiku alone 0.873 beats PoLL on HPQA). Arena Kendall τ 0.778 vs 0.667. Over 7× cheaper. Each scored model got its largest positive delta from its own family's judge | Text QA. A jury is not always best: a single judge won one dataset |
| **Nine Judges, Two Effective Votes**, arXiv:2605.29800v1 abstract + §1 | per item, NLI | Kish effective n and a Condorcet null on judge errors | 3 datasets × 100 human annotations per item; 9 judges, 7 families | About **2 effective votes** from 9 judges. Panel 8–22 pp below independent voting. Best single judge ≥ panel. Aggregation methods close ≤ 11% of the gap | Project audit cites it; numbers recorded here. Language tasks only |
| **Correlated Errors in LLMs**, arXiv:2506.07962v1 abstract, §4 | per question; LLM-as-judge case study | Agreement conditional on both models being wrong | 349 LLMs × 12,032 Qs; 71 × 14,042 (HELM); 20 × 1,800 résumé pairs | Models agree **60%** of the time when both err (one leaderboard). Larger, more accurate models have highly correlated errors **across providers**. A judge inflates the accuracy of models weaker than itself | Multiple-choice text; no video |
| **Great Models Think Alike**, arXiv:2502.04313v2 abstract | per sample | CAPA: chance-adjusted overlap of mistakes | LLM leaderboards | Judges favour models similar to themselves; mistakes grow more similar as capability rises | Text; measures similarity, does not give a correction bar |
| **Self-preference**, arXiv:2404.13076v1 abstract | per output | Self-recognition vs self-preference after fine-tuning | summarisation | Linear correlation between self-recognition and self-preference strength | Relevant only if a reviewer family also generated the videos (it did not) |
| **JudgeBench**, arXiv:2410.12784v2 (ICLR'25) §4.2, §4.4, Table 4 | pair of responses, objective label | Each pair judged twice with order swapped | 350 hard pairs (154 knowledge, 98 reasoning, 56 math, rest coding) | GPT-4o ≈ random (50% → 56% with the Arena-Hard prompt); o3-mini-high 80.86%. **Judge accuracy closely mirrors the model's own solver accuracy** | An AI reviewer can verify only what it can solve or see; our reference frame supplies the answer, but process checks do not |
| **MLLM-as-a-Judge**, arXiv:2402.04788v3 (ICML'24) *abstract* | image–instruction items | Scoring, pairwise, batch ranking vs humans | 14 datasets, 4,414 pairs, 6 MLLMs | Human-like on pairwise comparison; "significant divergence" on scoring and batch ranking; biases, hallucinated answers and inconsistency even in GPT-4V | Images, not video. Per-bias numbers not read (body text did not extract) |
| **Rating Roulette**, arXiv:2510.27106v1 (Findings EMNLP'25) §4 | test–retest of one judge | Krippendorff α across 3 identical runs | SummaC, SummEval, MT-Bench | MT-Bench intra-rater α: Llama-3.1 0.265, DeepSeek-R1 0.507, Qwen3 0.563. 0.8 called "the commonly accepted threshold". 5 runs gave no change vs 3 | Text. The temperature-0 result was not checked |
| **JUDGE-BENCH**, arXiv:2406.18403v3 *abstract* | per item, 20 tasks | 11 LLMs vs human annotations | 20 NLP datasets | Reliability varies with the property judged, the expertise of the human judges, and human vs model text | Text; no single bar |
| **Alt-Test**, arXiv:2501.10970v4 §1, §3, App. B–D | per instance | Leave-one-annotator-out: does the LLM align with the remaining humans as well as the excluded human, minus ε? BY-FDR q = 0.05; winning rate ω | ≥ **3** humans on **50–100** items; 10 datasets (3–13 annotators), 6 LLMs | Pass if **ω ≥ 0.5**. ε = 0.2 (experts), 0.15 (skilled), 0.1 (crowd). If human IAA is low, use ε ≤ 0.1 and more items. §D.2 single-expert variant | Our design has one owner, so this needs §D.2 or two more raters |
| **Trust or Escalate**, arXiv:2407.18370v1 abstract, §3, §5 | per pair | Selective evaluation: trust the judge only above a calibrated confidence threshold (fixed-sequence testing); cascade cheap → strong → human | **\|D_cal\| = 500**, δ = 0.1, 1,000 random splits | Guarantees > 80% human agreement at ≈ 80% coverage on an Arena subset where GPT-4 "almost never" reaches 80% | Needs a calibration set far larger than 30 |
| **PPI**, arXiv:2301.09633v4. **AutoEval**, arXiv:2403.07008v3 §2. **StratPPI**, arXiv:2406.04291v2. **Active Testing**, arXiv:2103.05331. **Confidence-Driven Inference**, arXiv:2408.15204v2 | population metric (e.g. solved rate) | Small human sample plus many AI labels → bias-corrected estimate with valid CI; stratified or actively chosen human labels, debiased | AutoEval ImageNet; CDI: 3 social-science tasks | Valid CIs without assumptions on the AI labeller (PPI). Effective sample size about +50% (AutoEval, ImageNet). Stratification tightens CIs (StratPPI). > 25% fewer human labels (CDI) | Validity needs known inclusion probabilities for the human-labelled items |
| **To Ship or Not to Ship**, arXiv:2107.10821v2 §3–5 | **system pairs** | Pairwise accuracy = share of pairs where sign(Δmetric) = sign(Δhuman); recomputed on pairs that humans separate significantly (Wilcoxon); bootstrap CI | 4,380 systems, 3,344 system pairs | COMET 83.4% on all pairs. Metrics inside the best metric's 95% CI are "comparable". Recommends a paired significance test | MT, thousands of systems; we have 14 checkpoints |
| **Deutsch et al.**, arXiv:2104.00054 (TACL'21) §6.1 | system- and summary-level correlation | Bootstrap over systems **and** inputs (BOOT-BOTH); permutation tests | TAC'08: 58 systems × 48 inputs; CNN/DM: 16 × 100 | ROUGE-2 system-level τ CI [.49, .74] (TAC'08) and **[−.09, .84]** (CNN/DM, 16 systems), i.e. 9–54% of pairs misranked. Uniform vs quality-based sampling of annotated items gave different results | 16 systems ≈ our 14: system-level τ alone is near-uninformative |
| **Tangled up in BLEU**, arXiv:2006.06264v2 §4 | system level | Outlier detection; pairwise thresholding giving type I/II errors | WMT19 | Outlier systems inflate correlation and lead to "falsely confident conclusions". Citing WMT19: on the top-4 systems some metrics correlated negatively | Drop broken or base checkpoints and recheck |
| **Power**, arXiv:2010.06595 abstract | experiment | Power analysis of NLP comparisons | meta-analysis | 2,000-sentence MT test sets: ≈ 75% power for 1 BLEU. Typical human-rating designs underpowered for small differences | Sizing argument only |
| **Ties Matter**, arXiv:2305.14324v2. **Soft Pairwise Accuracy**, arXiv:2409.09598 abstract | segment / system pairs | Tie-calibrated pairwise accuracy; SPA weights by human and metric significance | WMT | SPA more stable as the number of systems changes; official WMT24 system-level meta-metric. VQAScore (arXiv:2404.01291v2 §5) adopts tie-calibrated accuracy because Kendall's τ "cannot handle ties" | Fits graded (partial / correct) labels |
| **Fine-tuned MT metrics in unseen domains**, arXiv:2402.18747v2 abstract, Fig. 1–2 | segment-level τ, per domain | New MQM human labels collected in the shifted domain (biomedical) | 11 language pairs | Fine-tuned metrics show "a substantial performance drop" in the unseen domain relative to surface-form and pretrained metrics | Template for per-domain re-validation with fresh human labels |
| **VideoScore**, arXiv:2406.15252 (EMNLP'24) §1, §3. **PhyGenBench**, arXiv:2410.05363 §4–5, Table 1 | per video | Learned scorer vs human; cross-benchmark test | VideoScore: 37.6K rated videos. PhyGenBench: 8 models × 64 prompts = 512 videos × 3 annotators (0–3 scale) | VideoScore Spearman **77.1** on its own test → **59.5** on EvalCrafter (text-to-video alignment) → **0.19** on PhyGenBench physics. PhyGenEval overall 0.81. VideoScore's own raters: κ/α "around 0.4 or 0.5", deemed "sufficient" | Different constructs across hops, but in-distribution validity clearly did not carry over. Community IAA bars are lax |
| **SIMPLER**, arXiv:2405.05941 §III, Fig. 3, Table III | **policy ranking**, sim vs real | Pearson r plus **MMRV** (mean maximum rank violation, weighted by the real performance gap); visual-gap ablation | ~1,500 real episodes; a few policies per task (3 in the visual-gap ablation) | Pick Coke Can: MMRV 0.031, r 0.976. Partial visual matching gave "no correlation improvement"; only joint background + texture matching helped | Closest sim-to-real analogue of checkpoint ranking under an appearance shift; few systems |
| **CheckList**, arXiv:2005.04118. **Perturbation CheckLists**, arXiv:2109.05771. **DEMETR**, arXiv:2210.13746 | metric behaviour under controlled edits | Tests: minimum-functionality, invariance (INV), directional (DIR); minimal pairs differing in one aspect | DEMETR: 31K examples, 35 perturbations. Sai et al.: 25 metrics × 6 tasks × 18 criteria | No single metric tracks all criteria (Sai). Learned metrics beat string metrics on DEMETR but differ in sensitivity by phenomenon | Text; the test design transfers directly |
| **FVD content bias**, arXiv:2404.12391v1 abstract | metric sensitivity | Temporal corruption; selection of static videos | — | FVD rises "only slightly with large temporal corruption"; selecting motionless videos lowers it | Video example of a metric blind to the time axis; motivates shuffle and freeze controls |
| **GenEval**, arXiv:2310.11513v1 §4, Fig. 3 | per image, **detector-based** rule scorer | Scorer vs MTurk vs inter-annotator ceiling; per-task breakdown; unanimous subset | 1,200 images × 5 (6,000 annotations) | Scorer 83% vs inter-annotator 88%; **91%** on unanimously judged images. Threshold-tuned CLIPScore 80% | Closest analogue: a programmatic scorer reported against a human ceiling, per task |
| **TIFA**, arXiv:2303.11897v3 §5 | per image, Likert | QA-based scorer vs mean of 2 raters | 800 images / 160 prompts / 5 models × 2 raters | Rater α 0.67 ("substantial"); Spearman 0.60 vs CLIPScore 0.33 | α 0.67 sits at Krippendorff's tentative floor |
| **T2V-CompBench**, arXiv:2407.14505v2 §5.3, Table 1 | per video | Detector, tracker and MLLM metrics vs mean of 3 raters; real (GT) videos mixed into the human set | 651 videos × 3 MTurk raters | Kendall τ: G-Dino spatial 0.577, numeracy 0.406; DOT tracker motion 0.452 (CLIP numeracy 0.056) | Even the best tool-based video checks reach only τ 0.41–0.58 |
| **VBench**, arXiv:2311.17982 §3.3, §4.2, Fig. 5 | model win ratio per dimension | Pairwise human preference with randomised order; rater training, pre-labelling trial, 2 post-labelling checks | 4 models; N prompts × 5 groups × 6 pairs | Spearman per dimension over **4 model points** | System level with n = 4 says almost nothing per item |
| **EvalCrafter**, arXiv:2310.11440v3 §4–5 | per video, 1–5 | Linear regression from metrics to human scores, fitted on 80% and checked on 20% | 7 raters; 8,647 scores filtered to 1,024 "most objective and professional" | Spearman/Kendall reported after alignment | The filtering and fitted weights resemble our post-hoc τ = 0.85; holding out data is the safeguard |
| **GenAI-Bench**, arXiv:2406.13743v3 §3 | per item, 1–5 | 3 annotators | 1,600 prompts; 10 image/video models | — | Protocol reference only |
| **Measurement and Fairness**, arXiv:1912.05511v3 §3.2. **Position: GenAI evaluation is measurement**, arXiv:2502.00561v2 §3 | the instrument | Validity types: face, content, **convergent, discriminant**, predictive, hypothesis, consequential. Four levels: background concept → systematised concept → instrument → measurements | conceptual | — | Use discriminant validity: the score should not track appearance or artifacts |
| **BetterBench**, arXiv:2411.12990v1 abstract. **Measuring What Matters**, arXiv:2511.04703 §5.6–5.8 | benchmark design | Checklists | BetterBench: 46 practices × 24 benchmarks. Bean: 445 benchmarks, 29 reviewers | Most benchmarks report no significance (BetterBench); only **16.0%** used statistical tests (Bean). Recommends justified power, uncertainty on all primary scores, error analysis for confounders | Audit checklist, not numeric bars |
| **Pervasive label errors**, arXiv:2103.14749 abstract | test-set labels | Confident-learning flags, then crowd validation | 10 datasets | ≥ 3.3% label errors on average (ImageNet val ≥ 6%). ResNet-18 > ResNet-50 if mislabeled prevalence rises 6% | Reference (answer) errors can reorder checkpoints |
| **Hayes & Krippendorff**, *Comm. Methods & Measures* 1(1):77–89 (2007), Penn PDF. **Hughes**, arXiv:2210.13265v1 | reliability coefficient | Bootstrap CI for α and q = P(α_true < α_min). Hughes: jackknife beats the customary bootstrap | worked example | Example: CI 0.708–0.808; q = 0.0125 at α_min 0.70, but 0.947 at 0.80. Test against perfect reliability, not against chance (fn. 3) | Gives a decision rule, not just a point estimate |
| Krippendorff, *Content Analysis* (2004) p. 241 — **PARTLY VERIFIED** (secondary quotations only) | — | — | — | "customary to require α ≥ .800"; α ≥ .667 as "the lowest conceivable limit" for tentative conclusions | The book was not read |
| Feinstein & Cicchetti, *J Clin Epidemiol* 43:543–549 (1990) — **PARTLY VERIFIED** (secondary summaries) | κ | — | — | High agreement with low κ under imbalanced prevalence. Companion paper proposes reporting p_pos and p_neg | Our prevalence: 44 of 171 successes |

## (b) Supported methods we are not yet doing

1. **Per-domain re-validation with fresh human labels.**
   - Sources: arXiv:2402.18747; the VideoScore 77.1 → 59.5 drop (arXiv:2406.15252); SIMPLER Table III.
   - Application: compute κ, false accepts, false rejects and AUC separately for abstract, Blender and photoreal on the A14B videos. Never carry τ = 0.85 from abstract to natural. Choose τ on a development half and test it on the other half, per domain.
2. **System-level agreement across the 14 checkpoints that does not rest on τ alone.**
   - Sources: Kocmi pairwise accuracy (arXiv:2107.10821); MMRV (arXiv:2405.05941); BOOT-BOTH (arXiv:2104.00054); outlier recheck (arXiv:2006.06264); SPA (arXiv:2409.09598).
   - Application: report the share of the 91 checkpoint pairs that the score orders the same way as the human solved rate, restricted to pairs humans separate significantly. Add MMRV and a bootstrap over items and checkpoints, and rerun without base or broken checkpoints.
   - Our arithmetic: Kendall's τ null SE at n = 14 is 0.20.
3. **Treat the Claude + Codex jury as one correlated instrument and measure the correlation.**
   - Sources: arXiv:2605.29800; arXiv:2506.07962; CAPA (arXiv:2502.04313); PoLL (arXiv:2404.18796).
   - Application: on owner-labelled items, report P(Codex wrong | Claude wrong), CAPA and Kish effective votes, and the best single reviewer vs the jury.
   - Gate 1's inter-reviewer κ 0.954 came from the same model twice and is not evidence of independence.
4. **Test–retest of each AI reviewer.**
   - Source: Rating Roulette (arXiv:2510.27106), 3 runs suffice.
   - Application: re-review a fixed 50-packet subset 3× per reviewer with fresh packet IDs and shuffled order; report intra-rater α before using any reviewer's labels.
5. **Krippendorff α with jackknife or bootstrap CIs and a q decision rule.**
   - Sources: Hayes & Krippendorff 2007; arXiv:2210.13265.
   - Application: pass only if q = P(α < α_min) ≤ 0.05, not on the point estimate.
6. **Chance-corrected, prevalence-aware reporting.**
   - Sources: arXiv:2406.12624; Feinstein & Cicchetti (partly verified).
   - Application: report Scott's π or κ together with positive and negative agreement (p_pos / p_neg). Success prevalence is only 26%, so raw agreement flatters.
7. **Design-based estimates from the stratified owner subset, plus prediction-powered solved rates.**
   - Sources: PPI, StratPPI, Active Testing, AutoEval (above).
   - Application: the 30 owner packets were chosen by stratum (4 false rejects, 11 true accepts, 10 false accepts, 5 true rejects, against population counts 4 / 40 / 57 / 70). Any owner-vs-AI or owner-vs-scorer rate must be weighted by roughly 1 / 3.6 / 5.7 / 14.
   - Application: then estimate each checkpoint's solved rate as AI labels + PPI correction using owner labels, with valid CIs.
8. **Alt-Test before AI labels stand in for the owner.**
   - Source: arXiv:2501.10970.
   - Application: recruit ≥ 2 more human raters on 50–100 packets (the plan already expects two humans) and require ω ≥ 0.5 at ε ≤ 0.1, since human IAA is unknown. Otherwise use the §D.2 single-expert variant and say so.
9. **Selective scoring with abstention near the threshold.**
   - Source: Trust or Escalate (arXiv:2407.18370).
   - Application: auto-accept only score bands whose calibrated agreement meets the target, for example ≥ 0.95 or ≤ 0.3. Send the 0.5–0.9 band (where gate 1's false accepts live) to review, and report coverage. A guarantee needs on the order of 500 calibration items.
10. **Minimal-pair wrong-answer controls on natural video, with stated expected direction.**
    - Sources: DEMETR; CheckList INV/DIR; Perturbation CheckLists; the FVD temporal-corruption test.
    - Application: beyond frozen and next-instance controls, add per-family edits of one aspect, each with a declared expected score change:
      - wrong final cell or colour, correct motion (expect a drop);
      - correct endpoint with an illegal detour or skipped waypoint (expect a drop on process-scored tasks);
      - frame shuffle, reversed clip (expect a drop where order matters);
      - benign re-light or re-encode (expect invariance).
11. **Discriminant-validity check.**
    - Sources: arXiv:1912.05511 §3.2.4; arXiv:2511.04703 §5.7.
    - Application: regress the natural score on the reviewer success label plus the visual-artifact and first-frame-preserved labels. A non-zero artifact term means the adapter is measuring appearance, not the answer.
12. **Report the human ceiling and the unanimous subset per family.**
    - Source: GenEval §4.
    - Application: show scorer agreement next to human–human agreement, and on unanimous items separately, so the scorer gap is read against a ceiling.
13. **Reference-validity audit.**
    - Source: arXiv:2103.14749.
    - Application: sample references in each domain and have humans confirm that the reference actually solves the task. A few percent of bad references can swap close checkpoints.
14. **Order and layout randomisation for reviewers.**
    - Sources: MT-Bench swap rule; JudgeBench double trial.
    - Application: randomise which side of the sheet shows the reference vs the generated final frame, and re-ask flipped packets. Count a disagreement as "unclear", not as pass.

## (c) Recommended acceptance bars, with sources

Each bar is applied **per domain** (item 1 above). Each is judged on the **lower 95% bound**, not the point estimate (Hayes & Krippendorff 2007; Bean §5.6).

| Quantity | Bar | Source and reasoning |
|---|---|---|
| Human–human reliability (owner + ≥ 2 raters) on `success` | α ≥ 0.80 for reliance; 0.667–0.80 tentative only | Krippendorff 2004 (partly verified); Rating Roulette calls 0.8 "commonly accepted". VideoScore's 0.4–0.5 and TIFA's 0.67 are below a validation bar |
| AI-reviewer test–retest (3 runs) | intra-rater α ≥ 0.80 | Rating Roulette: best text judges reach only 0.56 on MT-Bench, so measure this rather than assume it |
| AI reviewers replacing humans | Alt-Test ω ≥ 0.5 at ε ≤ 0.1 (≥ 3 humans, 50–100 items) | arXiv:2501.10970: ε 0.1 when human IAA is low or unknown |
| Scorer vs human, for **solved-rate** claims | π or κ ≥ 0.80 **and** scorer agreement within about 5 pp of human–human agreement | arXiv:2406.12624: π > 80 kept scores within ≤ 5 points, while > 90% raw agreement allowed > 10. GenEval: 83% vs 88% ceiling |
| Scorer vs human, for **ranking-only** claims | κ ≥ 0.6 plus a system-level check (row below) | Gate 1's κ 0.64 at τ 0.85 supports ranking at most, not solved rates |
| False-accept rate | upper 95% bound ≤ the pre-registered target (e.g. 15%) | Our arithmetic: gate 1's 17/127 = 13.4% has Wilson CI [8.5%, 20.4%], which does not establish ≤ 15%. ±5 pp at 15% needs about 196 reviewer-labelled failures per domain |
| System level (14 checkpoints) | Pairwise accuracy on human-significant pairs with bootstrap CI; MMRV reported; no reversal among pairs humans separate significantly | Kocmi; SIMPLER; Deutsch (16 systems gave τ CI [−.09, .84]). No published numeric bar fits 14 systems; treat this as descriptive |
| Sample size | ≥ 50–100 multi-rated items for Alt-Test; about 300 items for a κ CI half-width ≈ 0.1; 500 for a selective-evaluation guarantee | arXiv:2501.10970; our bootstrap (κ 0.64: n 100 → [0.45, 0.79], n 300 → [0.54, 0.73]); arXiv:2407.18370 |
| Owner-vs-AI check at n = 30 | Not able to certify 0.8 | Our arithmetic: 24/30 has CI [0.63, 0.91]; a balanced-table κ of 0.73 has CI [0.46, 0.93]. Use it as a screen, or weight it by stratum (item 7) |

**Gaps.** No source found measures error correlation between Claude-family and GPT-family judges **on video**. No source gives a validated agreement bar for programmatic video scorers under appearance shift. Both must be measured locally. The search was targeted, not systematic; a claim that "no paper does X" is not established.
