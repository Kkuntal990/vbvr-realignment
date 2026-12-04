# VBVR photographic evaluation — source-duration method v2

This method implements the requested corrections from October 7, 2026. The complete collection is **500 canonical items (100 families ×5 samples), one accepted natural video per item**. Generate only untouched items; keep everything already produced or allocated by either session in the cross-session inventory. Keep detailed photographic environments and simple task props.

The old 20-item pilot is **historical v1 evidence**:9 accepted,4 terminal video rejections,1 terminal frame rejection,1 parked item and5 recovery-held items. Its old 18/20 criterion and failure remain in the archived report. **That criterion no longer controls v2 production.** Do not relabel those artifacts as v2, reopen exhausted budgets, or replace difficult new-cohort members to improve the rate.

## Method

1. Read the exact abstract task and full abstract answer video. Blender supplies theme/layout suggestions; the abstract source decides the task, identities, counts and action sequence. Measure source duration from actual frame count/FPS and verify its hash.
2. Plan a real photographic scene with everyday task objects and at least four specific peripheral background details. Avoid whole adults, faces, complicated counting hardware and decorative task-like duplicates. For manipulation, pin one right hand and bare forearm, short clean nails, no jewellery or sleeve. Autonomous physics keeps its real cause; do not have a hand drag falling objects.
3. Generate the initial photograph, then have an independent agent approve its source correspondence, lighting, layout, background and planned task. At most three initial-photo candidates; each correction follows review.
4. **Compose the final control photograph from that same first photograph. Never generate an image-model edit of a keyframe.** Use reviewed cutouts, rigid transforms and a clean background plate. The plate may use image inpainting to remove mutable objects; it supplies only the newly exposed background under masks. It is not an endpoint photograph. Preserve all unchanged pixels and identities. Every intermediate repair anchor is also rebuilt independently from the first photo. For a drawing task, a separately reviewed `ink_stroke` operation may deposit deterministic pigment on the existing photographed surface. Specify native path points, nib width, pigment/opacity, surface evidence and foreground silhouette occluders. This preserves surface texture and cannot invent objects or hidden views. The default planner still uses rigid operations; an independent reviewer must approve any authored ink amendment and its composed endpoint before Omni.
5. Have an independent agent approve the first/final photographs and the complete single-take prompt, bound to exact hashes. If a required new viewpoint, hidden surface, incoming object or state change cannot be composed faithfully, record `unsupported_composition`. Do not invent an image-edit exception or change the task.
6. **Round 1 is one continuous take**, using exactly two photos and the planned prompt. Request source-compatible duration, rounded up to provider integer seconds, minimum3s and maximum10s. Sources longer than10s are explicitly unsupported by this route; a14s countdown is not squeezed into3s.
7. Assemble and independently review the entire candidate **and every raw clip**. Score overall, task, physics, identity, photographic appearance and background out of5. Acceptance requires every score≥4, no major issue, complete causal motion, the correct ending and verified source timing. A correct ending does not excuse a bad transition.
8. After a failed review, use either a revised single take or the discrete repair route below. A previous turn is allowed when the reviewed endpoint/plan bindings still match; otherwise submit fresh with the newly approved photos. Stop after three total reviewed generation rounds, including round 1.

## Discrete repair and timing

Per-step generation is a **repair**, only for discrete manipulations or supported rigid transformations. It is forbidden as the baseline and for coupled dynamics, fluids, falls, clocks and camera motion. A rigid falling domino is continuous physics, not a discrete manipulation.

The repair limit is `max(1, floor(source_seconds / 1.2))` steps. O-39’s8.6s source permits 7 steps, not 15; O-29’s3.2s permits 2, not 10. Do not omit actions to fit the cap. Record over-cap repairs as ineligible and retain them in coverage.

Every repair clip is exactly3s. Write concrete contact, movement, release and withdrawal beats:

