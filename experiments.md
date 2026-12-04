# Experiments

Run log for think-gen training/eval. One entry per run, newest first.

Each entry records (per `CLAUDE.md` conventions): final metrics, what worked /
what failed + root cause, and artifacts (output dir on the PVC, wandb run, k8s
YAML, commit). Keep it concise; note only config diffs from the prior run.

---

## 2026-11-27 — Rapid G-15 tests of state supervision and legal video trajectories

On two matched obstacle-edit pairs, correct route drawings steered the trained Wan 5B LoRA to three legal shortest videos out of four. Plain seed-1 and correct written moves each scored zero. A learned planner plus the same Wan produced two legal videos out of four fresh tied-route worlds. In a three-seed CPU comparison on 200 held-out pairs, fixed-start action labels yielded 25.8% full success on both worlds, sampled reachable starts with a single tie-break 55.0%, and the same starts with all valid actions 79.8%. Blender reference calibration recovered eight of eight routes. In a 32-update clean-input Wan comparison, mixed starts scored 2/8 against 0/8 with fixed starts on abstract boards, and 0/2 against 1/2 on Blender. No abstract pair had both worlds solved. The Blender fixed-start result depended on cell-center tolerance relative to the original checkpoint. [Experiment record](docs/analysis/thinkgen-icml-2026-11-26/rapid-poc-2026-11-27.md)

## 2026-10-07 — VBVR-Natural bench prompts revised (500 clips) and published as a new repo, `xvreason/vbvr-natural-thinkgen`

