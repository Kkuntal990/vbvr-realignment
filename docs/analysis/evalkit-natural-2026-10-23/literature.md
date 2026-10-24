# Research evidence for the natural domain EvalKit design

Checked **2026-10-23**. Decision: adapt the existing evaluator with explicit data,
prompt and metric contracts; preserve legacy scores; prototype semantic state and
transition checking before making natural-domain benchmark claims. The implementation
plan is [here](../../evalkit-natural-adaptation-plan.md).

The [shared review](../../video-reasoning-literature-review.md) supplied the existing
VBVR, VBVR-Pro, temporal reasoning and physics context. Paper Lantern ran a targeted
approach survey (**118 unique papers explored**, tool-reported) and a focused deep
dive (**77 unique papers explored**, tool-reported). These counts may overlap and
are not a count of full papers reviewed. The first response included training and
generation-search approaches outside the task; they were not adopted. The deep dive
returned **PROTOTYPE** for hybrid semantic verification. Primary abstracts were
checked independently for the evidence retained below.

## Evidence and implications

| Source and verified version | Finding relevant to this design | Limit and resulting decision |
|---|---|---|
| [VBVR-Pro: A Scalable and Verifiable Suite for Native Visual Reasoning](https://arxiv.org/abs/2608.26105v2), first submitted Aug 26, 2026; v2 Sep 10 | Deterministic task-grounded scorers and a study of VLM judge failures support explicit rule evaluation. Paper Lantern also surfaced it. | Evidence is from its procedural tasks. It does not validate our photoreal detectors, changed prompts, or older natural weight mapping. |
| [Neuro-Symbolic Evaluation of Text-to-Video Models using Formal Verification](https://arxiv.org/abs/2411.16718v5), first submitted Nov 22, 2024; v5 Apr 25, 2025 | NeuS-V translates prompts into temporal specifications and videos into automata, then checks alignment. Paper Lantern discovery. | Transfer depends on perception and specification correctness. Use separate observation/predicate interfaces; a formal checker remains optional. |
| [VGIF-Score: Interpretable and Diagnostic Evaluation of Spatio-Temporal Instruction Following in Video Generation](https://arxiv.org/abs/2607.13527v1), Jul 15, 2026 | A dependency-aware objective-completion branch and separate subjective branch expose which instructions fail. Paper Lantern discovery. | Long compositional prompts differ from our short family prompts. Retain criterion evidence without importing its combined metric or weights. |
| [Metamorphic Testing of Vision-Language Action-Enabled Robots](https://arxiv.org/abs/2602.22579v2), first submitted Feb 26, 2026; v2 Mar 17 | Metamorphic tests can expose failures beyond the available oracle. Paper Lantern discovery. | Robot trajectory testing is not generated-video semantic validation. Every transform needs a task-specific expected relation and independent validity check. |
| [SemComp-Bench: Benchmarking Semantic Task Completion in Video Generation](https://arxiv.org/abs/2608.17426v1), Aug 18, 2026 | Separates intended outcome and semantic grounding using structured VLM questions; expressly does not require all intermediate steps. | Useful contrast: label endpoint-only tasks explicitly, while retaining process checks for tasks whose rules require them. A universal process penalty is inappropriate. |
| [World Models' Last Exam in Physics](https://arxiv.org/abs/2610.08791v1), Oct 6, 2026 | Task-specific observable physical relationships offer a measurement alternative to a broad plausibility score. Previously reviewed, abstract rechecked. | Measurement requires visibility and extraction quality; unknown is distinct from a demonstrated physical violation. |
| [PVBench: Quantifying Physical Plausibility in Video Generation with Object-Level Physical Measurements](https://arxiv.org/abs/2610.26711v1), **Oct 19, 2026** | Separates semantic, perceptual and physical dimensions and uses specialized vision measurements for tractable physical quantities. New after prior cutoff. | Abstract/code not locally reproduced; does not establish reliable 3D recovery in our scenes. Prototype only the measurements needed by a family. |
| [StreamEval: Evaluating Interactive Streaming Video Generation Models](https://arxiv.org/abs/2610.28402v1), **Oct 20, 2026** | Separately evaluates task execution, state consistency, visual fidelity and audiovisual coordination under timed requests. New after prior cutoff. | Interactive 15–300 s tasks differ from our fixed I2V tasks; borrow the separation of outcomes and preservation, not its metric or scores. |

All source checks in this table are **abstract-level** unless the shared review
explicitly documents a prior full-text check. No new paper result was reproduced
locally. Dates are arXiv initial submission dates; search aggregators sometimes show
the following day's announcement date.

## What the evidence supports

1. Version the **perception layer** separately from the **task predicates**. A correct
   rule applied to the wrong extracted object remains a wrong evaluation. NeuS-V and
   VBVR-Pro support the separation; selecting Python interfaces and JSON contracts is
   an engineering choice for this codebase, not a paper result.
2. Distinguish endpoint-only objectives from required event sequences. Preserve valid
   alternative routes and timings unless the task specifies them. VGIF-Score and
   SemComp-Bench study different evaluation targets; neither should replace all VBVR
   family semantics.
3. Assess task correctness, visual quality and physical measurements separately.
   PVBench and StreamEval provide recent examples of this separation. Their findings
   do not establish that one natural-domain score can be normalized into another.
4. Validate controls and references themselves. In this project, high self-scores on
   known conflicting references are direct local evidence that reference similarity
   cannot establish prompt compliance. The older Omni failure examples must be
   matched by media hash before being applied to the current release.
5. Retain a human-labeled held-out challenge set. A VLM judge or perturbation battery
   alone is insufficient evidence of correctness on independently generated videos.
   Calibration must include both valid alternatives and targeted rule violations.

## Claims deliberately excluded

Paper Lantern's focused response included an expected **10–15%** improvement for
our combined pipeline, specific CLIP thresholds, a **0.5/0.3/0.2** composite weighting,
and CPU throughput assumptions. Those estimates are not supported by a verified
experiment on our setting and are **not design requirements or expected outcomes**.
The proposal uses no universal confidence cutoff, blended semantic/visual/human
score, or claimed hardware budget from that response.

No need was established for retraining a video model, contrastive latent guidance,
expert routing, or temporal backtracking generation search. Those change generation
and exceed this evaluation integration task. No judge model was selected from
unverified model rankings. If a judge pilot is needed, choose an available pinned
model after measuring its agreement and failure modes on our data.

## Concrete design consequences

- Import the actual r1/r1/r15 prompts and bind semantic specifications to their hashes.
- Preserve upstream abstract metrics and the old natural metric as distinct versions.
- Ship complete 500-row diagnostic reports before semantic certification.
- Keep the 27 known photoreal issues and overlapping Blender review flags in release
  records; resolve task/reference validity before freezing semantic eligibility.
- Preserve aspect, timestamps and event evidence; version changes to sampling and
  geometry because they change the measurement instrument.
- Test alternative valid outputs, forbidden transitions, wrong identities and no-op
  tasks; use only transformations with an independently justified expected label.
- Use family-clustered paired analyses on certified comparable items; anchors alone
  do not validate cross-domain causal comparisons.

The latest two papers refresh the relevant post-October-15 evaluation evidence. This
was a targeted search, not an exhaustive new review of all video-generation work.
