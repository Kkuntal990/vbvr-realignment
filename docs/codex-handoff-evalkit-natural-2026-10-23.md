# Hand-off to Codex (gpt-6-astra): natural-domain EvalKit adaptation

Written 2026-10-23 by the Claude session that ran the prompt review, the code map and the
literature sweep. Codex continues from here. The **design of record** is
[`evalkit-natural-adaptation-plan.md`](evalkit-natural-adaptation-plan.md) (rewritten by the
Codex planning sessions of 2026-10-23 02:16–02:59) and its execution brief
[`codex-prompt-evalkit-natural.md`](codex-prompt-evalkit-natural.md). This file adds what those
two do not yet carry: the state of the prompt review, unfinished work, and facts measured or
verified in the Claude session. Where this file and the plan disagree, the plan wins on design
and this file wins on measured facts.

## 1. What exists and where

| Artifact | Path | State |
|---|---|---|
| Design + todos (WP0–WP7) | `docs/evalkit-natural-adaptation-plan.md` | current, untracked |
| Execution brief | `docs/codex-prompt-evalkit-natural.md` | current, untracked |
| Code map of upstream fork + `natural_evalkit` | `docs/analysis/evalkit-natural-2026-10-23/code-map.md` | done, line-referenced |
| Data inventory (release commit `8cc7fba`) | `.../data-inventory.json` | done (Codex) |
| Research evidence note | `.../literature.md` | done (Codex) |
| Literature sweep pass 1 (7 topics, fact-checked) | `.../literature-synthesis-pass1.md` | §1, §2, §7 complete; §3–§6 written from truncated inputs |
| Raw findings + verdicts for judge / perception / models / domain shift | `outputs/evalkit-natural-20261023/literature_topics_judge_perception_models_domainshift.raw.json` | complete raw input for re-synthesis |
| Measured dataset properties | `.../dataset-measurements.md` | done |
| VBVR-Pro `metadata.json` schema per task | `.../vbvr-pro-metadata-inventory.json` | done (100 tasks; 99 carry `semantic_ground_truth`) |
| Prompt review (500 items x blender + photoreal) | `.../prompt-review/{prompt-review-2026-10-23.md, review.json, edits.json, unverified_proposals.json}` | **incomplete**, see §2 |
| Review contact sheets (abstract first/final + 6 blender + 6 photoreal frames per item) | `outputs/evalkit-natural-20261023/review-packets/<F>/<S>/{sheet.jpg,packet.json}`, `.../families/<F>.json` | done |
| Review workflow (brief, schemas) and its journal | `outputs/evalkit-natural-20261023/prompt-review-workflow.js`, `prompt-review-journal.jsonl` | reusable brief |
| Edit-layer applier | `scripts/data/apply_domain_transfer_prompt_edits.py` | written, **never run**, untracked |
| Upstream clones (read-only) | `outputs/evalkit-natural-20261023/upstream/{VBVR-EvalKit@2377db4, VBVR-Pro-Bench@95265d0}` | reference |
| VBVR-Pro-Bench video metadata + prompts | `outputs/evalkit-natural-20261023/vbvr-pro-bench-data/` | reference |

Nothing was committed, pushed or uploaded by the Claude session. The `natural_evalkit` loader,
runner and CLI changes from 2026-10-08 (+460/−114 lines in `dataset.py`, `runner.py`,
`scripts/eval/natural_evalkit_run.py`) are still uncommitted.

## 2. Prompt review: results and what is left

Every item was checked in both natural domains against its frames for prompt–video match,
information parity with the VBVR-Bench original and the r1 revised abstract prompt, and wording.
A skeptic re-checked each family with flagged items, defaulting to refute.

| | blender r1 | photoreal r15 |
|---|---|---|
| reviewer OK | 459 | 410 |
| reviewer EDIT / STAGING_ISSUE / OWNER_CALL | 8 / 9 / 24 | 53 / 15 / 22 |
| skeptic-verified EDIT (candidate) | 0 | 24 |
| verified STAGING_ISSUE / OWNER_CALL | 3 / 1 | 10 / 4 |
| unverified (skeptic failed on a usage limit) | 32 | 49 |

- The 24 verified edits are all photoreal, in 18 families (mostly noun consistency within a
  family and a mark word that did not match the video). They are in `edits.json` labelled
  `r16-candidate`. **They are not applied.** The plan's "no r16 exists" stays true until the owner
  approves them.
