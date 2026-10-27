# Start prompt for Codex (gpt-6-astra)

Launch from the repo root:

```bash
cd /mnt/win2/kkokate/svcl-projects/vbvr-realignment
codex -m gpt-6-astra -c model_reasoning_effort=xhigh
```

Paste everything below the line.

---

Continue the natural-domain VBVR-EvalKit adaptation in this repository.

**Owner correction, 2026-10-26:** use the existing `merge-pro-eval` approach:
upstream task formulas, criteria and weights, with natural-domain perception/data
adapters. Read `docs/analysis/evalkit-natural-2026-10-26/upstream-alignment.md`
and the updated plan/brief before continuing. The older natural diagnostic and
independent semantic predicates are not the target metric. The broad two-reviewer
study is not a prerequisite for core adaptation or smoke tests. Preserve completed
work and use the execution records to avoid repeating the historical steps below.

Read first, in this order:
1. `AGENTS.md` and `CLAUDE.md` (repo rules, cluster rules).
2. `docs/codex-handoff-evalkit-natural-2026-10-23.md` (state at hand-off, unfinished work, verified facts).
3. `docs/evalkit-natural-adaptation-plan.md` (design of record, WP0–WP7) and `docs/codex-prompt-evalkit-natural.md` (execution brief).
4. `docs/analysis/evalkit-natural-2026-10-23/` (code map, data inventory, literature note, dataset measurements, prompt review).

Then do the following, reporting after each step with files changed, commands run and their output:

**Step 1: finish the prompt-review skeptic pass.** 27 families have unverified proposals, listed in
`docs/analysis/evalkit-natural-2026-10-23/prompt-review/unverified_proposals.json`. For each, look at the
contact sheets in `outputs/evalkit-natural-20261023/review-packets/<family>/<sample>/sheet.jpg` and pull
full-size frames from the videos under `outputs/vbvr-domain-transfer/` where a sheet is not enough. Apply the
skeptic brief in `outputs/evalkit-natural-20261023/prompt-review-workflow.js` (the `BRIEF` and `VERIFY`
constants and `outputs/vbvr-domain-transfer/prompts/revision-r1/RULES.md`): confirm, amend or refute each
proposal, defaulting to refute when the frames do not demonstrate the need. Merge your verdicts into
`review.json`, `edits.json` (still labelled `r16-candidate`) and the report. Do not apply any edit to
`outputs/vbvr-domain-transfer/`; the owner decides.

**Step 2: owner decision sheet.** Write `docs/analysis/evalkit-natural-2026-10-23/prompt-review/owner-decisions.md`:
one row per verified edit, staging issue and owner call, with before/after text, the frames that show the
need, and a recommended choice.

**Step 3: execute WP0 of the plan**, then continue through the work packages in order. Respect the brief's
boundaries: upstream abstract scoring unchanged, no fabricated Pro metadata, no Blender-to-photoreal state
transfer, separate environments until per-item parity is shown, no r16 until approved. Commit per work
package on a branch, never on `main`; do not push or upload anything without asking.

**Step 4: propose the model-evaluation phase.** When WP3 publishes diagnostic results, write a short proposal for
running several image-to-video models on the three domains: open models through pinned DiffSynth-Studio on the
cluster, API models as keys allow. Use the model facts in the hand-off §3, re-verified at that time, and give a cost
and GPU-hour estimate. Stop for the owner's approval before generating anything.

Stop and ask when an action would push, upload, delete, launch GPU jobs larger than a 10-item smoke, or change a
release.