> The same bare right hand enters from the lower edge, grasps the single wooden block at its sides, and moves it directly into the empty marked position. Complete placement at about1.0s, release, and withdraw completely by1.4s. From1.4–3.0s the block and all surrounding objects remain still. No other block moves. Keep the fixed camera, object dimensions, materials and background unchanged.

Replace the object, contact point, path and destination with the exact sample’s mapping. This template is not permission to simplify away a source action.

The assembler proposes trims from pixel changes, keeps boundary margins, and retains raw clips and frame-index provenance. **Pixel detection does not prove that a boundary is hand-free.** The independent reviewer must inspect actual withdrawal and every join. Cut only at hand-free boundaries. No crossfades through moving hands, optical-flow repair, frame averaging or hidden jump cuts.

For discrete motion, the trimmed spans are fitted to source duration, with at most2×playback; larger required compression produces an explicitly ineligible diagnostic for review and a brisker revision. Both retained endpoint frames survive resampling. Allocate output frames before concatenation, then add final still padding where needed. The export preserves exact source duration at an output FPS of at least 24 (an integer multiple of source FPS), avoiding a10 FPS export from a10 FPS abstract source.

For continuous physics/state/camera tasks, preserve the opening timeline and use no speedup. Only a trailing still surplus from the rounded provider duration may be removed. If motion extends past the source time, preserve a diagnostic and revise the single take; never cut its final action to meet the length. No diagnostic can be accepted.

The full-video verdict must explicitly contain:

```json
{
  "raw_clips_reviewed": true,
  "hand_free_joins_pass": true,
  "trim_preserves_action": true,
  "timing_pass": true
}
```

These are additional to the existing reviewer, evidence, video hash, acceptance flag, all six scores and issues. Even a rejected candidate needs `raw_clips_reviewed:true` before it can trigger another round. False checks are valid reasons to reject, not reasons to skip the review.

## Requests and three-round accounting

A fresh Omni I2V request contains **exactly two endpoint images**. Additional images remain in review evidence, never the I2V body. Preflight rejects a third image locally before a reservation or POST. A previous-turn correction uses the stored interaction and original project key.

- A returned candidate consumes its logical step/round whether it passes or fails review. Several segments may share a round; there is no fourth round.
- Confirmed 503 retries keep the same immutable request and slot, using 60 s then 180 s intervals. 429 respects shared cooldown. Transport POSTs and generated candidates are reported separately.
- A confirmed HTTP400 with no result, response or surviving segment does **not** consume a generated quality draw. Correct it in the same logical slot after independent approval of the exact amended request. Archive the old request/receipt; do not erase it or reset the entire round.
- The amendment approval records `approve`, `reviewer`, `evidence`, `rejected_receipt_sha256`, `rejected_request_sha256`, `corrected_request_sha256` (the SHA256 of JSON-sorted sanitized request), and `steps_sha256`. Store it at `review/request-amendments/step-NN-aR.json`. The normal video worker applies it. The same slot lock covers archival, reservation and dispatch. A durable amendment intent survives a crash or DNS failure.
- `submitting`, unknown timeouts, returned-but-undecodable outputs and contradictory response evidence remain held. Never assume they produced nothing. Generated evidence remains consumed even if a later receipt is damaged.
- O-29’s three rejected round 3 requests can be corrected without another draw, but its other round 3 requests returned videos, including a fatal physical failure. **Its mixed third round is still spent; its terminal rejection remains.**

The canonical ledger stays at `outputs/omni-photoreal/budgets/eval500-method-v1/`. Its historical directory name is intentional: changing methods or directories must not create a fresh budget. Cross-session claims remain keyed by item and canonical source hash.

Anchor grounding declares its coordinate space. The default is `normalized_yx_1000`: bounding boxes are `[ymin,xmin,ymax,xmax]` on 0–1000 axes, and `dx`/`dy` use the corresponding horizontal/vertical axes. `native_anchor_spec` converts once into 1280×720 `[xmin,ymin,xmax,ymax]` boxes and native displacements, recording provenance. Alternatively, a planner may explicitly declare `native_xy_pixels` throughout. Never guess units from a legacy array; obtain an exact reviewed conversion. In O-22, normalized `[392,611,554,694]` correctly locates the yellow block at native `[782,282,888,399]`; interpreting the original array as native X/Y crops blank desk. Prompt/schema upgrades reuse existing JSON requests through `frozen_json_request`, restoring their original text/schema and verifying media hashes instead of changing an immutable pending body.