- 81 flagged item-domains in 27 families never got a skeptic: G-167, G-21, G-222, G-273, G-3,
  G-39, G-45, O-10, O-16, O-23, O-25, O-29, O-30, O-31, O-32, O-34, O-39, O-43, O-5, O-54, O-58,
  O-59, O-60, O-61, O-64, O-65, O-9. Each proposal is in `unverified_proposals.json` with the
  reviewer's issues, frames cited and proposed text.
- The skeptic also listed 41 problems the reviewer missed; they are in the report and were not
  acted on.
- These feed the plan's **WP4 (freeze semantic and prompt contracts)**: the verified staging
  issues and owner calls are candidates for its issue-resolution table.

## 3. Facts the plan should carry (verified in the Claude session)

- **Environment.** `tests/test_natural_evalkit.py` passes 22/22 under the upstream pins
  (numpy 1.26.4, opencv-python-headless 4.11.0.86, Python 3.11). The battery numbers were produced
  under numpy 2.x / OpenCV 5.0, so per-item parity is still owed before environments merge.
- **OpenCV 5 breaks upstream v1 silently.** `HoughLinesP` returns `(N,4)` and 12 v1 call sites
  unpack `line[0]`; the exception becomes score 0.
- **Clip lengths.** Photoreal is 1280x720 at 24 fps, 96–654 frames (median 120); 199 items run
  longer than 5 s and 86 longer than 8 s. Blender has 108 items above 81 frames. Any generation
  harness needs an explicit duration policy.
- **Hybrid backend scope.** Its 73-task Pro selection was validated on abstract GT only, in
  no-metadata fallback mode. The Pro path centre-crops when aspects differ by more than 5 %; the
  v1 path stretches.
- **VBVR-Pro** is a fresh instance set (0/500 prompts identical to v1). Its metadata has
  `semantic_ground_truth` per `task_type`, but no file carries it for our items.
- **API model availability, for the follow-on adapter work.** Sora 2's API was shut down on
  2026-09-24. The Gemini-API Veo 3.1 previews were shut on 2026-10-22; GA is
  `veo-3.1-generate-001`, with retirement announced for no earlier than 2026-11-17. Runway's API
  also hosts Seedance 2.x, Kling 3.0, Wan 3.0 and MiniMax H3, and offers native 960:960. BytePlus
  ModelArk is not available in the US. Re-verify before building any adapter.
- **Open models in pinned DiffSynth-Studio:** Wan2.2 TI2V-5B and I2V-A14B, Wan2.1 I2V-14B
  480P/720P, LTX-2.3 and LTX-2.5 I2AV, HunyuanVideo-I2V, LingBot-Video 1.3B and 30B-A3B, MiniMax-H3.

## 4. Unfinished work, in priority order

1. **Finish the skeptic pass** on the 27 families. Use the brief and schema in
   `prompt-review-workflow.js` (the `BRIEF` and `VERIFY` constants), reading the sheets under
   `review-packets/`. Then re-run `aggregate_review.py <journal> <out> outputs/vbvr-domain-transfer/index.csv`,
   or produce the same `review.json` / `edits.json` shape directly.
2. **Owner decision** on the candidate edits, the staging issues and the owner calls. Do not apply
   the edit layer before that. When approved: `uv run python scripts/data/apply_domain_transfer_prompt_edits.py --staging outputs/vbvr-domain-transfer --edits <edits.json> --dry-run`, then without `--dry-run`, then re-upload only the changed text files to the HF release.
3. **Re-synthesise literature §3–§6** (judge protocol, perception components, model table, domain-shift design)
   from the raw JSON, and merge any decision-relevant point into `literature.md`.
4. **Execute the plan's WP0–WP7.** The model-adapter campaign is the plan's follow-on. The owner's
   original ask included evaluating with various video models, so propose it as the next phase
   once WP3 publishes diagnostic results.

## 5. Rules carried from the repo

No `tolerations:`. `priorityClassName: opportunistic` only on H100. A100 pinned to SXM4. Weights from
`/outputs/models` via `--model_paths`. Jobs never push to HF or GitHub. Monitors are observe-only;
never kill running training. One change per run, logged in `experiments.md`. Compute, never estimate.