- **Ask.** Apply the training-prompt revision (reviewer's two principles + the v7/v8 rule additions) to the 500 Blender bench prompts and put the result in a new repo.
- **Source.** The prompts live in two places with identical text (500/500): private `xvreason/vbvr-natural-2500@44dc965` and public `xvreason/XVReason-VisualShift@4853eea1`, folder `vbvr_bench_visual_shift/` (the collaborators' eval release; its `bench_index.csv` is what `Zane-ZYQiu/xvreason` `bench/` reads). The new repo mirrors that folder's layout.
- **Why it could not be scripted.** Bench prompts are worded differently from the training prompts of the same family (e.g. G-131 bench: "A sequence of shapes arranged from smallest to largest ..."), so the v6–v8 regex rules do not apply. 50 of the 100 bench families are training families (precedent: the published v8 prompt + the reviewer's ruling); 50 are not (sibling precedent only).
- **Method.** Work root `outputs/natural-reasoning-20261007/` (code copied to `scripts/natural_reasoning/`). Per family: a packet (5 clips: bench prompt, current natural prompt, contact sheet of abstract first/final + natural frames, recovered state) and precedent files. `BRIEF.md` = rules R1–R10 + 12 rulings from a 6-family pilot (26 open points). 16 drafting agents (6 families each) wrote, per clip, a revised ABSTRACT prompt and a revised NATURAL prompt plus a per-family policy; 16 independent reviewers (`REVIEW.md`) re-checked every clip against the frames. I read all 100 families' edits. `compile.py` lint: 0 problems.
- **Result.** 500/500 natural prompts changed (setting clause dropped everywhere; mean 55 → 38 words). Abstract bench prompt changed for 349 clips in 78 families (41 → 36 words); 22 families left as they are. By family, edits to the bench prompt: outcome removed 10, rule-to-infer removed 11, worked step removed 5, frame description removed 44; verified rule added 13 (G-13 G-18 G-41 G-47 G-51 G-174 O-5 O-6 O-15 O-21 O-22 O-31 O-44), mark colour added 17, false statement corrected 14+. Review: 477 clips passed as drafted, 23 changed (O-13 ×5 and O-11/O-12 ×1 each: over-edited, lighter edit restored; O-30 ×5: stated rule false, replaced; G-206 ×5: "pinkish-red" → "red"; O-54 ×3: slider label; G-202 ×2: "flow smoothly" removed; O-61 ×1: "4 and 7" restored).
- **Largest interventions (owner calls).** (1) **O-30**: the bench's cluster/nearest-average rule reproduces the GT in 0 of 5 clips (replayed with every threshold); replaced by the rule the GT follows in 5/5 ("into the empty places of the row, left to right in order of increasing height"; matches the bench's `insertion_indices.txt`). (2) **G-45/00001**: "Red" → "Yellow" — its GT is the same file as 00002's and fetches the yellow key. (3) **G-202/00002–3**: process clause "the wave should flow smoothly from left to right" removed; the wave is static in both GT videos. (4) **O-6**: "clockwise" added (5/5, the long way round in two clips). (5) mark colours differ between twins in G-138, G-222, G-223 (abstract black, natural red). (6) setting clauses dropped from all natural prompts. (7) O-44 keeps "rotated 90 degrees": every bench turn is a quarter turn, unlike training.
- **Not fixable by text (flags in the repo).** `render_issue` 114 clips / 34 families (e.g. O-43/00003 orange renders as red; G-217/00000 the ringed disc is not the one nearest the image centre; G-194 hoops end 6–8% off centre), `ambiguous_unfixed` 84 clips / 30 families (all five clips in G-3 G-13 G-15 G-16 G-41 O-2 O-16 O-55), `source_false` 44 clips.
- **Artifacts.** HF `xvreason/vbvr-natural-thinkgen` (PRIVATE, created with the org token as Zane-QIU): prompts at commit `29325eac` = tag `prompts-r1`, head `5e4ebcf5` (card + blind results added); 2,111 files / 889 MB; payload (2,001 videos, first frames, inputs) byte-identical to `XVReason-VisualShift@4853eea1` (checked by LFS sha on the Hub); columns `prompt` (revised natural), `source_prompt_revised` (revised abstract twin), `prompt_original`, `source_prompt`; `revision/{RULES.md,REPORT.md,policies.jsonl,prompts.jsonl}`. Local `outputs/natural-reasoning-20261007/{final/prompts.jsonl,repo/,work/<F>/{draft,review,final}.json}`.
- **Measurement — REPORTED.** `k8s/job-blind-ab-natbench.yaml` + `scripts/probe/blind_ab_bench.py`: paired blind A/B on both twins, 500 items × 3 candidate sets (own final frame + 3 of the family's other 4), Qwen3-VL-8B-Thinking, ~3 h per twin on one 48 GB GPU. Results `outputs/natural-reasoning-20261007/blind_ab_natbench_{natural,abstract}.json`, summary `blind_ab_summary.{json,md}` (`scripts/natural_reasoning/analyse_blind.py`; family-clustered 95% bootstrap). **Natural: blind 0.363 → 0.283, −0.081 [−0.121, −0.041]; sighted 0.476 → 0.455, −0.023 [−0.057, +0.010]. Abstract: blind 0.319 → 0.308, −0.013 [−0.045, +0.017]; sighted 0.581 → 0.611, +0.034 [+0.001, +0.068].** Control = the 151 clips whose abstract prompt is byte-identical: blind −0.011 [−0.063, +0.038], sighted +0.044 [0.000, +0.092], so the abstract sighted "+0.034" is inside the instrument's noise. Reads: the natural prompts identify their clip from text much less (near chance now); solving with the frame did not get measurably harder in either twin.
  - **The repeated-"before" arm was a weak control**: identical requests in an identical batch reproduce exactly (blind a2 − a = 0.000 in both twins; abstract sighted +0.004), so it shows determinism, not the batch-composition noise that the byte-identical subset exposes. Next time put the control prompts in a batch whose other prompts differ.
  - **This probe cannot see outcome/rule removal on a bench**: every distractor is a true ending of its own clip, so a stated rule or outcome fits all four candidates. In the 22 families that lost an outcome, rule or worked step the abstract blind delta is −0.009 [−0.080, +0.058]. It measures only instance-identifying text. Family-level numbers (n = 15, clustered) are not interpretable — G-168's abstract prompt is unchanged and its sighted arm moved −0.27. G-18 fell sighted in both twins (0.53 → 0.20, 0.60 → 0.27), the same direction as its −0.126 in the v7→v8 training test; consistent with losing the colour words a reader used to match frames, not evidence either way about the tie-break clause.
  - The first pod of each index exited non-zero during vLLM teardown AFTER writing its JSON; the retry found the file and skipped. Harmless, but the Job shows two Error pods.
- **Not done.** No human review of the 500 prompts; `Zane-ZYQiu/xvreason` not pointed at the new repo; no model run on the revised prompts.

## 2026-10-07 — v8 published: 12 families / 8,651 prompts on top of v7

- **What.** Owner go-ahead 2026-10-07 ("copy the token ... and use it"); published the v8 candidate unchanged, all 12 families (G-18 G-19 G-27 G-29 G-41 O-3 O-7 O-10 O-13 O-21 O-44 O-52), with `publish_hf_snapshot.py --prev-tag v7 --new-tag v8 --expect-prev-sha 11a7a6b8…`. sha `681ab1c37daf1a0b56364f24c93d26d5d3f7854001fcce33d1156e0a44cb0d7d`.
- **Artifacts.** HF `xvreason/vbvr-thinkgen` commit `a8f50574` (as Zane-QIU) and `Kkuntal990/vbvr-thinkgen` commit `1c5a21c6` — `main` = tag `v8`, tags `v7` / `v6` / `v5` kept; verified after the push: main hashes to `681ab1c3…`, tag v7 still `11a7a6b8…`, 105 files / 100 archives on both. Revert = `hf download <repo> metadata.csv --repo-type dataset --revision v7`. PVC `/outputs/vbvr-v8/Wan2.2-TI2V-5B/metadata.csv`. Local `outputs/v8/{metadata.csv,edit_report_v8.json,hf/}`. Rule files on local branch `data/prompt-v8` (`765e168`, not pushed — the card's "reproducible from the repo" line needs that push).
- **Tokens.** This Linux box had no HF credentials and the Mac refuses SSH from it; both tokens were restored from the cluster secrets (`hf-token-xvreason`, `hf-token`) to `~/.cache/huggingface/{xvreason_token,kkuntal990_token}` (mode 600).
- **Card.** Family count corrected to 69 differing from the original text (the v7 card said 70; recount gives 68 for v7).
- **Carried risk.** G-18, O-21 and O-44 lost ~0.1 sighted in the blind A/B (entry below); O-52 and G-41 were not interpretable there. No training A/B on v7 or v8.

## 2026-10-07 — Blind A/B results: v5→v7 (49 families) and v7→v8 candidate (12 families), two draws each

- **Setup.** `blind-ab-v7` (A = v5, B = v7) and `blind-ab-v8` (A = v7, B = v8 candidate sha `681ab1c3…`), Qwen3-VL-8B-Thinking, n = 60 per family, seeds 20260817 / 20260822, same probe code as `blind-ab-v5`. Both jobs Complete (19 h / 17 h wall, almost all of it queueing on the 48 GB lane). Results `outputs/analysis/blind_ab_v7_s<seed>_p<0|1>.json`, `blind_ab_v8_s<seed>.json` (PVC `/outputs/analysis/`). All numbers below are two-draw means over parsed replies.
- **Controls (byte-identical prompts).** v5→v7: G-34 −0.067 (both draws), G-14 0.000, G-2 +0.004 over four readings that span −0.167 … +0.100, G-6 +0.008, O-19 +0.033. v7→v8: G-6 −0.108 (−0.017 / −0.200), G-14 −0.092, G-2 +0.017; sighted control deltas −0.017 … +0.095. The −0.15 bar for a confirmed blind de-leak stands; a sighted delta inside ±0.10 is not a result.
- **v5→v7, confirmed de-leaks (blind ≤ −0.15):** **O-29 −0.617** (0.800 → 0.183; v7 dropped the ball counts and the total; sighted −0.042), **O-12 −0.433** (0.692 → 0.258; v7 removed the transformation narrative), **O-53 −0.181** (0.408 → 0.227; the reviewer's B15 clock-time deletion), G-26 −0.150 (draws −0.033 / −0.267, at the bar). Suggestive only: G-4 −0.139, O-8 −0.133, O-45 −0.117. The other ~40 families read no change, as expected: most v6/v7 edits were process-clause restorations and trims, not leak removals.
- **v5→v7, sighted arm.** **O-53 held (0.521 → 0.530)**: deleting the clock time removed the text shortcut without making the task harder for a reader with the frame — the open B15 question is closed. Gains: **O-8 +0.300** (0.325 → 0.625), **O-24 +0.288** (0.292 → 0.580, the restored stop rule), G-132 +0.154. **O-12 is flagged: sighted −0.192** (0.908 → 0.717; 28 items right → wrong, 5 wrong → right). The v5 text spelled out both steps, so the old sighted reader was reading the answer; 0.717 is the reader inferring the two steps from the top row. Read as the cost of removing the leak, not a broken task (referee: answer unique in 1000/1000), but it is the one v7 family past the −0.15 inspection flag. G-51 −0.109 (0.992 → 0.882, both draws) after "The colors repeat in a fixed cycle." — under the flag, worth a look.
- **v5→v7, not interpretable (parse coverage < 0.8):** O-52 (0.10), G-17 (0.58), G-41 (0.65), O-14, O-15, O-44, O-36.
- **v7→v8.** **G-19 is the clear win**: on the corrected clips sighted 0.574 → 0.984 and blind 0.115 → 0.705 (the old text named the wrong layout, so a blind reader was pushed below chance); unchanged rows of the same family flat (1.000 → 0.983). **O-13 sighted +0.167** (0.458 → 0.625, both draws). O-7 sighted +0.050. O-3, G-27 no change; G-29 and O-10 have 9 and 3 changed items in the sample — no read. **Three families lost ~0.1 sighted in both draws: G-18 −0.126 (0.530 → 0.404), O-21 −0.123 (0.307 → 0.184), O-44 −0.096 (0.491 → 0.396)** — under the −0.15 flag on the mean (O-21 −0.161 in one draw), at or just past the control band, and in the wrong direction. The probe scores the choice of FINAL frame; the G-18 clause fixes the route and cannot change the final frame, so the instrument can show a reading cost but not the benefit. O-52 (coverage 0.12; parse rate of the B arms rose 0.13 → 0.60 sighted, 0.30 → 0.64 blind — the model finishes the simulation more often with the rule stated, but the parsed subsets are not comparable) and G-41 (0.57) are not interpretable.
- **Side finding.** O-7 is still blind 0.84–0.94 after v7: the prompt names both shapes, which identifies the clip among other-clip distractors. The answer (the colour) is not in the text; this is the known other-clip-distractor limit, and a possible principle-1 trim (shape names) for the reviewer.
- **Status.** v8 is still a candidate; nothing published. No training A/B.

## 2026-10-06 — Prompt revision: seven-family pass, referee layer, **v8 candidate** (12 families / 8,651 prompts); blind A/B launched

- **Question.** Close what v7 left open: the 7 families the desk pass sent to GENERATOR_CHANGE / UNVERIFIED (G-11, O-18, O-44, O-52, G-41, G-165, O-53), the unverified path tie-breaks, the referee layer that never ran, and the acceptance measurement. Decisions follow the 2026-09-08 review: its two principles (remove what the frame shows or what leaks; never remove task-process clauses) and its per-family verdict table.
- **What made it tractable.** `Video-Reason/VBVR-Dataset` `data/metadata.parquet` carries the generator parameters of every clip (`metadata_json`: layout, hidden state, usually the solution) for all 100 families; 99,958 / 99,958 of our rows join on the video path. "Generators are gone, so A4/A6 is unverifiable" was wrong for everything except the route in the grid families, which the parameters do not record. `scripts/probe/gt_conventions.py` -> `outputs/analysis/gt_conventions_v8.json`.
- **Seven families (all 1,000 clips each).**
  - **O-52 -> prompt fix.** An initially-yellow light always turns red next and a light switches the moment its countdown hits 0: this reproduces colour AND countdown for 3,179 / 3,179 active lights (the other reading, 2,271). The reading changed the final state for 908 of 1,065 yellow lights, i.e. 650 clips were ambiguous. Two constant sentences added.
  - **G-41 -> prompt fix.** The GT path never repeats a cell and is the maximum over such paths, 1000 / 1000; without that rule "highest total cost" is unbounded. Clause added. 4-28 equally costly routes per clip remain (median 8); the GT is the generator's search order and is not stateable.
  - **O-44 -> prompt repair.** "Each square can be rotated 90 degrees" is false: 2,489 of 2,499 rotating squares turn by a non-multiple of 90 (seen in the GT clips). Every clip ends in the same closed square loop (1000 / 1000), 1 of 256 configurations. Sentence replaced; goal named "one closed loop".
  - **O-53 -> reviewer's deletion stands.** The minute hand never moves and the hour hand turns 30 deg x N in 1000 / 1000, so the answer needs the frame and the offset, not the clock time. 87 clips ask for 12 or 24 hours (final frame == first frame). The sighted arm of `blind-ab-v7` is the empirical check.
  - **G-165 -> no edit.** The tangent point is the image centre in 1000 / 1000: a constant answer. Speeds are unequal in 192 clips, so no speed clause is true and the only sufficient clause would state the answer.
  - **O-18, G-11 -> no edit** (reviewer approved both). O-18: the refractive index is not in the frame; the incident angle is drawn (ray plus a small "theta = 60" label). G-11: final frame == first frame by the task itself. O-1 (the fifth generator-change family): the lights are blurred glows, the stated RGB is not present as pixels, so the numbers stay.
- **Path tie-breaks** (`scripts/probe/track_grid_agent.py`, agent tracked in the GT clips, validated on G-12 whose source we have: 39 / 39 legs horizontal-first; `outputs/analysis/grid_routes_v8.json`). **G-18: horizontal-then-vertical on 286 / 286 ambiguous clips** (826 / 1000 clips have several shortest routes) -> clause added, the one v7 gave G-12. G-13 (205 ambiguous legs: 149 V-then-H, 52 H-then-V, 4 staircase), G-14, G-15 and G-17 follow a breadth-first neighbour order that differs per family and has no natural wording; G-31 (101 clips) and G-32 (155) follow the generator's edge order. Not fixable by a prompt; the clip lists are exact if we ever filter to unique-solution instances.
- **Referee layer** (8 agents, all 100 families, every check computed over 1,000 rows against the parameters; `outputs/analysis/referee_v8/`). 37 clean, 61 with a finding, 2 not decidable from parameters; desk pass confirmed 51 / partly 41 / refuted 8. Every finding acted on was re-computed and checked on a GT frame first. **Applied (8 more families):** G-19 (503 clips say "vertical column", the GT is a horizontal row - authors' error), O-3 (499 clips with 6-8 symbols are two rows, numbered top row first, moves cross rows), O-13 (743 clips say "filled", the shape is an outline), O-7 (v7 regression: dropped "the answer shape on the right"), O-21 (742 clips offer the gap shape rotated and the GT rejects it), G-27 (230 clips: the Total row is the column maximum, the GT ignores it), G-29 (128 rows: "week" -> "day"), O-10 (24 rows name the transformation). **Refuted on the frame:** G-4 (all 7 named circles are outlined; `is_target` is a narrower flag), O-23 (the frame itself says "Gap in Branch B"). **Left as the reviewer ruled:** O-8 marker-dot sentence, G-134 sequence rule, O-29 / O-31 smallest-first. 18 wording-only items not applied; 26 families have data-side defects no text can fix (worst: O-17 colour is not a subtractive mix in any clip; G-35 last leg bent onto the target in 606; O-30 rule does not pick the layout in 549; O-21 92 duplicate-candidate clips marked wrong; G-3 group order is a coin flip).
- **v8 candidate.** `scripts/data/review_edits_v8/` (12 rule files) on v7 with the same engine (extended: `only_videos_file` scopes a rule to listed clips, `accept_defects` waives named scan false positives; v7 still reproduces byte for byte). 99,958 rows, keys identical, 8,651 changed, 12 families, 0 refused, 0 new defects, max 666 chars, sha `681ab1c37daf1a0b56364f24c93d26d5d3f7854001fcce33d1156e0a44cb0d7d`. All 30 items of the 2026-09-08 review still hold. Local `outputs/v8/{metadata.csv,edit_report_v8.json}`; PVC `/outputs/vbvr-v8cand/Wan2.2-TI2V-5B/metadata.csv`. **Not published - v7 is still `main` on both HF repos.**
- **Measurement (running).** `k8s/job-blind-ab-v7.yaml`: paired blind A/B, A = v5, B = v7, 49 changed families + live controls G-2 G-14 G-6 G-34 O-19, n = 60, seeds 20260817 / 20260822, 4 pods. `k8s/job-blind-ab-v8.yaml`: A = v7, B = v8 candidate, 12 families + controls G-2 G-14 G-6, 2 pods. Same probe code as `blind-ab-v5` (sha-identical). The 48 GB lane was full: one pod running, five queued at the time of writing. Outputs `/outputs/analysis/blind_ab_v7_s<seed>_p<part>.json`, `blind_ab_v8_s<seed>.json`.
- **Not done.** No training A/B on v7 or v8.

## 2026-09-28/29 — WorldReasonBench × Gemini Omni: full 436-item run (planner v2 + reviewer, ≤3 attempts)

- **Setup.** One video per WorldReasonBench item (all 436 image × Difficult-prompt items).
  - Frame: 16:9 or 9:16 by orientation. A centre crop if that loses ≤10%, otherwise fitted onto
    blurred bands (342 items).
  - Planner v2 (`gemini-3.1-pro-preview`, fallback 3-flash): per-task camera, real-time pacing,
    outcome by 6.5 s, ≤1 s hold.
  - Omni: `gemini-omni-1.1-flash` at 720p, 8 s, `thinking_level high`.
  - Review: a Claude sub-agent per batch of about 10 videos, following
    `scripts/worldreasonbench/review_rubric.md` (12-frame grid, last frame, input, automatic metrics).
    It scores 1–5 and returns accept (≥4), an Omni correction turn (`previous_interaction_id`), or a
    regeneration with a revised prompt.
  - At most 3 attempts per item. The best score is kept, ties go to the later attempt.
  - Controller `scripts/worldreasonbench/wrb_campaign.py`, run locally with no pods,
    2026-09-28 21:31 → 09-29 03:51.
- **Result: 430/436 final videos, all 8 s.**
  - **238 accepted (score 4–5)**; mean review score **3.44**. Distribution: 30 × 5, 208 × 4, 115 × 3,
    76 × 2, 1 × 1.
  - First-draw baseline: mean 2.89, 137/430 accepted. Retries added 101 acceptances.
  - 950 Omni videos generated and 950 reviews.
  - Attempts used: 1 on 140 items, 2 on 60, 3 on 230.
  - By dimension (mean / accepted):
    - Human-Centric 3.83 / 60 of 78
    - World Knowledge 3.73 / 90 of 127
    - Logic Reasoning 3.24 / 56 of 131
    - Information-Based 3.04 / 32 of 100
  - Best sub-categories: Social Scenes 4.00 (14/15), Public Conduct 4.00, Creative Expression 4.00,
    Material Change 3.91.
  - Worst sub-categories: Visual Editing 2.50 (3/18), Logic Puzzles 2.58 (2/12), Data Reading 2.97
    (5/29), Pattern Discovery 3.00.
- **What worked.** Regeneration with the reviewer's revised prompt raised the next score 190 of 474
  times. Reviewers also caught planner reasoning errors and fixed them in the revised prompt (e.g.
  lr/074, lr/042, lr/110, lr/115, ib/023).
- **What failed, and why.**
  - Omni correction turns raised the score only **8 of 46** times. They keep the clip but do not fix
    timing, identity drift or written text/numbers. The rubric was updated mid-run to send those to
    regeneration.
  - Omni re-letters small chart and diagram text from frame 0, which sinks Data Reading and Visual
    Editing.
  - One correction turn returned a 16 s clip (hc/051); it was not the chosen final.
- **Blocks and failures.**
  - Omni's input policy refused 6 items at attempt 1, leaving no video: wk/068, wk/081, wk/085,
    hc/023, ib/089, ib/095 ("real people's likeness" / "safety violations"). They were not worked
    around.
  - 3 more items were blocked on a later attempt and keep an earlier attempt: wk/114, wk/126, ib/055.
  - The controller first counted blocks as API failures; they are now finalized as `omni_blocked`.
  - 8 generation failures; zero health pauses.
- **Dataset defect.** lr/067's input image is entirely black in the HF release (revision beaab94).
- **Caveats.**
  - Scores are the reviewer's judgement against the plan, **not** WorldReasonBench's QA-based
    score, which is not yet computed.
  - The final score is a max over up to 3 draws from the same reviewer, so it is biased upward; the
    first-draw numbers are the unselected baseline.
- **Artifacts.**
  - Run data: `outputs/wrb-omni-full/<dim>-<NNN>/` (`plan_v2.json`, `attempts/`, `review/`,
    `final.json`), `events.log`, `final_summary.json`.
  - Pages: `outputs/wrb-omni-full/pages/` built by `scripts/worldreasonbench/wrb_final_page.py`.
  - Published (private):
    - overview https://claude.ai/artifact/6VkCrZrwx6xuXUE9TaQFAP
    - WK https://claude.ai/artifact/SoyAEynf3nHdg3reNoaYVD
    - HC https://claude.ai/artifact/TDgL6X2bsWbz5bpxp4n3yE
    - LR https://claude.ai/artifact/WqjWsoCb32EGV4CgPdqZgn
    - IB https://claude.ai/artifact/LbHMjZKSuLegEKQLqhupcP
  - Authors' videos: WorldRewardBench (Veo 3.1 Fast / Kling 3.0 / Seedance 2.0 for 130 items,
    Wan 2.2 for 426).
- **Next.** Score the finals with WorldReasonBench's own QA judge to get a number comparable with
  the published generators.

## 2026-09-28 — WorldReasonBench × Gemini Omni: benchmark prompt vs planner prompt, 5 items

- **Question.** Can our Omni keys produce better WorldReasonBench videos than the published
  generators, and does a planner-written prompt beat the benchmark's own Difficult prompt?
- **Setup.** Five items, one per sub-category across all four dimensions: wk/046 (World Mechanics,
  vacuum-chamber drop), hc/001 (Object Handling, flashlight), lr/099 (Experimental Science,
  KMnO₄ "chemical chameleon"), lr/064 (Spatial Geometry, packing fractions), ib/066 (Visual
  Editing, barcode objects onto a bench). First frame centre-cropped to 16:9 at 1280×720 (all
  items were chosen with a near-16:9 image). `gemini-omni-1.1-flash` image-to-video
  (`<FIRST_FRAME>@Image1`), 720p, `duration "8s"`, 16:9, `thinking_level high`, **one draw per arm**.
  - Arm **raw**: the Difficult prompt verbatim.
  - Arm **plan**: a prompt written by `gemini-3.1-pro-preview`. It saw only the image and the
    Difficult prompt (never the QA), solved the item, then wrote a single-shot, static-camera,
    timecoded prompt of 150–190 words.
- **Result, by eye; not scored by the Qwen judge yet.** The plan arm was cleaner in all 5 items.
  - **wk/046.** raw duplicated the ball, moved the camera and cut to a floor shot; plan dropped ball
    and feathers together in one static shot, matching the vacuum-chamber physics.
  - **lr/099.** raw had the right purple→green→orange sequence but cut to a close-up at ~4 s, and
    the emptied beaker came back full; plan stayed single-shot with the labels intact, though the
    beaker pours with no hand.
  - **lr/064.** raw zoomed and garbled the equations; plan wrote 52% / 68% / 74% under SC/BCC/FCC,
    the correct values.
  - **ib/066.** raw morphed the barcode drawings into a real shower head and folder; plan moved all
    five onto the bench and rescaled them.
  - **hc/001.** Both switch the flashlight on; raw cuts between angles and to a second location.
  - Raw arms confirm Omni is multi-shot by default. Its own `thinking_level high` already gets
    lr/099's chemistry right.
- **What failed, and why.** The API was congested all afternoon. Successful Omni calls took 41–182 s,
  but 7 calls stalled past 8–24 min with `TimeoutError after sending`, spread across keys 02–05.
  - `gemini-3.1-pro-preview` answered a one-word prompt in 99 s. The planner stalled 8 times on
    hc/001 from its 1280×720 PNG (Flash too), then succeeded in 43 s from a 640×360 JPEG. The cause
    is unknown.
  - Rule added to the script: cut an Omni call at 480 s and resubmit it on another key.
  - Reference videos: the WorldRewardBench mp4 names (`1-c-03`) are **not** the GitHub repo ids
    (`1-a-3`), and zero-padding a repo id silently points at a different task. 4 of 5 items first
    showed the wrong videos. The real mapping was recovered by first-frame matching (0.96–1.00):
    wk/046=`1-c-03`, hc/001=`2-a-02`, lr/099=`3-c-24`, lr/064=`3-b-27`, ib/066=`4-c-10`.
- **Follow-up, same day: planner v2** (`--planner v2`, `plan_v2.json`, arm `plan2`).
  - **Owner feedback on v1.** The forced static camera lost objects that leave the frame (wk/046's
    fall happens off-screen), and v1 clips were slow, with 2–10× less motion than raw.
    Motion = mean absolute frame-to-frame change at 64×36, 8 fps; raw / v1 were wk 6.1/0.6,
    hc 10.5/1.9, lr099 7.0/1.5, lr064 7.8/2.7, ib 4.8/2.9.
  - **v2 changes.**
    - Camera chosen per task: static only if everything stays in frame, otherwise one smooth
      tilt/pan/follow, never a cut.
    - The complete process at real-time speed: first change within 1 s, time-lapse for slow
      processes, outcome by 6.5 s, hold ≤ 1 s.
    - A hand is shown when a person must act.
    - The planner reads a 960×540 JPEG.
  - **v2 motion.** wk 6.3, hc 4.2, lr099 3.6, lr064 2.2, ib 3.2.
    - wk/046 tilts down and shows the landing, but a second ball appears near the end.
    - lr/099 has a hand pouring and finishes by ~4 s, but the empty beaker still refills.
    - lr/064 writes and boxes all three values by ~6 s.
    - ib/066 regressed: the bag stays off the bench, the pencil hangs in the air, and the
      planner misread one item as an eraser.
  - All 5 v2 calls succeeded on the first try (34–226 s).
- **Caveats.** n=1 draw per arm. In the plan arms the planner does the reasoning, so read them as
  planner + Omni. No QA scoring yet.
- **Artifacts.**
  - Code: `scripts/worldreasonbench/omni_wrb.py` (plan + generate) and `omni_page.py` (page);
    `omni_client.py` is copied from `natural-omni-photoreal` @ f080325.
  - Outputs: `outputs/wrb-omni/<item>/{first_frame.png,plan.json,raw.mp4,plan.mp4,*.log.json}`;
    reference videos in `outputs/wrb-omni/refs/`.
  - Page: https://claude.ai/artifact/Wj8s7LRkiwTyxuJEtSqNbH
  - Research inputs: `outputs/external-benchmarks/worldreasonbench/`.
  - Local Mac only; no cluster pods.

## 2026-09-11 — VBVR-Natural: complete Omni archive ranked for transfer and trajectory fidelity

- **Scope:** 180 saved original Omni generations + 2 local derivatives reviewed across 12 families; 176 full-sequence originals enter the main ranking. Four partial G-12 probes and the derivatives are separate. All seeds/retries are retained; 47 requests without saved video are inventoried separately. One original source instance per family.
- **Outcome:** audited family/configuration-balanced index: natural reference + abstract video **31.43** (125 clips, 12 families), rendered video only **28.75** (5/5), abstract frame + abstract video **27.26** (14/6), composited natural video + polish **26.67** (9/5), natural reference + rendered video **18.75** (5/5). On the five shared original families, the order is rendered-only 28.75, composited polish 26.67, natural-reference/abstract 25.00, abstract-frame/abstract 23.33, natural-reference/rendered 18.75. The single-family natural-selector second pass scores 49.22 and is not a general winner.
- **Criterion:** independent 1–5 ratings for domain appearance, initial state, actual final state, ordered trajectory and coherence; index = 100 × (D−1)/4 × (min(I,F,T,C)−1)/4. Same route/events/extent required; speed and hold differences allowed. This is an ordinal comparative index, not a calibrated pass probability or the previous acceptance gate.
- **Evidence and audits:** 364 completed Gemini 3.1 Pro Preview calls with generation prompts/method labels hidden; all 19,656 frames decode. 44 assistant visual spot audits correct 25 videos; all-five-≥4 candidates decrease from 48 to **36/176**, with raw judgments preserved. Robot scale/pickup errors, domino counts/propagation, fixed-camera object rotation and numeric scale corruption are recurring defects. No independent human calibration or release certification is claimed.
- **Validation:** 48 repository tests and lint pass; all candidate/reference and frozen source-snapshot hashes verified; 0 unresolved API errors/unscorable outputs. Supplemental ordered-curve tracking measures 15/43 attempted G-22/O-32/O-62 clips; ambiguity remains unresolved and does not silently alter primary scores. Exact configurations reused under different run labels are canonicalized in recipe summaries.
- **Artifacts:** `src/think_gen/omni_ranking/`, `scripts/eval/{measure_omni_trajectories,finalize_omni_method_ranking}.py`, `docs/omni-method-ranking-{protocol,results-2026-09-11}.md`, and `outputs/analysis/omni-method-ranking-20260911-final/` (audited CSV/report, raw results, comparison frames, source snapshot, validation provenance).

## 2026-09-10 — VBVR-Natural: video acceptance pilot over the 72-video Omni gallery

- **Outcome:** 1 provisional PASS, 55 FAIL, 16 REVIEW; 72/72 complete model reviews, 0 unresolved API/measurement errors. A supplementary audit disputes clip 072's missing-wall explanation; it joins the 16 REVIEWs in a 17-clip manual-review queue, without overwriting raw model verdicts. All 9,208 frames decode. Cohort = 70 originals + 2 corrected derivatives, already selected by the gallery.
- **Method:** protocol `video-acceptance-v2.1`; independent first/last image inventory, candidate-only quality rubric, reference task comparison, and local endpoint/color/angle checks. Intended generation prompts and old verdicts are excluded. All four quality scores must be ≥4, with no mandatory gate failure. G-12/O-39 lack a calibrated path certificate and cannot pass on a VLM claim alone.
- **Finding:** clip 008 exposed an initial false PASS (two robots, seven papers, off-goal ending); image inventories now veto it. Clip 054's red ray needed wood/background separation and measures ~8.1° against 3.93°. Clip 052 is the provisional PASS: all quality scores 4, terminal ΔE00 0.54–0.97, checked against its initial/final images and measured midpoint.
- **Validation:** 32 repository tests; 5/5 numeric control expectations; saved-snapshot replay. Human precision/recall calibration remains unmeasured, so no release certification. Network failures were recovered using preserved caches and an explicit six-attempt lifetime cap.
- **Artifacts:** `src/think_gen/verification/`, `docs/video-acceptance-results-2026-09-10.md`, and `outputs/analysis/video-acceptance-20260910-final/` (per-video evidence, CSV, pass/review/fail manifests, exact source snapshot).


<!-- Template
## 2026-09-10 — v7 built and published: checklist fixes on top of v6 (21 families, 20,380 prompts)

- **What.** Owner approved the full v7 candidate list from the desk pass ("make the fixes and re-upload"). 21 rule files in `scripts/data/review_edits_v7/`, applied to v6 by `apply_review_edits_v6.py` (extended: `allow_unchanged_rows` for the G-27 hygiene fix; publisher gained `--message`). 5 defect repairs (G-45 1000/1000 stray periods, O-7 998/1000 "a unknown", O-8 answer-slot wording, G-27 422 stranded articles, plus O-1's process clause), 11 principle-2 restorations (G-46 G-133 G-134 O-4 O-13 O-14 O-21 O-23 O-24 O-29 O-31), 2 well-posedness ADDs (G-12 leg convention — verified in the local generator; G-51 "The colors repeat in a fixed cycle."), 3 leak/echo removals (O-12 narrative + color_NNN ids, O-75 level list, O-45 rule-type name).
- **Verified.** 99,958 rows, keys identical to v6, changes confined to the 21 families, 0 refused, 0 new mechanical defects, max 666 chars. sha `11a7a6b8d34bbc28b16e62e3b1128ce9d47a251c6982918428f8e5b511dfe434`. O-1 correction: its "article defects" were scan false positives on "an RGB"; the RGB triples are the leak and are measured NOT frame-legible → GENERATOR_CHANGE, restoration only.
- **Artifacts.** Local `outputs/v7/{metadata.csv,edit_report_v7.json,hf/}`; PVC `/outputs/vbvr-v7/Wan2.2-TI2V-5B/metadata.csv` (sha verified); HF `Kkuntal990/vbvr-thinkgen` commit `0957bfa0` and `xvreason/vbvr-thinkgen` commit `d936c11f` — `main` = tag `v7`, tags `v6`/`v5` kept; revert = `hf download <repo> metadata.csv --repo-type dataset --revision v6`. Rule files + script changes are uncommitted in the working tree.
- **Not yet measured.** `blind_ab` A=v6 B=v7 (two draws, live controls G-2 G-14 G-34 G-26 O-19, sighted arm as guard; O-53 rides along for B15); training A/B on the same GPU type. O-45's removal carries an n=1 prior of an In-Domain cost (0.960→0.806 in the reorg arm) — watch it.

## 2026-09-10 — v6 desk pass: the reasoning-prompt checklist over all 100 families; v7 candidate list

- **Question.** Working on top of v6 (sha `9049cdac…`, verified intact on both HF repos; nothing pushed to xvreason after our publish), apply `docs/reasoning-prompt-checklist.md` (D0 + A1–A6 + B1–B5) to every family and derive v7.
- **Result.** ALREADY_GOOD 19 · NO_REASONING_TO_INDUCE 53 · NEEDS_EDIT 21 · GENERATOR_CHANGE 4 (G-11, O-18, O-44, O-52) · UNVERIFIED 3 (G-41, G-165, O-53). Gate failures on v6: A5 18 · A4 17 (10 unverified tie-breaks) · A6 7 · A3 5 · A2 4 · A1 1. Only 8 families change state on "is reasoning possible" (O-1, O-7, O-12, O-75, G-12, G-51, O-24, O-45); the rest of v7 is defect repair + principle-2 restoration.
- **Measured defects nobody had seen (single-sample review misses template-wide breakage):** G-45 `"Find the. Blue key … matching. Blue door."` in 1000/1000 rows + process clause deleted (bench ID); O-7 `"a unknown … becomes a unknown …"` 998/1000 (reorg colour map failed; the 2 good rows leak the answer, blind 0.867); O-1 998 article defects + 106 "black/dark"; G-27 517 article defects. Reorg dropped "step by step"/invariant/"stop when" 100%→0% in G-45 G-46 G-133 G-134 O-1 O-4 O-8 O-23 O-24 O-29 O-31.
- **v6 edit audit:** 28/30 clean. O-8 B16 "at position C" names the given slot (answer is "?"), all rows. O-53 B15 deleted the time although legibility measured NEEDED on two draws (sighted 0.61/0.48) — the sighted arm of blind_ab v5→v6 is the guard; revert if it collapses.
- **A4 evidence:** G-12 generator (local clone) renders legs horizontal-first then vertical, takes first-found equal-cost reward order, no uniqueness filter → leg convention stateable; 9 other path families UNVERIFIED. **Generators are gone from GitHub** (VBVR-DataFactory 0 public repos; all 404) — regeneration-based data levers must be re-costed.
- **Method note.** Workflow `wf_1b504a5e-9be` hit the session cap after 9 gate rows; the other 91 were judged by hand from the same packets; referee layer NOT run (resume from cache). Deliverable: "v6 Desk Pass" artifact; `docs/v6-desk-pass.md`; `outputs/analysis/deskpass_v6/`.
- **Next:** owner sign-off on O-8, O-21, O-29, G-51, O-45, O-53, O-12, O-75 → build v7 (tiers 1–2 first) with `apply_review_edits_v6.py` + `scripts/data/review_edits_v7/` → resume referees → `blind_ab` A=v6 B=v7 two draws with live controls → recover leg conventions from GT videos for the unverified path families.

## YYYY-MM-DD — <run name>

- **Goal:**
- **Config:** model, framework, key flags (diffs from prior run only)
- **Artifacts:** `/outputs/checkpoints/<run>/`, wandb `<url>`, `k8s/<job>.yaml`, commit `<sha>`
- **Metrics:**
- **Result:** worked / failed + root cause
-->

## 2026-09-08 — VBVR ThinkGen **v6** prompts: owner review applied to 30 families / 30,000 prompts; published to HF under tags `v5`/`v6`

- **Goal:** apply the owner's per-family review of the v5 snapshot (`outputs/v6/review.md`): Part A = 14 fixes to already-revised families, Part B = 16 first-time trims of untouched families. No training run.
- **What changed (30 families, 1,000 rows each, verified 30,000/99,958 rows differ, zero rows outside the 30 families):**
  - **Restored task-process clauses** the earlier passes had deleted: "with a red circle and show the full process step by step" (G-131), "following the law of reflection" (G-35, G-48), "and show the full trajectory step by step" (G-48), "showing the complete movement process step by step" (G-44, G-41), "following elastic collision physics" (O-15); "colored" (G-16); the symbol-type word "letter/number/geometric/colored/mixed" recovered per row from the ORIGINAL prompt (O-3).
  - **Further trims** on revised families: G-44 scene description, G-49/G-50 parenthetical glosses, O-25 "This is a LEGO assembly step.", O-36 three clauses across all 24 paraphrase templates, O-3 two restatement sentences, O-45 layout sentence, G-22 "one on the left and one on the right".
  - **First-time trims** (Part B): G-132 (rewritten to the G-131 form), G-158, G-17 ("an agent"), G-194, G-26 (colour sentence dropped), G-29 (chart title + axis labels across 12 templates), G-31, G-32, G-3, G-4, O-32, O-33, O-44, O-52 (direction list across 396 variants), O-53 (clock time), O-8 (rule + shape names replaced by "Generate the corresponding shape at position C gradually.").
  - **Editor-class typo fixes beyond the reviewer's comment (flag for veto):** O-15 "2th/3th"→"2nd/3rd" (399 rows), G-41 "a yellow. Pac-Man"→"a yellow Pac-Man" (1,000), O-45 "a arithmetic"→"an arithmetic" (24) and one "element.)." scar (1), O-53 "after 1 hours"→"after 1 hour" (34).
- **SCOPE-RULE NOTE:** 7 of the 14 "v5 revisions" the review corrects are **VBVR-Reorganized's** rewrites, not ours (G-131, G-35, G-44, G-48, O-15, O-45, G-41). v6 therefore edits reorg-rewritten families for the first time, at the owner's explicit direction; the 2026-08-19 "never edit a reorg family" rule is superseded for these seven.
- **G-26 data check (reviewer's suspicion confirmed family-wide):** nearest-named-colour match between the prompt's two colour words and the generator RGB params is **0.7 % of rows (both words), 8 % per word**; a forgiving hue-bucket mapping reaches 22.8 % vs a 12.7 % shuffled null. The colour sentence was wrong far more often than right; dropping it is the correct fix.
- **Method:** `scripts/data/apply_review_edits_v6.py` + one regex rule file per family in `scripts/data/review_edits_v6/` (all-rules-must-match, every row must change, must-be-absent/present guards, mechanical-defect scan; a family that fails any is refused). Rules designed by one agent per family and independently refuted by a second agent reading every post-edit template (30/30 pass, no fix rounds). Reviewed samples reproduce the reviewer's Proposed text byte-for-byte in all 30 items. Max prompt 666 chars.
- **Not restored on purpose (matches Proposed text; owner may want otherwise):** G-44 "along the unique tree path", G-48 "Follow this unique trajectory" + the reflection-angle parenthetical, G-35 the same parenthetical. O-8's replacement says "at position C" per the reviewer's wording though the intent is the "?" slot.
- **Artifacts:** HF `Kkuntal990/vbvr-thinkgen` and `xvreason/vbvr-thinkgen` — `main` = tag **`v6`** (metadata sha `9049cdac…`), previous prompts under tag **`v5`** (`a8f156b0…`); revert = `hf download <repo> metadata.csv --repo-type dataset --revision v5`. PVC `/outputs/vbvr-v6/Wan2.2-TI2V-5B/metadata.csv` (v5 untouched). Report `outputs/v6/edit_report_v6.json`, workflow verdicts `outputs/v6/workflow_summary.json`. Publisher `scripts/data/publish_hf_snapshot.py`; Hub-to-org mirror `scripts/data/mirror_hf_dataset.py`.
- **Next:** blind_ab acceptance (arm A = v5, arm B = v6) with byte-identical control families, then the paired training A/B on the same GPU type.

## 2026-08-02 — CONTROL (matched prompts): Knowledge does NOT recover → the rewrite is a real trade, not a mismatch artifact

- **Question this answers.** The stock-prompt eval left the Knowledge collapse confounded: reorg-trained model, stock-prompt bench. So we re-scored the SAME checkpoint (`step-24990`) on the SAME 500 samples and SAME ground truth, swapping only the prompts to VBVR-Reorganized's own test prompts.

  | Run | ID | OOD | **Overall** | **Knowledge** |
  |---|---|---|---|---|
  | 5B LoRA, orig train / stock bench (baseline) | 0.6631 | 0.4778 | **0.5704** | 0.5212 |
  | 5B LoRA, reorg train / stock bench | 0.6030 | 0.4549 | 0.5289 | 0.3332 |
  | **5B LoRA, reorg train / reorg bench (control)** | 0.5779 | **0.5142** | 0.5461 | **0.3164** |

- **VERDICT: Knowledge does not recover.** 0.3332 → 0.3164 with matched prompts — slightly *worse*, not better. So the −0.19 Knowledge drop is **genuine capability loss**, not a train/test prompt-distribution artifact. Stripping law names, transformation scripts and answer-leaking sentences removes information those tasks are scored on, and the model cannot recover it from the image alone. Hypothesis (b) from the previous entry is refuted.
- **The rewrite is a TRADE, not simply harmful.** Matched prompts move the categories in opposite directions:

  | Category | stock bench | reorg bench | Δ |
  |---|---|---|---|
  | **Out-of-Domain** | 0.4549 | **0.5142** | **+0.0593 (+13.0%)** |
  | Perception | 0.4363 | 0.4802 | +0.0439 |
  | Transformation | 0.5528 | 0.5871 | +0.0343 |
  | Spatiality | 0.5893 | 0.6178 | +0.0285 |
  | Abstraction | 0.7140 | 0.6956 | −0.0184 |
  | **Knowledge** | 0.3332 | **0.3164** | **−0.0168** |
  | In-Domain | 0.6030 | 0.5779 | −0.0251 |

  **OOD 0.5142 is the best out-of-domain score any of our 5B runs has produced** — +7.6% over the 0.5704 baseline's 0.4778, and effectively tied with the A14B dual-LoRA's 0.5126 at ~3× fewer active params. Meanwhile In-Domain falls 12.8% below baseline. That is exactly the shape you would predict if removing the solution scaffolding forces the model to generalize rather than pattern-match the stated recipe: it transfers better to unseen generators and is worse at the in-domain tasks whose prompts used to hand it the rule.
- **Net:** Overall 0.5461 still trails the 0.5704 baseline by −4.3%, so on the headline metric the rewrite does not pay for itself — but the aggregate hides that it buys the single best OOD number we have while sacrificing Knowledge and In-Domain. Whether that trade is worth taking depends on whether the project values generalization over benchmark Overall.
- **CAVEAT (unchanged, and it bounds the conclusion):** the reorganized test prompts are the *training generator* template rewritten, NOT leak-stripped versions of the bench's terser prompts (448/500 differ, none whitespace-only, while only 134/540 have `prompt != prompt_original`). So this control varies leak content AND prompt style together. It settles "broken vs mismatched" but does not isolate the leak-strip. The clean separation is one more eval: `prepare_vbvr_reorg_bench.py --use-original` builds the same-template, leaks-restored prompt set.
- **Verification before scoring:** 500/500 videos, 4/4 shards, and every shard logged `0 fell back to bench prompt.txt` — so no sample was silently scored against a stock prompt. Sound by construction too: a pod that could not parse `--prompts-csv` died at arg-parse and produced zero videos.
- **Infra notes:** ran 4×A100 (1 cpu / 48Gi per shard — inference needs neither training's 12 cpu / 256Gi, and 64Gi was excluding 5 nodes with "Insufficient memory"; 32Gi is the known-bad floor per commit c4f9f05). Generation survived a mid-run migration H100 → A100 → H100 → A100 with all 203 completed videos reused each time. Root cause of the crash-loop in between: the SHARED `/outputs/think-gen-src` was re-staged by a concurrent oracle-plan-ceiling run whose harness takes `--prompt-map`, so our `--prompts-csv` shards died on arg-parse — fixed by `--src-dir` for isolated staging. A100 scheduling was misdiagnosed as contention at one point; the pods had in fact scheduled and died on that arg error.
- **Artifacts:** `/outputs/eval/reorg-lora-s24990-rp/`, scores `/outputs/eval/reorg-lora-s24990-rp.results.log`; prompt set `/outputs/vbvr-reorg/bench_prompts.csv` (+`.report.json`), built by `scripts/data/prepare_vbvr_reorg_bench.py`; commits `cdb2e00`, `1604a0d`, `9402f53`, `eed8f1a`.

## 2026-08-01 — VBVR-Reorganized LoRA: VBVR-Bench `mean_score` — **0.5289** (−7.3% vs the matched 0.5704), and it is almost entirely one category

- **Result (500 samples, stock VBVR-Bench, native-res protocol, `step-24990`):** the prompt-rewrite run scores **BELOW** the matched original-prompt baseline.

  | Run (identical training config, 100k, 1 epoch) | In-Domain | Out-of-Domain | **Overall** |
  |---|---|---|---|
  | 5B LoRA r32, **original** VBVR prompts | 0.6631 | 0.4778 | **0.5704** |
  | 5B LoRA r32, **VBVR-Reorganized** prompts | 0.6030 | 0.4549 | **0.5289** |
  | Δ | −0.0601 (−9.1%) | −0.0229 (−4.8%) | **−0.0415 (−7.3%)** |

- **The whole effect is Knowledge.** Per category (reorg vs original):

  | Category | Reorg | Original | Δ |
  |---|---|---|---|
  | **Knowledge** | 0.3332 | 0.5212 | **−0.1880 (−36.1%)** |
  | Perception | 0.4363 | 0.4822 | −0.0459 (−9.5%) |
  | Transformation | 0.5528 | 0.5714 | −0.0186 (−3.3%) |
  | Spatiality | 0.5893 | 0.5957 | −0.0064 (−1.1%) |
  | Abstraction | **0.7140** | 0.7003 | **+0.0137 (+2.0%)** |

  Four of five categories move by ≤0.046 and Abstraction actually **improves**. Knowledge alone falls off a cliff, and on its own accounts for roughly the entire Overall gap. That is mechanistically what the rewrite does: the PR rules strip law names, transformation scripts and answer-leaking sentences (families D_PHYSICS, C_ANALOGY, E_OUTCOME_NARRATIVE) — i.e. exactly the knowledge scaffolding Knowledge-category tasks are scored on.
- **CONFOUND — this is not yet a verdict on the rewrite.** The model trained on *rewritten* prompts but was scored against *stock* bench prompts, which still contain the leak phrases. So the Knowledge collapse has two candidate explanations that this run cannot separate: (a) the rewrite genuinely destroys knowledge-task capability, or (b) it is a train/test prompt-distribution mismatch — the model never saw "Snell's law"-style phrasing in training, so those tokens are OOD at eval. **Decisive control:** re-score this same checkpoint against the *reorganized* test prompts (`parquet/test_{in_domain,out_of_domain}.parquet`, ~210 MB, not yet downloaded). If Knowledge recovers, it is mismatch; if it stays ~0.33, the rewrite is genuinely harmful.
- **Cross-reference worth noting:** the vlm-cond `s_P` sweep RCA logged damage of the same shape and nearly the same magnitude — ID-only, Knowledge ≈ −0.18. Two unrelated interventions that shift the *conditioning-text distribution* away from what the bench expects both crater Knowledge by ~0.19 while leaving Spatiality/Abstraction near-flat. That points at Knowledge being the category most sensitive to prompt-distribution shift, rather than at anything specific to either intervention.
- **Eval config:** 4×H100 shards (1 GPU each, 2 cpu / 64Gi — inference needs none of training's 12 cpu / 256Gi), native first-frame res + GT frame count, `max_pixels=0`, LoRA fused at alpha 1.0. Gen ~3h05m, balanced 125/shard, **500/500 videos, 4/4 shards, 0 failures**; all outputs verified structurally sound (every sub-10 KB file carries a valid `moov` atom — they are small because those OOD symbol tasks are near-static, and their GTs are small too).
- **Two eval-path bugs found and fixed:** (1) the scorer cloned VBVR-EvalKit from GitHub at runtime, but Nautilus nodes cannot reach github.com — the clone timed out after ~133 s and killed the job (exit 128) **twice, after generation had already spent its GPU time**; it now prefers the PVC-staged `/outputs/tools/VBVR-EvalKit` and only clones as a fallback. (2) `--score-only` does not inherit `--shards`, so it defaulted to 8 and blocked on `.done.shard*` markers that could never appear — a silent 12-hour timeout, not an error. Worked around by passing `--shards 4`; the launcher should infer the count from the markers on disk.
- **Artifacts:** eval videos `/outputs/eval/reorg-lora-s24990/`, scores `/outputs/eval/reorg-lora-s24990.results.log`; `k8s/job-vbvr-eval-gen.yaml` (+`--gpu-type h100`), `k8s/job-vbvr-eval-score.yaml`, `scripts/eval/launch_vbvr_eval.sh`; commit `987434a`.

## 2026-07-31 — VBVR-Reorganized LoRA (matched prompts-only A/B vs the 0.5704 baseline) — training run

- **Goal:** second baseline on `May-apple/VBVR-Reorganized`, a prompts-only derivative of VBVR that splits tasks into Pure_Reasoning (PR) / Instruction_Following (IF) and rewrites PR prompts to strip reasoning-leak choreography. Held every training hyperparameter identical to the 5B LoRA r32 baseline so the delta isolates the prompt rewrite.
- **Data — zero download (the key finding):** the dataset's media are **hardlinks into the original VBVR** (byte-identical clips already on our PVC) and its `csvs/new_prompts_all.csv` is **already** our DiffSynth `video,prompt` format, with paths equal to ours modulo an `extracted/` prefix. So the advertised ~370 GB of parquet is entirely redundant; only the ~1.1 GB of CSVs was fetched. `scripts/data/prepare_vbvr_reorg.py` joins the new prompts onto the **existing** 99,958-clip list rather than re-deriving a subset, so clips/order/per-generator balance match the baseline exactly. Join: **99,958/99,958, 0 unmatched**; changed prompts **IF 0/53,000 (0.0%)**, **PR 27,719/46,958 (59.0%)** over 29 of 100 generators. The 4 paired-variant generators (G-21B/G-36B/O-18B/O-19B) are parquet-only and absent from the CSVs, so coverage is exactly our 100 generators.
- **Config:** identical to `job-wan-ti2v-5b-lora.yaml` — TI2V-5B, LoRA r32 (`q,k,v,o,ffn.0,ffn.2`), lr 1e-4, 384²/209, ZeRO-2, 1 epoch, grad-accum 1, `save_steps 1000`. Only `DATASET_METADATA_PATH` + `OUTPUT_PATH` differ. **Infra diffs:** 4×**H100** (`opportunistic`; the A100 budget was held by plan-text/judge-plan-text) and host RAM **256Gi/288Gi** (see OOM below).
- **Training result:** **COMPLETE — 24,990/24,990 steps**, `step-24990.safetensors` (161,287,952 B, same shape as the baseline adapter), 25 adapters. Throughput **p50 1.04 s/it** on H100 vs **1.58 s/it** on A100 (~1.5×). Survived **2 preemptions**, both recovered by the clean-resume patch (`RESUMED global_step=` ×2) — the first organic validation of that path on this job.
- **What failed + root cause (four independent gates, all infra):**
  1. **`transformers 5.14.1` vs torch 2.4.0** — unpinned pip resolved a v5 release that imports `DTensor` from the *public* `torch.distributed.tensor` (torch ≥2.5 only). All 4 ranks died before step 0, 5 crash-loop retries. Fix: `pip install "transformers<5"` before the DiffSynth install + a fail-fast import smoke test. **Every other manifest in the repo is latently broken the same way** (unpinned installs) — not yet ported.
  2. **`Insufficient cpu` on all 3 usable H100 nodes** — a 24-cpu *request* didn't fit. The NRP dashboard shows **utilization**; the scheduler bin-packs **requests** against **allocatable** (68, not 72). Reverting to the baseline's cpu 12 scheduled it in ~14 s. Diagnose via the `PodScheduled` **condition** (full message), not the Event (truncated at 1024 chars).
  3. **Nautilus account-level low-utilization webhook** denied *all* new jobs while plan-text pods used ~13% of a 12-cpu request; cleared on its own. Plus a `limit/request ratio ≤ 1.2` policy. Probe both with `kubectl apply --dry-run=server` on a *renamed* copy (runs webhooks, creates nothing).
  4. **OOMKilled (137) in `accelerator.load_state`** — the 44 GB `accelerate_state` is **43 GB of `mp_rank_00_model_states.pt` (the frozen 5B base)** vs 231 MB/rank of actual LoRA optimizer state; 4 ranks each reading that 43 GB blew past 160Gi. Fixed by 160→256Gi (same as A14B commit `b02ac3f`). **Note this path was never exercised by the A100 baseline** — it finished in one shot, so the first preemption exposed a latent bug.
- **Process error (mine, worth not repeating):** I deleted a pod that was **96% done (step 24,000/24,990)** while switching lanes, acting on a state snapshot taken hours earlier without re-checking immediately before the destructive step. Clean-resume capped the loss at ≤990 steps, but the rule stands: re-verify live pod state right before touching a job. The lane-switch rationale ("2 preemptions in 5h") was also drawn from an unrepresentative early window — the same lane then ran 6.5 h uninterrupted.
- **Result:** training done. Scored 2026-08-01 on stock VBVR-Bench -> **Overall 0.5289** (see the entry above).
- **Artifacts:** `k8s/job-wan-ti2v-5b-lora-reorg.yaml`, `scripts/data/prepare_vbvr_reorg.py` (+ `tests/test_prepare_vbvr_reorg.py`); data `/outputs/vbvr-reorg/{csvs,Wan2.2-TI2V-5B/metadata.csv,Wan2.2-TI2V-5B/metadata.report.json}`; checkpoints `/outputs/checkpoints/wan22-ti2v5b-vbvr-reorg-100k-lora/step-24990.safetensors`; wandb `sccn/think-get` (final segment `1s5vd7v2`); commits `bb8d578`→`e7d21a3`.

## 2026-07-09 — In-house Wan2.2-I2V-A14B dual-expert LoRA: VBVR-Bench `mean_score` (vs paper's matched-100k comparator)

- **Goal:** train the paper's own base model (A14B, 27B total/14B active MoE) on our identical balanced 100k VBVR data + native-res eval protocol, as a same-data-budget cross-check against our 5B results and the paper's Table-4 matched-100k number (0.623).
- **Config:** Wan2.2-I2V-A14B, timestep-split MoE — **two independent LoRA jobs**, no shared gradient: high-noise expert (`pipe.dit`, boundary [0,0.358]) and low-noise expert (`pipe.dit2`, [0.358,1]), each its own `k8s/job-wan-a14b-lora-{high,low}.yaml`, 4×A100 ZeRO-2, same 100k metadata.csv, lr/schedule matching the 5B LoRA recipe. Adapter-based checkpointing (`--lora_checkpoint` + `global_step.json` + `skip_first_batches`), trained to **step-24990** (survived a mid-run cephfs cluster-wide outage via adapter-resume).
- **Eval:** native-res 8-shard generation (pivoted A6000→**A100-80GB** mid-run — both 14B experts fit without OOM-skip and ~2× the compute; `k8s/job-wan-a14b-eval-gen.yaml`), then CPU-only VBVR-EvalKit scorer (`k8s/job-vbvr-eval-score.yaml`, launched **manually** after gen hit 8/8 `Complete`, per owner instruction to not reserve GPUs while gen is still running).
- **Metrics (500 samples, step-24990):**

  | Model | In-Domain (250) | Out-of-Domain (250) | **Overall** |
  |---|---|---|---|
  | A14B dual-expert LoRA (ours, 100k) | 0.6352 | 0.5126 | **0.5739** |
  | 5B LoRA r32 (ours, 100k) | 0.6631 | 0.4778 | **0.5704** |
  | 5B full-FT (ours, 100k) | 0.6594 | 0.4677 | **0.5636** |
  | A14B-LoRA, paper Table 4 @100k | 0.701 | 0.545 | **0.623** |

  By category: Abstraction 0.6949, Spatiality 0.6930, Transformation 0.5596, Perception 0.5533, Knowledge 0.3293.
- **Result:** our A14B dual-expert LoRA (0.5739) essentially **ties our own 5B LoRA (0.5704)** — only +0.6% relative despite ~3× the active params — and lands **~7.9% relative below** the paper's matched-100k A14B-LoRA (0.623), despite matching data budget and following the same dual-expert recipe. So at 100k, model scale (5B→14B-active) buys almost nothing on this benchmark for either of us, and our training/eval pipeline (independent per-expert LoRA, no shared optimizer step) underperforms the paper's joint training by a real margin — worth investigating (joint high/low step-sync? LoRA rank/alpha? data-order/repeat differences?) before reading too much into the model-scale conclusion.
- **Artifacts:** `k8s/job-wan-a14b-lora-{high,low}.yaml`, `k8s/job-wan-a14b-eval-gen.yaml`, `k8s/job-vbvr-eval-score.yaml`, `scripts/eval/launch_vbvr_eval.sh --a14b`; checkpoints `/outputs/checkpoints/wan22-a14b-vbvr-100k-{high,low}-lora/step-24990.safetensors`; eval videos `/outputs/eval/a14b-vbvr-100k/`; results `/outputs/eval/a14b-vbvr-100k.results.log`.

## 2026-06-20 — Phase 5 COMPLETE: base vs full-FT vs LoRA VBVR-Bench `mean_score` (the baseline result)

- **The measured baseline (milestone hit).** Wan2.2-TI2V-5B on the balanced 100k VBVR, native-res leaderboard protocol, 500 samples (ID 250 / OOD 250):

  | Model | In-Domain | Out-of-Domain | **Overall** | vs base |
  |---|---|---|---|---|
  | base (zero-shot) | 0.3339 | 0.2572 | **0.2955** | — |
  | full-FT (step-24990) | 0.6594 | 0.4677 | **0.5636** | +90.7% |
  | LoRA r32 (step-24990) | 0.6631 | 0.4778 | **0.5704** | +93.0% |

- **LoRA ≈ full-FT, LoRA nominally ahead.** rank-32 LoRA (**161 MB** adapter, frozen 5B base) **0.5704** vs full-FT (**9.3 GB**) **0.5636** — +0.007 Overall, LoRA ahead on BOTH ID and OOD. Effectively a tie, with LoRA the cheaper-to-train/store/serve winner ⇒ clean SFT base for the planned RL stage. Per-category: LoRA wins **Transformation (0.571 vs 0.493)** + Abstraction (0.700 vs 0.684) + Knowledge; full-FT wins Spatiality (0.630 vs 0.596) + Perception (0.516 vs 0.482).
- **Fair comparator = the A14B paper's data-scale ablation (Table 4), NOT the 0.685 full-data SOTA.** A14B-LoRA **@100k = 0.623** (ID 0.701, OOD 0.545); our 5B (~0.57) reaches **~91% of the A14B-LoRA at the SAME 100k budget with ~3× fewer active params** (5B vs 14B-active). 0.685 is the 500k full-data ceiling (data-advantaged, ~10× our data — not a matched comparator). Our 0K→100k relative jump (+90–93%) exceeds the paper's A14B 0K→100k (0.371→0.623, +68%) since our base starts lower.
- **Eval mechanics + a fixed infra trap.** Sharded 8×A6000 native-res gen (`scripts/eval/launch_vbvr_eval.sh` → `job-vbvr-eval-gen.yaml`), then VBVR-EvalKit scoring. The K8s score-Jobs kept scheduling onto the wedged **`alveo.sdsu.edu`** cephfs node (`FailedMount` → `Init:0/1` for ~8h, never trips backoffLimit), so scoring was run on the **helper pod** `think-gen-jupyter`; rendered score jobs got a nodeAffinity excluding `alveo` + `k8s-chase-ci-05`. EvalKit cloned to **`/outputs/tools/VBVR-EvalKit`** (pre-staged → kills the runtime-clone fragility, the prior TODO).
- **Artifacts:** `/outputs/eval/ti2v5b-{base-native-full,fullft-24990-native,lora-100k}/` + `*.results.log`; checkpoints `/outputs/checkpoints/wan22-ti2v5b-vbvr-100k{,-lora}/step-24990.safetensors` (full-FT pruned to 3 milestones: step-12500/20000/24990); wandb `sccn/think-get`; commit `32541c6` (LoRA path).
- **Result:** ✅ **Baseline established + measured.** Fine-tuning (either method) ~doubles the 5B base on VBVR-Bench; rank-32 LoRA matches full-FT at a fraction of the cost. Unblocks the project thesis (VLM→WAN conditioning, then VideoRLVR-style RL on this same base).

## 2026-06-19 — Base TI2V-5B VBVR-Bench `mean_score` (native res, leaderboard-protocol)

- **Goal:** first leaderboard-comparable **base** (zero-shot) `mean_score` with the corrected native-res harness — the number Phase 5's fine-tuned ckpt must beat. Supersedes the 0.1478 stretched probe AND a discarded 512²-capped run.
- **Config:** Wan2.2-TI2V-5B **base** (`DIT_PATH=""`), generate at **full native res** (`MAX_PIXELS=0`, up to 1024²) + GT frame count, seed 1, standard Wan negative prompt, fps 16, tiled, offload, 50 denoise steps (pipeline default = authors'). Sharded **8×(1-A6000) Indexed Job** → score with VBVR-EvalKit `run_evaluation.py` (`task_specific_only` → per-task rule score, flat per-sample mean).
- **Metrics (500 samples):** **In-Domain 0.3339 (250) · Out-of-Domain 0.2572 (250) · Overall 0.2955 (500).** Anchors: A14B base zero-shot 0.371; VBVR-Wan2.2 A14B-LoRA fine-tuned 0.685; Human 0.974. Sane — below the larger A14B base (5B vs 27B/14B-active), ID>OOD as expected.
- **Artifacts:** `/outputs/eval/ti2v5b-base-native-full/` (500 mp4) + `…-full.results.log`; formalized manifests `k8s/job-vbvr-eval-{gen,score}.yaml` + `scripts/eval/launch_vbvr_eval.sh` (commits `3e21fed`, `c4f9f05`).
- **What worked / failed + root cause:**
  - Native 1024² **fits the 46 GB A6000 with offload** (probe-verified); ~5m20s/video for 1024²/61f; ~46 GPU-h for 500 → 8-way shard ≈ done in a few h.
  - **OOM:** 5/8 shards OOMKilled at 32 Gi on the heaviest 1024²×~200-frame samples (peak just past 32 Gi *after* VAE decode) → bumped per-shard mem to **64 Gi** (`c4f9f05`); resume skipped the 124 already done; zero OOM after.
  - **SIGPIPE:** `find|head` under `set -o pipefail` aborted the old single-pod eval *before* scoring (only bites when >5 files exist) → fixed `(…|head)||true`.
  - **Per-node infra flakes (scoring):** `alveo.sdsu.edu` = wedged rook-cephfs mount (`FailedMount`); `k8s-chase-ci-05` = blocked GitHub egress (hung on `git clone EvalKit`). Fixed by pinning scoring to a proven gen node (mounts PVC + reaches GitHub). TODO: pre-stage EvalKit to the PVC to kill the runtime-clone fragility for Phase 5.
- **Result:** ✅ full pipeline proven (data → 8-shard native gen → EvalKit → `mean_score`). Base **Overall 0.2955**. Next: Phase 5 — eval the fine-tuned checkpoint with the *same* harness (`launch_vbvr_eval.sh --dit …`) and compare.

## 2026-06-19 — LoRA fine-tune launched (rank 32), concurrent with full-FT on the spare 4 A100s

- **Goal:** a LoRA baseline for Wan2.2-TI2V-5B on VBVR to compare against the full-FT run on identical data (same 100k, 384²/209, 1 epoch) — only the FT method differs (LoRA r32 @ lr 1e-4 vs full-FT @ lr 1e-5). Concurrent on the OTHER 4 A100s (8-A100 budget), full-FT baseline untouched.
- **Recipe = the VBVR authors' proven LoRA config** (`Video-Reason/VBVR-Wan2.2` → 0.685 on A14B), dense-5B-adapted: `--lora_base_model dit --lora_target_modules q,k,v,o,ffn.0,ffn.2 --lora_rank 32`, lr **1e-4**, 1 epoch. **Single adapter** (TI2V-5B is dense — no dual high/low-noise experts, no `--min/max_timestep_boundary`, which are the only A14B-MoE-specific parts).
- **DiffSynth gotcha (verified in the pinned `a205acb` source):** full-FT→LoRA is a one-flag swap (`--trainable_models dit` → the three `--lora_*` flags). **There is NO `--lora_alpha` CLI flag** — alpha is hardwired = rank (scale 1.0). The VBVR authors also left alpha=rank=32, so we match their recipe exactly with zero patching.
- **Smoke (TEST_LIMIT=500, spare 4 A100) — PASSED end-to-end:** flags parsed at `a205acb`, ran all 125 steps to `Succeeded`, **~1.6–2.0 s/it** (faster than full-FT's ~2.8 — frozen 5B base), wandb logged. **Adapter = 154 MB** (vs full-FT's ~10 GB → confirms LoRA, not full weights). `accelerate_state` = **44 GB** (vs ~89 GB full-FT: DeepSpeed still checkpoints the frozen base, but no full-model Adam state) ⇒ each save stalls **~130 s** (vs ~267 s). So `SAVE_STEPS=1000` (~25 saves ≈ ~54 min over the run), `KEEP_CKPTS=0` (154 MB adapters are cheap to keep).
- **Code/infra:** new `k8s/job-wan-ti2v-5b-lora.yaml` (clone of baseline; ZeRO-2/staging/clean-resume/resources all preserved). Eval LoRA path: `run_vbvr_bench.py` `--lora-path`/`--lora-alpha` (base DiT + `pipe.load_lora`, mutually exclusive with `--dit-path`) + `job-vbvr-eval.yaml` `LORA_PATH`/`LORA_ALPHA`. Monitor armed on the LoRA job (hourly, AUTO_REDEPLOY, own status log `/tmp/think-gen-lora-status.log`).
- **Artifacts:** `k8s/job-wan-ti2v-5b-lora.yaml`, `scripts/eval/run_vbvr_bench.py`, `k8s/job-vbvr-eval.yaml`; output `/outputs/checkpoints/wan22-ti2v5b-vbvr-100k-lora`, wandb `sccn/think-get`. **Pending:** LoRA epoch completion + Phase 5 3-way `mean_score` (base / full-FT / LoRA).

## 2026-06-19 — 100k run live: workers throughput, measured save cost, ckpt retention, monitor auto-resume

- **Workers fix confirmed on the live run:** with `--dataset_num_workers 8` (spawn) the GPUs sit at **99–100% util** (no longer bursty), **~1.92–2.0 s/it** (vs `num_workers=0` ~2.93), VRAM 60/80 GB ⇒ now **compute-bound**, ~14 h/epoch (100k clips × full native frames). One residual inefficiency: per-step time swings 2.0→2.9 s/it + a rank can sit at "100% util" / low power = **variable-clip-length load imbalance** (batch-1, no length bucketing → ranks idle at the all-reduce waiting on the longest clip). Inherent to DiffSynth's batch-1 design.
- **Checkpoint save cost — MEASURED (not estimated):** each save froze training **~267 s (~4.4 min)** — step 499→500 elapsed jumped 961 s→1228 s (the ~89 GB `accelerate_state` flush + `os.sync`, GPUs idle by design so the next decode hits a quiet cephfs). At `SAVE_STEPS=500` that is **~50 saves ≈ ~3.7 h of pure stall (~22% of wall-clock)**.
- **Config diffs for NEXT runs (NOT applied to the running job):** **`SAVE_STEPS` 500→2000** — the middle hedge, chosen over 5000 because the cluster's been failure-heavy (3 in ~8 h): ~13 saves ≈ ~58 min stall (vs ~3.7 h at 500, ~22 min at 5000) and ≤2000 steps ≈ ~1.1 h redo/failure (vs ~17 min at 500, ~2.7 h at 5000). **Checkpoint retention `KEEP_CKPTS=2`** via a background shell pruner in the job (`ls -t step-*.safetensors | tail -n +3 | xargs rm`) — DiffSynth has no built-in retention; resume uses `accelerate_state` not the weight files, and mtime-newest are kept so the mid-write file is safe. Pruner is decoupled from the clean-resume patch (no risk to it).
- **PVC cleanup:** deleted 6 stale checkpoint dirs (`wan21-1p3b-smoke`, `_ti2v5b-step250-bak`, `_vram_probe`, `…-baseline`, `…-baseline-v2`, `…-baseline-clean`) via a dedicated CPU-only pod with a keep-guard ⇒ **~264 GB freed**; only `wan22-ti2v5b-vbvr-100k` remains.
- **Monitor upgrades (`watch_training.sh`):** **hourly** steady-state (`SLOW_INTERVAL=3600`) + **`AUTO_REDEPLOY=1`** — on `backoffLimit` exhaustion the watcher delete+applies the Job (resume via clean-resume) up to `MAX_REDEPLOYS=3`, then escalates. Genuine code bugs still escalate first (fatal-pattern grep); dropped benign `Killing subprocess`/`terminate called` from that grep (preemption teardown noise → was false-escalating).
- **Test harness added:** `k8s/job-wan-ti2v-5b-test.yaml` — faithful baseline clone (distinct name/label/`OUTPUT_PATH`, `backoffLimit 0`, `TEST_LIMIT`-row subset, `SAVE_STEPS=250`) to test config changes on the **spare 4 A100s** without ever touching the running baseline (owner rule: 8-A100 budget = 4 baseline + 4 test; never release a running slot to test).
- **Cluster churn (external, auto-recovered):** 4 pods today — `22blr`/`rxjgw` **preempted** (opportunistic contention / reserved-node reclaim), `sf5hc` died to a **NODE FAILURE** (`gp-engine.usd.edu` NotReady: unhealthy A100 devices + cephfs CSI driver deregistered), `vk85j` resumed on a healthy node from the banked **step-1000** checkpoint. backoffLimit + clean-resume handled every one with no manual action.
- **Artifacts:** `k8s/job-wan-ti2v-5b-baseline.yaml`, `k8s/job-wan-ti2v-5b-test.yaml`, `scripts/monitor/watch_training.sh`; output `/outputs/checkpoints/wan22-ti2v5b-vbvr-100k`, wandb `sccn/think-get`. **Pending:** epoch completion + Phase 5 (fine-tuned vs base `mean_score`).

## 2026-06-18 — Perf profile + DataLoader workers (spawn) + corrupt-clip cleanup

- **Corrupt data:** the 100k run crash-looped at ~step 77 on a truncated G-134 mp4 (`moov atom not found`). A parallel `ffprobe` scan found **42 undecodable clips, all G-134** (the over-extracted gen from an interrupted earlier run). Dropped them ⇒ **99,958** verified clips. Lesson: `require_exists` checks presence, not decodability — scan decodability for a clean set.
- **Perf profile (`num_workers=0`):** GPUs bursty **0↔100%** (input-starved by synchronous imageio decode), **~2.93 s/it (~20 h/epoch)**, VRAM **~60/80 GB** (climbs 45→60 as ZeRO-2 optimizer state allocs). Bottleneck = data pipeline, NOT compute/VRAM. **`grad_acc=2` does NOT speed it up** (same total decode+compute; only changes effective batch / optimizer-step frequency).
- **Workers research (3 agents):** `--dataset_num_workers>0` IS supported + **version-independent** (pin `a205acb` is byte-identical to `main`/2.0.14 for the data code; imageio backend throughout — nothing to upgrade to). The old worker crash was the **cephfs read-timeout**, gone with NVMe staging.
- **Fix — spawn workers:** clean-resume patch **Anchor 4** swaps the DataLoader to `multiprocessing_context="spawn"` + picklable `operator.itemgetter(0)` collate (stock `lambda x:x[0]` can't pickle for spawn; `train.py`'s `__main__` guard makes spawn workers safe). **Verified cheaply on the helper pod** (`scripts/train/test_spawn_dataloader.py`): dataset pickles to ~48 MB (holds no model), 2 spawn workers decoded clips at 384²/native-frames. Lesson: pre-verify spawn-picklability on the helper, don't gamble a 4×A100 redeploy (and a stdin/no-guard test hangs — run as a guarded file).
- **Config:** `NUM_WORKERS=8`, CPU 8→12, mem 196→160Gi (16/196 queued Pending; lean ask schedules 4×A100 at priority 0 better — and don't release a *running* slot to test a change). Monitor consolidated: `watch_training.sh` auto-captures a GPU util/VRAM/throughput snapshot on first step + is patient on Pending (45 min).
- **Artifacts:** commits `9d27175` + monitor follow-up; `scripts/train/test_spawn_dataloader.py`; `k8s/job-wan-ti2v-5b-baseline.yaml`. **Pending:** workers throughput (run queued for 4×A100 at write time).

## 2026-06-18 — Phase 4 SCALE-UP: full 100k VBVR + node-local NVMe data staging

- **Goal:** train the baseline on the **full VBVR** (all 100 generators, not just G-1), and fix the cephfs instability that wedged the 10k run.
- **Data:** all 100 generators downloaded (`k8s/job-vbvr-download.yaml`, first 1000 `ground_truth.mp4` each; 7 gens over-extracted to 6–10k from earlier ⇒ ~159k on disk). `prepare_vbvr.py --per-generator-limit 1000 --require-exists` ⇒ **balanced `metadata.csv` = exactly 100,000 rows (1000/gen, 100 gens)**, verified with a real CSV parser (5000 prompts have embedded newlines → multi-line quoted fields; `cut`/line-tools corrupt the list — use `csv.DictReader`).
- **Root cause of the prior step-445 freeze (proven by live probe, not inferred):** cephfs **small-file/metadata latency**, not throughput. Single 200 KB read = 0.165 s, but 200 reads sequential = 36 s (~180 ms/file) and under load **one 200 KB read took 4m56s** → ranks wedged in uninterruptible `D` state. Writes are fine (~500 MB/s). The directory-per-sample layout at 100k files is the worst case.
- **Fix — node-local NVMe staging:** parallel `-P 32` reads beat cephfs per-file latency **~50×** (~294 files/s; ~6 min for 100k), and node-local NVMe is 2.6 GB/s / 1.7 TB free. So the job mounts a node-local `emptyDir` at `/localdata` (+`ephemeral-storage` 60/120Gi) and stages the balanced 100k cephfs→`/localdata/vbvr` at startup, then trains from there. `/dev/shm` RAM-cache was rejected (20 GB+ in RAM eats training headroom at 100k).
- **Staging bug found + fixed at launch:** first launch died with `cp: cannot make directory … File exists` — `cp --parents -P 32` **races** on shared parent-dir creation. Fixed: pre-create the dir tree single-threaded (`mkdir -p`), then parallel copy with **no `--parents`** (`tr '\n' '\0' | xargs -0 -P 32`); validated locally incl. a concurrent re-run (exit 0, trees match). A completeness gate aborts on a partial copy.
- **Config diffs vs 2026-06-17:** **1 epoch** (was 2; ~25k steps on 100k), **grad-accum 1** (clean-resume assumes it), `save_steps 500` (was 250), fresh output `/outputs/checkpoints/wan22-ti2v5b-vbvr-100k`. Kept: ZeRO-2, lr 1e-5, 384²/**209** (cap; 100k clips span 6–144f so zero truncation — the old 61 truncated ~36% of multi-gen clips), clean-resume + `os.sync` flush + decode-retry, priority-0 (no priorityClassName), `backoffLimit 10`.
- **Monitoring:** new skill `/monitor-think-gen-training` + `scripts/monitor/watch_training.sh` — adaptive 5→30 min checks, silent while healthy, escalates (and the agent redeploys from the latest checkpoint) on stall/crash/OOM/error.
- **Artifacts:** `k8s/job-wan-ti2v-5b-baseline.yaml`, `k8s/job-vbvr-download.yaml`, `scripts/data/prepare_vbvr.py`, `scripts/train/apply_clean_resume_patch.py`, `.claude/skills/monitor-think-gen-training/`; commit `4867c79` + the staging-race fix; wandb `sccn/think-get`.
- **Result:** LAUNCHED + staging-path validated end-to-end (deps install, clean-resume patch applies, dataset stages to NVMe). **Pending:** training loss/throughput on 100k + Phase 5 (fine-tuned vs base `mean_score`).

## 2026-06-17 — Phase 4 TRAINING (config resolved after a long debug saga)

- **Result:** Wan2.2-TI2V-5B full-FT is **training** at **~2.77 s/it on 4×A100 (ZeRO-2)** (~1h52m/epoch). Reached step 726+ and saves checkpoints; resumes the newest checkpoint across preemptions and accumulates progress.
- **WORKING config (`k8s/job-wan-ti2v-5b-baseline.yaml`, commit `28bbf61`):** ZeRO-2 (`zero3_init_flag=false`), accum=1 (eff batch 4), lr 1e-5, 2 epochs, 384²/61, `dataset_num_workers=0`, NO gradient_clipping, `save_steps 250`, **RESUME=1** (auto-resume newest ckpt), `backoffLimit 20`. wandb `sccn/think-get`.
- **Root causes of the saga (all my additions on top of the proven recipe, NOT the recipe):**
  1. **`--dataset_num_workers > 0` crashes** — imageio-ffmpeg spawns ffmpeg in forked DataLoader workers → `OSError: Could not load meta information`. Use **0** (DiffSynth default; decode in main process). Data is clean (120/120 imageio reads OK).
  2. **Auto-resume × ZeRO-3 is broken** — DiffSynth `resume_from_checkpoint` does a plain `load_state_dict` in `__init__`, but ZeRO-3 leaves params `[0]`-partitioned → `size mismatch ... torch.Size([0])` crash-loop. Resume only works under **ZeRO-1/2 with `zero3_init_flag=false`**.
  3. **The "hang at step 1/2" was a FALSE ALARM** — GPUs were at 100% util; the **first DeepSpeed optimizer step for 5B lazily allocates ~60 GB optimizer state + a heavy first all-gather (several MINUTES)**. A monitor must be patient (don't flag a hang unless GPUs are *idle* for tens of minutes).
  4. **Preemption + no-resume** — the opportunistic node preempts ~every 30-60 min; without working resume each restart began at step 1 and the Job hit backoffLimit → Failed. Fixed by ZeRO-2 + `RESUME=1`.
- **ZeRO-2 vs ZeRO-3:** ZeRO-2 trains the same and is **faster** (2.77 vs 4.21 s/it; no per-layer param all-gather) and **supports resume**. DDP/no-ZeRO OOMs (5B AdamW ~80 GB/GPU).
- **Artifacts:** `/outputs/checkpoints/wan22-ti2v5b-vbvr-baseline/step-*.safetensors`; backup `/outputs/checkpoints/_ti2v5b-step250-bak/`. wandb `sccn/think-get`.
- **Next:** let it accumulate, then Phase 5 (eval the latest fine-tuned ckpt vs base on VBVR-Bench, native-res harness) for the baseline number.

## 2026-06-16 — Phase 4 LAUNCHED: hardened TI2V-5B full-FT + base eval re-run (native-res)

- **Goal:** launch the real baseline fine-tune with a proper researched config; re-measure the base number on the corrected (native-res) harness.
- **Training config (`k8s/job-wan-ti2v-5b-baseline.yaml`, commit `2c382e6`):** Wan2.2-TI2V-5B full-FT of `dit`, 4×A100 ZeRO-3 bf16. 384×384 / num_frames 61, lr 1e-5, 2 epochs, dataset_repeat 1 (10k G-1 samples → ~20k sample-views). **Per-GPU batch fixed at 1 (DiffSynth design, maintainer issue #501); GRAD_ACCUM=2 → effective batch 8.** AdamW/ConstantLR, weight_decay 0.01, gradient_clipping 1.0 (patched into ZeRO-3 cfg). save_steps 250 (~10 ckpts/epoch) + **auto-resume** from newest checkpoint (weights-only). dataset_num_workers 8. wandb on (entity `sccn`, project `think-get`). backoffLimit 6.
- **Batch-size finding (researched):** DiffSynth v2.0.13 == current `main` (`2c1794d`); no `--batch_size` (DataLoader `collate_fn=lambda x: x[0]`), intentional per maintainer; gradient accumulation is the sanctioned lever. musubi-tuner/finetrainers/CogVideoX allow batch>1 only via bucketing DiffSynth lacks.
- **Base eval re-run:** `job-vbvr-eval.yaml`, corrected native-res harness (LIMIT=0, 500 samples, 1×A6000-class) → `/outputs/eval/ti2v5b-base-native/` + `.results.log`. Supersedes the 0.1478 stretched-harness probe.
- **Infra:** removed `nautilus.io/reservation` NoSchedule toleration from all manifests; helper pod defaults to A6000 + 2 CPU/32Gi.
- **Status:** base eval Running (`rci-tide-gpu-07`); Phase 4 pod Pending for a non-reserved 4×A100. **Results pending** (training loss/VRAM/throughput, base `mean_score`) — log here when they land.

## 2026-06-16 — Data verification + resolution/preprocessing fix (no new training run)

- **Goal:** verify the downloaded VBVR data is correct, and check our preprocessing against the reference (`Video-Reason/VBVR-Wan2.2`) + industry practice before spending 4×A100 on Phase 4.
- **Data verified (helper pod, L40):** parquet = 1,000,000 rows / 100 generators; cols match `think_gen.data` constants. G-1 `metadata.csv` = 10,000 `video,prompt` rows, all paths resolve. **G-1 clips = 1024×1024 square, 16 fps, 64 frames, mpeg4.** VBVR-Bench = 250+250 leaf dirs, each `first_frame.png/prompt.txt/ground_truth.mp4` (bench is heterogeneous: 640×480@15fps … 1024²@30fps). **Format correct.**
- **Issue found (preprocessing, not data):** baseline job + eval harness used 480×832. DiffSynth's `ImageCropAndResize` = scale-to-cover + center-crop (no bucketing); forcing the square source into 480×832 **center-crops ~21% off every frame** (train), and `run_vbvr_bench.py` **anisotropically stretched** the square first-frame (eval). Both damage a spatial-precision dataset.
- **Reference recipe (authoritative):** `Video-Reason/VBVR-Wan2.2` trains **384×384 square / 209 frames** and evals at **native first-frame res + GT frame count**. Industry standard for res-mismatch = aspect-ratio bucketing; DiffSynth lacks it, so square-source→square-target (isotropic, no crop/stretch) is the clean fix.
- **Fix applied:** baseline job → **square 384×384, num_frames=61** (whole 64-frame G-1 clip); `run_vbvr_bench.py` + eval job → **native first-frame res + GT frame count** (`ImageOps.fit` cover+center-crop, `--max-pixels` cap for the 46 GB A6000). Lint + 5 tests pass.
- **Consequence:** the **0.1478** 8-sample base probe was produced by the old stretched/cropped harness → **superseded; re-measure** the base number with the corrected harness (re-stage `think-gen-src` to the PVC first).
- **Also:** helper pod now defaults to one A6000-class GPU + 2 CPU / 32Gi (was CPU-only) per owner pref.

## 2026-06-16 — Pipeline bring-up (Phases 0–3): data → train → eval proven on cluster

- **Goal:** stand up + validate the full WAN-on-VBVR pipeline end-to-end before the real baseline.
- **Phase 0 — infra:** `think-gen-outputs-pvc` (5 TB rook-cephfs) bound; A100 + `priorityClassName: opportunistic` scheduling validated.
- **Phase 1 — smoke train:** Wan2.1-T2V-1.3B full-FT on DiffSynth's example data (2×A100, ZeRO-3) → `Complete`, **checkpoint `epoch-0.safetensors` (2.84 GB)** on PVC. Validates the exact DiffSynth train path the TI2V-5B baseline uses.
- **Phase 2 — data:** VBVR (HF) parquet + tar `G-1_object_trajectory` extracted (10k samples) → `metadata.csv` (`video,prompt`, 10,000 rows, 0 skipped). VBVR-Bench eval set = 500 samples (`In-Domain_50` + `Out-of-Domain_50`).
- **Phase 3 — eval harness:** `run_vbvr_bench.py` (TI2V-5B I2V gen, shardable) + `job-vbvr-eval.yaml` → VBVR-EvalKit. **Validated** on an 8-sample probe (base TI2V-5B, In-Domain/Abstraction): **VBVR-Bench `mean_score` = 0.1478**. EvalKit ran clean (no missing deps).
- **Key data fact:** training metadata = `video,prompt`; image conditioning auto-derived from the video's first frame via `--extra_inputs input_image` (DiffSynth `train.py:70`).
- **Infra issues fixed (each surfaced by a real run):** base image lacked `git`/`ffmpeg`; missing `deepspeed`/`librosa`; `| tee` masked failures (`set -o pipefail`); private repo unclonable in-pod → think-gen staged to PVC (`/outputs/think-gen-src`); **modelscope ~1.5 MB/s → HF-prefetched local weights ~85 MB/s** (`--model_paths`/`--tokenizer_path`); 4-GPU A100 eval unschedulable → eval moved to **48 GB A6000-class** (generic `nvidia.com/gpu`, off the a100 quota).
- **Artifacts:** PVC `/outputs/{models,vbvr,vbvr-bench,checkpoints,eval}`; repo `Kkuntal990/think-gen` @ `96d2cf3`; manifests `k8s/job-wan-1p3b-smoke.yaml`, `k8s/job-vbvr-eval.yaml`, `k8s/job-wan-ti2v-5b-baseline.yaml`.
- **Result:** worked — full pipeline proven. Not yet done: full 500-sample **base** VBVR-Bench number (subset only so far), and the actual TI2V-5B fine-tune (Phase 4) + its eval (Phase 5).

<!-- next: record Phase 4 results (loss/VRAM/throughput + checkpoints) and the native-res base mean_score, then Phase 5 eval of the fine-tuned ckpt vs base -->

## 2026-09-16 — Twenty O-32 / O-24 real-object design previews

- Produced 10 curved-route variants (A1–A10) and 10 interrupted-chain variants (B1–B10), each with distinct object geometry, materials and scene details. One original sample 00001 per family; isolated from the production benchmark renderer.
- Artifacts: `outputs/design-previews-20260916/index.html`, `videos/<ID>/video.mp4`, two family reels, contact sheets, `design-previews-20.zip` (53.7 MB), and `validation.json`. Renderer and preparation/review utilities: `scripts/design_previews/`.
- Rendered with Blender 4.3.2 / Cycles / 32 samples at 960×640, using local Metal and a 20-index generic-GPU job. O-32: 50 frames at 10 fps; O-24: 120 frames at 15 fps. All 20 decode completely (1,700 frames), meet dimensions/fps and motion-record checks, and pass the missing-texture color diagnostic. Both family reels decode completely (50 s / 80 s). Browser playback verified. Python lint/compile and shell syntax checks pass.
- Motion: O-32 measured centers with subpixel route smoothing and articulated parts; O-24 source onset schedule, nine objects, 1–5 fall and 6–9 stand, with zero adjacent silhouette-proxy intersections. These are stylized design previews, not physics-solver simulations or benchmark-certified twins.
- QA fixes: filtered AppleDouble texture sidecars, replaced unsupported FFmpeg selection with `/usr/bin/ffmpeg`, refined rook/bottle contact proxies, tied ladybird gait to distance, and converted source references to browser-playable H.264. Re-rendered rejected outputs locally. Staged assets and logs locally, reused identical still poses, and enabled OptiX denoising for subsequent NVIDIA runs. Final clip validation, rather than scheduler success alone, determines completion.

## 2026-09-17 — Sixteen detailed Blender design variants, rendered in the namespace

- Produced D1–D4 dominoes, C1–C4 chocolate, P1–P4 phones, and R1–R4 route subjects from the second design brief. Geometry, material construction and supporting props differ by design; close-up stills accompany all clips.
- All final videos rendered in `svcl-self-improve` on generic NVIDIA GPUs: indexed job `design-previews-v2-20260917` completed 16/16; `design-v2-route-fix-20260917` completed 3/3 replacement routes after final-pose inspection. Blender 4.3.2 / Cycles / 48 samples / 1280×800. Source durations retained: twelve 120-frame clips at 15 fps and four 50-frame clips at 10 fps.
- O-24 now uses Bullet with conservative box collision envelopes: nine objects, sequential falls of 1–5, 6–9 upright, and checked ground clearance. Contact timing is simulated rather than copied from the abstract source. O-32 retains measured center trajectories, with maximum smoothing residual 0.4733 source pixels and articulated wheels/tracks/brushes.
- QA fixes: corrected Boolean construction coordinates and ceramic pip backing, exposed the wafer cross-section toward the camera, flattened phone screen graphics, moved water/acrylic reflections, and extended rails/road/canal beyond subject endpoints. The corrected route scenes have positive conservative end support clearances of 0.869 / 0.618 / 0.474 world units. Superseded route outputs are retained outside the delivered bundle.
- Validation: all sixteen clips decode completely (1,640 frames), match frame rate and dimensions, show motion, and pass recorded task/ground/support constraints and the missing-texture diagnostic. Four comparison reels decode completely (32/32/32/20 seconds). Python lint/compile and runner shell syntax pass. Source snapshots and per-clip hashes retained. These are procedural design studies, not benchmark-certified replacements or full mesh collision certification.
- Artifacts: `outputs/design-previews-v2-20260917/index.html`, `videos/<ID>/video.mp4`, `D-all-4.mp4`, `C-all-4.mp4`, `P-all-4.mp4`, `R-all-4.mp4`, first-frame/detail contact sheets, `validation.json`, and `design-previews-v2-16.zip`. Full render outputs and logs also persist under the corresponding `/outputs/` path on `think-gen-outputs-pvc`.


## 2026-09-17 — Blender 2,500-video campaign resumed; 825-video wave submitted

- Scope remains 100 families × five source samples × five distinct design variants. All current Blender rendering runs only in Nautilus namespace `svcl-self-improve`, with additive artifacts under `/outputs/blender-natural-2500-20260917`.
- Verified completion snapshot: 126 fully encoded/decoded videos (25 each O-23/O-24/O-25/O-32/O-55, plus one O-44). Rendering is separate from visual/semantic acceptance; only O-23/00000/0 had a manually accepted exact-bundle/video-hash review in this snapshot.
- All-500 CPU reference-footprint preflight: 2,185 accepted, 165 actor-refused, 150 requiring bespoke contracts. This measures builder compatibility, not complete temporal/semantic validity. Current f102 preview revision produced 426 successful units; 26 explicit failures remain in the resume snapshot.
- Source repairs: G-25 all five samples reconstructed as complete rigid shapes with measured rotations/translations, native 17 frames at 10 fps; minimum mask IoU .9813–.9891. O-43 all five samples recovered complete stationary bodies with measured whole-body opacity and source-colour checks across all 35 frames. G-174 all five 80-frame sources now replay complete circles through occlusion, minimum per-frame foreground IoU .9854–.9932 and minimum visible colour agreement .9798–.9952. Circle fitting evidence and whole-source validation remain separate from GPU acceptance.
- Shared defects fixed in bundle `a114798044aff31e78dfd98f68475c3f00986e1dde3c7c64e465921d6daa87b5`: annotation masks paint directly on the scene carrier with no individual white backing cards or stroke dilation; source annotation roles override mistaken solid-object bindings; animated upstream HSV tint path supported; fading surfaces get private materials so unrelated objects cannot disappear. Three current-bundle canary midpoint images (G-158/00000/4, G-136/00000/4, O-53/00000/0) confirm backing-card removal. More canaries queued.
- Submitted shared full queue of 825 units in 33 reference-audited families: `bn2500-full-wave-gpu-r5` (eight workers), `bn2500-full-wave-a100-r5` (four workers), pinned to a114. Additional probe jobs plus the prepared A10 validation pod keep total campaign GPU requests at 23. At submission all 22 new workers were Pending for cluster capacity; queued is not rendered. No priority classes or user-added tolerations.
- Prompt backfill completed for all 100 legacy 0401 videos: 51 already current, 49 added. Plans/videos/completion markers unchanged; prompt sidecars have their own source/render hash manifest.
- Continuing work: whole-body recovery for remaining fragmented families; G-273 tank/fluid/cube recovery still fails closed on source border details; O-44 rounded channel construction and distinct fixture bodies implemented but awaiting GPU review. Large-batch appearance is not yet accepted. Gallery served at `http://127.0.0.1:8767/index.html` while the namespace port forward remains active.
- Artifacts: `planning/resume-snapshot.json`, `planning/preflight-reference-d6398f0c/`, `planning/full-wave-r5.json`, `qa/resume-f102/`, `qa/ink-a114/`, `qa/prompt-backfill-resume.json`, `planning/g25/`, `planning/o43/`, `planning/g174/` beneath the local campaign output directory. No commit created.

## 2026-09-17 21:47 UTC — GPU fleet broadened; 232 full videos completed

- Snapshot: 232 fully encoded/decoded videos and 498 preview units. Nine families have all 25 full videos: G-3/G-8/G-9/G-25 and O-23/O-24/O-25/O-32/O-55. G-13 and G-174 have three each; O-44 has one older full video. These completion counts do not imply visual or semantic acceptance.
- User requested more pods and broader GPU coverage. Batch fleet now requests 33 GPUs: 18 flexible generic NVIDIA, eight A100 SXM4 80GB, three A40, three RTX A6000, and one Quadro RTX 8000. Five batch workers are Running (one A100, two V100s, two RTX 2080 Ti); the RTX 8000 worker has been assigned a node and is creating its container. The other 27 await scheduling. A prepared A10 validation pod and a separate pending Pascal hardware canary are additional to this batch count.
- Added 20 workers in r10, then replaced only the eight entirely unscheduled generic r10 workers with eight r11 workers allowing PCIe V100, T4, GTX 1080/1080 Ti, Titan Xp/Pascal, and A2 alongside the existing modern GPU choices. Added a separate `nvidia.com/rtx8000` request because the RTX 8000 node does not advertise capacity under `nvidia.com/gpu`. New workers request two CPUs/four GiB RAM and test OptiX rendering and denoising before claiming campaign work. No running workers interrupted, render quality unchanged, and no user-added tolerations or priority classes. A100 requests fill the namespace quota of eight; H100/H200/GH200 quota excludes our jobs.
- All new batch workers join the existing 825-unit shared queue pinned to immutable bundle `a114798044aff31e78dfd98f68475c3f00986e1dde3c7c64e465921d6daa87b5`, using atomic claims. New deployment manifests passed shell syntax validation and Kubernetes server dry-run validation. Scheduling does not imply GPU canary success; RTX 8000 and Pascal canary results remain pending at this snapshot.
- Additional completed repairs: G-25 full set finished; G-174 v3 recovery preserves whole circles and audits every codec-fringe adjustment, with 25 reference checks and nine GPU canaries passing. O-43 zero-opacity visibility now removes conflicting visibility F-curves; five theme canaries confirm the faded object disappears completely. A separate validation worker is rendering the repaired G-174/O-43 50-video set from bundle `85fa8a5363789bb9a1e560bc52f02d5e43a0fbbc77c0ba14f39276472cdad437`.
- Exact-frame caching verified on paired GPU renders: ID arrays exact, beauty/albedo differences at most one 8-bit level; native frames and timestamps retained. One full G-25 clip used 12 Cycles renders for 17 output frames. This optimization is in newer repair bundles, not the frozen a114 shared queue.
- O-62/O-54 source-hash-bound annotation repairs pass all 50 reference checks; 14 GPU canaries are running from d970. G-273 pale-fluid canary improves submerged-object visibility but remaining theme review is pending. O-44 fixture themes still require greater visual differentiation. Remaining fragmented families and final appearance review are outstanding.
- Current fleet/count record: local and PVC `planning/gpu-expansion-r11.json`. Deployment manifests: `k8s/blender-natural-2500/full-expand-{broad,rtx8000}-r11.json` plus r10 A100/A40/A6000 jobs. All Blender runs remain in context `nautilus`, namespace `svcl-self-improve`; no local Blender run or commit.

## 2026-09-17 22:37 UTC — Retargeted waiting jobs to measured spare capacity

- User requested checking free GPUs and moving pending jobs to those GPU types. Cluster-wide pod listing is forbidden to this account, so used the public NRP Prometheus resource metrics plus permitted Kubernetes node status. Capacity calculations use active, assigned pods and per-pod maximum of regular-container request totals and init-container requests. Initial r12 estimates omitted init reservations; r13 corrects this and is the authoritative capacity snapshot. Monitoring estimates guide placement; the Kubernetes scheduler remains authoritative.
- Found unrequested GTX 1080 Ti, Titan X Pascal, RTX A4000 and RTX 3090 GPUs whose hosts lacked enough spare CPU or RAM for the existing two-CPU/four-GiB workers. Replaced the entirely unscheduled six-worker A100 and three-worker A40 jobs. Final replacements request two GTX workers at 750m CPU/four GiB each; one Titan at 750m/four GiB; one A4000 at 500m/four GiB; one A4000 at 1500m/1792Mi; and one RTX 3090 at 500m/four GiB. Requests equal limits. OpenMP/BLAS threads capped at one; Blender source, native video lengths, resolution and sample count unchanged. Shared a114 queue and atomic claims retained.
- Assignment increased from seven to thirteen batch GPUs: six new placements across the four GPU types. Snapshot at 22:37:40 UTC: twelve batch containers Running and the RTX 3090 assigned/starting, seventeen other batch requests unscheduled. Total active batch requests now thirty; prepared A10 validation is additional. No active renders interrupted. A previously considered image change was refused by the guard because the GTX container had just started; both GTX workers retain the original image.
- Both new A4000 workers and the Titan passed the per-pod Blender 4.3.2 OptiX rendering/denoising gate. The low-memory A4000 entered full rendering and was observed at 808 MiB during the check; GPU smoke success is distinct from completing a full clip. GTX setup was still running. Hardware/worker failures remain fail-closed; no CPU rendering fallback.
- Latest completion snapshot: 382 fully rendered/encoded/decoded videos. Visual and semantic acceptance remain separate. At 22:36, remaining healthy unrequested GPUs had less than 0.12 CPU or less than 0.4 GiB memory free on their hosts; simply changing GPU model could not place additional useful workers there.
- Artifacts: local/PVC `planning/gpu-capacity-r13.json` (exact PromQL and node estimates), `planning/gpu-retarget-r13.json` (fleet and GPU canary records), `qa/gpu-smoke/*capacity*.json`; manifests `k8s/blender-natural-2500/full-capacity-*-r12.json` and `full-capacity-*-r13.json`. Superseded r12 A4000/3090/low-memory GTX jobs are suspended; their replacements passed Kubernetes server dry-run validation before launch. No new tolerations or priority classes added.

## 2026-09-17 23:56 UTC — 759 videos; new expansion blocked by admission policy

- Latest measured snapshot: 759 full videos, 27 families with all 25 outputs, 502 preview units. Batch fleet has 21 Running pods and eight unscheduled pods; the prepared A10 validation pod is additional. The earlier 23:48 snapshot had 710 videos and 293 completions in the preceding hour. Render counts remain separate from visual/semantic acceptance.
- Fresh Prometheus accounting found an A6000 on `nrp-01.csumb.edu` with 1.224 unrequested CPUs/103 GiB, and an A4000 on `ry-gpu-16.sdsc.optiputer.net` with 0.614 CPUs/27.846 GiB. Prepared one-CPU/12-GiB A6000 and 500m-CPU/eight-GiB A4000 replacements, using image digests already cached on those nodes. Both r15 Jobs were rejected during server dry-run by `job.nrp-nautilus.io`: account resource utilization is too low. They were NOT deployed. Attempts to reduce CPU on two existing pending pods through the resize subresource were separately denied by RBAC (`cannot get resource pods/resize`). No alternate identity, tolerance, priority or policy bypass attempted.
- Recovered a previously assigned V100 PCIe worker from ImagePullBackOff by selecting the exact cached PyTorch runtime image digest `68c022c2f4627943a6f3e574cfd2c8ae4256210d5f66ae2b117942e0a8d4fa9d`. Its original large development-image extraction repeatedly failed. The container had never started; GPU allocation, Blender/source/asset hashes and mandatory OptiX canary were retained. It passed setup and entered the shared queue, raising Running batch count from twenty to twenty-one.
- The four-GiB A4000 worker was OOMKilled at 23:34:53 while rendering G-140/00001/0. `campaign_audit.py --apply` verified the exact terminal owner UID and removed only that stale claim. Retried the unit with the same a114 source and shared claim protocol on the existing twelve-GiB validation pod, isolated scratch `/tmp/bn2500/oom-recovery`; observed `RENDER G-140/00001/0`. Retry still in progress at this snapshot. No completed video deleted or live claim stolen.
- Audit interpretation: the all-2,500 audit is pinned to a114; outputs from other frozen bundles appear as non-current in that audit and must not be conflated with missing files. The audit found one eligible stale claim, which was reconciled. Outstanding low-memory G-134/00003/3 render was still owned by a live pod; its claim was preserved.
- Artifacts: `planning/gpu-capacity-r14.json`, `planning/recovery-audit-r14.json`, `planning/pending-resize-r15.json`, `planning/image-pull-recovery-r15.json`, `planning/deployment-block-r15.json`; prepared but unsubmitted `k8s/blender-natural-2500/full-capacity-{a4000,a6000}-r15.json`. Existing workers continue; increasing the fleet requires the account utilization admission restriction to clear.


## 2026-09-18 02:50 UTC — stalled count recovered to 1,025; remaining scope explicit

- Full-video completion count reached 1,022 at 01:25 UTC, then stayed unchanged through 02:35 UTC. Most workers finished the 825-unit queue; multiple 4 GiB workers were OOM-killed on O-64. G-134/00003/3 stalled on a 1,792 MiB A4000 worker; that owned Job was suspended and its claim removed only after its exact pod disappeared. The A10 validation retry then expired at its six-hour deadline before completing G-134. Repair/probe work during that period did not add full videos.
- Admission rejected new Jobs for low account resource utilization until the user-requested retry at 02:03 UTC. The retry passed. The A6000 r15 job was actually created but failed bootstrap: its node-cached NGC image lacked Python venv support. No successful render is attributed to it. Replacement `bn2500-full-recovery-a6000-r19` uses the known working PyTorch image and only G-134/00003/3. CPU staging restored as `bn2500-stage-r3-20260918`; prepared validation restored as `bn2500-validation-r3-20260918`, Quadro RTX 8000, 2 CPU / 16 GiB, running on k8s-u200-00.
- Four exact outstanding tasks were separated from the slow 825-unit completion scan. RTX 8000 retry r19 completed O-64/00000/0, O-64/00002/1, O-64/00003/1; all three completion records have video_verified=true and nonempty MP4s. At 02:50:39 UTC, total=1,025, main queue=824/825; G-134/00003/3 remains. Old full-campaign audit r18 was stopped because its broad PVC scan was redundant; scoped reconciliation and exact current-owner checks are recorded instead. Render completion does not imply visual acceptance.
- O-62: the old source compiler absorbed red fill tracks into a black ring; reviewed ring-as-ink override then removed the entire solid ball. New additive `recover_gravity.py` reconstructs one complete sphere for every sample, preserves native 45 frames / 15 fps and all static masks, registers every visible red core, and verifies quadratic trajectory residual <=0.79 px. Two tiny final clipped caps use a <=2 px bidirectional boundary check instead of a misleading small-area IoU threshold. Original masks/source videos were not modified. Required solid actor counts now refuse missing/duplicated balls. 41 obsolete fragment overrides archived.
- Immutable bundle `9c051d550c6414c145d48d10d3ab86edf4946edd839fa4a540769dcbc8f23d69` includes O-62 recovery support, exact native-bottom clipping, and four contextual assemblies fitted to source-empty regions. Nine namespace GPU probes passed; contact sheet confirms the ball now renders. Visual design still reads as sparse display shelves and three ball variants remain too similar: O-62 full generation is NOT approved. O-54 flat UI variants also remain unapproved. Remaining 1,475 videos require additional scene/recovery work, so fleet throughput is not a delivery ETA.
- G-273 pale-liquid canaries now running on RTX 8000 under the new immutable bundle, using nine explicit sample/variant units before a 25-video release. All original/repaired source identities and timing remain pinned.
- Artifacts: `planning/gravity-recovery`, `planning/gravity-plans`, `planning/gravity-superseded-overrides.json`, `qa/o62-9c05/contact.jpg`, `planning/recovery-r16*`, `planning/recovery-r17*`, `planning/recovery-r19-worker.json`, `planning/gpu-capacity-r18.json`; PVC worker log `planning/recovery-r19-worker.log`. No commit.


## 2026-09-18 05:02 UTC — seven additional workers landed and entered the new queue

- G-134 retry completed: the original 825-unit a114 wave is now 825/825. Total before the new wave=1,026, including 41 complete families and one older O-44 video.
- G-273 nine new-bundle GPU probes passed (all five themes for sample 00000 plus the four remaining source samples). Pale liquid leaves the task cubes visible; sample-00000 contact reviewed in `qa/g273-pale-9c05.jpg`. Full 25-unit render queue released under 9c051d55, with visual acceptance still pending.
- User requested more pods. Fresh public Prometheus effective-request accounting (including init containers) and Ready/taint checks selected currently schedulable GPU types. Created `bn2500-full-buoyancy-fast-r20` (3 workers, 2 CPU/12 GiB: V100 16 GB, V100 32 GB, RTX 2080 Ti), `bn2500-full-buoyancy-a4000-r20` (2 workers, 1 CPU/12 GiB), and `bn2500-full-buoyancy-titan-r20` (2 workers, 2 CPU/12 GiB, Titan Xp). All seven are Running and every worker logged RENDER for a claimed G-273 unit, so these are no longer merely submissions. Existing prepared RTX 8000 worker also joined the same atomic queue with exact pod UID; total eight active render workers.
- Working image used consistently: pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel. No user-added tolerations or priority classes. Immutable bundle and source contracts pinned, native 210-frame/30-fps timing preserved. These jobs cover G-273's 25 videos only; they do not automatically validate or render all remaining families.
- Artifacts: `planning/buoyancy-wave-r20.json`, `planning/buoyancy-full-r20-worker.json`, k8s `full-buoyancy-{fast,a4000,titan}-r20.json`. Namespace gallery port forward restored to `http://127.0.0.1:8767/index.html`.


## 2026-09-18 17:29 UTC — buoyancy batch finished; 1,051 verified videos

- Namespace PVC audit checked every full completion: status=rendered, video_verified=true, MP4 exists, byte size equals the publication manifest. Verified 1,051 videos; zero invalid completions. 42 families have all 25 videos; O-44 has one older video. Remaining target=1,449. Counts still describe rendered candidates, not accepted visual quality.
- G-273 finished all 25 videos. All seven r20 batch pods exited successfully by 05:43 UTC; the prepared RTX 8000 pod and CPU staging/gallery pods subsequently reached their deadlines. No active render workers at the status check. Remaining families are not automatically queued; they still need scene repair/validation.
- Suspended the obsolete pending A100 r7 job after its entire a114 825-unit queue was verified complete. Used a temporary 250m CPU/512 MiB status pod, which completed its read-only audit and exited. No GPU allocated for counting.
- Artifact: `planning/status-20260918-172940.json`.


## 2026-09-19 — lower CPU, <=48 GiB GPUs, 2,357 completed candidates

- User requested deleting the prior fleet and reducing CPU; all A100 and >48 GiB GPUs forbidden going forward. Suspended remaining nonterminal old jobs and deleted campaign pods. Generated PVC files preserved.
- Finite CPU audit verified 2,357 completion markers against video existence and exact recorded byte size: 84 complete families, 14 partial, 143 remaining. Report planning/resume-r23.json. This is not visual acceptance.
- Updated cluster defaults to one 500m CPU worker, 12 GiB RAM, GPU-memory affinity <49153 MiB, and runtime checks rejecting A100/>48GiB/broken CUDA. Threads limited via environment. Ephemeral request/limit both24Gi. No tolerations or priority classes.
- Submitted full-retry-lowcpu-r23 for three interrupted/GPU-failed units; RTX A4000 16GiB landed. CPU verification saturates the smaller CPU request while GPU can idle; do not assume CPU right-sizing proves GPU utilization compliance. Observed cgroup peak10.3GiB keeps 12GiB RAM justified for this worker.
- Recovered complete O27 blue/pink spheres, retaining every native frame and static target mask. All175 source-frame comparisons and25 CPU compilation plans passed. Pale static fragments were verified within3px of the blue target and retained as ink, not absorbed into the moving sphere. Submitted one-worker full-pair-lowcpu-r24 for25 videos from isolated state-pair-v1. Render/visual checks remain pending.

### 2026-09-19 — r25 wooden-kit repair batch and CPU validation split

Launched bn2500-full-wood-lowcpu-r25 for 35 previously failed units using the kit's declared exact-outline polygon member when coarse circle/rectangle classification is incompatible. Original masks/islands/holes retained. GPU startup confirmed RTX A4000 16 GiB, 500m CPU/12 GiB RAM; no A100 or >48 GiB permitted. Immutable source c6520b9b682f05221dae5b76d6dc606d04a01f500efb483fdfa951e9bebeccef.

New deferred validation releases GPU work from CPU geometry/MP4 checks: pending-verification candidates only become completed videos through finite CPU finalizer jobs. Local actual-video integration checks passed decoding, atomic completion, idempotency, artifact-corruption rejection and black-frame rejection; Ruff passed. No local Blender execution. Cluster end-to-end validation still pending at launch. Supervisor and deployment artifacts: outputs/blender-natural-2500-20260917/planning/verify-r25, k8s/blender-natural-2500/full-wood-lowcpu-r25.json. Three r23 retries finished successfully; r24's 25 repaired ball videos still running. 80 other geometry failures are not fixed by this batch.

### 2026-09-19 — Final five-family recovery pilot r27

Fresh PVC audit:2420/2500 videos,95 full families,80 remaining. Previous ball25 and wood35 batches completed, including CPU validation. Recovered all25 source samples for the final5 families into isolated state-final-r27; all80 selected compile plans ready. O15 visible convex-hull overlap minimum0.913 across250 native frames; G222 reconstructed full circle masks overlap >=0.985 with filled source bodies; O34 all blue marker pixels covered and original labels/segments retained; O37 native colour state timeline drives complete signal-lamp lenses and physical emission. O22 preserves masks/timing and binds only substantial colored faces as blocks.

Launched three 500m CPU/12Gi GPU pilot workers, restricted <=48Gi and noA100; immutable bundle4c6fd80a3af4c33e6647c598c98a511877a37520d2fc19422384a40c5208580d. Five pilot videos cover all repaired families. Remaining75 manifest prepared but not yet submitted; visual and CPU pilot checks pending. All Blender execution stays on namespace svcl-self-improve. Artifacts planning/recovered-r27, planning/final-r27-queue.json, k8s/blender-natural-2500/final-pilot-r27.json.

### 2026-09-19 — Final production wave r28

Four r27 family pilots rendered and CPU-verified; images inspected. Added continuous measured lamp emission fade and its render audit record; restored designed O15 boundary structures and O34 solid red segments. All80 selected plans ready. Isolated source state-final-r28, archiveSHA e2303e708dca72cadc2504b433352ddc6be2b1153eb071423e3d1a3e2a59b7fa. Immutable renderer5f192cf95cf635e2ef1ab611061c06f523f10aa0fb19f7e119ffaa0abc35125f.

Launched bn2500-full-final-main-r28 with3GPUworkers(500mCPU/12Gi each,<=48Gi/noA100) for69renders:66outstanding+3pilotrefinements. Remaining9block-stack videos await ongoing O22pilot CPU/visualcheck; concrete manifest final-blocks-r28.json prepared. Baseline2420verified beforepilots. O22pilot peakmemory7.13GB supportsretaining12Gi ratherthan4Gi. GPU steady samples55-58% onlamp pilot.


## 2026-09-19 — family-by-family design review

The user rejected current render quality and requested a design review before further generation. Prepared one original benchmark example per family (100 families; sample 00000), exact first frames and prompts, and H.264 browser copies preserving resolution, frame rate and frame count. Authored ten distinct scene directions per family (1,000 total), including fixed task invariants and realism/ambiguity notes. Symbolic transformations remain explicit design/measurement displays where literal object behavior would be physically implausible. No Blender jobs launched. Review gallery source: `apps/family-review`. Validation: all family/idea counts, prompt hashes, frame hashes, and media timing checks passed; site production build passed. Await family/concept selection before any new Blender pilot.


## 2026-09-19 — researched family shortlists

Selected five ranked domain-transfer concepts for all 100 families (500 total) with three research agents and independent physical-fidelity reviews. Primary research: VIPE, KiVA, Physion, VIMA, Kubric and LucidSim. Each concept documents its scene, mechanism, domain shift, fidelity limits and citations; paper findings are distinguished from our design inferences. 218 physical, 199 instrumented and 83 representational concepts. No new Blender rendering or cluster operations.

Artifacts: `outputs/family-review-selection-20260919/selected-500.json` and `.md`; `docs/family-review-selection-method.md`. Published owner-private gallery version 2: https://vbvr-family-design-review.kokatekuntal.chatgpt.site — nested Site commit `0f7e4bb4d8fae5fac1ec814c7a6c19c03e8376bd`. Original examples and earlier 1,000 ideas retained. Full catalog/source integrity validation and production build passed. These ranks are design recommendations, not measured generalization or rendered-quality results.


## 2026-09-22 — owner-review gallery refresh and selective camera corrections

Published 220 of 380 natural clips across 44 complete families to the owner-private revision gallery, plus all 380 H.264 abstract references with explicit downloads. Replaced five G-3 bakeware clips with sequential supported lifts preserving the original XY routes and rigid dish geometry; all five pass continuous swept collision checks and retain separated destinations. Added five G-218 layered cheesecake clips with source-exact largest-angle marker placement. Perspective corrections remain family-specific. These clips await owner review; render completion is not visual acceptance.

G-240 remains held: edge paint was too subtle at gallery size. Two CPU previews now check tighter framing, more visible tools and a pigment line distinguishable from edge shadows. G-202 remains held because the alpine ridge still reads as regular fins. Archived and deleted terminal G-3/G-202 jobs after fetching outputs. Future three-frame previews use four CPU cores with no GPU; full-video workers retain permitted GPUs.

Artifacts: `outputs/owner-review-20260922/g3-collision-r4`, `g218-texture-r3`, `g240-finishing-r4`, `visual-review.json`, `job-logs/`; gallery source commit `67640978020f25a94e97fd845d8a3bd431517f34`, live version 8.


### Owner-review follow-up — G-240 and G-40

G-240 now has larger visible edge-paint rollers, tighter selective perspective framing and a thin inset pigment line distinguishable from the panel shadow. Five full samples in `outputs/owner-review-20260922/g240-finishing-r4/videos` pass source, codec, checksum and border-eligibility checks. Sample 00003 is intentionally static because all source pieces already have borders; gallery task notes make that explicit. O-53 wall-clock checks now compare every native hand angle and the requested hour advance; O-55 checks compare all recovered voxels and the fixed-elevation camera orbit.

G-40 was additionally requested. It is absent from the current 100-family gallery catalog. Reviewed training reference `combined_objects_spinning_00001325`: rotate in place, then translate horizontally from frame 17/35. Natural video location is still needed; request and source audit are in `outputs/owner-review-20260922/additional-reviews.json` and `g40-source-review/`. It is not counted as a benchmark rendering.

Resource follow-up: measured GPU utilization during rendering is not whole-job utilization. Short O-53/O-55 clips spend substantial extra time writing/encoding output; this reduces effective utilization. Future review workers omit the unused 768px transcode, use faster full-resolution encoding, and record end-to-end time plus a conservative utilization estimate. Generated CPU/GPU worker syntax verified; the changed encoding runtime still needs measurement on its next actual job. Completed CPU previews are archived and removed. G-202 r6 remains withheld because the foreground terrain still looks synthetic.

### 2026-09-22 — G-189 alignment correction and revised Hugging Face replacement

- G-189 native reference asks for a perpendicular red line through its designated midpoint. The old renderer used extracted stroke x=513 instead of candidate x=512 and centered the workbench on random-candidate extrema. Revised all five clips with the target centered, exact target x, surface-following guide, unchanged growth timing and 64-degree perspective; separated the mat from the bench to avoid coplanar artifacts.
- All five clip alignment/source/frame/checksum checks pass; deliberately shifting the line by one pixel fails the regression check. First/middle/last frames inspected. Gallery v10 published privately at the existing URL; 235 reviewable clips remain available.
- Owner explicitly requested replacing the previous 2,500-video campaign in xvreason/vbvr-natural-2500. Inventory found 2,491 old MP4s; removed old videos and obsolete metadata in cleanup commit aa05d86953e450613d8fe4f0f21bec99eb017ff9, then uploaded 235 revised clips across 47 families. Final data commit d0fcda63685751cdd7068742d4559f655c1e7185; every remote video SHA-256 and size matched, zero old variant paths remain, repo stays private. README/CSV/family metadata label owner visual review as pending. Upload tooling is resumable; only current gallery entries qualify.
- G-189 CPU preview and GPU video jobs archived and deleted after completion. Other 25 newly rendered clips are downloaded and pass mechanical checks but have not yet been added to gallery/dataset. O-45/00001 shows touching/overlapping paint pans and needs correction before publication.


### 2026-09-22 — gallery v11 and rendering source sync

- Published O-5, O-22, O-37 and O-39 (20 clips), bringing the private review gallery and xvreason dataset to 255/380 clips across 51 families. Source-specific checks cover toy identities/removal, crane attachment, fixture count/state traces, and corn-maze walls/routes. All await owner visual review. Gallery v11 source ca0bb56cc1aa829780b76370f6889f9127555ce9; video data commit 1afce7871c930c3d74a5c798f74752d733c92a2a.
- Synced 57 rendering-source/provenance files to the same private Hugging Face dataset in commit c57928ebc154e80727dc9cfe6916a562c63b8ec1. All 19 exact historical source bundles match recorded SHA-256 hashes; every uploaded clip is mapped to its bundle, recovered input and render settings. Readable current scripts are explicitly a work-in-progress snapshot. Shared HDRI/PBR assets remain a separately required, hash-pinned dependency on the project PVC. Every remote file content hash was checked.
- Added review_hf_code.py; future verified video uploads automatically sync code and per-video provenance. Parent research repository remains uncommitted.
- O-45 sequence probes recovered missing arithmetic labels and proper source shape variants, and separated touching paint pans. New o45-studio-r4 previews add visible aluminum rims, closer art supplies and a selective 52-degree perspective. lab-bracket-r2 previews check a detailed tiled laboratory for O-54 and a clearly machined, bolted rotation fixture for O-6. These remain diagnostic candidates, not published videos.


### 2026-09-22 — selected-version uploads and O-45 publication

- User requested the current selected version (five samples per family) for families outside the 76-family feedback list, preserving 50 uploads from another session. Fresh private-dataset inventory found exactly those 50 across ten families, bringing the previous total to 305. Their CSV rows matched local full-render hashes. Prepared the remaining 70 full-resolution clips from fourteen families, including completed G-45 samples; source, codec, frame count/rate and SHA-256 checks passed.
- Uploaded 70 selected clips plus five new O-45 clips. Dataset now has 380/500 selected videos: 260/380 within the feedback revision scope and all 120/120 outside it. Other-session paths and content are preserved. Metadata now covers both groups, with one family/sample entry per clip. Data commit 772219bb54e10639bd4330480084247b1b0267be; source commit ac5972fc19df5bcb3225c55093d8c2da07f666a2. All 380 remote video hashes and 63 source/provenance files verified; 23 exact source bundles map all uploaded clips.
- O-45 studio-r4: five 1024px native-rate clips pass sequence-kind, original numbers/polygons, pan-separation and reveal-timing checks. First/middle/last images inspected. Gallery v12 is live privately with 260 feedback revisions at the existing URL; source commit 2222c60dc95054a6418bf88e3b18e4528d00a07a. Owner acceptance remains pending.
- O-6 and O-54 previews show rigid brackets with bolted pivots/visible destination outlines and a calibrated water tank on a white tiled lab bench. Ten full clips are queued in lab-bracket-r4 using three GPU workers. Several clips per worker amortize setup; new metrics include worker startup in cumulative GPU-utilization estimates. Previous O-45 and preview jobs archived/deleted.

## 2026-09-24 — Natural EvalKit: scoring generated videos on VBVR-Natural, plus its validation battery

Built `src/think_gen/natural_evalkit/`, the natural-domain adaptation of the authors' VBVR-EvalKit. Same contract (`evaluate(eval_info, task_specific_only=True)`, per-family `_evaluate_task_specific`, In/OOD/overall `mean_score` plus a family-clustered bootstrap CI), same per-family criterion weights (EvalKit `275472f`, mapped criterion by criterion onto final-state / process / preservation / no-extra components in `specs.py`), and detectors that use the item's own natural render as the oracle instead of hard-coded colour: change field of the GT split into start and arrival zones, noise-floor-corrected progress `d0/(d0+d1)` inside those zones, first-frame templates for per-object endpoints, motion-centroid trajectories, robust per-channel Lab alignment on the static region. Family-specific rules for O-15 (bounce count / final position / path length / smoothness on the tracked ball) and the nine route families (endpoint, path-length ratio, in-order waypoints, axis-aligned moves). Design and results: `docs/natural-evalkit.md`.

**Validation battery** (`scripts/eval/natural_evalkit_battery.py`, cluster Job `k8s/natural-evalkit/job-battery.yaml`, 24 CPU, ~25 min): for each of the 500 items, 19 clips derived from its own GT — identity; 7 nuisances (JPEG q45, exposure ×1.15+8, blur σ1.5, noise σ6, 0.8×/1.25× pace, held ending); 3 partial-answer cuts; still-answer; answer displaced by ½ and 2 object widths; wrong-instance and wrong-splice from the sibling whose final state differs most; shuffled; reversed; frozen. 9,427 rows, zero errors, environment python 3.11.14 / numpy 2.2.6 / opencv 5.0.0 (the Mac's ffmpeg decodes slightly different pixels; the Job's numbers are canonical).

Control means over the 100 families: identity **0.987**; nuisances 0.90–0.98 (exposure 0.90 is the worst); partial 25/50/75 % **0.35 / 0.66 / 0.83** (monotone); still-answer 0.89; displaced ½ / 2 widths 0.52 / 0.38; wrong-splice **0.30**, wrong-instance 0.36, reversed **0.27**, frozen **0.23**; shuffled 0.68 (its last frame is usually still the answer).

Verdicts: **36 VALIDATED** (21 In-Domain, 15 OOD; incl. O-15 and 6 of 9 route families), **60 WEAK**, **4 BROKEN** (G-41, G-135, G-219, O-55), 2 unmeasurable items (G-193/00004, G-240/00003: the GT render changes nothing at 512²). Of the 60 WEAK, 31 fail only the nuisance tolerance (exposure in 21 of them; median drop 0.20 while separation stays at AUROC ≥ 0.9) and 20 fail only because the two-width displacement control does not move the score enough (O-23 0.92, O-5 0.87, O-34 0.80: multi-part or wide footprints where the displaced patch stays inside the tolerance zone, a limit of the control's construction more than of the evaluator). Only 2 families have AUROC < 0.9 (G-189 0.88, G-219 0.81). The four BROKEN: O-55's footprint is a rotating polycube (28 % of the frame; two samples read 0.31 on their own GT because the "static" region is not static), G-41's hop-and-hold clips give the route tracker too few moving frames (process 0.4 on identity), G-135 and G-219 each have one sample whose GT change field is misdetected.

What failed and why, in order of cost: (1) a first cluster run was OOM-killed because every control clip was materialised at once (19 × 300 MB per worker) — controls are now built lazily; (2) an uncapped adaptive threshold cut through the change itself when most of the frame changes (O-55 identity 0.34) — capped at 40; (3) exposure/JPEG/blur eroded the progress ratio because they add the same distance to both terms — subtract the frame's own static-region noise floor (80th percentile); (4) the onset split left a 6-pixel arrival sliver on the cluster's decode of G-134 — slivers under 10 % of the footprint now fall back to the whole footprint; (5) the displacement control moved only the largest arrival component — it now moves all of them.

Artifacts: `outputs/natural-eval/battery-v1/{battery_rows.jsonl,battery_summary.json,battery_report.md}` (local copies of the Job's PVC outputs `/outputs/natural-eval/battery-v1/`); snapshot `outputs/natural-eval/hf-8fe736e` (Hub `8fe736e`, prompts `natural-prompts-v2`); states `outputs/selected-renders-20260921/input` (= the frozen bundles' inputs); tests `tests/test_natural_evalkit.py` (15 pass); runner `scripts/eval/natural_evalkit_run.py`.

**Cross-check (same Job, `scripts/eval/natural_evalkit_crosscheck.py`):** the same 19 edits scored on the abstract twins by the authors' evaluator, 95 families (the O-18/O-19/O-23/O-34/O-53 rules crash on every re-encoded control). Abstract EvalKit: identity 0.90 (31 families below 0.85), frozen 0.38, reversed 0.39, wrong-splice 0.49, wrong-instance 0.65, displaced-two 0.52. Its median drop on the worst gating negative is **0.18 vs 0.55** for the natural evaluator; in 51/95 families a gating negative stays within 0.2 of its ceiling (4/95 natural). Where the abstract rule itself separates (34 families) the two instruments agree at Spearman 0.76 over the 19 control means (0.66 overall). The natural evaluator separates where the abstract one does not in 45 families; the reverse in 2 (G-13, O-5). Results: `docs/analysis/natural-evalkit-battery-v1/crosscheck_{summary.json,report.md}`.

## 2026-09-25 — O-2 paint colours calibrated and re-rendered (VBVR-Natural, 5 clips, not uploaded)

Owner review "O-2: have proper colors during mixing". The published `paint_mixing` clips (bundle `ae581fa6…`, `outputs/owner-review-20260922/new-scenes-r3`) had every paint element off by **CIEDE2000 10–35**. Cause: the scene-wide AgX view (its gamut can't reach targets like (0,126,126) or (7,0,73)), glossy paint, and recovered sRGB set as albedo under ~2.3–2.9× exposure with no calibration. The mixture timeline was already copied correctly from the recovered state; only its colour mapping was wrong.

Fix (O-2 only; `scripts/pilot_real/o2_paint_colour.py` + `paint_mix` in `review_new_scenes.py`): this scene alone uses the `Khronos PBR Neutral` view at exposure 0. Paint is matte and low-specular. Each albedo is solved from the measured per-element response: grey-card probe, `scene_linear = gain×albedo + offset`, max residual 0.005, inverted through Blender's own `pbrNeutral.cube` with per-channel floors. The mixture is still copied per frame.

Result (encoded video): 20 dollop/label elements at CIEDE2000 ≤ 2.4 (median 0.35), hue ≤ 1.5°. Final zone ≤ 1.0 in all 5 and darker than both pigments, as in the abstract. Zone timeline mean ΔE00 over frames 5–39 fell from 19.8–30.0 to 0.51–0.84, and it keeps the abstract's white → step at f5 → linear blend to f34 schedule. Camera, frames (40), fps (10), size and source hash are unchanged. Side effect: palette whiter, wood warmer (ΔE00 4.5–9 on non-paint regions). Residuals: 00001 magenta dollop G 108 vs 92 (highlight shoulder); 00002 near-black frames 30–33.

Artifacts: `outputs/o2-rerender-20260925/{report.md,O-2/<S>/,before_after.jpg,zone_timeline.{png,csv}}`. Package `5fb4ab61…` = frozen `ae581fa6…` with the two O-2 files swapped in. Jobs `review-o2-cal-20260925-probe`, `review-o2-v1-20260925-probe` (CPU) and `review-o2-final-20260925-videos` (GPU), manifests in `k8s/pilot-real/`. PVC `/outputs/owner-review-20260922/o2-final-20260925/videos/O-2-S1/`.


## 2026-09-28 — Omni photographic/physics prompt pilot

Tested both requested routes on O-15/00000 (billiards) and O-24/00000 (domino gap): photographic first-frame generation with no video / Blender / VBVR reference, and editing either source video. Added compact/minimal prompt probes, previous-interaction correction, and original-versus-cleaned photographic plate comparison. Code/configs live as new files in `../vbvr-natural-omni-photoreal`; existing G-5 campaign preserved.

Final new-pilot ledger: **19 video requests; 9 videos returned; 10 API errors (9×503, 1×404); 0 accepted final clips.** Returned-video screening: 5 count failures, 2 domino-outcome failures, 1 event-sequence failure, 1 photographic-quality failure. Do not report service errors as physics failures. Omni preview probes are separately labeled, not pooled as Omni 1.1 quality. The 47-word edit preserved a single ball/source-like motion but remained visibly rendered. With the same compact prompt, the cleaned plate retained one ball while the original produced two; n=1 per plate, no seed control, and image-edit/resolution differences prevent causal attribution. The cleaned clip still missed the required rebound sequence. Preview domino correction still left 3 fallen/5 standing instead of 2/6.

Artifacts: `outputs/omni-photoreal/physics-pilot-20260928/`, `physics-preview-probe-20260928/`, `physics-plate-probe-20260928/`; exact requests/prompts, videos, dense timestamped sheets, reviews and `campaign-summary.json`. Research: `docs/omni-physics-prompt-research-2026-09-28.md`. Full results/video links: `docs/omni-physics-pilot-results-2026-09-28.md`. Validation: 42 relevant tests passed, Ruff passed. No VIPE-quality claim, no dataset-scale rollout, no accepted-video substitution. No new-pilot calls pending at completion.


## 2026-09-29 — VBVR first-frame photographic Omni comparison

Executed the WorldReasonBench-style recipe on O-15, O-24, G-21, O-85 and O-34, sample 00000: abstract first frame → photographic setting; source video/task → assistant-authored natural-action plan; exactly one photograph plus one prompt sent to Gemini Omni 1.1 Flash. Compared short naturalized task prompts with 145–178-word planned prompts, two draws each, 720p/high thinking, identical inputs/settings within each family. No source video, Blender video, last frame or previous turn was attached.

Network recovered: **21 API attempts, 20 returned clips, one HTTP 400 preserved and then successfully retried**. Visual task screening: 3/10 short-prompt task passes (two cabinet clips and one domino endpoint), 0/10 planned-prompt task passes. The domino task pass still bends during landing. Final review disposition: **2 cabinet candidates, 18 rejected, 0 validated joint task/physics/realism passes**. Wrong billiard rebounds/extra balls, incorrect plaque rotation and detached drawing pens remain unresolved. These are small-sample visual findings, not a general prompt-length ranking or VIPE-quality claim.

Artifacts: `outputs/omni-photoreal/vbvr-first-frame-planned-20260929/` contains all twenty clips, exact prompts, sanitized requests, failed-attempt history, 24-frame overviews and per-clip reviews. Dense frame inspection covered the leading cabinet clip and both baseline domino falls. The comparison page was opened in Chrome at `http://127.0.0.1:54836/`. Protocol/results: `docs/omni-vbvr-first-frame-planned-2026-09-29.md`. Next changes are documented hypotheses, not a second submitted generation round.


## 2026-10-08 — Omni EvalKit phases 1–3 and WAN2.2 smoke

Implemented a frozen 409-item/97-family scoring contract, Omni manifest and prediction loading with fixed denominators, and an auditable baseline diagnostic runner. Revised prompt release: `xvreason/vbvr-natural-omni@f88e419bd1f763c980519a41c96e182a948c5916`. Existing numerical scoring rules are unchanged; every Omni score remains diagnostic-only and semantically unvalidated.

Kubernetes baseline: 31 videos across 17 families, 713 requested control records (709 numeric, four explicitly N/A), zero runtime errors. Identity mean 0.8495 by item. Legacy checks: six passing, five weak, six broken. Known conflicting G-202/00001, O-30/00004 and O-58/00002 references still self-score near 1.0; passing this battery does not establish compliance with revised prompts.

Generated and scored four WAN2.2-TI2V-5B clips using the shared ThinkGen pipeline, pinned DiffSynth, seed 1, 50 steps, 1024×576 at 24 fps. Four successes, zero generation or evaluator errors; all file hashes/decodes/formats verified. Diagnostic scores: G-131/00000 0.2003; G-18/00000 0.6598; O-21/00000 0.2105; O-58/00001 0.3377 (mean 0.3521, not benchmark accuracy). G-18's visually failed destination behavior scores above its reference self-score, exposing a measurement failure.

The H100 job was externally preempted once, then completed on exp-19-09; jamming/amusing were excluded. CPU scoring was rerun with the exact baseline image after a floating tag resolved to a different Python patch. Final CPU runs use Python 3.11.16, NumPy 2.4.6 and OpenCV 5.0.0. Four descriptive contract corrections that raced with baseline startup are archived byte-for-byte; scoring code and weights are identical.

Validation: 106 tests passed, Ruff and contract checks passed; four Blender identity/frozen regressions retain expected separation. All code/configuration, source hashes, run receipts, masks/tracks, generated videos and visual spot checks are preserved. Results: `reports/omni-evalkit-phase123-20261008.md`; artifacts: `outputs/omni-evalkit-phase123-20261008/` and the same root on the PVC. Later semantic scorers and validation remain future work.


## 2026-10-23 — Natural EvalKit diagnostic integration and packaged CPU smoke

Continued the retained WP0–WP7 plan on `natural-eval-integration-20261023` in this repository and the sibling `../VBVR-EvalKit-natural`; no push, upload, release change or model generation. The sibling implementation is committed through `a80f12e240817677b12b3942052ed92cdf98e575`. Existing October 8 changes and unrelated work remain preserved and unstaged.

Finished the second check of 81 prompt proposals in 27 families. Final candidate inventory: 46 edits (45 photoreal, one Blender), 27 staging issues and 40 owner calls. The decision sheet includes exact before/after text and evidence; no candidate has been applied. Rewrote the interrupted literature sections from complete saved findings, with targeted primary-source checks and recorded Paper Lantern evidence.

Imported four 500-item manifests (abstract r1/original, Blender r1, photoreal r15), preserving exact conditioning text and separate prompt/media hashes. All 1,500 unique reference videos fully decoded and final release checksum verification passed. Missing natural final frames are derived outside the release. Exact raw parity: 100/100 abstract-family fixtures against unchanged upstream in the recorded separate environment, and 500/500 self results in each natural domain against the prior pinned local run. The abstract environment lacks OCR/torch, so this is adapter compatibility, not full historical validation.

Full diagnostic controls retain all 2,000 rows. Blender self/frozen observed means: 0.996434 / 0.233282, with 499 numeric and one unmeasurable item per run. Photoreal: 0.892885 / 0.254615, with 496 numeric and four unmeasurable items per run. Unknowns remain unresolved in operational bounds; semantic means remain null. Preflight bounded concurrency from measured peak RAM; six streaming probes are separately versioned and do not change these baseline scores.

Validation: **126 CPU tests passed, one older-private-snapshot test skipped; lint passed**. The unpacked 99-file source bundle passed a fresh five-family CLI smoke in each natural domain: five exact self matches, one deliberately corrupt control, one synthetic failure and 493 missing submissions, with all 500 rows retained. An initial harness attempt resolved the virtualenv symlink to system Python; its six instrument errors were preserved, the interpreter selection fixed, and both smokes passed on rerun. Source archive SHA-256: `7ae20e5c72df4befea7fbc2ee6ec0e2a493ad643491fac1436bfae047b77ec96`.

WP4 semantic adjudication/domain-native mappings and WP5 independent perception/human-label validation remain pending; no family passes G3 and no G4 benchmark is released. Five predicate pilots and a bounded decoder are implemented, with missing evidence/calibration abstaining. Owner selected 14 available Wan2.2-A14B/LTX-2.3 configurations; both revised 50K cells remain pending. Per the latest owner instruction, finish evaluator adaptation and its smoke tests before investigating unknown training configs or moving to real model evaluation.

Results and reproduction: `docs/analysis/evalkit-natural-2026-10-23/integration-results.md`, machine-readable verification and per-family control CSV beside it; prompt decisions in `prompt-review/owner-decisions.md`. Private artifacts: `outputs/evalkit-natural-20261023/session-20261023/`; imports: `outputs/evalkit-natural-adaptation-20261023/manifests/`; evaluator usage: sibling `docs/natural-eval.md`.


## 2026-10-23 — Native semantic pilots, human review packets and checkpoint forensics

Continued the retained plan on `natural-eval-integration-20261023`; evaluator fork commit `ce5b951d32286c2c4e62842996292929670cce4c`. Added five native perception extractors and full task wrappers, a manifest-bound experimental runner, independent-human-label screening and adversarial regressions. Upstream abstract scoring and vendored diagnostics are unchanged. Original dirty work remains preserved.

Prepared 50 hash-bound annotation candidates and two blinded human reference packets. The independent AI audit was frozen before scorer-output inspection: 13 candidate-consistent references, two fade/lift violations, four suffix-fade interpretation cases and 31 unresolved cases. The owner will arrange two human reviewers; no human labels have been received. The existing 46 prompt candidates, 27 staging issues and 40 owner calls remain unapplied.

Final smoke: 150 actual video attempts (50 references, 50 frozen controls, 50 early prefixes), representing 25 paired source items. Eight candidate satisfied judgments, 54 candidate not-satisfied judgments, 88 abstentions, zero instrument errors. Every run retains its 500-row inventory and null official scores. O-31 has no complete-reference coverage; other families retain explicit identity, occlusion, geometry and process gaps. All current replay items are development-exposed; no family passes G3. Reference/transform labels were not assumed.

Validation: 181 CPU tests passed, one unavailable dataset-snapshot test skipped; Ruff passed. Counterexamples closed marker-shape, deletion-teleport/reappearance, terminal-stop and evidence-storage false-pass paths. The 113-file source/environment package was hash-verified after unpacking; new CLIs and natural-worker description succeeded. Archive SHA-256 `b1e6d28f60b36189d9eae52bcd43cbb47022f8660803174c0e7a37c83cf2b015`. All 7,512 release checksums passed.

After these engineering smokes, inspected all 21 requested adapter headers across 14 available configurations: factor dimension 32/BF16, 400 A/B pairs per Wan expert and 1,152 per LTX adapter. LTX includes audio and cross-modal factors. Only 3,496,136 header bytes read; zero tensor payload. Squashed HF history and bounded local searches did not recover exact base revisions, trainer commit, alpha/scaling or training FPS. Older local batch-4 A14B recipes are different runs and were not substituted. Both missing revised 50K configurations remain pending; the ten-clip/six-GPU-hour proposal is not launched or approved.

Results: `docs/analysis/evalkit-natural-2026-10-23/semantic-pilots/results.md`; human packets in its `human-review/` directory; forensics in `checkpoint-forensics.md` beside the model proposal. Artifacts: `outputs/evalkit-natural-20261023/semantic-continuation/`. No push, upload, release edit or model generation occurred.


## 2026-10-26 — Reviewer and evaluator bias methodology audit

Re-read the retained WP0–WP7 plan, human reference workflow, native semantic pilot
results and `semantic_validation.py`. Researched primary annotation/uncertainty
literature with Paper Lantern and inspected five pinned evaluation repositories.
Saved the findings and provenance in
`docs/analysis/evalkit-natural-2026-10-26/reviewer-bias-audit.md` and adjacent JSONs.

Added plan §5.1 and targeted WP4/WP5/WP7 requirements: preserve independent labels
and defensible disagreement, measure agreement separately from correctness, use
fresh source-item-disjoint validation and probability audits, predeclare risk and
coverage criteria, audit model-dependent perception errors, and report common-rule
score/ranking sensitivity separately from sampling intervals. Clarified that the
browser quick pass is triage and current references are development-exposed.

Verified downloaded source hashes and illustrative uncertainty arithmetic; checked
changed documentation links and whitespace. No accuracy estimate or new human
labels were produced. These are documented requirements, not implemented reporting
tools or passed qualification gates. No scorer code, released data, generation,
paid judge call, push or upload was changed or performed by this audit. Raw research
artifacts are in `outputs/evalkit-natural-bias-audit-20261026/`.


## 2026-10-26 — Realign natural adaptation with upstream merge-pro-eval

Owner clarified that the target is the existing VBVR-Pro/EvalKit approach, not a
separate evaluation method. Verified remote `merge-pro-eval` still resolves to
`2377db486e66873d6baf7898b70a87e7198b3885`; checked all 100 hybrid class bindings
(73 Pro, 27 legacy) against the pinned source and confirmed upstream Python source
identity in the evaluator fork. Inspected executed formulas for G-131, O-15, O-31,
O-39 and O-58; declarations/docstrings are not always the actual formula.

Corrected the plan and execution/start handoffs: preserve upstream task formulas,
weights and score thresholds, adapt natural perception/metadata, and validate with
upstream-style controls and targeted failure checks. Reuse existing infrastructure;
keep the old natural scorer historical and defer independent semantic predicates
and the broad human-label study. Full human reference packets do not block core
adaptation/smokes. Existing scores and validation flags remain unchanged.

Evidence: `docs/analysis/evalkit-natural-2026-10-26/upstream-alignment.md` and
`alignment-verification.json`. Checked source bindings, documentation links and
whitespace; no scorer execution or model generation was performed in this audit.
Natural adapters for the actual hybrid scorers remain to be implemented; merely
changing the current CLI backend cannot supply them. No push or upload occurred.


## 2026-10-26 — Close Blender prompt and reference review

Owner selected prompt finalization plus affected Blender reference repairs.
Closed all 36 outstanding October 23 Blender cases: 33 accepted media repairs,
one prompt-only edit, one indexing clarification and one valid no-action control.
Applied 13 prompt edits across 39 changed items, including four otherwise-OK O-61
siblings for consistent slot counting. Retained the prior 464 OK decisions and
all historical flags; this is not a claim of universal dataset correctness.

Built `outputs/vbvr-domain-transfer-blender-r2` as a separate local snapshot.
Repairs cover red-ring material, central-button selection, accidental tangency,
missing circle, answer-revealing guides, START visibility, endpoint marking,
LEGO target visibility, absorption colors, insertion order and biscuit framing.
O-61 positions 4/7 were confirmed from temporal evidence; the sixth final position
results from subsequent gap closing and does not justify changing 7 to 6.

Validated all 33 repaired videos / 1,812 native frames, scene contracts and sampled
visual evidence. Eight focused tests and Ruff pass. All 7,512 original file hashes
pass; all 7,559 new release hashes pass. All 500 Blender prompt representations
agree and all 33 replacement first-frame PNGs equal the decoded video first frame.
All 4,502 other-domain files/prompt manifests remain byte-identical. Strict file
allowlisting permits only 155 changed existing files; 7,357 remain unchanged.

Source bundle SHA-256:
`b463e186d624a89d360395cf9ed885d65455bd40439c4d3eedee0cbb4aefe054`.
Release manifest SHA-256:
`f75c41407c3df706b32aa5006c60bc0e036e9f95cffa83740ccf497caa610b8c`.
Full rendering used one Quadro RTX 6000, two concurrent processes, 2 CPUs and
4 GiB RAM with equal CPU/memory requests and limits; no priority class or added
tolerations. The finite Job completed in approximately 38 minutes; live GPU
utilization was 100%, with sampled aggregate metrics retained per clip. Deleted
all closure Jobs/pods and verified absence. Prior WAN jobs remain stopped.

Report: `docs/analysis/blender-closure-2026-10-26.md`; receipts/source patches,
media audit and release verification: `outputs/blender-closure-20261026/`.
Reused the literature review plus targeted Paper Lantern evidence; temporal
checks informed by MoVer (arxiv:2502.13372), without importing its algorithm or
claiming its performance. No push/upload/publication or model generation.
Natural-domain EvalKit adaptation/qualification remains separate unfinished work.


## 2026-11-02 — First actual upstream natural adapters and controls

Implemented G-131 selection and O-15 bounce in sibling VBVR-EvalKit-natural,
commit 18d0e31163f73a1e34fca21c576f337b5849d640. The hybrid-natural backend
inherits pinned upstream task calculations and adapts native observations.
Target inventory remains 500 Blender + 500 photoreal = 1,000 natural references,
plus 500 abstract compatibility twins. This milestone covers 20 natural videos;
98 families remain unsupported. Imports use separately pinned Blender r2 and
unchanged photoreal r15; original releases were preserved.

Six full-inventory development control runs produced 60 supported attempts:
50 numeric, ten unmeasurable. Selection reference means are 1.000 Blender and
0.951 photoreal (5/5 each); all ten frozen selection controls score zero.
Bounce reference means are 1.000 Blender and 0.865 photoreal, with 4/5 measurable
in each domain. Two missing tracks and three photoreal extra-component counts
remain visible. Frozen bounce scores remain nonzero under inherited formulas.
These are development controls, not model accuracy or broad semantic validation.

Exact same-environment abstract parity: 100/100 task families. Test suite:
190 passed, one skipped under upstream-compatible Python 3.12.3, NumPy 1.26.4,
OpenCV 4.11.0; Ruff and whitespace checks pass. All six final worker fingerprints
match current source/runtime bytes. No human score labels were imported; prior
native image regions were reused with strict prompt/video/first-frame hashes.
The targeted Paper Lantern query returned no matching evidence; no paper claim
was invented. Continue O-15 perception fixes, then O-31/O-39/O-58 and remaining
family groups before real model evaluation. No GPU generation, push or upload.

Report: docs/analysis/evalkit-natural-2026-11-02/results.md. Tracked numerical
receipt: results.json and control-summary.csv in the same directory. Full raw
runs, earlier development failures, environment receipt and evaluator archive:
outputs/evalkit-natural-upstream-20261102/.


### 2026-11-07 — Wan 5B Blender/Omni evaluation restarted

Owner selected base Wan 5B and authorized evaluation. Two-family development
scope only: 20 cases; 98 families lack finalized natural adapters. Full benchmark
score remains unavailable. CPU preflight verified all twelve model files;
31 generation/collection tests pass. A100 smoke is running; model results are
pending. Reference controls retain detector failures, so no supported-subset
mean should be described as validated benchmark accuracy. Details and final
status: [evaluation record](docs/analysis/wan5b-natural-evaluation-2026-11-07.md).

Update: A100 smoke completed; G-131/00000 scores 0.0 in both domains, with
69/184-second generation times and successful full decode. Remaining 18 cases
are queued on one A40 and one A100; detached collection/scoring is active. The
local 4090 became occupied by unrelated work and was not used. These two smoke
scores are not final domain means or full-benchmark accuracy.
