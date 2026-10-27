# Reviewer and evaluator bias audit — 2026-10-26

> **Subsequent owner correction:** the [upstream alignment record](upstream-alignment.md)
> governs implementation. This audit remains research for stronger validity claims;
> its expanded human study and reporting tools are deferred, not prerequisites for
> adapting and smoke-testing the existing upstream task evaluators. It does not
> authorize a replacement scoring system.

**Two independent reviewers plus adjudication are useful, but insufficient to establish an unbiased score.** We must preserve disagreement, quantify how it affects conclusions, and independently validate the automatic measurements. Agreement can coexist with a shared mistake. The magnitude of bias in VBVR-Natural is currently unknown: no completed human labels or target-model comparison was available to this audit.

This is a targeted amendment to the [WP0–WP7 plan of record](../../evalkit-natural-adaptation-plan.md), not a replacement plan. It changes validation requirements, not released prompts, videos, score weights, or implemented scorers. The requirements below still need implementation and evidence before qualification.

## 1. What the current review can and cannot change

The existing automatic diagnostic scorers do **not** consume the human reference forms. The native semantic pilot publishes null official scores and `semantic_validated=false`. Human judgments can nevertheless introduce bias through future choices of problem eligibility, reference acceptance, object mappings, event definitions, tolerances, and validation labels. One disputed family-wide rule could affect many predictions; its influence is not bounded by the number of references reviewed.

The plan already has important protections: distinguish problem/reference/pair validity; freeze eligibility before model scoring; retain every inventory row; keep instrument failures unresolved; separate calibration from testing; report paired family uncertainty. Keep these protections.

The gaps are specific:

| Finding in the plan or implementation | Consequence | Required addition |
|---|---|---|
| Two reviews and third-person adjudication, without an agreement or sensitivity report | Adjudication can hide a fragile interpretation | Preserve first-pass labels; categorize disagreement; propagate defensible alternatives into validation and score comparisons |
| `semantic_validation.screen()` uses observed recall/specificity thresholds and descriptive Wilson intervals | A tiny perfect sample can pass this **screen** | Separate screening from qualification; predeclare sample design, risk tolerance, and uncertainty criterion for each claimed scope |
| Current 50 reference views and their controls were used during development | They cannot measure held-out extractor accuracy | Keep them as development/regression data; obtain fresh independent source items for qualification |
| Browser quick pass selects sample `00000` in five families and two domains | Convenient workflow trial, not a probability sample | Mark it triage only; never extrapolate its agreement/error rates to 500 items |
| References and synthetic controls dominate current tests | A scorer may fail differently on Wan and LTX outputs | Later audit authorized generated outputs across model, domain, and task strata, with rules frozen beforehand |
| Many native measurements abstain | More reviewer agreement alone cannot make events observable | Improve perception or narrow supported scope; retain coverage and unresolved bounds |

The screening implementation always returns `semantic_qualified=false`; this audit found no path that currently promotes a tiny human screen into official qualification. The weakness is in what a future qualification policy might infer from `screen_passed`.

The [latest pilot report](../evalkit-natural-2026-10-23/semantic-pilots/results.md) records 150 executions from **25 paired source items**, with 88 abstentions. These are neither 150 independent samples nor an accuracy estimate. Reference review alone does not resolve those engineering gaps.

## 2. Research and repository evidence

The shared literature review was reused, followed by targeted primary-source checks. Paper Lantern explored approach families and then compared frozen predicates, latent annotator weighting, and multi-model judges. It reported 113 and 246 papers explored respectively; these are discovery counts, not papers individually read or a deduplicated systematic review. Raw responses and source snapshots are saved under `outputs/evalkit-natural-bias-audit-20261026/`; exact repository revisions and source hashes are in [source-audit.json](source-audit.json).

### Human disagreement should remain visible

