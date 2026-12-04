# Scaling Omni natural-video generation to the training set

Audit date: 2026-10-08. This is an implementation proposal grounded in the current
Claude run, not a qualified production pipeline or a generation launch.

**Recommendation: make the family the unit of agent work.** Build a parameterized
scene/action/verification recipe once per family, then execute its instances with
ordinary workers and bounded model calls. Keep expert judgment for recipe design,
calibration and systematic failures. Increasing the number of reviewer agents will
reproduce the present token problem at a larger scale.

The owner wants all source samples attempted, ideally all accepted, with a target
of at least 70,000 accepted and a fallback of at least 300 accepted from **every**
family. The family floor is not a stopping cap. Preserve family, difficulty and
failure denominators even when the aggregate target cannot be reached.

## Verified scope and baseline

The current PVC manifest is
`svcl-self-improve/think-gen-outputs-pvc:/outputs/vbvr-v8/Wan2.2-TI2V-5B/metadata.csv`.
Its SHA-256 is `681ab1c37daf1a0b56364f24c93d26d5d3f7854001fcce33d1156e0a44cb0d7d`.
It contains **99,958 rows in 100 families**: 99 families have 1,000 rows and G-134
has 958. Intersection with the existing scene-card catalog is **50 families**;
the other **50 need new designs**. The manifest was read from a temporary pod with
the PVC mounted read-only; that pod has been removed.

The source parameters are stored in `/outputs/vbvr/data/metadata.parquet`
(274,988,269 bytes, existence verified on the PVC). The prior parameter audit
records complete coverage of the training rows. The parquet contents were not
rejoined in this audit; repeat that join before compiling production recipes.
Reuse [gt_conventions.py](../scripts/probe/gt_conventions.py) and
[track_grid_agent.py](../scripts/probe/track_grid_agent.py). Some grid-family
parameters omit the actual route, so recover it from the abstract answer video.
Do not assume every answer is available directly in the parameters.

The actual Claude implementation is in the sibling worktree
`../vbvr-natural-omni-photoreal`, inspected at commit `1e8d0cc`:

- `src/think_gen/omni_photoreal/campaign.py`: photograph preparation, review queue,
  first/last-conditioned Omni generation and retry loop.
- `planned.py`, `composed.py`, `stepwise.py`: planned/generated endpoints, composed
  repairs, and per-action generated clips.
- `judge.py`: the latest Gemini review/triage replacement.
- `experiments.md`, October 7 entry: historical all-500 result of 409 accepted,
  combining several runs and sources.

The Codex `source-duration-v2` method in this checkout is a **different protocol**.
Do not treat its composition, timing and three-round policies as a description of
Claude r12. Claude also used extra draws, 3–5x step playback and shortened long
clips; those are unresolved fidelity choices, not defaults for the training set.

Measured retained artifacts, including archived step plans:

| Quantity | Claude single-take `eval500-r12` | Repair `steps-r12` |
|---|---:|---:|
| Enrolled source items | 377 | 114 |
| Retained generated videos/segments | 893 | 1,475 |
| Retained endpoint-miss segments | 0 | 345 |
| Review verdicts | 1,720 | 321 |
| Frame/keyframe verdicts | 834 | 148 |
| Video verdicts with matching media | 886 | 173 |
| Items with a recorded confirmed passing video | 266 | 35 |
| Median recorded generation latency | 56.8 s | 36.15 s |
| Mean recorded generation latency | 76.081 s | 55.626 s |

These runs overlap. Adding their accepted counts would double-count items. Repair
work is incomplete and disproportionately difficult; its numbers are not a fair
head-to-head method comparison. Artifact counts are not an invoice: old image
tries were deleted, uncertain requests are missing, and archived files can be
copies. The 255 joined repair videos are assemblies, not another 255 API draws.

Current single-take reviewed pass fractions by attempt are 141/370 (38.1%),
54/229 (23.6%), and 35/175 (20.0%) for attempts 1–3. The later attempts contain
selected failures and revised prompts. They cannot be modeled as independent
draws with a constant success probability. The cohort also includes 50 eval
families absent from training, so these are diagnostics, not training forecasts.

