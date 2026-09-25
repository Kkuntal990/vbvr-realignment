Both reports are written and the sentinel printed. Here are the findings.

---

# AUDIT COMPLETE — `audit-evalkit` (job `audit-evalkit`, pod `audit-evalkit-r9fxr`, Succeeded, 2026-08-28T02:22:37Z)

**Artifacts (all numbers below are read out of these, not recalled):**
- `/outputs/analysis/evaluator_audit.json` (1,164,435 B, schema `vbvr-evaluator-audit/v1`, records SHA-256 of all 10 EvalKit part files + `__init__.py` + `base_evaluator.py`)
- `/outputs/analysis/bench_state_audit.json` (1,930,831 B, schema `vbvr-bench-state-audit/v1`, generated 2026-08-28T02:22:36Z)
- `/outputs/logs/audit-evalkit.log` — full readable summary, sections A–H
- Manifest: `/Users/kuntalkokate/svcl-projects/think-gen-natural-alt/k8s/natural-alt/job-audit-evalkit.yaml` (CPU-only; parsed pod spec has **no** `tolerations`, **no** `priorityClassName`, **no** `nvidia.com/*` key; cpu 4 / mem 16Gi). Staged to the isolated `/outputs/think-gen-src-audit`; `ccnf-restage` and `/outputs/think-gen-src-natural-alt` untouched.
- Reconciliation: `ruff format`/`check` clean, `pytest tests -q` = **366 passed** (285 pre-existing + 81 new), both CLIs work, both emit documented schema.

---

## 1. What EvalKit actually reads — the decision-relevant answer

**65 of 100 families (325 of 500 items) never score a single intermediate frame.**

| frame class (generated clip) | families | items |
|---|---|---|
| `first_and_final` | 42 | 210 |
| `final_frame_only` | 23 | 115 |
| `sampled_frames` | 19 | 95 |
| `all_frames` | 16 | 80 |
| `unknown` | **0** | 0 |

Zero families resolved to `unknown` — the interprocedural walk resolved every one of the 100 `_evaluate_task_specific` entry points, so this is a complete census, not a sample. Folding in the GT reference frames barely moves it (65 endpoint-only either way; only O-37 and one other shift).

**This strongly supports the masked-composite hypothesis.** For 65 families the generator is completely unconstrained mid-clip; only the endpoint frames carry score. Only **5 families read the GT video at all** (`gt_frames`): G-13, G-16, G-18, O-15, O-24.

**The counterweight, and it is real: 15 families difference raw pixels against the GT frame** — G-193, G-21, O-12, O-14, O-21, O-23, O-25, O-27, O-29, O-30, O-33, O-34, O-37, O-47, O-62. Any natural restaging changes every pixel, so these score near zero however correct the reasoning is. Intersecting the two: **56 families / 280 items are endpoint-only AND carry no raw-pixel-vs-GT check** — that is the honest size of the design's free space.

## 2. The 34-themeable-family list — **16 of its names are not bench families at all**

⚠ **CONTRADICTS THE BRIEF, LOUDLY.** The list supplied has **38** names (not 34), and **16 of them do not exist in VBVR-Bench or in EvalKit's registry**: `O-87, G-35, G-48, G-36, O-66, G-33, G-34, G-7, G-11, G-1, G-2, G-19, G-165, G-27, G-30, G-12`. Verified two ways — the registry↔disk cross-check reads `n_registry_tasks: 100`, `n_bench_task_dirs: 100`, **`in_registry_not_on_disk: []`, `on_disk_not_in_registry: []`** — and by listing the 100 task dirs directly. These 16 are training-corpus families only.

Consequences:
- **"~34 of 100 bench families ⇒ ~170 of 500 samples" is wrong. It is 22 of 100 ⇒ 110 of 500 items.**
- **G-12 — one of the five families the v3 Blender renderer was built for — has no bench presence whatsoever.** That renderer work cannot produce a bench item for G-12 by any route.
- **21 of the 22 real themeable families are In-Domain; only O-39 is Out-of-Domain.** The project's primary endpoint is the family-clustered OOD mean. A natural set built from this list is almost entirely In-Domain and cannot move the headline endpoint.

Frame class of the 22 that do exist: **7 `final_frame_only`, 6 `first_and_final` (13 endpoint-only), 6 `sampled_frames`, 3 `all_frames` (9 read mid-clip)**. The 9 mid-clip ones are O-24, O-23, O-75, O-15, G-21, O-31, O-32, G-5, G-8. **8 of the 22 do raw pixel identity vs GT** (G-21, O-21, O-23, O-25, O-29, O-30, O-34, O-37). Only **7 of 22** are both endpoint-only and pixel-identity-free: G-3, G-29, O-18, O-19, O-38, O-39, O-55.

## 3. Colour hardcoding — the quoted "86 of 100" is **CORRECTED to 77**

| measure | count |
|---|---|
| converts to a non-grayscale colour space anywhere in the class | **86** |
| hardcodes a colour VALUE anywhere in the class | 79 |
| **hardcodes a colour value reachable from `_evaluate_task_specific`** | **77** |

The **86 is exactly reproducible but counts the wrong thing** — it is the colour-space-conversion count, not colour hardcoding. Under `task_specific_only=True` only code reachable from `_evaluate_task_specific` can affect `mean_score`, and that is **77**. The 79→77 gap is dead helpers left by rewritten evaluators (clearest case O-30, whose colour detectors are reachable only from a retired `_evaluate_task_specific_old` — O-30 measures `colour_dependence: none`). Full corpus split: **hardcoded_colour 77, grayscale_only 12, relative_colour 10, none 1**. Of the 22 real themeable families, **18 hardcode colour reachably**.

