# Generated-video verification: problem formulation and proposed acceptance criteria

Date: 2026-09-07 (America/Los_Angeles). Status: literature-grounded proposal; thresholds remain provisional. The subsequent [implementation](video-acceptance-implementation.md) and [72-video pilot results](video-acceptance-results-2026-09-10.md) document the checks actually run and their limitations.

Scope: acceptance of generated natural-domain counterparts to abstract VBVR videos. The current instruction permits approximate intermediate motion and state, while requiring similar task-relevant objects, colors, and final states. This replaces the blanket trajectory/timing equality requirements in the earlier [VIPE survey](vipe-quality-survey.md) and [restyle survey](natural-restyle-techniques-survey.md) **for this proposed acceptance protocol**. Existing evaluators and historical results remain separate.

## 1. Formulate the problem

**We need to decide whether a generated video is a visually usable, task-preserving realization of an abstract reference, allowing variation in how the solution unfolds.**

Given an abstract video, its first frame, task instruction, and available latent state, evaluate a generated counterpart on two independent questions:

1. Does it preserve the same problem and communicate the correct outcome through a sufficiently coherent sequence?
2. Is the video clear, temporally stable, and convincing enough for its intended visual domain?

“Similar final state” should mean **equivalence of the answer-bearing properties**, with tolerances for their visual measurement. It should not mean high similarity between whole images. A natural forklift can replace an abstract agent; it must retain that agent's role and reach the correct destination. Surface texture and lighting can change, while the number of required rewards cannot silently change.

Let an item be

\[
x=(V_a,p,z_0,R,y^*,\phi),
\]

where \(V_a\) is the abstract reference, \(p\) the instruction, \(z_0\) the initial task state, \(R\) the task rules, \(y^*\) the reference answer, and \(\phi\) the declared mapping from abstract entities to natural objects. Recover \(z_0\) and \(y^*\) from generator metadata or a verified solver where possible. When only pixels are available, independently verify the recovered reference; do not assume every metadata field exists.

For a candidate \(V_g\), extract an observed state/event sequence \(\hat Z_g\) and an observed answer \(\hat y_g\). Define an admissible set:

\[
\mathcal A(x)=\{V_g: \hat z_{g,0}\equiv_{\phi}z_0,
\ \hat y_g\equiv_{\epsilon,\phi}y^*,
\ \hat Z_g\models R_{\mathrm{required}},
\ Q_j(V_g)\ge\tau_j\ \forall j\}.
\]

Here \(R_{\mathrm{required}}\) contains the essential events and prohibitions specified **before judging candidates**. Equivalence is exact for discrete answers such as a selected object or destination cell, and tolerance-based for continuous quantities such as a color or angle. The numerical quality thresholds are our proposed operating choices, not literature-established constants.

The central distinction is between **a different valid realization** and **a changed task**. A longer pause can be harmless. A reward disappearing before collection can remove a required step. Reaching the correct goal by crossing a wall can preserve the endpoint while failing the navigation task.

The default claim supported by this protocol is “task and outcome preserved within declared tolerances.” It does not establish exact physical simulation. If a project elects to accept an outcome despite a missing essential event, label that result endpoint correctness and explicitly record the relaxed rule; it cannot support the stronger task-preservation claim.

## 2. What VIPE actually contributes

Here VIPE means *Visual prompt engineering for video models*, not NVIDIA's similarly named pose engine.