Claude transcript usage, deduplicated by API message ID, from October 7 00:00 UTC
through the last recorded message on October 8 07:34 UTC:

| Counter | Tokens |
|---|---:|
| Uncached input | 35,628 |
| Cache creation input | 82,458,815 |
| Output | 21,264,118 |
| Cache read input | 3,305,032,222 |

There are 16,644 unique model messages in this window. It includes coordination,
review, repairs and other work in the same session; do not divide it by one run's
accepts and label that an exact per-video cost. Cached input, cache writes and
output have different billing treatment. These counters substantiate the token
problem without treating the earlier approximate 100M figure as a bill.

## Changes in order of expected value

1. **Compile family recipes.** Each recipe contains the natural scene, source-to-prop
   mapping, supported parameter ranges, action compiler, first/last-state builder,
   verification predicates and a short list of repair operations. Parameterize
   the existing 50 designs; design the new 50 once each. Store accepted precedents
   with recipe versions. A new count, layout or route instantiates the recipe;
   it must not restart an open-ended agent conversation.
2. **Use source truth directly.** Build a compact instance record from v8's task
   prompt, parameters and tracked abstract trajectory. Separate the construction
   answer/action trace from the released training prompt. Ground-truth knowledge
   is legitimate for constructing training targets but must not leak into the
   first frame or input prompt. Retain exact source identities, counts, order,
   valid alternative solutions and source timing.
3. **Reuse visual components where valid.** For rigid planar tasks, use a family
   background/asset/mask system and deterministic placements to construct paired
   states. Validate shadows, occlusion and object scale. Reuse style and assets,
   not an identical frame when instance geometry changes. New views, fluids,
   deforming objects and camera motion need a qualified family-specific route;
   a 2D paste cannot fabricate their hidden geometry. Existing first-frame image
   generation remains available where reusable assets are insufficient.
4. **Replace conversations with bounded inference.** Prompt compilation, polling,
   frame extraction, queue management and accounting are Python. Ordinary samples
   use no Claude/Codex agent session. If a visual grounding or review model is
   needed, send a compact structured packet in one request and require a compact
   response, e.g. object bindings, predicate results, timestamps and uncertainty.
   Track and cap thinking separately from visible output. Cache fixed family
   instructions when the provider supports it. Do not resend repository contents,
   long narratives or all prior failed clips.
5. **Replace holistic grading with calibrated checks.** Verify the known count,
   target, route/order, causal contact and identity explicitly. Run decode/timing
   checks and full-frame lightweight motion/identity diagnostics locally; ask the
   VLM only questions requiring visual interpretation. Escalate uncertain evidence
   windows, including occlusion and possible missing events. Sparse contact sheets
   cannot certify that no transient defect occurred between sampled frames.
6. **Repair the recipe before repeating an expensive failure.** Each source gets
   its first candidate before routine per-item retries. Classify failures into
   reusable repairs: wrong endpoint, wrong action order, unexpected person, identity
   drift, unsupported dynamics, transport error. Repeated common defects trigger
   one family recipe revision followed by bounded regeneration of affected items.
   A per-step route is worthwhile only after it wins on *generated seconds and
   accepted samples*, including all its segments and failed segments.

Start with explicit routing rules and measured family statistics. A learned router
is optional once there is enough held-out data; fitting a complex router to five
benchmark instances per family would be premature. Avoid blanket changes from
high to low reasoning or 720p to 360p: ablate those settings on qualified recipes
and measure both acceptance and billed output. Shorter clips must still preserve
the task's causal sequence and timing requirements.

## The verifier is the remaining technical bottleneck

Simply substituting Gemini for Claude is already a measured failure. The latest
`judge_either` revision improves on the original strict judge but passes only
26/50 Claude-accepted clips and also passes 6/50 Claude-rejected clips. On that
balanced set its proposed accepts include 6/32 proxy-label disagreements (18.75%).
These are **agreements with historical Claude labels**, not objective error rates.
The implementation correctly still requires confirmation of Gemini positives.
False rejections also cost money when they trigger unnecessary video regeneration.

