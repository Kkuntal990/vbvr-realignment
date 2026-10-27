# Video reasoning and generation literature review

Saved: **2026-10-22**. Literature search cutoff: **2026-10-15**.
Audience: local Codex and Claude sessions working on this research programme.

Targeted evaluation-design refresh: **2026-10-23**, recorded below. The original
broad-review cutoff remains October 15; the refresh includes relevant new papers
submitted October 19–20 and does not claim an exhaustive field-wide update.

This is the reusable record of the literature review discussed on October 8 and
October 15. It covers reasoning about observed video, reasoning through generated
video, and predictive world models. The owner's reading preference is **recent,
relevant papers first**; older foundations are retained as a compact reference.
This document does not claim a literature refresh through October 22.

The central finding is that video usefulness depends on the capability and
supervision it exposes: temporal order, persistent identity, hidden state,
physical transitions, causal interventions, or progress toward a goal. Visual
realism, task correctness, and transfer must be measured separately.

## How future sessions should use this review

1. Read the field distinctions and recent-paper summaries before starting another
   broad search. Use the primary-source links to investigate specific details.
2. Treat reported paper results as **author-reported evidence**, not local
   reproductions. A summary based on an abstract is not an implementation audit.
3. When freshness matters, search for additions after October 15 and revisions of
   relevant papers. Update this file with the new evidence and verification date.
4. Keep paper findings, project observations, and proposed experiments distinct.
   The experimental suggestions below are synthesis, not completed local runs.
5. Follow current owner instructions and project records for implementation scope.
   Literature relevance does not authorize changing datasets, launching training,
   or reopening an abandoned implementation route.