If source review corrects a plan **before any first photo is returned**, preserve the original plan and rejected request, stage the correction under the item's `design/plan-corrections/`, and obtain independent exact-plan approval before installation. For an existing confirmed no-output HTTP400/500/502/503/504 first-photo request, use `review/first-request-version.json` with `attempt`, a distinct `slot` such as `first-01-source-v1`, `prior_slot`, `approve`, `reviewer`, `evidence`, `prior_receipt_sha256`, `prior_request_sha256`, `plan_sha256` and `corrected_request_sha256`. The normal `work` command applies this via `first_request_slot`; it checks the old receipt has no returned/uncertain output and waits out the failure interval. This remains the same returned-photo attempt, not a fourth image candidate. A successful or uncertain request cannot be replaced through this route. Do not change an immutable pending body in place.

## Staged validation and production

Predeclare an untouched cohort before any new-method calls. Keep its denominator fixed. Report separately for `discrete_rigid`, `continuous_physics` and `continuous_camera_state`:

| Measure | Denominator |
|---|---|
| First-pass yield | All assigned items |
| First-video pass rate | Complete, independently reviewed round 1 videos |
| Repair recovery | Reviewed first-pass failures, also separately the repair-eligible subset |
| Cumulative yield | All assigned items |
| Unsupported, frame-failed, pending and transport-held | Explicit status counts; do not remove them |

The reported50% first pass and85% after repair are **comparison benchmarks**, not new mandatory launch thresholds or independently verified v2 results. The old90% gate is removed. Production authorization is an independent review of the new staged results and technical evidence, bound to cohort, code, prompts and policy hashes. Authorize categories separately only after their first/repair passes resolve and accepted examples demonstrate the method. A blocked continuous lane does not silently become a discrete repair or claim validation from the discrete lane.

`report` produces measurements, never authorizes itself. An independent agent supplies a hash-bound approval naming the validated categories. Accepted existing videos stay accepted under their historical provenance; they are not new-method pilot wins.

## Maintained implementation and commands

Run from `/mnt/win2/kkokate/svcl-projects/vbvr-realignment` on Amusing. No key values belong in commands, documentation or reports.

| File | Responsibility |
|---|---|
| [eval500_prompts.py](../scripts/natural_prompts/eval500_prompts.py) | Initial scene/task plan and composed final-frame/single-take prompt contracts |
| [run_eval500.py](../scripts/natural_prompts/run_eval500.py) | First-photo review, composition, dedupe, request preflight and production category gate |
| [eval500_protocol.py](../scripts/natural_prompts/eval500_protocol.py) | Routing, source timing, step cap, frame-exact assembly and raw/final review checks |
| [run_stepwise_repairs.py](../scripts/natural_prompts/run_stepwise_repairs.py) | Immutable segments, previous-turn binding, reviewed revisions and full-video requests |
| [omni_budget.py](../scripts/natural_prompts/omni_budget.py) | Canonical budget, generated-vs-rejected accounting and locked request amendments |
| [eval500_stages.py](../scripts/natural_prompts/eval500_stages.py) | Offline cohort declaration, repair proposals/installations, staged metrics and authorization |
| [config](../configs/omni-eval500-method-v1.json) | Active protocol configuration; original filename retained for workers |