Plank distinguishes annotation mistakes from plausible variation in interpretation. This supports retaining individual labels and explicit ambiguity instead of assuming every split vote is noise. The paper concerns NLP, so it supplies a methodological warning, not a measured effect in our videos. ([EMNLP 2022](https://aclanthology.org/2022.emnlp-main.731/).)

Stutz et al. explicitly propagate uncertain expert labels into performance estimates. Their dermatology results do not transfer numerically to VBVR; the useful principle is to propagate uncertainty rather than turn adjudication into certainty. Our initial implementation should use transparent bounds and prespecified scenarios, without fitting a complex posterior to two sparse reviewers. ([arXiv:2307.02191v2](https://arxiv.org/abs/2307.02191v2) — Paper Lantern discovery, primary abstract verified.)

T2VHE provides explicit criteria, annotator training, interface guidance, and agreement measurement. Training improved agreement in its study, but did not make judgments unanimous. Borrow these procedural safeguards; its comparative video-quality ranking is a different endpoint from whether a procedural task was correctly solved. ([NeurIPS 2024 / arXiv:2406.08845v3](https://arxiv.org/html/2406.08845v3).)

### Automation also needs independent validation

GenEval 2 found substantial drift between GenEval and human judgments across newer image generators, reaching a reported **17.7 percentage-point** difference for one model. Its study used three annotators and majority labels, which themselves retain uncertainty. The result is evidence against assuming an initially validated detector remains valid across generators; it is not an estimate of our error. ([arXiv:2512.16853v1, §3](https://arxiv.org/html/2512.16853v1).)

An AI jury is not a substitute for independent evidence. A recent panel study found correlated errors among nine LLM judges on language inference tasks. Separately, *Agreement Without Alignment* found that rubric edits could increase judge consensus without increasing human alignment. Neither establishes video-specific effect sizes, but both argue against using consensus as the validation target. ([arXiv:2605.29800](https://arxiv.org/abs/2605.29800) — Paper Lantern discovery, primary abstract verified; [arXiv:2610.13303v1](https://arxiv.org/html/2610.13303v1), recent preprint.)

Sparse-overlap research supports planning which cases receive multiple labels and preserving informative strata. Its reported overlap thresholds are study-specific. Our two reviewers should overlap on the selected validation cases; we should not import a universal percentage or minimum sample size from LLM judge studies. ([arXiv:2609.31857v2](https://arxiv.org/abs/2609.31857v2) — Paper Lantern discovery, primary abstract verified.)

### What inspected repositories actually do

| Repository and inspected revision | Useful design | Limitation or practice not adopted |
|---|---|---|
| [VBVR-EvalKit `2377db4`](https://github.com/Zane-ZYQiu/VBVR-EvalKit/blob/2377db486e66873d6baf7898b70a87e7198b3885/vbvr_pro_bench/VALIDATION.md) | Per-task comparison of reference, static, and mismatched-instance controls; explicit hybrid support list | Five instances and reference self-scores do not establish natural-domain semantic validity; its own document says mismatches are not always negatives |
| [GenEval `af4902f`](https://github.com/djghosh13/geneval/blob/af4902f24d3ca90ebbb446dd9891a59e0f82725f/evaluation/evaluate_images.py) | Structured object/count/relation predicates, per-image verdict and failure reason; separate task aggregation | Detector confidence and spatial tolerances encode assumptions; fixed code is reproducible, not automatically unbiased |
| [GenEval2 `a6e82d2`](https://github.com/facebookresearch/GenEval2/blob/a6e82d2289e8d418f27f0adee77908b07060eea3/evaluation.py) | Atomic questions and retained per-question outputs support diagnosis | Soft answer probabilities are model outputs, not calibrated correctness probabilities for our videos; arithmetic/geometric aggregation does not enforce our temporal contracts |
| [VBench `fd18b3d`](https://github.com/Vchitect/VBench/blob/fd18b3d055cb0fc6f066ca90fe2c3c8cbb698490/vbench/__init__.py) | Separate dimensions, explicit custom-input restrictions, warning about missing standard videos | A warning alone does not enforce a fixed denominator; perceptual quality dimensions are not task success |
| [T2V-CompBench `dd5eff7`, branch `V2`](https://github.com/KaiyueSun98/T2V-CompBench/blob/dd5eff7b93af0550b9efa2bdabbb21b3b017ceda/README.md) | Uses different detection, tracking, and MLLM tools for different compositional criteria | README explicitly excludes missing generations from reported averages; we retain our fixed-inventory policy. Numeracy code exposes detector thresholds, which require calibration rather than blind transfer |

These were source/document inspections, not local reproductions of their published performance. No external scorer was installed or run. Repository patterns are evidence for engineering choices, not proof that a copied method validates VBVR-Natural.

## 3. Revised protocol within the existing work packages

### A. Make the task contract, not a reference vote, the primary definition

For each supported family/domain, freeze the released instruction, required observations, allowed solutions, predicate, applicability conditions, and measurement tolerances. Use original generator logic to establish intended answers where justified. Use verified domain-native renderer metadata for Blender where available. Neither source logic nor abstract coordinates prove what a photoreal video actually depicts.

Review observable statements: which object was selected, whether an object remained present, which boundary was crossed, which event preceded another. Do not ask a single overall “looks correct” question to stand in for the full contract. Provide whole-clip playback, timestamps, and frame stepping; extracted frames may assist but cannot establish that no intervening event occurred.

A reference is one proposed solution. A bad reference does not automatically invalidate a well-defined input when the scorer can verify other allowed solutions without it. Conversely, a reference-dependent scorer may remain unsupported until its reference is repaired and revalidated. Do not choose either outcome after seeing a model's score.

### B. Use independent review to diagnose the specification and the instrument

Use a small development training batch to clarify instructions and show accepted, violated, and unobservable examples. Discussion is appropriate there. Then freeze the rubric and collect independent first-pass validation labels without discussion or access to other labels, candidate scorer verdicts, or AI audit conclusions.

Hide checkpoint identity and randomize presentation. Assess the natural prompt/initial scene and video before revealing the abstract comparator, so comparison does not dictate the natural judgment. Record prior exposure and roles. Visual style can reveal a generator despite hidden names; report this limitation rather than claiming perfect blinding. A reviewer completing both A and B forms is still one reviewer.

Retain raw labels, timestamps, evidence, rubric version, hashes, and every subsequent correction. Classify disagreements as clerical mistakes, observation/measurement disagreement, ambiguous task contract, or insufficient visual evidence. A third person can resolve factual mistakes with evidence, but need not force a binary answer. Keep materially defensible alternatives even when a preferred adjudication is recorded.

Report the paired label contingency table, raw agreement, category frequencies, unobservable rate, and nominal Krippendorff alpha with sample counts and appropriate uncertainty. Show family/domain/criterion breakdowns when supported; mark sparse or degenerate estimates undefined. Separate binary correctness agreement from applicability and observability. Do not use a universal alpha cutoff as a correctness certificate. Repeated views measure within-reviewer consistency and do not increase the independent item count.

### C. Separate calibration, qualification, and debugging samples

All current pilot references and derived controls remain development-exposed. Fresh qualification cases must be independent at the **source-item** level: natural/abstract counterparts and all temporal transformations stay in the same partition. Add verified alternative solutions and targeted wrong-process/wrong-object cases. Generated controls need independent semantic checks; “frozen” and “truncated” are not labels by themselves.

Maintain two distinct audit queues:

1. A model-blind probability sample, stratified by the declared family/domain/model scope, with seed, inclusion probabilities, and paired item IDs recorded. Use design-appropriate weighting for population estimates.
2. A targeted debugging queue for disagreements, detector failures, ambiguity, and boundary cases. Report it separately; do not treat its error prevalence as representative.

Synthetic challenge sets estimate performance on those challenges, not prevalence on real generated outputs. After generation is separately authorized, audit each claimed model/checkpoint scope for differential extraction errors and abstentions. Calibration outputs and confirmatory outputs must be distinct. If a frozen scorer fails that audit, report the failed scope or create a new scorer version and new held-out test; do not silently tune on the comparison being reported.

Predeclare acceptable false-pass/false-fail risk, coverage, independent sample sizes, and the confidence criterion for each qualified scope. Use fixed sample sizes or a prespecified sequential inference rule; repeated peeking at ordinary intervals is not a valid stopping rule. Five families cannot certify all 100. Narrow claims when the evidence budget is insufficient rather than requiring the owner to review the whole benchmark to proceed with engineering.

For scale: zero errors among five independent negative cases still permits a **45.1% one-sided 95% upper binomial bound** on false-pass probability. With zero errors, 59 independent negative cases are needed for that upper bound to fall below 5%. This is an illustrative single-stratum calculation under an independent Bernoulli sampling assumption, not a mandatory 59-per-family prescription or a simultaneous guarantee across families. Correlated transformations do not provide 59 independent trials. Reproducible arithmetic is in [sensitivity-examples.json](sensitivity-examples.json).

### D. Make reviewer influence visible in the final comparison

Preserve the plan's frozen eligibility, family weighting, OOD reporting, and status taxonomy. Generation failures follow the declared failure policy; instrument failures remain unresolved. Never drop outputs selectively because a detector or reviewer struggled with a particular model.

For materially disputed labels or defensible tolerance choices, prespecify coherent alternative profiles during calibration and evaluate **the same profile across all models**. A family-wide interpretation must apply consistently across its items. Report the main profile, alternatives, and the range of paired model differences. If the ordering reverses, report an unresolved comparison. Post-test ambiguity requires a new version and fresh confirmation, not retroactive selection of a favorable profile.

For a fixed eligible set of N binary-scored items, if k item scores are genuinely unresolved and every other score is fixed, the mean lies in:

`[sum(known scores) / N, (sum(known scores) + k) / N]`.

Its width is k/N. For N=500 and k=10, that is 2 percentage points. If both models have ten independently unresolved scores, a conservative interval for their difference can span 4 points; common constraints and paired scenarios may narrow it. This arithmetic is an illustration, not a measured uncertainty for our run. A changed shared predicate can affect more than k outputs, so those cases require rescoring the whole affected scope. For family macro scores, propagate the declared family weights rather than substituting the global micro formula.

Show these **judgment/measurement sensitivity bounds separately from sampling confidence intervals**. The paired family bootstrap addresses sampling variability; it does not repair shared label errors or detector bias. Resample source items and preserve paired domains, seeds, and model outputs as appropriate to the declared estimand. Any winner claim across many comparisons needs a prespecified multiplicity policy. A stable ordering under tested scenarios is evidence of robustness within those scenarios, not proof of zero bias.

### E. Avoid complicated aggregation before there is evidence to fit it

Do not fit annotator-reliability weights, IRT, or a latent “true label” model to two reviewers and a small convenience sample. Such models require explicit identifiability assumptions, anchors, adequate overlap, and validation. They may become useful with a richer annotation study; they should not make uncertainty disappear by assumption.

Do not replace human review with a majority of VLM judges. An optional judge can provide secondary evidence under the same held-out validation, versioning, and cost constraints as other instruments. Its agreement with itself or another judge does not certify it.

## 4. Work that can proceed now

| Existing work package | Concrete next artifact | What it establishes |
|---|---|---|
| WP4 | Versioned criterion cards, applicability rules, exposure log, and independent/adjudicated label schema | A reviewable contract and an audit trail; no qualification by itself |
| WP5 | Source-item-disjoint control manifest; independently checkable event/object evidence; perception repairs | Better measurement and fresh validation inputs |
| WP5 | Agreement/confusion report with raw labels and sparse-stratum handling | How reviewers differ, once labels arrive |
| WP5 | Prespecified risk, sample, and coverage policy; human-vs-instrument errors by scope | Qualification evidence with honest uncertainty |
| WP7 | Common-profile sensitivity report, fixed-denominator bounds, paired comparison and coverage tables | Whether a proposed conclusion survives defensible judgments |

The current ten-item quick pass remains useful for finding unclear questions and estimating review effort. It is optional development triage, not gold labels and not a score gate. Two independent humans remain necessary for the plan's human-validation evidence, but the owner need not review every model output. The next implementation work can prepare all of the artifacts above while human review is pending; population error rates and ranking robustness must remain unknown until the required data exist.

No model generation, paid judge calls, uploads, release edits, or scorer changes were made for this audit.
