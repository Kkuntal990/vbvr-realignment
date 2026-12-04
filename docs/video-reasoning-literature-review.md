# Video reasoning and generation literature review

Saved: **2026-10-22**. Literature search cutoff: **2026-10-15**.
Audience: local Codex and Claude sessions working on this research programme.

Targeted evaluation-design refresh: **2026-10-23**, recorded below. The original
broad-review cutoff remains October 15; the refresh includes relevant new papers
submitted October 19–20 and does not claim an exhaustive field-wide update.

The [November 26 research decision](#november-26-research-decision-for-thinkgen-and-blender)
revisits ThinkGen, checks competing work through November 25, and reports a
CPU feasibility study for training and testing Wan on paired changes to a scene.

The [November 27 rapid experiments](analysis/thinkgen-icml-2026-11-26/rapid-poc-2026-11-27.md) test those ideas on the trained Wan checkpoint. A correct spatial route steered generated motion on a four-board screen. Learned planners benefited from sampling more start states and accepting every valid next action. The proposed paired-difference loss had lower full-route success than ordinary supervision in this experiment. A 32-update mixed-start Wan LoRA scored 2/8 on clean abstract boards against 0/8 for a matched fixed-start LoRA, with 0/2 versus 1/2 on Blender. Neither solved both worlds of an edited pair. The report includes generated videos, both checkpoints, the matched training pack and a Blender reference-tracker audit.

Three neighboring contributions sharpen the question. Wan-Move conditions video on a provided trajectory, Diffusion Policy models multiple valid action sequences, and work on imitation learning explains why changes in the distribution of visited states matter. For this project, measure whether extra state or continuation coverage improves valid *unassisted generated video* across obstacle edits and appearances. Paper Lantern's targeted follow-up returned no close match. The links here are primary sources checked directly. [Chu et al., Wan-Move, NeurIPS 2025](https://proceedings.neurips.cc/paper_files/paper/2025/hash/00b67df24009747e8bbed4c2c6f9c825-Abstract-Conference.html) · [Chi et al., Diffusion Policy](https://diffusion-policy.cs.columbia.edu/) · [Ross, Gordon and Bagnell, AISTATS 2011](https://proceedings.mlr.press/v15/ross11a.html)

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

Targeted campaign-planning check, **2026-10-26**: Paper Lantern
`explore_approaches` reported 112 unique papers explored and surveyed five families:
deterministic task rules, frozen rubrics with evidence execution, multidimensional
VLM diagnostics, structured QA, and geometric consistency metrics. For the WAN-first
campaign, retain existing task-specific evaluators and the natural diagnostic
qualification boundary; additional judge stacks are outside the initial integration.
Rechecked the primary abstract of *VBVR-Pro: A Scalable and Verifiable Suite for
Native Visual Reasoning*, [arXiv:2608.26105v2](https://arxiv.org/abs/2608.26105v2),
first submitted August 26 and revised September 10, 2026. It supports deterministic,
task-grounded verification and documents limitations of VLM judges. It does not
establish validity on our Blender/photoreal references. No local reproduction or
new quantitative research claim was added. Paper Lantern's broad claims of universal
human alignment and suitability without human validation are not adopted.
The [campaign TODO draft](wan-first-evaluation-todos-2026-10-26.md) specifies the
local implementation choices; this check is not a field-wide literature refresh.

The owner subsequently selected **Wan2.2-TI2V-5B** as the first engineering test.
The official [model card](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B), checked
October 26, documents a 5B image/text-to-video model and 24-FPS output. A second
targeted Paper Lantern query reported 115 papers but mainly proposed architectural
changes and distillation rather than comparing ready checkpoints. Those suggestions
are outside this smoke and were not adopted; they supply no evidence that our
5B model solves the benchmark or accepts A14B LoRAs. The selection is owner-directed
and supported operationally by the existing local 5B smoke, not a new research
performance claim. No new paper findings were incorporated from that query.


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

## Blender reference closure — 2026-10-26

For the owner's prompt-and-reference repair scope, reuse deterministic scene state
and explicitly verify visibility, motion order and final outcomes. Paper Lantern's
targeted survey reported 108 unique papers explored and described five approach
families; this is discovery coverage, not 108 individually verified papers. The
raw response is saved in `outputs/blender-closure-20261026/paper-lantern.json`.
MoVer (arxiv:2502.13372, via Paper Lantern) motivates checking temporal predicates
rather than accepting a correct final frame alone. This campaign does not import
its algorithm or claim its reported performance. Existing source geometry and
Blender renderers suffice for the identified repairs; learned video editing would
add an unnecessary source of state changes. The concrete engineering checks are
our implementation decisions, not claims of benchmark validity from that paper.

## November 26 research decision for ThinkGen and Blender

**Proposed paper question.** Can supervision from two almost identical scenes teach Wan to generate the correct intermediate actions when the start, goal, instruction and number of moves are the same? Change one visible obstacle or directed edge so that every previously optimal route becomes invalid. Change the visual setting independently. The outcome of interest is whether a single Wan rollout follows a legal route in each world, including on a held-out appearance and rule. A successful experiment would establish a transferable improvement in generated behavior on the tested tasks. It would leave the model's internal planning algorithm open.

**Recommendation.** Use the Blender builders to create these comparisons and use exact events to supervise Wan during training. Keep ThinkGen's explicit VLM planner as a strong competing system. Decide between the two on generated videos. A second hidden-state connector, a million ordinary renders, or a broad RL campaign is a weaker first investment given the existing controls and the deadline. ICML lists **January 14, 2027** for the abstract and **January 22** for the full paper, both 11:59 p.m. AoE. [ICML 2027 call](https://icml.cc/Conferences/2027/CallForPapers)

### What the project has established

ThinkJEPA combined a dense predictive video pathway with sparse VLM observations in a latent world model and evaluated manipulation trajectory prediction. ThinkGen tried a different transfer. Frozen Qwen3-VL read the first frame and task, produced a reasoning sequence, and supplied eight layers of hidden activations. A Perceiver resampled them into 128 tokens. A separately gated cross-attention branch injected them into Wan2.2-TI2V-5B blocks 0–9 alongside the ordinary conditioning. The August Run A brought the train and evaluation feature recipes into agreement and measured a live signal in all ten blocks. The measurements support a negative finding for that signal and interface. [ThinkJEPA, arXiv:2603.22281](https://arxiv.org/abs/2603.22281) · [Connector implementation](../../think-gen-conditioning/src/think_gen/connector.py) · [Trainer](../../think-gen-conditioning/scripts/train/train_vlm_cond.py) · [Run log](../../think-gen-conditioning/experiments.md)

| Re-scored local VBVR-Bench, 500 clips | In-domain | Out-of-domain | Overall mean rule score |
|---|---:|---:|---:|
| Plain 5B rank-32 LoRA | 0.6631 | 0.5101 | 0.5866 |
| 32B hidden states, Run A | 0.6074 | 0.4625 | 0.5350 |
| Train Wan with 32B plan text, Run B | 0.6760 | 0.5410 | 0.6085 |
| Plain LoRA with first-frame 32B plan text at inference | 0.6638 | 0.5786 | 0.6212 |

The last row measures a planner-assisted 5B system. A separate A14B dual-LoRA scored 0.6261 overall. The most informative control gave each instance an 8B oracle plan written for a **different instance in the same family**. On OOD families this raised the score by 0.0880 over plain LoRA. Matching the oracle plan to the correct clip added a further 0.0343 on OOD, statistically unresolved in the family-clustered comparison, while it added 0.1145 in-domain. Correct plans mattered on one split. Structured but incorrect prose explained much of the effect on the other. The perception-text arm passed an extraction smoke test on 200 clips. Its proposed 100k extraction has no measured model gain in this record. [Conditioning experiments, August 3, 13 and 25](../../think-gen-conditioning/experiments.md)

The training source has one million parameter records across 100 families. The Blender training worktree reconstructs renderer-independent records with entities, per-frame tracks, answers and events. Bulk rendering is under way. One million is the source inventory. A released render count requires reconciliation of superseded designs, refused clips and held families. The separate evaluation release contains **500 matched problem identities** with abstract, Blender and photoreal presentations. Reserve those for evaluation. The training builders and their source records are where new branches can be created. Current G-15 uses one pool-room design with fixed lighting. G-31 has limited lighting variation. A genuinely unseen third design requires authoring or independently sourced equivalent scenes. [Training plan](blender-train-1m-plan.md) · [TaskRecord](../../vbvr-blender-train/src/think_gen/blender_train/record.py) · [Release selection](../../vbvr-blender-train/scripts/blender_train/release_select.py) · [Evaluation release manifest](../outputs/vbvr-domain-transfer-blender-r2/release.json)

The latest coverage table registers natural adapters for 100 families. Of these, 85 pass development controls in both natural domains, and 92 pass when inherited upstream weaknesses are included. This is a different question from whether a generated path is legal. In the local abstract Wan/LTX checkpoint audit, 57 of 127 clips labeled failures by two correlated AI reviewers scored above 0.5. Independent owner review was pending in that record. A plausible endpoint and high partial credit can coexist with an illegal detour. Keep the original rule score for comparability and report strict trajectory validity as a separate endpoint. [November adapter coverage](../outputs/evalkit-natural-allfamilies-20261116/coverage/coverage.md) · [Checkpoint quality audit](analysis/quality-gate-2026-11-27.md)

### Where the literature leaves room

This targeted refresh reused the October literature review. Three agents investigated representation learning, interventions and measurement, and alternatives based on planning or search. They exchanged objections about inference inputs, matched controls and pixel-level verification. Paper Lantern's new targeted and broadened queries returned no matching papers. New attributions below are to primary sources. The earlier Paper Lantern discovery of VR-JEPA is documented above.

| Research direction | Closest evidence | Consequence for this paper |
|---|---|---|
| VLM or predictive latent guidance | VChain uses multimodal-model keyframes for sparse inference-time adaptation. VR-JEPA learns guidance from reference/generated discrepancies. Its VBVR-Pro comparison improves ID 55.4→65.9 and OOD 45.1→46.1. [VChain](https://aclanthology.org/2026.findings-acl.12/) · [VR-JEPA, arXiv:2609.40129, Table 1, originally surfaced by Paper Lantern](https://arxiv.org/html/2609.40129v1) | A more elaborate bridge offers little novelty alone. Measure unseen-task behavior and test a wrong, equally specific guide. |
| State supervision and anticipation | Guo et al. show symbolic state supervision improves sticker-state prediction on prescribed cube moves. WorldWeaver learns world-state registers for multi-agent generation. Video-Mirai trains future-aware features and drops its auxiliary components at inference. PhysOPSD uses executable simulations as privileged context during video post-training. [Guo et al.](https://arxiv.org/abs/2609.36599) · [WorldWeaver](https://arxiv.org/abs/2607.21594) · [Video-Mirai, Nov. 10 revision](https://arxiv.org/abs/2606.03971v2) · [PhysOPSD](https://arxiv.org/abs/2611.12411) | The new experiment must isolate **true pair correspondence** over the same individual state labels. A training-only head or a simulator teacher already has precedents. |
| Decision-level diffusion training | ViDecide trains Wan2.2-5B to generate successive decisions and stop, then corrects failures using successful continuations. On one Sokoban baseline it reports 98.2% final-state success versus 50.8% strict success. [ViDecide, Nov. 19, Table S2](https://arxiv.org/html/2611.26389v1) | Decision segmentation and legal-path evaluation already exist. Compare on compatible tasks where feasible. The distinctive intervention here holds the goal and optimal length fixed while changing the only acceptable intermediate decisions. |
| Graphics interventions, appearance and paired evaluation | CG-World records state and observation/action/mechanism branch lineage. What-If World tests sensitivity to a single changed physical detail. CRONOS varies appearance and viewpoint. WorldState-Bench tests rule-sensitive twin outcomes and an external state executor. [CG-World](https://arxiv.org/abs/2607.26452) · [What-If World](https://arxiv.org/abs/2605.27589) · [CRONOS](https://arxiv.org/abs/2605.23699) · [WorldState-Bench](https://arxiv.org/abs/2610.26811) | Cross the visible, task-changing edit with an appearance change. Require the *process* to switch where the rule requires it and survive an equally salient irrelevant edit. |
| Explicit planning, symbolic solvers and verifiers | Solve Vision with Code evaluates programs that render solutions from public inputs on VBVR-Pro. VIPER evaluates process and outcome. Ni et al. distill cross-sample consensus into single-rollout diffusion reasoning. [Solve Vision with Code, Nov. 25](https://arxiv.org/abs/2611.34813v1) · [VIPER](https://aclanthology.org/2026.acl-long.934/) · [Ni et al., Nov. 24 revision](https://arxiv.org/abs/2609.36826v2) | Include public-image parsing plus a solver, an explicit VLM plan plus Wan, and a budgeted sampling comparison if usable verification exists. Report planner, generator and selector cost. |

The hypothesis worth testing is that **learning which intermediate actions must change across a matched edit** improves new single-rollout solutions beyond ordinary video training, per-instance event supervision, and test-time help. The review did not establish priority for this exact experiment. Transfer beyond navigation would require evidence on a separate reasoning skill.

### Feasibility on actual source geometry

We checked both 10,000-row family shards with breadth-first search on CPU. Each qualifying source below admits at least one edit. Both branches retain their start, goal and shortest-path length. A pair with disjoint sets of optimal routes can share many individual moves. It cannot be solved with one unchanged complete route.

| Training family and edit | Qualifying source records | What the count measures |
|---|---:|---|
| G-15, move one obstacle, allow ties | **3,371 / 10,000** | Old and new sets of shortest routes have empty intersection. There is one distinct raw source prompt in the shard. |
| G-15, require a unique optimum on both boards | **506 / 10,000** | Subset admitting at least one stricter edit. Useful for initial exact action labels. |
| G-15, require a different first move while the edited obstacle is distant | **153 / 10,000** | Across all admissible edits, the sets of optimal first moves are disjoint and both obstacle positions are at least two Manhattan steps from the start. At a distance of at least three, **47** source boards qualify. |
| G-31, retarget one directed edge, keep node positions | **2,395 / 10,000** | A different unique shortest route on each graph with the same number of steps. Original unique route agrees with the supplied path. |

The 2,395 eligible graph layouts represent **2,179** distinct directed topologies after allowing node renaming while preserving start and goal. The 3,371 eligible grid layouts are distinct even under all eight square symmetries. Link originals and edited siblings sharing a geometry or topology into components before assigning folds. Different media IDs can still describe equivalent problems. The two shards each have only ten distinct internal metadata task IDs. [Executable feasibility audit](analysis/thinkgen-icml-2026-11-26/pair_feasibility.py)

**A worked example.** G-31 media clip **00000001** has a three-move solution, **1 → 2 → 4 → 6**. Redirecting edge **2 → 4** to **2 → 3** changes the unique solution to **1 → 2 → 3 → 6**. These are solver IDs for the figure and labels. The generator sees the graph and its arrows. The edited asset must be rebuilt with the newly solved route. The current adapter replaces a cached route only when its *length* differs from its BFS result, so an equal-length edit can otherwise animate the old route. [G-31 builder and solver](../../vbvr-blender-train/src/think_gen/blender_train/adapters/g31.py)

G-15 media clip **00000015** offers a complementary check. Move the obstacle from (1,3) to (3,4) in (column,row) coordinates. The unique five-step route from (4,4) to (0,3) now goes up first instead of left. Both (4,3) and (0,4) stay visually unchanged. Each must be visited on one board and cannot appear on an optimal path on the other. This tests inference about **untouched cells** beyond detecting the relocated obstacle. Screening just the first qualifying edit per G-15 board found **675** boards with an obligatory-to-impossible change at least two Manhattan steps from both obstacle locations. Other admissible edits were not searched for this harder subset. [G-15 builder](../../vbvr-blender-train/src/think_gen/blender_train/adapters/g15.py) · [Grid solver](../../vbvr-blender-train/src/think_gen/blender_train/adapters/grid.py)

**How to reproduce the screen.** Use the per-family Parquet shards under `outputs/vbvr-1m/inputs/vbvr_data_metadata.parquet.by-family/`. For G-15 enumerate new blocker destinations along any one original shortest path, in the builder's left/up/down/right traversal order, excluding start and goal. A disjoint optimum must block a cell of that path. For each destination and each original blocker in lexicographic order, move the blocker, solve again, and retain equal lengths. The graph with the union of both obstacle sets must have no path of that length. For the remote test, count shortest paths from both endpoints. A cell is obligatory if the number of optimal paths through it equals the total, and impossible if none pass through it. For G-31 enumerate legal endpoint replacements, reject loops, duplicate and opposed edges, and independently solve both sides. Use the media path plus canonical input geometry for identity. Metadata task IDs repeat within each shard. These are symbolic results. The edited videos, their visual legibility, and new model gains remain to be established.

### The proposed training comparison

G-31 measures whether the agent follows the right directed edge. The two optimal paths can share their entire prefix up to the changed edge. A local arrow-following strategy is a serious baseline there. Use a spatial pointer to a visible disc because its simulator index is absent from the image. For a stronger test of look-ahead, use G-15 cases where a distant edit changes an early move. Compare a greedy agent that proceeds toward the target and replans only when blocked. [G-31 rendered design](../../vbvr-blender-train/src/think_gen/blender_train/blender/designs/g31.py)

1. **Build a controlled unit of data.** For each source, render the original and edited world in abstract and Blender form. Store both layouts, the single edit, legal transitions, the full set of relevant event labels, visible camera mapping, source ID and design version. Add equally conspicuous obstacle or edge edits that preserve the relevant route. Use the same role-based instruction across appearances, counterbalance edit direction, and verify the distinguishing cue at the actual model resolution. A further withheld design or family–appearance combination must be defined before training. The current paired references cover the original problem only. New edits need both renderings.
2. **Train a readout on information Wan can have at inference.** Start with the same 5B Wan and LoRA configuration in every arm. Keep ordinary flow matching. On a second pass through shared blocks, encode frame one independently, supply the instruction, fix the horizon, and put pure Gaussian noise independent of the target in all future latent slots. A small spatial head on a shared intermediate block forecasts required intermediate visits or ordered events. The solver supplies training targets only. Generate from Wan with the head removed. The extra pass prevents a bidirectional denoiser from reconstructing an event from a partly visible target movie. Set the horizon explicitly because the existing benchmark harness otherwise reads the reference duration. [Generation harness](../scripts/eval/run_vbvr_bench.py) · [Wan architecture](wan2.2-architecture.md)
3. **Teach the difference between worlds.** Start on unique routes. Label intermediate visits in a common board coordinate system, derived from the renderer for supervision only. For each aligned event, penalize the difference between predicted and true *changes* in visit probability across the two worlds. Encourage agreement across the two renders of the same world. Keep the ordinary per-instance event loss so the predictions remain calibrated. For tied routes, supervise required and impossible events and mask optional visits. Include remote events and placebos so “avoid the cell that changed” cannot solve the task. The map can be correct while the generated agent teleports. The primary result must come from decoded video.
4. **Compare the right arms.** (A) Matched ordinary LoRA on the same ungrouped videos. (B) The same head with individual event supervision only. (C) B plus true matched change and appearance losses. C versus B is the decisive comparison. Keep the same examples, update schedule, trainable weights and noise assignment where applicable. Retain per-example labels when permuting pair links within family, length and appearance as a placebo. If pairing helps, drop the change loss and the appearance loss separately. Account for the extra forward in GPU-hours and give A an equal-compute check. A generic future-feature target is a useful additional baseline if the main comparison clears. No external planner is required at test time for A–C.
5. **Run a competing explanation of the original ThinkGen idea.** From public pixels and instructions, have the VLM identify the layout or predict a short event plan. Compare that plan with a pixel parser plus shortest-path solver, then feed the plans to the *same* Wan via its existing text interface. Report public layout parsing, plan legality, and generated execution separately. Supply a correct solver plan, an equally specific sibling plan and neutral text in distinct diagnostic arms. An oracle with access to the task record measures execution headroom. A public parser and solver can also render its own solution as a strong system comparator. The oracle is excluded from deployable comparisons. If correct and sibling plans produce the same behavior, that text interface has little leverage here. The result says little about whether training-time paired loss can help.

### Evaluation and January decision points

**A second paper direction exploits the twins without training another generator.** Ask how much of the domain gap originates in the VLM and how much in Wan. Run the same planner on the abstract and Blender first frames of a problem, express both proposed routes in a shared spatial vocabulary, and cross each plan with both target renderers' inputs to frozen Wan. Compare execution of a correct plan, a sibling's wrong plan and each inferred plan. If an abstract-derived plan consistently repairs Blender output while a Blender-derived plan fails in both domains, test for a perception or planning bottleneck. If both plans are correct and only the Blender video fails, investigate execution or tracking. Exchange of the other view supplies extra information and belongs in the diagnostic table. The single-view system is the deployable comparator. This experiment would give ThinkGen's original VLM hypothesis a specific, falsifiable role.

**Primary endpoint.** For each appearance report the fraction of source pairs for which **both** single-sample videos reach the goal by a legal shortest route. Decode the agent track from RGB. Check adjacency or directed edges, obstacles, move count, arrival, and disappearance, duplication or teleportation. Accept every legal optimum. Report individual-branch success, endpoint-only success, first illegal transition, required intermediate event accuracy and placebo preservation. Also report success on all four world–appearance combinations, keeping consistency between two wrong answers from earning credit. Keep all attempted pairs in the denominator and give measurement coverage plus best/worst bounds for genuinely ambiguous clips. Preserve upstream EvalKit results in a separate column. [G-15 natural measurement and limits](../../VBVR-EvalKit-natural/docs/natural-adapters/G-15.md) · [G-31 natural measurement and limits](../../VBVR-EvalKit-natural/docs/natural-adapters/G-31.md)

**Validation and splits.** Start with two blinded people transcribing visited cells or nodes on fresh generated clips in each style. Mix in alternate-valid, wrong-middle/right-goal, freeze, duplicate and teleport controls. Compare extracted trajectories with the transcriptions, including abstentions by domain and arm, before using automatic scores to guide training. Group a layout with all its edits, rotations, appearances and seeds. Split graphs by start/goal-preserving topology as well as geometry. Check the initial checkpoint's VBVR training inventory, reserve a genuinely unseen family for the transfer claim, and distinguish a held-out renderer combination from an entirely new renderer. If prior checkpoint exposure cannot be ruled out, use base Wan for the controlled comparison or qualify the claim accordingly. Test new layouts, new appearance, new rule, and their intersection separately. G-13 ordered waypoints is one candidate rule if digits and visit order are readable in both renders. These navigation variants support a navigation claim. A broader claim needs a separately specified non-navigation family and enough independent families to estimate transfer. [G-13 rule](../../vbvr-blender-train/src/think_gen/blender_train/adapters/g13.py)

**Uncertainty and compute.** Paired intervals should resample the source layout or topology and retain the sibling worlds, styles and sampling seeds together. Report training-seed variation and intervals per family. Two or three families cannot support field-wide transfer estimates. Choose a smallest worthwhile effect and evaluation size from development data before opening the holdout. For illustration, 320 independent pairs with a 20% discordance rate between two methods give approximately a five-percentage-point 95% half-width for their paired difference. Topology clustering and training-seed variation can widen it. Three arms × 320 layouts × two branches × two styles costs 3,840 generated clips for one sampling seed. At a hypothetical 90 seconds per clip that is 96 GPU-hours for generation alone. Time the actual profile before committing. Match hardware, sampling settings, resolution, horizon, scorer version and pixel budget across arms.

| Proposed milestone | Decision it buys |
|---|---|
| Nov. 27–Dec. 3 | Render 20–40 fresh layouts per pilot family with their edits and placebos. Verify legal traces from RGB, branch legibility and answer-independent prompts. Test plain Wan and correct/sibling/neutral text on the same seeds. If generated trajectories cannot be measured, fix one family or use blinded transcription before training. |
| Dec. 4–14 | Run A/B/C pilots on the usable data. Measure improvement on decoded paths, a readout-only change, and dependence on genuine pair links. Compare explicit planner and solver execution. Benchmark throughput and size the confirmatory run. |
| Dec. 15–Jan. 5 | Train and evaluate the matched arms on source-disjoint layouts with a withheld rendering combination and rule. Add independent training seeds for the key comparison. Reserve a published compatible external task or a non-navigation family for a broader claim if practical. |
| Jan. 6–13 | Freeze the evaluation. Check hard negatives and measurement coverage, compute paired intervals, and write the abstract around the result obtained. |
| Jan. 14 and Jan. 22 | Submit the abstract on January 14 and the full paper on January 22. Allow the intervening week for reproducibility, analysis and writing. |

**What would change the paper.** A replicated C-over-B improvement in legal generated trajectories on the held-out condition supports a method paper. If a public planner plus ordinary Wan is competitive, estimate how much failure comes from reading the board, choosing the action, or executing a correct plan, and report the cost of that division of labor. If the plain generator sometimes solves the pair, compare a fixed four-sample selector against single-sample generation. Oracle pass@4 measures headroom. A deployable selector must choose using public inputs and a validated verifier. If only the training head improves, report forecast decodability. If conventional scores stay high on independently verified illegal routes across multiple models, the defensible contribution is an evaluation study. A small, noisy pilot alone cannot establish equivalence between methods.