VIPE has two distinct evaluation stages. Its optional **input-image filter** ranks edited candidates for quality and faithfulness; the VPCT experiment uses five candidates and author verification. Its **output-video evaluation** includes human scene-consistency checks for spontaneous appearance, disappearance, and morphing, plus task-dependent validators. VPCT extracts container choice; mazes use a rubric; RushHour parses moves and validates them logically. Its lenient RushHour parser accepts deviations after initial moves, so that result does not certify full-clip integrity. Maze autorater agreement improves from κ=0.252 to 0.583 with a grid overlay. These are task-specific protocols, not a universal video-quality threshold. [VIPE, §§2–3, §8, Appendix H](https://arxiv.org/html/2607.25537v1).

The earlier local survey described the image filtering stage but omitted this video evaluation. Our proposed extension is to combine output-quality checks with explicit final-state and task-invariant tests, and to validate every automated judge on our own domains.

## 3. Literature sweep and implications

This is a targeted sweep of primary papers and official implementations, covering perceptual quality, video editing, compositional correctness, physical/event validity, and metric limitations. Publication years below refer to the cited paper or release; newer preprints provide supporting evidence rather than an established standard. The rightmost column contains our proposed adaptation.

| Work | Relevant evidence | Implication for our criteria |
|---|---|---|
| **VBench** (CVPR 2024) | Separates identity/background consistency, flicker, motion smoothness, imaging quality, aesthetics, and semantic dimensions. Explicitly identifies the advantage static videos can obtain on consistency scores. [Paper, §3 and supplement G](https://arxiv.org/html/2311.17982v1) | Score quality by dimension. Check that required action actually occurs; camera motion alone must not satisfy that check. Avoid treating dynamic degree as a quantity to maximize. |
| **VBench++** (2024 preprint) | Adds I2V subject/background consistency against the input image. [Paper, §III-A3](https://arxiv.org/html/2411.13503v1) | Check the candidate against its natural conditioning image, as well as internally across time. Whole-image feature similarity across abstract and natural domains is only diagnostic. |
| **DOVER / DOVER++** (ICCV 2023) | Studies technical and aesthetic quality as distinct perspectives, with models and human annotations. [Paper](https://openaccess.thecvf.com/content/ICCV2023/papers/Wu_Exploring_Video_Quality_Assessment_on_User_Generated_Contents_from_Aesthetic_ICCV_2023_paper.pdf), [official code](https://github.com/VQAssessment/DOVER) | Use a technical-quality model as a screening signal. Calibrate on our generated scenes; a user-generated-video quality predictor does not verify an answer or establish photorealism. |
| **IVEBench** (ICLR 2026) | Separates video quality, instruction compliance, and video fidelity; combines conventional and multimodal-model metrics. [Official evaluation description](https://github.com/RyanChenYN/IVEBench) | Distinguish whether the restyling succeeded from whether task content survived. Evaluate preservation only over attributes that the edit was required to preserve. |
| **T2V-CompBench** (CVPR 2025) | Evaluates attribute binding, counts, relations, motion, and interactions. Its dynamic-attribute evaluation explicitly considers initial and final states and the intervening transition. [Paper, §4](https://openaccess.thecvf.com/content/CVPR2025/papers/Sun_T2V-CompBench_A_Comprehensive_Benchmark_for_Compositional_Text-to-video_Generation_CVPR_2025_paper.pdf) | Check object–color and object–action bindings separately. Seeing the right color somewhere is insufficient; it must belong to the correct object. |
| **WorldModelBench** (2025) | Distinguishes partial instruction following from successful task completion, and evaluates physics and commonsense separately. [Paper, §3.1](https://arxiv.org/html/2502.20694v1) | A plausible attempt is insufficient for an accepted reference. Keep completion separate from appearance and generic plausibility. |
| **VBench-2.0** (2025) | Extends evaluation to intrinsic faithfulness, including physical state changes and geometric consistency. Uses concrete descriptions of observable expected behavior. [Paper, §3.1.4 and supplement G](https://arxiv.org/html/2503.21755v1) | Ask concrete questions such as whether a ray changes direction at the interface. Do not rely on a generic “is the physics correct?” judgment. |
| **PhyGenBench / PhyGenEval** (2024 preprint; ICML 2025) | Separates key-phenomenon detection, event-order verification, and overall naturalness. [Paper, §4](https://arxiv.org/html/2410.05363v1) | Inspect evidence before, during, and after task-critical events. Permit varied timing when order and task meaning remain intact. |
| **VideoPhy-2** (2025) | Reports joint success when both semantic adherence and physical commonsense score at least 4/5; its rule judge can report that a rule is not observable. [Official protocol](https://github.com/Hritikbansal/videophy/blob/main/VIDEOPHY2/README.md) | Use conjunctive acceptance rather than letting strong aesthetics compensate for incorrect content. Include an unknown/review outcome. The 4/5 rule below is an adaptation, not a transferred calibration. |
| **Physics-IQ** (2025 preprint; WACV 2026) | Uses separate spatial, spatiotemporal, weighted spatial, and pixel metrics; repeated experiments estimate physical variation. [Paper](https://openaccess.thecvf.com/content/WACV2026/papers/Motamed_Do_Generative_Video_Models_Understand_Physical_Principles_WACV_2026_paper.pdf) | Separate where an outcome occurs from its timing. Use multiple valid realizations to establish nuisance tolerance; pixel/time correspondence is appropriate only where required. |
| **Physics-IQ Verified** (2026 preprint) | Audits prompts, reference-video artifacts, and aggregation; introduces sample-level scoring and removes irrelevant motion activations. [Paper, §3](https://arxiv.org/html/2606.18943v1) | Validate references and mask irrelevant motion. Score individual clips before aggregating; moving scenery must not dominate the signal. |
| **PhyGround** (2026 preprint) | Operationalizes physical laws through observable subquestions and evaluates with a controlled human annotation study. [Paper abstract](https://arxiv.org/abs/2605.10806) | Store specific failure predicates and evidence timestamps. Treat a specialized judge's transfer to VBVR-Natural as something to measure. |
| **VBVR** (2026) | Uses task-specific rules for outcomes including positions, colors, identities, and paths; some tasks also score efficiency and temporal behavior. [Paper, §4.1](https://arxiv.org/html/2602.20159v1), [EvalKit](https://github.com/Video-Reason/VBVR-EvalKit) | Build family-specific answer representations. Record which original requirements a relaxed protocol retains; keep its results distinct from the original benchmark score. |
| **On the Content Bias in FVD** (CVPR 2024); **Beyond FVD / JEDi** (ICLR 2025) | Document temporal insensitivity and distributional-estimation limitations; JEDi offers a different distributional metric. [FVD analysis](https://arxiv.org/abs/2404.12391), [JEDi](https://arxiv.org/abs/2410.05203) | Neither is a per-clip acceptance test. Optional dataset-level reporting cannot establish whether a particular final state is correct. |

The reviewed works support the dimensions and the evaluation design. They do **not** establish a universal VBench, embedding-similarity, color-distance, or motion-error cutoff that can be imported into our domains without validation.

## 4. Proposed acceptance rubric

Use mandatory semantic checks plus quality floors. Keep their individual outcomes visible.

| Check | Requirement to pass | Examples of failure | Measurement |
|---|---|---|---|
| **A. Same initial problem** | Initial entities, required attributes, start/goal, obstacles, and task-defining relations match under the declared mapping. | Moved reward; opened maze wall; changed launch direction; new answer hint in the first frame. | Compare structured initial state with the abstract source/metadata and the natural conditioning frame. |
| **B. Object identity and count** | Required entities stay identifiable; creation, removal, or merging occurs only when the task permits it. | Agent becomes another object; a second ball appears; reward vanishes without collection. | Object tracks, masks, role associations, and event-conditioned counts. Occlusion is distinguished from deletion. |
| **C. Attribute and color preservation** | Each task-relevant color/shape/size remains bound to the correct entity, except for instructed state changes. | Two differently colored rewards become indistinguishable; the correct mixed color appears on the background instead of the result. | Per-object measurements against reference attributes and competing valid identities. |
| **D. Correct final state** | Every required final predicate is satisfied: target identity, count, destination, relation, color, orientation, or selected answer. | Correct color but wrong object; correct goal but rewards remain; endpoint lies in an adjacent cell. | Deterministic answer comparison after visual state extraction; continuous errors use declared tolerances. |
| **E. Essential transition** | The relevant action/transition occurs and required event order or path constraints hold. | Frozen first frame; jump cut to the answer; agent crosses a wall; wrong collection sequence when order matters. | Event evidence and task-rule validation. Exact source trajectories are not the default. |
| **F. Observable ending** | The intended ending can be read reliably, without a contradictory later state in the scored interval. | Correct state appears briefly, then reverses; target is hidden at the endpoint; video stops before completion. | Explicit endpoint policy, terminal-frame inspection, and visibility/coverage checks. |
| **G. Usable visual quality** | Each applicable quality dimension meets the minimum below. | Severe blur, flicker, malformed task objects, incoherent motion, or inadequate natural-domain appearance. | Human rubric initially; calibrated automated signals subsequently. |

A missing observation is **REVIEW**, not automatic correctness or automatic semantic failure. A clearly visible wrong state is **FAIL**. An undecodable or truncated file is a technical failure.

### Quality dimensions and a provisional 1–5 scale

Score four dimensions independently:

- **Technical clarity:** answer-bearing regions are readable at the intended playback resolution; no disruptive blur, noise, compression, or exposure failure.
- **Appearance/domain quality:** the scene convincingly depicts the intended natural setting, with coherent materials, lighting, and contact. If a particular style is deliberately allowed, judge that declared style. A label such as “warehouse” alone is insufficient evidence of visual quality.
- **Temporal/scene consistency:** no distracting flicker, texture crawling, unintended cuts, or scene deformation; identity failures also trigger the mandatory semantic checks.
- **Motion/transition plausibility:** motion and changes look coherent enough to interpret. Mild imperfections are allowed. Required collisions or abrupt state changes must not be penalized merely for being nonsmooth.

| Rating | Shared interpretation |
|---|---|
| 5 | Clean and convincing; no material defect detected. |
| 4 | Minor defects, but the scene, action, and answer remain convincing and unambiguous. |
| 3 | Noticeable defect or ambiguity; needs review before inclusion. |
| 2 | Major defect makes the clip unsuitable. |
| 1 | Broken or largely unusable. |

**Proposed initial rule:** PASS only when A–F pass and every applicable quality dimension is at least 4. A clear mandatory violation or quality score ≤2 yields FAIL. Otherwise return REVIEW. An unavailable quality judgment also yields REVIEW. This 4/5 cutoff is a proposed human operating rule and must be tested against actual acceptance decisions.

Do not average these checks into a compensatory score. Within the accepted set, quality scores can rank alternatives; the acceptance decision itself remains conjunctive.

## 5. What may vary, and what must remain equivalent

| Property | Default policy | Important exception |
|---|---|---|
| Texture, shadows, lighting, harmless background detail | May differ. | Must not hide a referent, alter a task color, or add answer information. |
| Speed, pauses, transition onset | May differ when timing is irrelevant. | “Position after t seconds,” a deadline, or synchronized events retain their timing semantics. |
| Intermediate route | May differ among valid routes. | Required waypoint order, forbidden cells, or shortest-path requirements remain binding. |
| Intermediate visual state | May differ if the same essential transition is depicted. | Required phases or event order cannot be removed. |
| Small geometric deviations | Allowed within calibrated task-space tolerance. | A small pixel change can cross a cell or decision boundary and change the answer. |
| Final discrete answer | Exact semantic agreement. | Exchangeable objects may be matched only if the task does not distinguish them. |
| Final continuous answer | Agreement within declared measurement/acceptance tolerance. | Tolerance must not merge distinct answer alternatives. |
| Camera motion | Small, recoverable variation may be acceptable. | Reject a task-changing viewpoint/crop; do not use nonrigid alignment to conceal geometry errors. |

The five existing pilot families suggest the following initial specifications. These are grounded in the local [family instructions](vipe-instructions/G-12.md) and companion files, **not a completed audit of all original scoring rules**. Resolve each item against its actual prompt, generator state, and pinned evaluator before freezing the contract; local prose is inconsistent about some endpoint versus path requirements.

| Family | Preserve | Allow | Specific rejection |
|---|---|---|---|
| **G-12: reward collection** | Agent, reward identities/colors, start/goal, required collection events, final reward state; required order if specified. | Pauses and valid travel variations consistent with the task. | Goal reached with an uncollected reward, or reward deleted remotely. |
| **O-39: maze** | Maze connectivity, start/goal, valid traversal, final agent cell; required path markings if part of the answer. | Different valid routes only when the task permits them. | Correct endpoint reached through a wall or after the maze changes. |
| **O-15: bouncing ball** | Ball identity/color, initial setup, required boundary interactions, and requested endpoint. The current source fixture explicitly requires six bounces and then a stop. | Small motion/speed deviations; timing may differ for the current bounce-count fixture. A time-defined fixture would retain its stated horizon. | Teleportation, disappearance/replacement, wrong bounce count, or stopping at the wrong endpoint. |
| **O-17: color subtraction** | Input colors, the stipulated combination rule, final result color and region/object state. | Transition speed and appearance of the mixing process. | Wrong result color, ambiguous mixture, or result bound to the wrong object. |
| **O-18: refraction** | Incident configuration/interface and final refracted direction/angle. | Beam reveal timing, modest intensity/width variation. | Beam bends on the wrong side, misses the interface, or ends at the wrong angle. |

For O-17, take the answer from the verified abstract rule. A visually familiar “paint mixing” story does not authorize replacing the dataset's color arithmetic with a different physical convention.

## 6. Operational measurements and starting tolerances

All numeric values here are **pilot settings**, proposed for calibration. They are not measured performance and not universal perceptual thresholds.

**Object correspondence.** Bind each natural object to its source role from the initial scene and declared mapping, then maintain that identity through time. Do not choose whichever final object happens to match the answer. Use object masks/points, redetection, and track-confidence checks; SAM-style segmentation and CoTracker-style point tracking are instruments, not correctness certificates. [SAM 2](https://github.com/facebookresearch/sam2), [CoTracker](https://github.com/facebookresearch/co-tracker).

**Discrete states.** Destination cell, selected item, required final count, and categorical relations use exact match after mapping into task coordinates. Review a detection whose uncertainty crosses a relevant cell/relation boundary. A high whole-frame IoU cannot override one wrong discrete predicate.

**Continuous position.** Measure in scene coordinates after any justified camera registration. For a grid-like pilot, try endpoint distance ≤0.2 cell widths **and** the correct cell. For non-grid scenes, define the scale from the task's physical dimensions or answer precision; do not reuse a pixel threshold across resolutions. Require the uncertainty interval/region to lie inside the accepted range for automatic acceptance.

**Color.** Measure a robust color estimate within the answer object's interior mask, excluding boundaries, severe shadows, and highlights by a fixed policy. Use a consistent decoded color-space pipeline and record any independently established illumination calibration. CIEDE2000 provides a color-difference calculation, with published implementation tests; it does not supply a universal acceptance threshold for generated videos. [Sharma, Wu & Dalal, 2005](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/).

For the O-17 pilot, try median ΔE00 ≤5 against the verified target and a margin of at least 3 ΔE00 units over the closest competing answer swatch, when a discrete palette exists. Review overlapping uncertainty or indistinguishable alternatives; validate on positives with allowed lighting and negatives with wrong colors. For continuous-color answers, use the target tolerance without inventing a candidate palette. Preserve categorical color identity in non-color-arithmetic tasks, and calibrate any additional numeric tolerance separately. Hue alone is insufficient for gray/white objects. Never white-balance a candidate against its desired answer, since that could correct away the error being tested.

**Angle.** For O-18, try an absolute angular error ≤3° in the correct coordinate frame, together with correct interface/side relationships. Validate this against the task's angle precision and uncertainty of ray extraction. If different valid answers are closer than the proposed tolerance, tighten it or require review.

**Ending.** Specify an `endpoint_policy` per family:

- `terminal_state`: the answer should settle. Inspect the last 0.5 seconds as an initial policy; require the actual last decoded frame and at least three distinct, readable frames to support the answer, with no confidently observed contradiction in that interval. Reassess this window for short clips and references that do not hold their final state.
- `fixed_horizon`: evaluate the stated time, with neighboring frames used to assess measurement stability; do not require a moving object to stop or remain in one location.
- `event_outcome`: evaluate a predefined event such as first contact, if that is the task's answer definition. Still inspect the full exported clip for integrity defects, and state explicitly that success is event-based rather than final-frame-based.

Do not scan for the best-looking correct frame, trim after a successful event, or ignore a contradictory ending unless that endpoint convention was defined beforehand. If the intended ending is unobservable, the result needs review or regeneration.

**Motion.** Compare required events, their order, and path legality. Keep per-frame trajectory RMSE, dense optical-flow similarity, and dynamic time warping as diagnostics unless the family requires those constraints. Camera motion and irrelevant background movement cannot count as task progress. Avoid smoothing across contacts or discrete state changes.

**Quality automation.** Use selected VBench dimensions and a technical-quality predictor such as DOVER/MUSIQ as candidate signals, then fit thresholds to our human labels. Restrict background residual checks to regions expected to remain unchanged and compensate only for valid camera motion. An outside-mask SSIM requirement assumes a fixed plate; it is not a general restyling criterion. Neither CLIP/DINO/DreamSim similarity nor a global aesthetic score should gate final-answer correctness by itself.

## 7. Verification workflow

1. **Write the family contract.** Record source IDs; task instruction; abstract-to-natural role mapping; initial and final predicates; required events/order; permitted variations; forbidden shortcuts; endpoint policy; tolerances; and reference provenance. Use the same frozen contract for every candidate from that item/family.
2. **Validate the reference.** Cross-check metadata, abstract frames, and the task rule. When they disagree, mark the reference unresolved and review it before judging the candidate. The source clip supplies evidence, not an infallible visual target.
3. **Check the file and initial scene.** Decode the complete clip, record dimensions/FPS/duration, detect premature truncation, and compare initial task state. Do not mandate equal frame count when timing is explicitly a nuisance.
4. **Extract observations.** Use dense tracking where necessary, explicit endpoint frames, and before/during/after windows around critical events. A sparse contact sheet supports appearance review but cannot prove that a fast collision or wall crossing did not occur. Inspect at native FPS when the answer depends on such events.
5. **Compare in task space.** Produce per-predicate PASS/FAIL/UNKNOWN with observed values, errors, confidence, and evidence timestamps. Prefer deterministic comparisons for colors, counts, cells, angles, and logical state once observations are extracted.
6. **Rate appearance and coherence.** Present the full clip plus crops/keyframes to the human reviewer or validated judge. Require observable reasons for each quality rating. Use an observation-first judge pass that does not reveal the desired final answer, followed by deterministic comparison; this reduces the opportunity to describe the expected result instead of the visible result.
7. **Apply the decision rule.** Mandatory failure or severe quality defect → FAIL; unresolved evidence or borderline quality → REVIEW; all requirements satisfied → PASS. Human review may resolve evidence or apply the frozen rubric, but should not silently change a rule for one candidate.
8. **Record every attempt.** Log all gate outcomes and rejected candidates, then select the highest-quality passing candidate under a fixed generation budget. No candidate passing is a valid result of the pipeline.

The minimum useful record contains `item_id`, `candidate_id`, `source_hashes`, `contract_version`, `model_and_seed`, `endpoint_policy`, `observed_final_state`, `predicate_results`, `quality_ratings`, `evidence_timestamps`, `measurement_coverage`, `verdict`, and `review_reason`. Keep model versions, judge prompts, sampling policy, and thresholds versioned with the report.

## 8. Calibrate before automatic filtering

Start with roughly **100–150 candidate clips across the five pilot families**, spanning visual themes, generation routes, seeds, and obvious/borderline failures. This is an initial calibration budget, not sufficient evidence of a low production error rate. Two independent reviewers label A–G, with a third resolving disagreement. Hide method identity and randomize presentation order.

Construct both natural failures and controlled counterexamples:

| Should preserve acceptance | Should trigger rejection or review |
|---|---|
| Correct answer with a different valid speed or pause | Frozen first frame; still image of the final answer for a task requiring a transition |
| Alternative legal route where permitted | One-cell endpoint shift; wall crossing; removed obstacle |
| Allowed lighting/texture changes, including gray/pale objects | Wrong output color; swapped object–color binding; same-color distractor replacing the target |
| Correct collection/merging event with different timing | Premature reward deletion; object duplication; required event reversal |
| Recoverable small camera movement | Changed scene geometry disguised as camera motion; crop hides the answer |
| Small allowed rendering defects | Correct-frame insertion followed by a wrong ending; identity switch; severe flicker or blur |

Test corruption strength near the proposed decision boundaries. A deliberately shifted endpoint is useful only if the detection and registration system can still observe it. Known-correct abstract/rendered controls should establish **semantic** instrument validity; they need not pass the natural-appearance requirement.

Split by **underlying source item**, keeping its seeds, restyles, and corruptions together. Set thresholds on development items and measure performance on held-out items. A claim of transfer to unseen themes additionally needs held-out themes. Freeze the policy before the final generation comparison.

Report per-family/per-theme confusion matrices, accepted-set precision, valid-clip recall, invalid-clip false-acceptance rate, review/coverage rate, and confidence intervals. Report raw reviewer agreement plus Cohen's κ (and weighted agreement for ordinal quality), but choose deployment criteria based on error costs and accepted-set precision rather than κ alone. A judge's stated confidence is not automatically a calibrated probability.

**Suggested deployment target:** at least 95% accepted-set precision with a reported lower confidence bound, while showing recall and review workload. To substantiate a stronger claim such as <1% contamination, a small pilot is insufficient: under independent Bernoulli sampling, zero invalid clips in 300 randomly audited accepted clips gives a one-sided 95% upper bound of approximately 0.994%, calculated as \(1-0.05^{1/300}\). Related seeds/items violate independence, so use independent source items or account for clustering. Controlled negatives measure sensitivity, not the real contamination prevalence.

Do not accept “reject everything” as a successful validator. The calibration must demonstrate both rejection of incorrect examples and acceptance of the allowed variations that motivated this revised problem.

## 9. Integration and reporting

Several existing components are reusable. In the sibling natural-domain worktree, `gate_answer_colour.py` already separates color visibility from distractors, and `gate_scene_reality.py` distinguishes a real-world setting from a diagram. The former still needs per-object final-state coverage and family-specific color calibration; the latter's `place_rate` includes CGI and is not a photorealism certificate. Existing trajectory/structure gates remain useful diagnostic instruments, but their fixed-time and fixed-pixel thresholds should not silently define this new acceptance policy.

Keep the [existing VBVR metric](eval-metrics.md) separate. A relaxed task/outcome acceptance rate is not the same quantity as EvalKit `mean_score`, and an aggregate reference-score ceiling is not a per-clip correctness cutoff. Detector transfer should be tested against independently verified natural references and wrong-answer controls, rather than requiring every clip to exceed a historical dataset-average ceiling.

For construction, report:

- Candidate acceptance rate, separated by semantic, quality, and unresolved causes.
- Item coverage at a fixed budget K: fraction of requested source items with at least one accepted counterpart.
- Attempts per accepted item and quality of the selected clips.
- Failure reasons by family, theme, and generation route, plus the identities of uncovered items.

For downstream model evaluation, evaluate the fixed item set and report all outputs, including failures. Selecting generated **reference assets** for correctness is dataset construction; filtering a model's test outputs to only correct clips would inflate its measured performance. If reporting best-of-K model performance, label the budget and selection rule explicitly.

The first implementation should cover **initial-state equivalence, object/color binding, final-state comparison, essential events, and a human quality rubric** on the five pilot families. Add automatic quality filtering only after its decisions have been calibrated. The resulting acceptance test should reward a clear, coherent video with the right task outcome while tolerating the intermediate differences declared irrelevant to that task.

## Implementation status — 2026-09-10

The pilot implementation and reproducible commands are in
[video-acceptance-implementation.md](video-acceptance-implementation.md). It uses independent
image inventories, a video quality rubric, reference comparison, and applicable numeric
endpoint checks. Source inspection confirms six bounces for the current O-15 fixture and
shortest-path semantics for G-12. G-12/O-39 lack a calibrated cell tracker and logical route
certificate, so those requirements cannot receive an automatic PASS from a VLM assertion
alone. The pilot thresholds remain proposals; this run does not replace human calibration.