Verify implementation without provider calls:

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_eval500*.py'
.venv/bin/python -m unittest discover -s tests -p 'test_round 10_codex.py'
.venv/bin/python -m unittest discover -s tests -p 'test_round 11_three_frames.py'
.venv/bin/python scripts/natural_prompts/run_eval500.py dedupe
.venv/bin/python scripts/natural_prompts/run_eval500.py fingerprint
```

Select only IDs from the refreshed `remaining-items.txt`. These are command templates: replace `FAMILY/SAMPLE` with selected canonical IDs.

```bash
.venv/bin/python scripts/natural_prompts/eval500_stages.py predeclare --items FAMILY/SAMPLE FAMILY/SAMPLE
.venv/bin/python scripts/natural_prompts/run_eval500.py work --watch --items FAMILY/SAMPLE FAMILY/SAMPLE
.venv/bin/python scripts/natural_prompts/run_eval500.py videos --watch --items FAMILY/SAMPLE FAMILY/SAMPLE
```

`predeclare` verifies untouched status, preserves the historical cohort, writes `qualification-cohort-v2.json`, and selects the new cohort in the config. It **retains** `.defer-submissions`; remove that maintenance hold only after implementation review and worker-scope verification. The existing supervisor rereads the config and restarts missing workers. First-photo, anchor-plan, composed-keyframe and full-video reviews are still required; a running worker is not a reviewing agent.

For a failed v2single take, write a cumulative repair anchor plan using the same first-photo objects/plate. Set `strategy` to `stepwise_repair` or `single_take`, and provide composed `anchors` and complete `steps` with valid timing. Prepare an immutable proposal:

```bash
.venv/bin/python scripts/natural_prompts/eval500_stages.py prepare-repair --item FAMILY/SAMPLE --plan /absolute/path/repair-plan.json
```

Review the generated `design/repair-proposals/r2-v1/review/install-request.json`, every proposed frame and the full source/action coverage. The independent approval contains `approve`, `reviewer`, `evidence` and `request_sha256`. Then install:

```bash
.venv/bin/python scripts/natural_prompts/eval500_stages.py install-repair --item FAMILY/SAMPLE --proposal /absolute/path/to/repair-proposals/r2-v1 --approval /absolute/path/approval.json
```

Rejected proposals may produce `r2-v2`, etc.; proposal revisions are not Omni generations. Installation validates before changing active files, archives the old specification, preserves old videos/calls, and publishes the exact new dispatch gate last. If endpoints/strategy stay unchanged, an ordinary `aN.retry.json` can instead name `bad_steps`, `step_prompts`, `step_modes`, `reviewer`, `evidence` and `previous_verdict_sha256`. Every regenerated segment must be explicitly named; unchanged approved segments retain their hashes.

After first-pass and repair reviews:

```bash
.venv/bin/python scripts/natural_prompts/eval500_stages.py report
.venv/bin/python scripts/natural_prompts/eval500_stages.py authorize --report /absolute/path/staged-results-v2.json --approval /absolute/path/staged-approval.json --output /absolute/path/production-authorization-v2.json
```

The staged approval contains `approve`, `reviewer`, `evidence`, `report_sha256`, and `categories` (the validated category names). Authorization does not launch production. Set config `phase` to `production`, set `production_qualification_report` to this authorization path, remove temporary execution subsets and rerun the fingerprint/method check before starting untouched work. No percentage is substituted for actual review.

An unsupported assessment is a reviewed `review/unsupported.json` with protocol, source hash, current `plan_sha256` (null if no plan), category, reviewer, evidence and status `unsupported_composition`, `unsupported_duration` or `rejected_frames`. A repair-ineligible assessment binds `review/repair-eligibility.json` to `first_verdict_sha256`, with reviewer/evidence and `eligible:false`. Neither erases the sample from the results.

## Historical evidence

The pre-change runner, prompts, config, tests and reports were preserved under `outputs/omni-photoreal/runs/codex-eval500-20261005/provenance/before-user-method-revision-20261007/`. The original `qualification-cohort.json`, `method-checkpoint.json` and v1verdicts remain unchanged.

Claude’s reference implementation was read at `../vbvr-natural-omni-photoreal/docs/omni-step-keyframes.md` and `src/think_gen/omni_photoreal/{stepwise,composed,campaign}.py`. It establishes the useful3 s/source-duration technique but has legacy exceptions and warning-only timing limits. No Claude files, sessions or generations were modified.