Build a durable calibration set from existing clips before spending on new video
draws. Keep every attempt from the same source sample in the same partition.
Evaluate familiar families on held-out instances and new families separately.
Adjudicate disagreements on a bounded visual audit sample; do not train and test
against the uncalibrated Gemini judge's own decisions. The prior calibration files
were temporary and are reported as not retained, so the published code tables are
historical evidence, not a reproducible calibration dataset.

Measure false acceptance, false rejection, abstention, event-level misses, review
tokens, and resulting video redraws. Calibrate the **whole decision rule**; its
checks are correlated. Unknown should mean unresolved or escalated, not an automatic
reject that spends another draw. Per-family quality floors cannot be established
from five examples. For perspective, even zero errors among 300 independent audited
accepts gives an approximately 1% one-sided 95% binomial upper bound only for that
sampled population; it does not certify all 100 families or survive arbitrary
distribution shift.

## Execution and coverage

Use a durable queue in the existing namespace, with artifact files on the PVC and
work on local scratch disks. Separate CPU preprocessing, image generation, video
generation, verification and export queues. Provider quotas determine API
throughput; extra Kubernetes pods do not create provider capacity. Query ready
jobs through indexed state rather than rescanning all 100k directories every 15 s.
Use a transactional database suitable for the deployment; do not put a multi-node
SQLite WAL database on the shared CephFS volume.

Every job binds source hash, recipe version, model/configuration, stage, logical
attempt and immutable request hash. Record submission intent and budget reservation
before a POST; retain provider ID, returned usage, status, latency and artifact
hashes afterward. A restarted worker resumes the last unfinished stage. A timeout
after submission is **unknown**, not a confirmed failed generation: recover by
provider ID where available, otherwise quarantine that job while others proceed.
Local deduplication alone cannot guarantee exactly-once remote execution. Claude's
current `call_omni` and `segment` functions can move to another key after an unknown
outcome; do not carry that behavior into the scaled worker.

Budget both dollars and workload: generated seconds, image draws, reasoning tokens,
review tokens, calls per sample, per-family caps and a global reservation ceiling.
Count endpoint-miss redraws and every per-step clip. Store uncertainty explicitly
when response usage is absent. Separate HTTP retries from completed quality draws.
Apply rate limiting across workers sharing a provider quota, not independently
per key. Poll and heartbeat through ordinary processes, with bounded retries and
automatic resume; the LLM is not the supervisor.

Make progress in family-balanced waves. First qualify each family on a small,
parameter-diverse set; cover count/layout/path-length/duration extremes. After
qualification, release first attempts across all families in comparable waves.
Reserve repair capacity for families below 300 accepts; a very cheap easy family
must not consume the resources needed for a difficult family's floor. Continue
toward 70,000 total and beyond where marginal cost permits. Report acceptance
within difficulty strata to expose filtering toward easier training tasks.

Only accept videos under a qualified recipe/verifier version. Systematic failures
go to a family-level revision queue. Isolated exhausted or ambiguous items remain
visible. None are silently removed to inflate coverage.

## Cost and elapsed-time envelope

Google's current public 720p Omni rate is 5,792 video-output tokens/second at
$17.50/M tokens, or **$0.10136/generated second**. This is the standard public rate,
not confirmation of this account's credits or negotiated billing.
([Google pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-omni-flash),
checked October 8, 2026.)

| Scenario for 99,958 sources | Video-output cost alone |
|---|---:|
| One six-second draw for every source | $60,790 |
| 1.3 six-second draws/source (unvalidated target) | $79,028 |
| Current single-take retained seconds/source extrapolated | about $143,323 |

These scenarios exclude image generation, input/thinking tokens, review, missing
transport work and stepwise repairs. The last line is not a training forecast.
The current single-take count and recorded service-time mean extrapolate to about
21 idealized days at ten occupied video slots, before those omitted stages and
provider outages. Wall time should be modeled as the bottleneck stage's total
service demand divided by its effective concurrency, plus queue/availability
losses; overlapping stages need not have their elapsed times added.

