# Execution brief for natural domain EvalKit adaptation

> **Owner correction, 2026-10-26:** follow `merge-pro-eval`'s existing per-task
> evaluators. Preserve actual formulas/criteria/weights and adapt natural perception,
> data access and metadata. See the
> [upstream alignment record](analysis/evalkit-natural-2026-10-26/upstream-alignment.md).
> This takes precedence over earlier instructions to build new semantic predicates
> or complete a broad human-label study before core adaptation. The old natural
> backend is a historical diagnostic; the separate semantic pilots are deferred.
> The actual upstream hybrid adapter currently accepts abstract inputs only, so
> implementing its natural-domain adaptation remains outstanding.

Updated **2026-10-23** to match the researched
[design and detailed todos](evalkit-natural-adaptation-plan.md). This is an
implementation handoff; the design session has not implemented the integration.

Adapt `Zane-ZYQiu/VBVR-EvalKit@2377db486e66873d6baf7898b70a87e7198b3885`
(`merge-pro-eval`) to evaluate predictions for 500 Blender and 500 Omni photoreal
items with their corresponding prompts, retaining abstract twins for compatibility.

Read the local AGENTS.md and CLAUDE.md, shared literature review, design, audited
[code map](analysis/evalkit-natural-2026-10-23/code-map.md),
[inventory](analysis/evalkit-natural-2026-10-23/data-inventory.json),
[research note](analysis/evalkit-natural-2026-10-23/literature.md), and relevant
Natural/Omni evaluation records before implementation.

## Inputs and boundaries

- Dataset: `xvreason/VBVR-domain-transfer@8cc7fba02ab8a61d14b1a831e2d788a3d6231d24`,
  staged under `outputs/vbvr-domain-transfer/`. Join by the index's `bench_id`.
- Prompt releases: abstract r1, Blender r1, photoreal r15; abstract original is a
  separate compatibility arm. No r16 exists. Canonical conditioning text is the
  exact CSV string; terminal newlines in prompt files have separate file hashes.
- Proposed evaluation checkout: `../VBVR-EvalKit-natural`, branch `natural-eval`.
  Inspect existing state before creating it; preserve unrelated working changes.
- Preserve upstream abstract scoring behavior. Add a manifest-driven path and
  versioned natural diagnostic backend; do not describe it as current hybrid parity.
- Preserve all 500 inventory records per domain, review flags and issue labels.
  Eligibility is a separate frozen contract, not the list of files a model produced.
- First frame and generation prompt are model inputs. Reference videos, final frames,
  state/solutions and scoring rubrics are evaluator-side assets.
- No automatic Blender coordinate/state transfer to photoreal; no fabricated Pro
  metadata. A canonical task ID does not prove unchanged task semantics.
- Keep environments separate initially. Pin code, dependencies, ffmpeg and images;
  any consolidation requires per-item parity evidence.
- This repo owns dataset contracts; conditioning-model work belongs to the sibling
  conditioning repo. Training and broad model-adapter campaigns are outside the
  core evaluation integration.

## Execution order and deliverables

1. **WP0 source lock:** isolate the pinned upstream checkout, snapshot exact local
   natural source including relevant dirty files, preserve license notices, add CPU
   CI and capture unchanged abstract fixtures. Do not commit unrelated files.
2. **WP1 data adapter:** implement canonical manifests, exact prompt handling, hashes,
   media checks, derived final-frame cache and optional folder views. Test malformed
   joins, duplicate IDs, missing files and nonexistent prompt revisions.
3. **WP2 backend adapters:** preserve the completed legacy/natural diagnostic bridge,
   then implement natural adapters around the pinned hybrid-selected classes. Keep
   their executed formulas, weights, score thresholds and raw details. Refactor
   intertwined detection only with unchanged abstract fixture parity.
4. **WP3 complete accounting:** evaluate every expected ID; validate prediction
   receipts; add cache fingerprints, statuses, coverage, bounds, anchors and family
   bootstrap. Run a longest-clip RAM preflight before full diagnostic self-scoring.
5. **WP4 upstream contracts:** map each natural task to the upstream class, required
   observations and actual formula; record prompt/reference/mapping conflicts.
   Preserve criteria and propose prompt edits separately from the existing release.
6. **WP5 scorer validation:** adapt perception, beginning with G-131 and O-15; retain
   versioned geometry. Run upstream-style reference/static/next-instance controls
   and targeted failure probes. Inspect concrete ambiguities and record support by
   family/domain. The extended human study and new semantic metrics are deferred.
7. **WP6 prediction integration:** connect existing WAN/API results through manifests
   and receipts. Any necessary generation smoke has a declared duration/aspect
   policy; unsupported generation differs from unsupported scoring.
8. **WP7 release review:** package reproducible workers, document supported families,
   record actual runs in experiments.md, and produce an auditable result report.

WP4 can overlap WP2–WP3. WP5 depends on WP3–WP4. WP6 can follow WP3. Detailed
checkboxes, acceptance criteria and proposed CLI contracts live in the design.

## Result semantics and verification

Every item keeps its raw status, criterion evidence, prompt/data hashes and effective
scorer version. Model task failure is numeric zero; instrument failure or required
unknown evidence is null. Distinguish unsupported generation from unsupported scoring.
Late-discovered reference invalidity invalidates the semantic summary instead of
silently changing eligibility. Treat GT self-match and held-frame results as anchors,
not guaranteed upper and lower limits. Normalization does not establish metric or
cross-domain comparability.

Required checks include exact abstract raw-score/error parity, natural fixture parity,
500-item accounting in both domains, prompt-byte round trips, stale-cache rejection,
missing/refusal/error cases, and geometry/timestamp tests for any changed decoding.
Use relevant existing tests; the design audit ran 106 natural/Omni tests successfully.
Re-run tests after code changes. Unit tests do not establish semantic accuracy.

If cluster execution is used: namespace `svcl-self-improve`, no tolerations,
H100-only opportunistic priority, versioned isolated staging paths, and fail-fast
package installation. Do not alter another session's source or running jobs.
Publishing or large generation campaigns are distinct from local implementation.

For each work package, report changed files, exact checks and result artifacts,
measured failures with their evidence, and remaining dependencies. Mark integration
complete only when all expected records can be evaluated reproducibly. Mark a
semantic benchmark complete only for its explicitly validated eligible scope.

## Hand-off state (2026-10-23)

Before starting, read [`codex-handoff-evalkit-natural-2026-10-23.md`](codex-handoff-evalkit-natural-2026-10-23.md): it records the incomplete prompt review (24 verified candidate edits, 81 unverified proposals), unfinished work, and facts verified after this brief was written.