## 4. The ~0.92 ceiling is **not** an evaluator score cap

⚠ **CONTRADICTS a stated belief.** Only **1 family of 100 is statically capped below 1.0**: **O-19**, whose `symmetry` sub-score has only constant assignments {0.2, 0.8} at weight 0.3 → `static_max_score 0.94`. Every other family can reach 1.0 by construction. So the empirical ~0.92 (GT fed back scores 0.9214) is **not** explained by hard caps in the return path — it comes from detector tolerances failing on real pixels. That matters: it means the ceiling is a *detector sensitivity* property and can move with rendering, which is the opposite of an immovable cap.

## 5. Latent state — **the bench does ship metadata.json, for 15 items**

⚠ **CONTRADICTS THE BRIEF.** Measured per-item file inventory over all 500 items: `first_frame.png 500, final_frame.png 500, ground_truth.mp4 500, prompt.txt 500` — plus **`metadata.json` 15**, `insertion_indices.txt` 5, `.ipynb_checkpoints` 4. Zero items are missing an expected file.

The 15 are **G-167, G-218, O-65** (5 items each, all Out-of-Domain), and they carry **full generator latent state** — I read one: exact polygon vertex coordinates, `longest_side_index` (the answer), `polygon_color`/`outline_color`/`circle_color`, `param_hash: 74accead72da55f7`, `generation.seed: 42`. O-65 ships per-object type/colour/size/`initial_center`/`target_center`. Separately, **all 5 O-30 items ship `insertion_indices.txt`** — answer-adjacent data the brief never mentions.

The bench index files carry nothing: `VBVR-Bench.json` keys are `[final_frame_path, first_frame_path, first_image, ground_truth_video_path, id, prompt, prompt_path]`, `bench_metadata.csv` is `[video, prompt]` — both `carries_parameters: False`.

**Route distribution over the 500 items:**

| route | families | items |
|---|---|---|
| `local_metadata` | 3 | 15 |
| `regenerable` | 5 | 25 |
| `prompt_derivable` | 31 | 155 |
| `pixel_derivable` | 44 | 220 |
| `none` | 17 | 85 |

**Read this honestly.** Only the first two are *demonstrated* state. `prompt_derivable` means the prompt has numeric/colour/coordinate slots — partial state, not full. `pixel_derivable`, the largest bucket, only means the frames separate into 2–60 stable saturated colour clusters; it is a *plausibility* signal, and the analyser's own note says the blockers cut both ways (`no_saturated_colour` 12 families are greyscale/outline-coded, where colour is simply the wrong probe; `palette_changes` 7 are families whose answer *is* a colour change, e.g. O-16). **So the defensible floor is 40 items with real state, not 500.**

The 5 `regenerable` families are G-131, G-134 (training clips carry `metadata.json` at coverage 1.00, with `param_hash` + `seed`) and O-15, O-18, O-39 (regenerated state on the PVC: 359/331/341 `metadata.json` under `theme-smoke`/`natural-alt`, with the `VBVR-DataFactory` generator repo recorded).

**Two further training-corpus facts that bound the fallback:**
- **Only the In-Domain 50 have any training-corpus counterpart.** All 50 bench families with a training dir are In-Domain; the OOD 50 have none. There is no "build it from training items" fallback for the half of the bench that carries the primary endpoint.
- **Only 2 of those 50 In-Domain families carry per-clip `metadata.json`** (G-131, G-134). The generalised belief that training clips carry the full generator record holds for 2 families, not broadly. And **0 bench clips are byte-identical to any training clip** (checked where it could pay off).
- Caveat on both: `--scan-train-clips 400` against families of up to 10,000 clips; coverage read 1.00 in both hits, so this is family-level, not a sampling artifact — but a family with sparse metadata deeper in its clip list would be missed.

## 6. Cross-tab — frame class × state route (the design's real target set)

Largest cells: `first_and_final × pixel_derivable` 23 fam / 115 items; `final_frame_only × prompt_derivable` 9/45; `sampled_frames × prompt_derivable` 9/45; `final_frame_only × pixel_derivable` 9/45. The two cells with *demonstrated* state are small: `first_and_final × local_metadata` 3 fam / 15 items and `first_and_final × regenerable` 3/15 (+1 fam each in `final_frame_only` and `all_frames`).

## 7. Housekeeping observed
`Out_of_Domain_50_part1.py.orig` (96,242 B, dated Aug 3 02:14, one byte-count off the live 96,257 B `part1.py` dated the same minute) exists in the evaluators package as instructed to report. It is excluded from the audit (`skipped_files`) and is not importable as a module, so it cannot affect scoring — but a stale `.orig` sitting beside a hand-edited scorer is worth someone's attention given the project already ate one scorer-version-induced +0.0162 headline shift.

## Bottom line for the design decision
The masked-composite hypothesis's **frame-access premise holds and is stronger than hoped**: 65/100 families are endpoint-only, 56/100 (280 items) are endpoint-only with no pixel-identity trap. Its **latent-state premise is where it breaks**: only 40 of 500 items have demonstrated recoverable state, and the family list the plan is built on is 16 names of misfire — the real bench-resident themeable set is 22 families / 110 items, of which **21 are In-Domain**, so as scoped it cannot move the OOD endpoint at all. Rescope the themeable set against the measured 100-family registry before any further build.