Use supported batch endpoints for independent planning/image/review requests when
the latency tradeoff is acceptable. Google documents a 50% batch discount and a
24-hour target turnaround, but support is model-specific. No Omni batch discount
was established in this audit, and batch creation itself is not idempotent.
([Google Batch API](https://ai.google.dev/gemini-api/docs/batch-api).)

If video draws use research credits, first concentrate on eliminating agent loops
and redraws. If public API cost is binding, family reuse alone will not remove the
video-output bill: evaluate deterministic natural rendering for suitable families
or a local model trained from a smaller accepted Omni teacher set. Those are
separate experiments; the project's earlier unsuccessful restyling attempts rule
out assuming a cheap local replacement will preserve quality.

## Research grounding and limits

Paper Lantern's approach survey explored 119 papers and its focused verification
search explored 80. The selected findings below were checked against primary sources.

- Step-level model routing is evidence for spending frontier-model effort only
  where needed: AgentRouter reports about 72% cost reduction while retaining 97.3%
  of its frontier-only quality. This is agent-workflow evidence, not a measured
  saving for these videos. ([arXiv:2609.22951 — Paper Lantern](https://arxiv.org/abs/2609.22951).)
- FIRM-Video constructs atomic checklists, grounds them in temporal visual evidence
  and aggregates verified checks. Its dataset uses 29,348 videos; its benchmark
  has 750 human annotations over 250 videos. This supports testing targeted checks
  instead of repeating the existing holistic prompt; it does not validate our
  detector thresholds or acceptance policy.
  ([arXiv:2608.21839 — Paper Lantern](https://arxiv.org/abs/2608.21839).)
- VIPER reports process-outcome consistency near 20% under its strict metric,
  showing why a correct ending cannot replace trajectory checking.
  ([arXiv:2512.24952 — Paper Lantern](https://arxiv.org/abs/2512.24952).)
- Sherlock reports selective verification and up to 48.7% latency improvement with
  speculative execution. Here speculation should be limited to cheap preparation:
  launching paid video generation before a necessary failed check can increase
  cost. ([arXiv:2511.00330 — Paper Lantern](https://arxiv.org/abs/2511.00330).)

Do not transfer research cost-saving percentages, confidence thresholds, or
automatic acceptance guarantees to this dataset without testing. In particular,
the Paper Lantern recipe's suggestion to use Gemini as ground truth conflicts with
our local calibration evidence and is not adopted.

## Deliverables and next executable milestone

The read-only [audit tool](../scripts/analysis/audit_omni_scaling.py) and five
regression tests are implemented. Its output includes an exact training-family
catalog with reuse/new-design status and disabled, unqualified production entries.
Results are in `outputs/analysis/omni-scaling-20261008/`: `audit.json`,
`family-catalog.{json,csv}`, `pvc-inventory.jsonl`, and `cost-scenarios.json`.

Reproduce the artifact and token audit:

```bash
python3 scripts/analysis/audit_omni_scaling.py \
  --runs-root outputs/omni-photoreal/runs \
  --training-csv outputs/analysis/omni-scaling-20261008/training-v8-metadata.csv \
  --cards configs/pilot_real/cards.json \
  --output outputs/analysis/omni-scaling-20261008
```

Optional `--claude-session PATH --since 2026-10-07T00:00:00Z` adds transcript usage.
It writes no transcript text and deduplicates streaming message records. An audit
without this option has no token census; retain the original report if comparing.

The next milestone is a bounded comparison on **ten families, five existing and
five new, twenty parameter-diverse source instances each**, with fixed source
partitions and retained calibration evidence. First build their reusable recipes
and replay the verifier on existing media; then compare recipe execution against
the frozen baseline on matched instances. Measure frontier tokens per accepted
sample, generated seconds per accepted sample, acceptance by family, verified
error/abstention rates and elapsed time. An engineering target is at least 10x
fewer frontier tokens per accepted sample, but it remains a target. Two hundred
instances can expose gross failures; they do not certify a 1% error rate for all
families. Expand only the qualified recipes and preserve the family coverage floor.

Outstanding implementation: the 100 recipe compilers (including 50 new designs),
the calibrated verifier, durable execution workers, billing instrumentation and
the bounded live comparison. These have not been represented as complete or
production-ready by the audit artifacts.