Paper Lantern explored **114 unique papers** during the October 8 discovery pass.
Its suggestions were followed by primary-source checks for the papers summarized
here. For example, the latent-guidance direction is grounded in
[VR-JEPA, arXiv:2609.40129](https://arxiv.org/abs/2609.40129)
— Paper Lantern, 114 papers explored. This count is a tool-reported discovery
count, not a claim that 114 full papers were manually reviewed. No new Paper
Lantern survey was run when archiving these findings.

## Field distinctions

| Area | Typical input and output | What a successful result establishes |
|---|---|---|
| Video understanding | Observed video → labels, descriptions, answers | Recognition or interpretation of the supplied observations |
| Video reasoning | Video and question → answer, potentially with evidence | Relations across time, inferred consequences, hidden state, or causal alternatives, depending on the task |
| Video generation | Text, image, video context, or controls → video | Synthesis conditioned on the input; correctness requires additional evaluation |
| Predictive world modeling | Observations, possibly actions → future states or observations | Predictive utility under the tested conditions; outputs may be latent features rather than pixels |
| Reasoning through generation | Initial problem and goal → generated solution states | A valid visual solution under the task's rules; does not by itself reveal the model's internal reasoning mechanism |

Examples of these distinct interfaces are
[CLEVRER](https://arxiv.org/abs/1910.01442),
[UniSim](https://arxiv.org/abs/2310.06114),
[V-JEPA 2](https://arxiv.org/abs/2506.09985), and
[VBVR](https://arxiv.org/abs/2602.20159).

An image-to-video problem can legitimately begin with one frame. The temporal
requirement may lie in the **output trajectory**. Do not apply an input-video
single-frame shortcut test mechanically to such a task. Conversely, a task about
an observed sequence should be checked for whether the sequence is actually
needed to answer the question.

Also separate the sampling process from depicted time. Diffusion and flow matching
describe how a generator produces samples; their sampling steps are not the
physical time steps of the depicted environment. Autoregressive video models
generate successive frames or chunks, but generating sequentially does not alone
establish planning.

## Recent papers to prioritize

Priority reflects relevance to this programme, not citation impact or a global
leaderboard. The October papers were only days old at the search cutoff.

| Reading order | Paper | First submission | Main use here |
|---|---|---|---|
| 1 | [VBVR-Pro](https://arxiv.org/abs/2608.26105) | 2026-08-26 | Task design, verification, modality comparison |
| 2 | [Scaling Video Generation for Reasoning](https://arxiv.org/abs/2609.36599) | 2026-09-29 | State supervision and reasoning-specific evaluation |
| 3 | [VR-JEPA](https://arxiv.org/abs/2609.40129) | 2026-09-30 | Latent trajectory guidance and transfer limits |
| 4 | [ProAR](https://arxiv.org/abs/2610.03664) | 2026-10-02 | Goal-directed generated trajectories |
| 5 | [World Models' Last Exam in Physics](https://arxiv.org/abs/2610.08791) | 2026-10-06 | Measurable physical consistency |
| 6 | [Video-Arena](https://arxiv.org/abs/2610.14158) | 2026-10-09 | Verifiable understanding of evolving states |
| 7 | [WorldMemBench](https://arxiv.org/abs/2610.19063) | 2026-10-13 | Persistence and memory in generated worlds |
| 8 | [Open-o3-Video-v2](https://arxiv.org/abs/2610.17656) | 2026-10-13 | Evidence acquisition in observed-video reasoning |

### VBVR-Pro

**Full title:** *VBVR-Pro: A Scalable and Verifiable Suite for Native Visual
Reasoning*. Xu et al. [Paper](https://arxiv.org/abs/2608.26105),
[full text checked in the earlier review](https://arxiv.org/html/2608.26105v2).
Checked October 8; the observed version was v2, revised September 10.

The suite contains 300 procedurally generated tasks and compares image, video,
and interleaved generation. Deterministic task-specific scorers provide evaluation
and reward signals. The authors report particular strengths for video on tasks
requiring persistent spatiotemporal state tracking, with interleaved generation
offering a compute-efficient alternative. They also investigate how intermediate
visual states contribute to solving tasks.

**Relevance:** a direct source for asking when video is worth its cost and for
designing task-grounded feedback. **Limit:** results under this suite do not prove
that every reasoning task benefits from video or that naturalistic rendering
improves transfer. Comparisons with the original VBVR require checking dataset,
scorer, model, and protocol differences.

### Scaling Video Generation for Reasoning

**Full title:** *Scaling Video Generation for Reasoning: At What Cost?*
Guo et al. [Paper](https://arxiv.org/abs/2609.36599),
[full text](https://arxiv.org/html/2609.36599v1). Checked October 8, v1.

The controlled task predicts nine prescribed moves of an initially solved
2×2×2 Rubik's Cube from a view exposing three faces. Exact simulator state allows
the authors to distinguish convincing geometry from correct sticker states.
Lower validation generation loss does not reliably track downstream state
accuracy. Symbolic supervision raises a 20M model's frame accuracy from **31.1%
to 67.3%** at the same training-data budget.

**Relevance:** useful evidence for retaining state labels and measuring semantic
state correctness separately from reconstruction quality. **Limits:** these are
prescribed moves, not a search for a cube-solving plan; frame accuracy is not
whole-trajectory success. The reported scale/compute tradeoffs are specific to
this controlled setting, not a universal ranking of small and large generators.

### VR-JEPA

**Full title:** *VR-JEPA: Learning Contrastive-State Latent Guidance for
Generation-based Video Reasoning*. Ma et al.
[Paper](https://arxiv.org/abs/2609.40129),
[Table 1 and experimental discussion](https://arxiv.org/html/2609.40129v1).
Checked October 8, v1. Discovered through Paper Lantern's 114-paper exploration.

The method learns latent trajectories that guide video generation. Successful
reference videos and generated alternatives identify informative states for
contrastive supervision; skill-specific experts specialize the predictor.
In its VBVR-Pro-Bench comparison, overall score rises **50.3% → 56.0%**, in-domain
score **55.4% → 65.9%**, and out-of-domain score **45.1% → 46.1%**.

**Relevance:** close conceptual fit to guided generation and learning from
state-transition failures. **Limits:** the overall improvement is 5.7 percentage
points, approximately 11.33% relative; these are different quantities. Transfer
improves by only 1 point in the cited comparison. Do not present the overall
increase as equally strong evidence of generalization, or compare these numbers
directly with this repository's original VBVR scores.

### ProAR

**Full title:** *ProAR: Learning Prospective Reasoning with Autoregressive Video
Models*. Shen et al. [Paper](https://arxiv.org/abs/2610.03664),
[author project page](https://luka-group.github.io/ProAR/).
Checked October 8 through the abstract and project page.

ProAR adds predicted goal-frame guidance and future-representation alignment to
autoregressive video generation. The goal prediction guides intermediate states;
the alignment objective trains representations to anticipate upcoming dynamics.
The project page reports **0.7079 at 2,500 steps**, versus **0.6635 for the standard
AR baseline at 10,000 steps**, on a **10-task VBVR subset**.

**Relevance:** a concrete approach to keeping a generated trajectory directed
toward an outcome. **Limits:** the quoted efficiency result is a subset comparison,
not the full VBVR benchmark, and training steps are not automatically equivalent
to wall time or total compute. The goal frame is predicted; do not describe this
as requiring the ground-truth answer frame at inference without checking the
actual interface. Implementation details need a full method review.

### World Models' Last Exam in Physics

Gao et al. [Paper](https://arxiv.org/abs/2610.08791).
Checked October 15 through the primary abstract, v1.

The benchmark supplies 40 controlled image-and-prompt tasks spanning mechanics,
optics, fluids, thermal and phase-change phenomena, electromagnetism, and surface
tension. It evaluates observable physical relationships using task-specific
measurements and observability screening, without requiring reference videos.
The authors evaluate eight generators over 1,280 videos; the best reported
overall score is **57.76/100** under their protocol.

**Relevance:** expands candidate physical tasks beyond collisions and offers an
alternative to undifferentiated visual judgments. **Limits:** measurements have
visibility and extraction requirements. A physically wrong state and an
unmeasurable state are different outcomes. Applicability to our natural videos
and evaluator must be validated; this score is not a VBVR success percentage.

### Video-Arena

**Full title:** *Video-Arena: A Scalable Agentic Video Benchmark for
Spatiotemporal Capability*. Zhang et al.
[Paper](https://arxiv.org/abs/2610.14158). Checked October 15 through the primary
abstract, v1.

Game records produce videos with aligned state references. The benchmark tests
critical-event perception, interpretation of state updates, and tracking of
resulting states. Its curated evaluation set has 180 tasks across nine games,
with native visual and tool-assisted protocols. The authors report that tools
help recover events while state interpretation and tracking remain difficult.

**Relevance:** a scalable design for observed-video reasoning with known state.
**Limits:** game-derived evidence does not establish transfer to everyday physical
video. The retrieved abstract omitted the numerical F1 values, so no such values
are recorded here. Consult the paper tables before citing those results.

### WorldMemBench

**Full title:** *WorldMemBench: A Comprehensive Benchmark for Memory of Video
World Models*. Zhou et al. [Paper](https://arxiv.org/abs/2610.19063).
Checked October 15 through the primary abstract, v1.

Across 260 test cases, controlled camera departures and repeated revisits test
static content retention and dynamic state persistence. Appearance and geometry
are evaluated alongside event-specific state transitions. In nine evaluated
models, strong static retention does not guarantee correct dynamic evolution;
repeated returns expose degradation beyond the first revisit.

**Relevance:** motivates tests in which an object leaves view and returns after a
meaningful change. **Limits:** camera following, visual fidelity, and memory are
separate diagnostics. Reproducing an object's original appearance can be wrong if
an intervening event should have changed it. These tests concern generated
worlds, not ordinary video-question-answering accuracy.

### Open-o3-Video-v2

**Full title:** *Open-o3-Video-v2: Seek, Ground, and Reason with Verifiable
Spatio-Temporal Evidence*. Meng et al.
[Paper](https://arxiv.org/abs/2610.17656). Checked October 15 through the primary
abstract, v1.

The system seeks additional video observations when information is missing and
records supporting timestamps and object bounding boxes before continuing its
reasoning. It introduces grounded training trajectories and a reinforcement
learning objective rewarding useful evidence acquisition while discouraging
redundant retrieval.

**Relevance:** represents the observed-video side of the field and provides ideas
for evidence-producing analysis tools. **Limits:** grounding an answer does not
make a generated-video judge automatically reliable. A verifier adapted to our
data still needs positive, negative, and ambiguous controls. Do not confuse this
video understanding system with a video generator or infer organizational
affiliation from its name.

## Other recent context already reviewed

### Original VBVR

*A Very Big Video Reasoning Suite*, Wang et al., submitted February 23, 2026.
[Paper](https://arxiv.org/abs/2602.20159). The October 8 check observed v4, revised
September 23. Over one million clips across 200 tasks support generated visual
solutions and task-specific rule scoring. The paper reports early evidence of
generalization to unseen tasks. This remains the project's dataset context,
but its published results and later VBVR-Pro results are distinct from local runs.
For historical task/interface notes see [the existing VBVR/ThinkJEPA note](vbvr-and-thinkjepa.md).

### ThinkJEPA

*ThinkJEPA: Empowering Latent World Models with Large Vision-Language Reasoning
Model*, Zhang et al., submitted March 23, 2026.
[Paper](https://arxiv.org/abs/2603.22281). Checked October 8; observed v2, revised
June 16. A dense JEPA pathway models motion while a more sparsely sampled VLM
pathway supplies semantic guidance. Evaluation concerns hand-manipulation
trajectory prediction. This supports the general idea of combining semantic
guidance and dynamics prediction; it does not directly demonstrate pixel-video
reasoning performance on VBVR.

### TimeBlind

*TimeBlind: A Spatio-Temporal Compositionality Benchmark for Video LLMs*, Li et al.
[Paper](https://arxiv.org/abs/2602.00288). First submitted January 30, 2026;
October 8 check observed v4, revised September 8. Minimal video pairs preserve
static content while changing temporal structure. The best evaluated model's
**48.2% instance accuracy** is compared with **98.2% human accuracy**; an instance
requires correctly distinguishing both videos. Useful for testing temporal
dependence; the statistic is not ordinary single-question accuracy or a timeless
statement about all current models.

### VWG-Bench and Vid-PRE

*From Evaluation to Enhancement: Benchmarking and Improving Think-with-Video
Reasoning for Video Generative Models*, Luo et al., September 10, 2026.
[Paper](https://arxiv.org/abs/2609.11242). Checked October 8 through the primary
abstract, which listed ECCV 2026 acceptance. VWG-Bench distinguishes fluency,
rule adherence, and goal achievement across nine reasoning dimensions and 38
tasks. Vid-PRE uses a dedicated VLM to rewrite prompts. Its gains concern the
combined system: a better solved prompt may improve rendering without showing
that the generator independently inferred the solution. Its VLM-based evaluation
also differs from deterministic task verification.

## What kinds of videos are useful

The following is our experimental synthesis from the papers above. It specifies
capabilities and controls, not a proven optimal training-data mixture.

| Capability | Candidate videos | Labels or controls worth retaining |
|---|---|---|
| Temporal order | Put in/take out; assemble/disassemble; ordered exchanges | Event sequence, timestamps, paired alternatives with changed answers |
| Identity and hidden state | Occlusion, containers, repeated object exchanges | Stable object IDs, visibility, hidden state, reappearance identity |
| Physical prediction | Collisions, support, falling, rolling, containment | Initial conditions, contacts, relevant physical parameters, resulting state |
| Causal alternatives | Matched scenarios with one object/action changed | Explicit intervention, unchanged variables, independently derived outcome |
| Planning | Mazes, sorting, pushing puzzles, assembly | Goal predicates, legal transitions, constraints, valid solution trajectories |
| Action consequences | Same initial state with different actions | Action sequence and units, state transitions, observation history |
| Long-term memory | Leave a scene and revisit after changes | Before/after state, intervening events, camera path, repeated revisits |
| Real-world robustness | Cluttered manipulation, varied viewpoints and objects | Domain labels, task equivalence, visibility and extraction confidence |

For observational pretraining, natural video supplies diverse appearance and
motion experience. For targeted reasoning training, controlled tasks can supply
precise states, goals, and feedback. For evaluation, control and reliable labels
may matter more than scale. These uses should not be collapsed into one generic
request for more videos. [V-JEPA 2](https://arxiv.org/abs/2506.09985) and
[VBVR](https://arxiv.org/abs/2602.20159) illustrate different data regimes.

### Information sufficiency and prompt leakage

State the initial problem, legal rules, and goal without inadvertently supplying
the solution when the aim is to test the generator's own reasoning. However,
removing useful input is not automatically de-leaking. A hidden velocity,
refractive index, or object label may be necessary to make the problem solvable.
Check whether the image or context supplies that information before removing it.

For observed-video QA, text-only, single-frame, and shuffled-frame comparisons
can reveal shortcuts when the task is expected to require time. For I2V,
appropriate controls instead test dependence on the initial scene, validity of
the generated sequence, and sensitivity to task-changing input edits. Reversal
or mirroring is only a useful intervention when its expected answer change is
known; not every task should respond to those transformations.

Training targets are allowed to contain successful solutions. The leakage
question concerns what information is supplied in the model's **conditioning
input** and what capability the evaluation claims to measure.

### Native reasoning and planner-assisted execution

Keep two legitimate experiments distinct:

- **Generator reasoning:** initial state + rules + goal → generated solution.
- **Planner-assisted execution:** initial state + rules + goal → planner output
  → generated solution.

The second evaluates a system and may be practically useful. Report planner
identity, its inputs, whether it has privileged state or answer access, and
whether its guidance is produced at training time or evaluation time. Also check
whether guidance is correct before attributing execution failures to the
generator. Vid-PRE is relevant evidence for this separation.

### Naturalistic counterparts and preservation

Treat appearance as an experimental variable. An abstract dot and a natural
object may play the same task role if initial conditions, relevant attributes,
rules, and answer remain equivalent under an explicit mapping. Realism alone
does not establish equivalence, learning benefit, or transfer to recorded video.

Prefer matched comparisons: abstract original, appearance-control variant, and
naturalistic counterpart with the same underlying problem. Where a visual
change affects task-relevant color, scale, contact, or visibility, document the
mapping and validate the answer instead of assuming it is preserved.

Do not require exact pixel trajectories or identical timing by default. Multiple
valid realizations may solve the same task. Preserve required events, relations,
and prohibitions; use exact trajectories only where they define the task.
The project's [generated-video acceptance proposal](generated-video-acceptance-criteria.md)
already makes this distinction and supersedes stricter earlier wording for its
stated protocol. This review does not replace that protocol.

## Evaluation design to carry forward

These are proposed design principles; numerical thresholds require calibration.

1. **Problem validity:** verify that the inputs specify an answerable problem and
   that the reference itself satisfies the rules.
2. **Initial-state preservation:** check task objects, attributes, geometry,
   constraints, and goal under the declared visual mapping.
3. **State and identity consistency:** track required objects through occlusion,
   interactions, and allowed state changes.
4. **Transition validity:** test essential events and prohibited transitions.
   Correct endpoints do not excuse crossing a wall or skipping a required step.
5. **Outcome correctness:** score discrete predicates exactly where possible and
   continuous measurements under declared tolerances. Do not require matching a
   single arbitrary reference path if other solutions are valid.
6. **Observability:** distinguish a visible failure from an unobservable state,
   extraction error, or malformed video. Report coverage alongside accuracy.
7. **Visual quality:** assess clarity, identity stability, temporal consistency,
   motion plausibility, and intended appearance independently of task success.
8. **Generalization:** report new instances of seen tasks, unseen task families,
   appearance changes, and longer horizons separately.

Before trusting a scorer, test verified positives, targeted rule violations,
endpoint-only shortcuts, frozen or truncated videos where applicable, and benign
appearance changes. A deterministic rule applied to erroneous extracted state
can still give a wrong judgment. Validate state extraction as well as the rule.

For causal comparisons, preserve sample matching and record model/checkpoint,
conditioning, resolution, duration, sampling budget, seed policy, hardware,
scorer version, and aggregation. Separate frame accuracy, trajectory success,
graded task score, and best-of-k success. Hold out the evaluation tasks from
training, reward tuning, and prompt selection as appropriate to the claim.
Uncertainty should reflect the sampling unit and task-family structure rather
than treating highly related clips as independent evidence.

## Project implications and document map

This repository owns **data realignment and natural-domain benchmark work**.
Model-conditioning implementation belongs to `../think-gen-conditioning`, as
specified in [CLAUDE.md](../CLAUDE.md). VR-JEPA and ThinkJEPA are useful literature
context, not instructions to start conditioning work in this checkout. Existing
local negative results on a particular hidden-state connector do not prove that
all latent guidance fails; a different paper's positive result does not erase
those local results either.

| Existing record | Use it for |
|---|---|
| [CLAUDE.md](../CLAUDE.md) | Project boundaries, conventions, historical decisions |
| [experiments.md](../experiments.md) | Local run history; follow its provenance and stale-score cautions |
| [Evaluation metrics](eval-metrics.md) | What the local headline metric actually measures |
| [VBVR and ThinkJEPA](vbvr-and-thinkjepa.md) | Earlier interface details and historical paper comparisons |
| [Prompt leak comparison](vbvr-prompt-leak-comparison.md) | Local prompt analysis and caveats |
| [Reasoning prompt checklist](reasoning-prompt-checklist.md) | Prompt-design workflow |
| [Natural-domain transfer plan](natural-domain-transfer-plan.md) | Earlier paired-domain design; date-sensitive novelty and scope claims |
| [Generated-video acceptance criteria](generated-video-acceptance-criteria.md) | Task equivalence and permitted variation |
| [Acceptance implementation](video-acceptance-implementation.md) | Implemented verification checks |
| [Acceptance pilot results](video-acceptance-results-2026-09-10.md) | Measured pilot evidence and limitations |
| [Natural EvalKit](natural-evalkit.md) | Natural-domain evaluation context |
| [WAN architecture](wan2.2-architecture.md) | Project-specific model architecture |
| [WAN stack research](wan-stack-research.md) | Historical training-tool investigation; recheck software compatibility before implementation |

Do not copy historical baseline tables into a new report as current results.
This archive deliberately does not duplicate local performance numbers, whose
correct interpretation depends on evaluator repairs and run provenance. Older
documents also contain time-sensitive novelty statements; this review does not
validate claims such as nobody having studied a particular problem.

## Questions that remain open

- Does naturalistic training improve transfer after controlling for sample count,
  reasoning-task coverage, prompt information, and scorer behavior?
- Does a revised prompt remove answer disclosure while preserving necessary
  inputs and references to the correct objects?
- Which task families benefit from a full video relative to a final image or
  sparse intermediate states at comparable compute?
- Do gains persist on new task families, longer trajectories, different
  appearances, and independently collected natural video?
- Does a planner supply the improvement, does the generator execute better, or
  do both change?
- Can failed candidate trajectories provide reliable training signals without
  teaching the model to exploit evaluator weaknesses?
- How much of a score change comes from visual state extraction rather than a
  changed reasoning capability?

These are research questions, not findings already established by our review.
There is no justified universal ratio of synthetic to natural data, minimum
video length, or automatic physical-correctness threshold in this archive.

## Foundations and bridge papers for reference

All were located and summarized in the October 8 discussion. They are retained
to avoid repeated introductory searches, not as the owner's immediate reading list.

| Paper | Main idea and role |
|---|---|
| [Something-Something, Goyal et al., 2017](https://arxiv.org/abs/1706.04261) | Everyday object interactions emphasize actions and temporal relations rather than object identity alone. |
| [World Models, Ha and Schmidhuber, 2018](https://arxiv.org/abs/1803.10122) | Learned compressed dynamics support policy learning and imagined experience. |
| [CLEVRER, Yi et al., 2019 / ICLR 2020](https://arxiv.org/abs/1910.01442) | Collision videos distinguish description, explanation, prediction, and counterfactual reasoning. |
| [DDPM, Ho et al., 2020](https://arxiv.org/abs/2006.11239) | A foundational denoising-based generative model; a synthesis mechanism, not evidence of reasoning. |
| [Physion, Bear et al., 2021](https://arxiv.org/abs/2106.08261) | Physical prediction across diverse simulated phenomena with human comparisons; highlights the importance of physical state representations. |
| [Ego4D, Grauman et al., 2021 / CVPR 2022](https://arxiv.org/abs/2110.07058) | Large first-person daily-activity dataset providing natural context beyond controlled simulations. |
| [Video Diffusion Models, Ho et al., 2022](https://arxiv.org/abs/2204.03458) | Extends diffusion to coherent video and joint image/video training. |
| [Flow Matching, Lipman et al., 2022 / ICLR 2023](https://arxiv.org/abs/2210.02747) | Learns probability-flow vector fields connecting noise and data; the flow is not depicted object motion. |
| [Diffusion Transformers, Peebles and Xie, 2022 / ICCV 2023](https://arxiv.org/abs/2212.09748) | Transformer generation over latent patches; original evidence concerns image generation. |
| [UniSim, Yang et al., 2023](https://arxiv.org/abs/2310.06114) | Learns interactive visual simulation from diverse data and uses simulated experience for policy learning. |
| [VBench, Huang et al., 2023 / CVPR 2024](https://arxiv.org/abs/2311.17982) | Decomposes generation quality into 16 dimensions; complements task-specific correctness checks. |
| [Video-MME, Fu et al., 2024](https://arxiv.org/abs/2405.21075) | Broad video understanding evaluation across domains, durations, audio, and subtitles. |
| [Wan, Team Wan, 2025](https://arxiv.org/abs/2503.20314) | Open video generation system with video compression, transformer architecture, and large-scale curation. The report is associated with Wan2.1, not a complete specification of Wan2.2. |
| [V-JEPA 2, Assran et al., 2025](https://arxiv.org/abs/2506.09985) | Predictive latent representations learned from observational video, with action-conditioned adaptation for robotic planning. It need not render future pixels. |

## Natural domain evaluator design refresh on October 23

Decision context: integrate the 500-item Blender and 500-item Omni photoreal release
with the EvalKit `merge-pro-eval` branch while preserving prompt and metric identity.
See the [design](evalkit-natural-adaptation-plan.md) and
[evidence note](analysis/evalkit-natural-2026-10-23/literature.md).

Paper Lantern's targeted survey reported **118 unique papers explored** and its
focused hybrid-verification deep dive reported **77**. The counts can overlap;
they are tool discovery counts, not full-paper reviews. Training and generation
search suggestions were outside scope. The deep dive's **PROTOTYPE** verdict fits
the unresolved state-extraction and calibration work. Its predicted gains, numeric
confidence thresholds and composite weights were not independently substantiated
and are not adopted.

Primary abstracts were checked on **2026-10-23** for the additions below. No paper
result was locally reproduced. These are design evidence, not measurements of our
dataset or proof that the existing natural scorer is semantically valid.

| Paper and version | Initial submission | Finding, limitation and local use |
|---|---|---|
| [Neuro-Symbolic Evaluation of Text-to-Video Models using Formal Verification](https://arxiv.org/abs/2411.16718v5), v5 Apr 25, 2025 | Nov 22, 2024 | NeuS-V separates temporal specifications and video-state evidence before verification. Perception remains a dependency; use separate observation and predicate interfaces. Paper Lantern discovery. |
| [VGIF-Score: Interpretable and Diagnostic Evaluation of Spatio-Temporal Instruction Following in Video Generation](https://arxiv.org/abs/2607.13527v1) | Jul 15, 2026 | Dependency-aware completion checks and a separate subjective branch motivate criterion evidence. Its long-prompt setting and combined metric differ from ours. Paper Lantern discovery. |
| [Metamorphic Testing of Vision-Language Action-Enabled Robots](https://arxiv.org/abs/2602.22579v2), v2 Mar 17, 2026 | Feb 26, 2026 | Metamorphic testing extends available oracles, but evidence concerns robot trajectories. Our video transforms require independent task-applicability labels. Paper Lantern discovery. |
| [SemComp-Bench: Benchmarking Semantic Task Completion in Video Generation](https://arxiv.org/abs/2608.17426v1) | Aug 18, 2026 | Studies outcome achievement and semantic grounding without requiring all intermediate steps. Useful for explicitly distinguishing endpoint-only tasks from trajectory-constrained ones. |
| [PVBench: Quantifying Physical Plausibility in Video Generation with Object-Level Physical Measurements](https://arxiv.org/abs/2610.26711v1) | **Oct 19, 2026** | Specialized vision measurements support separate semantic, perceptual and physical checks. Its abstract does not establish reliable pose or physical recovery in our particular scenes. |
| [StreamEval: Evaluating Interactive Streaming Video Generation Models](https://arxiv.org/abs/2610.28402v1) | **Oct 20, 2026** | Separates request execution, state consistency, fidelity and audiovisual coordination. Its interactive streaming tasks differ from our fixed I2V benchmark; use the distinction, not its scores. |

Also rechecked [VBVR-Pro v2](https://arxiv.org/abs/2608.26105v2) and
[World Models' Last Exam in Physics v1](https://arxiv.org/abs/2610.08791v1);
the observed versions remain those described above. The former supports explicit
task rules; the latter reinforces observability requirements. Neither validates
transferring abstract-coordinate detectors or legacy weights to photoreal scenes.

Local consequence: release manifest/prompt support and reproducible diagnostic
scores first. Qualify semantic scoring on independently reviewed references,
valid alternative solutions and targeted rule violations. Keep task correctness,
reference similarity and visual quality separate; a high self-score or normalized
cross-domain score is not evidence of unchanged semantics.

## Maintenance and verification record

### October 23 executable semantic-pilot continuation

For native-coordinate CPU extraction and abstention, a targeted Paper Lantern
survey explored **156 unique papers** (discovery count, not full-paper reviews).
Three primary abstracts were checked on October 23; no published gain was locally
reproduced:

- [From Reasoning Failures to Composable Video Spatial Intelligence,
  arXiv:2610.01999v1](https://arxiv.org/abs/2610.01999v1), submitted October 1, 2026:
  separates perception, missing context, measurement choice and coordinate-frame
  failures under typed spatial contracts. This supports recording native geometry
  and observation provenance separately from predicates. Paper Lantern discovery.
- [Confidence-Aware Tool Orchestration for Robust Video Understanding,
  arXiv:2606.26904v1](https://arxiv.org/abs/2606.26904v1), submitted June 25, 2026:
  combines temporally grounded tool evidence with calibrated reliability and a
  training objective. Its gains do not establish that our HSV/template margins
  are calibrated probabilities. Paper Lantern discovery; abstract-level evidence.
- [Learning Conformal Abstention Policies for Adaptive Risk Management in Large
  Language and Vision-Language Models, arXiv:2502.06884v1](https://arxiv.org/abs/2502.06884v1),
  submitted February 8, 2025: learns adaptive abstention policies with reinforcement
  learning and conformal prediction. Three development clips per family do not
  reproduce its statistical guarantees. Paper Lantern discovery; abstract checked.

Local decision: use explicit native first-frame annotations, bounded dense CPU
tracking and narrow task predicates as experimental pilots. Record heuristic
thresholds, camera/identity/occlusion failures and unsupported obligations. Heavy
segmentation/reconstruction tools and conformal guarantees are not assumed CPU-cheap
or adopted without measurements. Reference similarity remains the unchanged
diagnostic baseline. Independent AI reviews are candidate judgments; the owner is
arranging two human reviewers. Preserve original development/held-out receipts and
label any post-test repair as development-exposed, requiring new qualification data.

### October 23 continuation: event evidence and recovered topic reports

The complete saved judge/perception/model/domain-shift reports and their skeptical
corrections now inform [synthesis sections 3–6](analysis/evalkit-natural-2026-10-23/literature-synthesis-pass1.md).
The earlier synthesis overstated several conclusions: judge agreement is not
per-item accuracy; Physics-IQ twins must be two takes of one setup, not different
visual domains; its combined revision is not evidence that scorer changes alone
reorder models; and five-item family estimates have low power, rather than being
mathematically forbidden. These corrections preserve the plan of record.

For the specific remaining sampling/perception decision, Paper Lantern explored
**119 unique papers** (discovery count, not full-paper reviews). Primary abstract
checks on October 23 confirmed these v1 papers; no result was locally reproduced:

| Paper | Initial submission | Evidence depth and local use |
|---|---|---|
| [dKFD: Phase-Structured Evidence Allocation for Fixed-Budget Localized Event Understanding, arXiv:2609.33083v1](https://arxiv.org/abs/2609.33083v1) | Sep 27, 2026 | Abstract: event-phase supervision is essential; reported +30.97 Frame AUC at K=12 is on DoTA, not VBVR. Paper Lantern discovery. Implement a versioned uniform baseline plus dense event interface; do not claim an untrained phase heuristic reproduces the result. |
| [PhysMind: From Video to Executable Worlds for Training-Free Physical Reasoning, arXiv:2608.04575v1](https://arxiv.org/abs/2608.04575v1) | Aug 5, 2026 | Abstract: segmentation, reconstruction, pose tracking and dynamics fitting precede reasoning. Paper Lantern discovery. Separate perception error from predicate error; the complete reconstruction stack is outside the CPU integration milestone. |
| [PhyProbe: Rethinking Physical Consistency Evaluation in Generated Videos, arXiv:2609.38377v1](https://arxiv.org/abs/2609.38377v1) | Sep 29, 2026 | Abstract: a frozen encoder/head uses heterogeneous supervision and anchor calibration; physics correlates with broader quality. Paper Lantern discovery. This is not evidence that an unlabeled natural dataset can certify a learned judge. |

Paper Lantern's suggestion that rule-based evaluation eliminates the need for human
labels is not adopted: rules still depend on correct observations and task/reference
validity. The new pilot predicates remain explicitly unqualified. Model selection
is now owner-directed: Wan2.2-I2V-A14B and LTX-2.3 checkpoint variants; the broader
API landscape is historical context, not the campaign plan.

- **2026-10-08:** broad introductory review, Paper Lantern discovery, primary
  abstract checks, and targeted full-text checks of VBVR-Pro, VR-JEPA, and the
  cube-scaling study; ProAR also checked against its author project page.
- **2026-10-15:** recent-paper shortlist updated; primary abstracts checked for
  the physics benchmark, Video-Arena, WorldMemBench, and Open-o3-Video-v2.
- **2026-10-22:** archived the conversation findings in this repository, added
  local-agent entry points, and reconciled recommendations with project scope
  and the existing acceptance proposal. No new literature search or reproduction.
- **2026-10-23:** targeted EvalKit adaptation survey/deep dive with Paper Lantern;
  independently checked primary abstracts and relevant versions, added the October
  19–20 PVBench/StreamEval papers, and recorded implications and evidence limits.

For each future addition, record the full title, stable paper identifier, initial
submission date, exact version when known, date checked, source depth
(abstract/method/results/code), core claim, tested setting, limitations, and local
relevance. State whether any local experiment reproduced the claim. Keep new
leaderboard numbers out unless their dataset, metric, split, and protocol are
explicit. If an existing link now serves a revised paper, verify the relevant
claim in the new version before treating the old summary as current.


## Targeted update — reviewer and evaluator bias, 2026-10-26

The [bias audit](analysis/evalkit-natural-2026-10-26/reviewer-bias-audit.md)
rechecks the human-validation design without replacing WP0–WP7. It adds §5.1 to
[the plan](evalkit-natural-adaptation-plan.md). This is methodology research and
source inspection, not a new evaluator-accuracy experiment. No human labels or
model ranking were available; local bias magnitude remains unknown.

Primary evidence checked:

- [Plank, EMNLP 2022](https://aclanthology.org/2022.emnlp-main.731/) distinguishes
  mistakes from plausible label variation. Keep individual judgments and explicit
  ambiguity; an NLP position paper does not quantify video-review error.
- [T2VHE, arXiv:2406.08845v3](https://arxiv.org/html/2406.08845v3) supplies explicit
  criteria, reviewer training and agreement measurement. Its quality/preference
  endpoint does not replace procedural task correctness.
- [GenEval 2, arXiv:2512.16853v1](https://arxiv.org/html/2512.16853v1) reports
  generator-dependent drift in an automatic image evaluator. Audit natural-domain
  perception across the actual generated-output scope instead of assuming one
  successful calibration covers new models.
- [Stutz et al., arXiv:2307.02191v2](https://arxiv.org/abs/2307.02191v2) explicitly
  propagates uncertain expert labels into evaluation. Adopt the uncertainty
  principle; do not transfer dermatology effect sizes or fit a latent label model
  to two sparse reviewers. **Paper Lantern discovery; primary abstract verified.**
- [Sparse overlap, arXiv:2609.31857v2](https://arxiv.org/abs/2609.31857v2) and
  [correlated judge panels, arXiv:2605.29800](https://arxiv.org/abs/2605.29800)
  motivate deliberate overlapping audits and caution about AI consensus. Their
  quantitative requirements are not universal or validated for our videos.
  **Paper Lantern discovery; primary abstracts verified.**
- [Agreement Without Alignment, arXiv:2610.13303v1](https://arxiv.org/html/2610.13303v1),
  a recent preprint, separates improved judge consensus from human alignment.
  Do not optimize rubric agreement and call that correctness validation.

Inspected pinned sources from VBVR-EvalKit, GenEval, GenEval2, VBench and
T2V-CompBench. The latter explicitly drops missing generations from averages;
retain our stronger fixed-inventory policy. Predicates, detector thresholds and
atomic questions are useful engineering patterns, not certificates of unbiased
measurement. The audit records source paths, revisions, SHA-256 hashes and transfer
limitations in its adjacent `source-audit.json`; no external scorer was executed.

Paper Lantern reported 113 papers explored for the approach survey and 246 for the
comparison; these are discovery counts, not individually read papers or a combined
unique count. Its suggestions of zero-label qualification, universal sample counts,
or automatic bias correction were not adopted. Raw responses are preserved in
`outputs/evalkit-natural-bias-audit-20261026/`. Remaining work is implementation of
raw-label/agreement reporting, fresh validation sampling, and common-profile score
sensitivity. The ten-item quick review remains development triage only.


## Owner-directed scope correction — upstream EvalKit, 2026-10-26

The owner directed us to adapt the existing `merge-pro-eval` approach rather than
continue a separate semantic scoring system. The
[upstream alignment record](analysis/evalkit-natural-2026-10-26/upstream-alignment.md)
now governs implementation; the preceding bias-study recommendations are optional
research for stronger claims and do not block core adaptation or smoke tests.

This was a source audit, not another literature survey or a new algorithm choice.
Reused the saved research and checked the owner's selected implementation. Git
remote verification confirmed `2377db486e66873d6baf7898b70a87e7198b3885`; all 100
hybrid class bindings were inspected against the saved comparison. Preserve actual
executed task formulas and adapt perception/data access. G-131's declared weights
and O-39's docstring differ from their returned calculations, so executable parity
is the authority. Current old-natural diagnostics and independent Boolean semantic
pilots are not implementations of those upstream formulas. No new paper findings
or natural-domain validity claims are added by this correction.
