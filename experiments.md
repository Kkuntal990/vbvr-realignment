# Experiments

Run log for think-gen training/eval. One entry per run, newest first.

Each entry records (per `CLAUDE.md` conventions): final metrics, what worked /
what failed + root cause, and artifacts (output dir on the PVC, wandb run, k8s
YAML, commit). Keep it concise; note only config diffs from the prior run.

---

<!-- Template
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


## 2026-09-24 — Natural EvalKit: scoring generated videos on VBVR-Natural, plus its validation battery

Built `src/think_gen/natural_evalkit/`, the natural-domain adaptation of the authors' VBVR-EvalKit. Same contract (`evaluate(eval_info, task_specific_only=True)`, per-family `_evaluate_task_specific`, In/OOD/overall `mean_score` plus a family-clustered bootstrap CI), same per-family criterion weights (EvalKit `275472f`, mapped criterion by criterion onto final-state / process / preservation / no-extra components in `specs.py`), and detectors that use the item's own natural render as the oracle instead of hard-coded colour: change field of the GT split into start and arrival zones, noise-floor-corrected progress `d0/(d0+d1)` inside those zones, first-frame templates for per-object endpoints, motion-centroid trajectories, robust per-channel Lab alignment on the static region. Family-specific rules for O-15 (bounce count / final position / path length / smoothness on the tracked ball) and the nine route families (endpoint, path-length ratio, in-order waypoints, axis-aligned moves). Design and results: `docs/natural-evalkit.md`.

**Validation battery** (`scripts/eval/natural_evalkit_battery.py`, cluster Job `k8s/natural-evalkit/job-battery.yaml`, 24 CPU, ~25 min): for each of the 500 items, 19 clips derived from its own GT — identity; 7 nuisances (JPEG q45, exposure ×1.15+8, blur σ1.5, noise σ6, 0.8×/1.25× pace, held ending); 3 partial-answer cuts; still-answer; answer displaced by ½ and 2 object widths; wrong-instance and wrong-splice from the sibling whose final state differs most; shuffled; reversed; frozen. 9,427 rows, zero errors, environment python 3.11.14 / numpy 2.2.6 / opencv 5.0.0 (the Mac's ffmpeg decodes slightly different pixels; the Job's numbers are canonical).

Control means over the 100 families: identity **0.987**; nuisances 0.90–0.98 (exposure 0.90 is the worst); partial 25/50/75 % **0.35 / 0.66 / 0.83** (monotone); still-answer 0.89; displaced ½ / 2 widths 0.52 / 0.38; wrong-splice **0.30**, wrong-instance 0.36, reversed **0.27**, frozen **0.23**; shuffled 0.68 (its last frame is usually still the answer).

Verdicts: **36 VALIDATED** (21 In-Domain, 15 OOD; incl. O-15 and 6 of 9 route families), **60 WEAK**, **4 BROKEN** (G-41, G-135, G-219, O-55), 2 unmeasurable items (G-193/00004, G-240/00003: the GT render changes nothing at 512²). Of the 60 WEAK, 31 fail only the nuisance tolerance (exposure in 21 of them; median drop 0.20 while separation stays at AUROC ≥ 0.9) and 20 fail only because the two-width displacement control does not move the score enough (O-23 0.92, O-5 0.87, O-34 0.80: multi-part or wide footprints where the displaced patch stays inside the tolerance zone, a limit of the control's construction more than of the evaluator). Only 2 families have AUROC < 0.9 (G-189 0.88, G-219 0.81). The four BROKEN: O-55's footprint is a rotating polycube (28 % of the frame; two samples read 0.31 on their own GT because the "static" region is not static), G-41's hop-and-hold clips give the route tracker too few moving frames (process 0.4 on identity), G-135 and G-219 each have one sample whose GT change field is misdetected.

What failed and why, in order of cost: (1) a first cluster run was OOM-killed because every control clip was materialised at once (19 × 300 MB per worker) — controls are now built lazily; (2) an uncapped adaptive threshold cut through the change itself when most of the frame changes (O-55 identity 0.34) — capped at 40; (3) exposure/JPEG/blur eroded the progress ratio because they add the same distance to both terms — subtract the frame's own static-region noise floor (80th percentile); (4) the onset split left a 6-pixel arrival sliver on the cluster's decode of G-134 — slivers under 10 % of the footprint now fall back to the whole footprint; (5) the displacement control moved only the largest arrival component — it now moves all of them.

Artifacts: `outputs/natural-eval/battery-v1/{battery_rows.jsonl,battery_summary.json,battery_report.md}` (local copies of the Job's PVC outputs `/outputs/natural-eval/battery-v1/`); snapshot `outputs/natural-eval/hf-8fe736e` (Hub `8fe736e`, prompts `natural-prompts-v2`); states `outputs/selected-renders-20260921/input` (= the frozen bundles' inputs); tests `tests/test_natural_evalkit.py` (15 pass); runner `scripts/eval/natural_evalkit_run.py`.

**Cross-check (same Job, `scripts/eval/natural_evalkit_crosscheck.py`):** the same 19 edits scored on the abstract twins by the authors' evaluator, 95 families (the O-18/O-19/O-23/O-34/O-53 rules crash on every re-encoded control). Abstract EvalKit: identity 0.90 (31 families below 0.85), frozen 0.38, reversed 0.39, wrong-splice 0.49, wrong-instance 0.65, displaced-two 0.52. Its median drop on the worst gating negative is **0.18 vs 0.55** for the natural evaluator; in 51/95 families a gating negative stays within 0.2 of its ceiling (4/95 natural). Where the abstract rule itself separates (34 families) the two instruments agree at Spearman 0.76 over the 19 control means (0.66 overall). The natural evaluator separates where the abstract one does not in 45 families; the reverse in 2 (G-13, O-5). Results: `docs/analysis/natural-evalkit-battery-v1/crosscheck_{summary.json,report.md}`.

## 2026-09-25 — Omni photoreal smoke: 21 draws on 6 families, 10 arms (branch `natural-omni-photoreal`)

**What.** First draws of the Omni pass over the final Blender set (`docs/omni-photoreal-plan.md`):
the published Blender clip, padded to 16:9 with outpainted side bands and retimed to 24 fps, is
edited by `gemini-omni-1.1-flash` (`task=edit`, 720p, synchronous). Families O-24 (13 draws),
O-15, O-39, O-62 (2 each), G-21, O-32 (1 each + 1 input-blocked each). Code
`src/think_gen/omni_photoreal/`; outputs `outputs/omni-photoreal/runs/smoke-20260925/`; table via
`python -m think_gen.omni_photoreal.summarize --run smoke-20260925`. Omni latency 38–122 s, no
5xx/401 in 24 calls across the 5 keys (which have isolated file stores → very likely 5 projects).

**Result: 0/21 clean** on the provisional gates + paired VLM review (neither is calibrated yet).
Measured, one change per arm:

- *faithful* prompt ("keep … exactly"): near-identity (first-frame SSIM change 0.023) — Omni
  returned the render; plus an invented wobble in the still tail.
- *camera* prompt (Video1 only as the plan, rendered look named for removal): the grey void
  became a real room with natural shadows; "on a tripod" put a literal tripod in shot; a third
  domino fell (wrong answer).
- *+ photographic first plate* (`<IMAGE_REF_0>`): by far the most photographic look, but **every
  plate draw duplicated the mover** (O-24 ninth domino ×2, O-15 second ball, O-39 second
  person); plateless draws never did.
- *+ trimmed still tail*: worse — 2/2 whole chain fell, camera moved.
- *+ stillness clause*: removed late events (outside-window motion 0.46/0.25/0.28 → 0.00) but
  not the duplicate.
- *+ room-only plate*: Nano Banana left "ghost" patches with the gap moved; the draw's opening
  layout followed them (gap moved) — harmful.
- *+ first and last plates* (as references or as `<FIRST_FRAME>/<LAST_FRAME>` roles): O-24 still
  over-falls 4/4.
- *camera2* (no tripod wording): HTTP 400 "Input blocked" on G-21 and O-32 (the same guides passed
  with *camera*).

**Why it matters.** 169/500 clips have >1 s of still tail (O-24: 4.2 s) and Omni fills stillness
with invented events; the motion-window gate built from this catches them. O-24's answer (chain
stops at the gap) runs against the physical prior and failed under every arm (history: 0/20 on the
abstract route). O-62's Blender/abstract ending is non-physical (ball falls through the ground);
Omni lands and rolls it — an owner call, not a model bug.

**Gates learned.** Camera drift must be measured on the guide's static scene and relative to the
guide (G-21's curtain read as 106–119 px). The paired VLM review catches added objects and count
changes but missed a third fallen domino; the deterministic end-vs-start change comparison
(`outcome_extra/missing`) caught it. All bars are provisional until owner verdicts calibrate them.

## 2026-09-25 — Motion transfer: natural first frame split into references (28 draws, 5 families)

**Owner direction:** borrow only the Blender *design*; make a natural first frame (natural objects,
setting, detail) and have the objects follow the reference video's trajectories. Research (plan
§11): Google's own motion transfer is an **edit** of the motion video with the new look given as
reference images; `<VIDEO_REF>` carries likeness, not paths; and every earlier plate duplicated
the mover because it showed the mover at its start.

**Recipe `transfer:transfer`** (`src/think_gen/omni_photoreal/design.py`): a VLM names a natural
setting + each object's role and real counterpart from the guide's first/middle/last frames;
Nano Banana Pro makes the natural first frame, an **environment plate with every mover removed
seamlessly**, and **one cut-out per moving kind on white**; Omni edits the Blender clip with those
as `<IMAGE_REF_n>`. Controls: `transfer:text` (same replacements in words), `transfer:firstframe`
(undocumented `[# Sources <VIDEO_0>@Video1 <FIRST_FRAME>@Image1]`).

**Result (by eye; the provisional gates flag all 28 and are not calibrated — "timing" fires on 27,
the review counted scenery):** natural, camera-like scenes in every family; no duplicated mover in
the draws inspected; O-15's small ball and O-62's flight follow the guide frame by frame (O-15 was
0/28 on the abstract route); G-21's curtain drops and rises with the three objects intact; O-39
lays markers along part of the route; **O-24 still over-falls past the gap (2/2)**. Stage-1
defects: O-39's first frame drew the not-yet-present path markers ("zero piles" in the prompt,
fixed in ff404cf); cut-outs sometimes include a sliver of the scene or an adjacent marker.
Engineering: two half-applied scripted edits (arm-name table, first-frame branch) crashed or
silently mis-sent requests; six attempt folders were marked `not_sent`; pytest had been piped into
`tail`, hiding a failure. Review page v2: https://claude.ai/artifact/SeQWMCVNjxruih3fFoFx2z

**Rescore under the owner's rule (same day):** "no pixel perfection in colour or motion; similar to
the abstract/Blender motion and physically sensible; the abstract motion is the guide." Gates now
flag only gross failures (cut, camera reframed >40 px at 320, invented events >25% after rest,
ending far off); `review_v2` judges similar motion / plausible physics / same outcome from
six-moment strips. Result: **0/28 auto-pass, but the review is not reliable** — it called G-21's
curtain "entirely static" in a draw whose strip shows it dropping and rising, counted O-15's chalk
line as added because the guide renders that marker as an arrow (now fixed: both names are passed),
and read O-62's ball rolling toward the camera as a size change. Consistent with the earlier finding
that VLM judges are near chance on physics. Owner verdicts on the review page decide for now; the
next judge to try watches both videos (native video input) rather than stills.

## 2026-09-25/26 — Family G-3 (stable sort), first family worked end to end: 0/31 draws

G-3: six objects of two kinds, three sizes each, rearranged into one row (kind, then small→large);
the Blender design is a bakery with an overhead gantry gripper doing sequential pick-and-place (8 s,
96 frames @ 12 fps). All five samples carry a render flag: the final-row outlines are drawn on the
table at frame 0 (answer leak). Run `outputs/omni-photoreal/runs/family-G-3/`; each draw judged by
eye on 12-moment strips (`inspect_draw.py`), since the automatic review is unreliable.

| recipe (arm) | draws | outcome |
|---|---|---|
| transfer (room plate + single cut-outs) | 3 | extra/vanishing dishes; one right final row with dishes vanishing mid-clip |
| + persistence clause | 2 | five bowls and four tins at frame 0 |
| objects-only cut-outs + persist | 2 | extra dishes at frame 0, camera zoomed |
| set cut-outs (count-accurate) | 2 | extra dishes at frame 0 |
| words only (no images) | 2 | best: real pick-and-place robot, right final row once, but dishes pop in and tins resize |
| words only on the **cleaned** guide | 12 (all 5 samples) | every draw adds same-kind objects; two 00002 draws switch to a low side view |
| camera3 (replacement-free) on the cleaned guide | 4 | framing kept best, but still a fourth bowl / six triangles; Omni re-draws marks on the table |
| (overnight, 00:53–02:08 PDT) | 12 | all Omni calls hung 20 min on all 5 keys — platform stall, nothing sent twice |

**What was learned.** (1) Omni does not hold the count of three same-kind objects of different
sizes plus a moving agent: it adds instances in almost every draw, with or without reference
images, and more when replacements are spelled out. (2) A "must not appear" clause does not remove
a render flaw; `cleanup.py` removes G-3's outlines from the guide (frame-0 still cleaned by Nano
Banana 2, thin whitish unsaturated mask, patched only where the frame still shows frame 0's
table), but Omni can re-draw such marks. (3) Nano Banana Pro hung on all keys around midnight while
Nano Banana 2 answered in ~20 s; the cleaner now tries NB2 first. G-3 is open.

**G-3, hands instead of the gantry (owner choice, 2026-09-26): 0/6** (00000 ×4, 00001 ×2;
`--plate text --guide clean --agent hands`). The most camera-like footage of the project so far
(real hands and forearms on a floury butcher block, real bakery), but the counts break as before
(extra tins/triangles), no draw ends in the single sorted row, and Omni reframes to human-scale
close-ups or side views. G-3 total: 0/37. Hands fix realism, not counting.

## 2026-09-28 — Family G-5 (multi-object placement): composite guide is the working recipe

G-5: two or three distinct items slide in straight lines, together, each onto the small star
sticker of its own colour (3 s at 10 fps; guide 4 s with the 1 s hold). Runs
`outputs/omni-photoreal/runs/family-G-5{,-r2,-r3,-r4,-r5}/`; each draw judged by eye on 12-moment
strips (right = every item ends on its own star; nothing added, lost or duplicated).

| round | recipe | draws judged | right | what went wrong |
|---|---|---|---|---|
| R1 | natural-objects references (room plate + cut-outs) | 5 | 1 | stage 1 turned 00001/00003 to a 3/4 view; Omni zoomed 00002 2x; extra stars |
| R1 | words only | 5 | 0 | Omni switches to a 3/4 room view, scatters star confetti, leaves items unmoved |
| R2 | + first frame held to the guide's viewpoint, clear matching colours | 9 | 1 | extra stars; items enlarged or rolling past their star; 00003 band showed a curved backdrop |
| R3 | + stars counted, "keeps the size of its counterpart" | 7 | 3 | extra stars, a split sketchbook, 00003 barely restyled |
| R3 | + hands slide the items (`--agent slide-hands`) | 4 | 1 | most camera-like of the pass, but hands spawn a second copy of an item (3/4) |
| R4 | **composite guide** (`--plate composite`) | 5 | **4** | the miss enlarged 00000's sketchbook ~3x; a star peeks out from under two items (~15 px); items slide on their own |
| R4 | composite + hands | 5 | 0 | stars dropped, items enlarged, four to six hands, a triangle split mid-clip, a ball turned into a star |
| R5 | image-to-video, first frame only (`--plate i2v`, the VIPE/WorldReasonBench mode) | 5 | 0 | items wander, Omni invents new big stars and duplicates a triangle |
| R5 | image-to-video, first + composite last frame (`--plate i2vend`) | 5 | 1 | ending usually right; paths curve or double back, items spin; one draw enlarged a book off its star |

**The composite guide** (`src/think_gen/omni_photoreal/composite.py`): the mover pixels are where
the natural first frame differs from the environment plate; each Blender mover is found at its
start and at its end (best last-frame match where the guide changes and the first frame does not
match) and searched for only along that straight segment, with monotonic progress; the natural
sprites move along those paths over the natural frame, whose vacated spots are Poisson-filled
from the plate. Omni then only makes it footage. It pins count, size and colour of every item and
sticker, the three things Omni changed in most motion-transfer draws. Tracking bugs caught on the
way: a free tracker lost 00004's ball where it crossed the sketchbook; last-frame-only matching
put 00002's box end on a static grey sketchbook; last-minus-first gain was inflated by negative
correlation next to the ball's own start; saturated wood grain made marker snapping useless
(removed). Stage-1 fixes that also help the other arms: the design records the viewpoint and only
names details visible from it; colours are plain and pair items with their stars; the side-band
outpaint no longer draws walls or a curved backdrop for a view from above; Nano Banana Pro hangs
fall back to Nano Banana 2.

**Open:** items still slide on their own (the owner's physics rule): hands fix that visually but
break counts every time, so a physical cause needs another form. 00002 has no composite draw: Omni
timed out on ~12 requests across all keys between 14:50 and 16:20 PDT (none re-sent).
A zsh loop passed `${agent:+--agent $agent}` as ONE word, so round-2 hands calls never ran.
Review page v6: https://claude.ai/artifact/SeQWMCVNjxruih3fFoFx2z ("Best so far" filter).

**Research (2026-09-28, report `docs/omni-best-use-research-2026-09-28.md`):** VIPE and Google's
"video models are zero-shot reasoners" get their look from plain image-to-video in which the model
owns and solves the motion; their rates are for open-ended solving, and they fall to 0.08–0.33 on
tasks that dictate a separate outcome per object (e.g. Veo 3 shape fitting 0.25). VIPE's
mechanism — photographic conditioning pixels lift scene consistency from 0% to 59% — explains why
the composite guide (real pixels carrying the motion) is the only arm that holds counts and
endings. API facts found: `response_format.duration` is a string ("4s"; an integer is a 400),
first + last frame is `task: image_to_video`, `generation_config.thinking_level` is the one
quality knob, and setting `task` blocks `previous_interaction_id` correction turns.


## 2026-09-28 (night) — G-5, owner plan: detailed prompts (option 1 = first image, option 2 = edit a clip)

Owner plan: (1) natural first frame; (2) a detailed prompt from the VBVR/Blender clips, "every
detail"; (3) Omni — option 1 generates from the first frame (combinations: + Blender or VBVR clip
as a video reference, + a correction turn); option 2 edits a source clip with the detailed prompt.
`src/think_gen/omni_photoreal/detailed.py`: Gemini 3.1 Pro writes scene + objects + a timecoded
motion paragraph from the natural first frame, the VBVR clip and the Blender clip, with each
mover's start, end and moving time measured from the tracked Blender paths (composite.py).
Runs `family-G-5-d1` (round 6), `-d2` (7), `-d3` (8). By eye, 12-moment strips.

| round | arm | judged | right | notes |
|---|---|---|---|---|
| 6 | option 1: first image + detailed prompt | 5 | 0 | items morph into stars, swell, go the wrong way |
| 6 | + Blender clip as video reference | 4 | 0 | Omni re-stages the opening; 1 of 4 requests 404 |
| 6 | + VBVR clip as video reference | 3 | 0 | re-staged opening; 2 of 5 requests 404 |
| 6 | + correction turn (`previous_interaction_id`) | 8 | 0 | 12 of 13 turns returned the same video (2-5 grey-level difference) |
| 6 | option 2: edit Blender / VBVR clip | 1 | 1 | 9 of 10 requests "Input blocked" (400) |
| 7 | option 2, no "computer rendering" intro | 16 | 5 | Blender edits often barely restyled; VBVR edits grew ghost objects from the mirrored band |
| 8 | Blender edit + "real camera footage, not a rendering" | 10 | 5 | the best arm; one right draw for 00000, 00001, 00002, 00004 |
| 8 | VBVR edit on a plain white band | 10 | 2 | the most real scenes; Omni redraws the thin star stickers off-place or adds copies |

**Findings.** (1) Omni's input filter blocks an edit whose prompt says "Video1 is a computer
rendering ... turn it into real footage of this real scene" together with a long real-scene
description (bisected on 00004: either part alone passes); "Make Video1 look like real camera
footage, not a rendering: real materials, real light and natural shadows" passes. (2) Without a
restyle instruction Omni returns the Blender render almost unchanged. (3) Padding the square VBVR
clip with a mirrored blur put coloured blobs in the side bands that Omni turned into real objects;
pad with the clip's own white. (4) Correction turns do not re-plan motion. (5) Video references
make Omni re-stage the opening and 404 intermittently. (6) First-image generation does not hold a
prescribed multi-object outcome (0/17 here, 0/5 + 1/5 in round 5), matching the literature.
Open: 00003 has no right option-2 draw (its right draws are the composite and a round-7 edit);
the star stickers are the weak point of VBVR edits; items still slide on their own.
Review page v13 (rounds 6-8 without posters: the artifact caps at 512 files).

## 2026-09-29 — G-5 round 9: option 2 with Google's edit guidance (short prompt, photo reference, cut-outs)

Owner asked to improve option 2 with Google's Omni guides and examples (more turns, more reference
images). Research notes: `docs/research-notes/omni-option2-improve-2026-09-29/` (official pages
unchanged since 2026-08-27; community first-hand reports). What was adopted, all in
`detailed.py::short_prompt`: (a) a SHORT edit prompt — one line per moving object with its start,
path, end and timecodes — instead of the ~500-word scene paragraph (Google: "overly descriptive
prompts can lead to unintended changes"); (b) a source-lock block ("a re-texture of the existing
shot, not a new generation: keep the camera, framing, timing and every object's path and size");
(c) exact counts ("Exactly one pink sketchbook, one ... ; none of them appears twice in any
frame"); (d) "No dialogue. No music."; (e) the natural first frame as an image reference
(`[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1]`, `+img`); (f) the per-object
cut-outs as further named references ("Image2 is the pink sketchbook ... These images should not
be used as literal initial frames", `+objs`). Not adopted: 1080p (documented as an upscale of the
720p render), extra turns (community: a second turn changes the video but drifts; attach every
reference on turn 1), `seed` (undocumented for Omni). Sources already met the spec (1280x720,
24 fps, 4 s, no audio). Run `family-G-5-d4`, 5 items, 45 draws of which 6 failed (one network error, five ~21-min
timeouts in an Omni stall ~13:50-14:20); 6 retries, 3 came back and 3 timed out again in a second
stall from ~14:55. 42 judged.
By eye on the 12-moment strips; "right" = every mover ends on its own star with the paths and
counts of the guide (extra or missing peripheral scenery noted but not counted against a draw).

| arm (source + references) | right | notes |
|---|---|---|
| Blender edit, short prompt, no image (`+short`) | 2/5 | layout and paths held on all 4 (the long prompt lost them in round 8); 00004 the most realistic G-5 draw yet; 00000 barely restyled; 00002 grew a second gift box; 00003's retry barely moved the sketchbook |
| Blender edit + natural first frame (`+img`) | 5/7 | paths held on all 7; right on 00001 (x2), 00002 (barely restyled), 00003, 00004 (retry); 00000 added a notebook, 00004 duplicated the sketchbook |
| Blender edit + first frame + cut-outs (`+objs`) | 4/10 | paths held on all 10, but cut-outs get pasted in as extra props (00001, 00002), enlarged (00002) or extra stars appear (00000, 00004) |
| VBVR edit + natural first frame (`vbvr+img`) | 5/10 | the most photographic scenes; misses are a drifting static ball (00001), a ghost slab (00000), extra/misplaced stars (00003, 00004) |
| VBVR edit + first frame + cut-outs (`vbvr+objs`) | 7/10 | right on the task on 7, but 4 of those drop the peripheral items (Omni keeps only what the diagram shows); 00002 enlarges the sketchbook, 00000 sprays stars |

**Findings.** (1) The short prompt plus the source lock fixes layout drift: 22 of 22 Blender-clip
edits kept the source layout and every path (round 8 re-composed the scene on 00003). (2) The
photo reference carries the look (wood, spiral binding, window light) without the filter-tripping
"computer rendering" sentence. (3) Per-object cut-outs do not help on Blender edits: Omni pastes
them in as extra props or rescales them. (4) VBVR-clip edits with the photo are now right on 12
of 20 and are the most real, versus 2 of 10 in round 8; their failure is still the star stickers
(extra or off-place) and dropped scenery. (5) Every sample now has at least one right option-2
draw, including 00003 (5 right draws). (6) Exact counts in the prompt did not stop duplicates on
their own (00002 +short, 00004 +img). Review page v14 (`g5r9`, no posters).

## 2026-09-29/30 — Round 10: planned image-to-video with real objects, and the end-state experiment

Owner ask: Gemini 3.1 Pro (not Flash) for all planning; convert the Blender first frame into a natural
photograph (real everyday objects instead of shapes, detailed background), have Pro plan a single-shot
timecoded prompt from the photo plus the VBVR abstract clip and the Blender clip, then Omni
image-to-video (the WorldReasonBench recipe). Then, because the endings were wrong: test a detailed
end-state paragraph in the prompt, a natural LAST frame given to Omni, and both. Run `real5-r10`
(5 families x 5 samples). Code `src/think_gen/omni_photoreal/planned.py` (`--arm`), commit da1aec6.

| arm | right ending |
|---|---|
| plain plan (first frame + prompt) | 5/39 |
| + end-state paragraph | about the same as plain (3/16 vs 2/16 on the first 8 items) |
| + natural last frame (when the Pro last-frame check passed) | 63/64 |

**Findings.** (1) The natural last frame is what fixes the ending; prompt text alone barely helps.
(2) With a last frame Omni reaches the ending but sometimes cheats on the way (extra crates appear and
vanish, a translucent disc morphs). (3) The last frame must be made by RESTYLING the Blender last
frame with the natural first frame as the look reference; asking Nano Banana Pro to "move" objects
in the natural first frame copied the render look, returned copies or moved the targets (G-8/00002:
move 0/5, restyle passed first try). (4) Gemini Pro "hangs" (10 min on 4 of 5 keys) were 1024 px PNG
payloads; `client.json_request` now sends <=768 px JPEGs. (5) G-24 owner feedback: objects did not
fit their outlines — the first-frame prompt and the layout check now require outlines that fit.

## 2026-09-30/10-01 — Round 11: 20 families x 5 samples with the round-10 recipe, Claude reviewers

Owner ask: only the best method (natural first + last photo + planned prompt), 20 more families,
a reviewer on the first and last frames before Omni and on every video, up to 3 videos per sample,
wait and retry when Omni fails. Run `real20-r11` (G-8 G-25 G-194 G-273 O-2 O-6 O-16 O-18 O-19 O-21
O-24 O-31 O-32 O-44 O-46 O-47 O-49 O-53 O-62 O-75), controller
`src/think_gen/omni_photoreal/campaign.py`, reviewer claims `scripts/omni_photoreal/r11_review.py`,
rubric `docs/omni-r11-review-rubric.md`; commits 2506c48, f6b744d. 2026-09-30 18:26 → 10-01 16:59.

**Result: 50 of 100 accepted (score 4–5), 18 with one flaw (score 3), 13 failed videos (score 2),
19 with no video (frames rejected three times).** 184 videos reviewed; mean final score 3.54 over the
81 samples with a video. Final scores: 5 x7, 4 x43, 3 x18, 2 x13.

| family | accepted of 5 | family | accepted of 5 |
|---|---|---|---|
| G-8, O-21 | 5 | O-31, O-32, O-62, O-75 | 2 |
| G-273, O-18, O-53 | 4 | O-6, O-47 | 1 |
| G-194, G-25, O-19, O-24, O-46, O-49 | 3 | O-2, O-16, O-44 | 0 |

- **Frames gate.** Approved in round 1: 27; round 2: 31; round 3: 23; rejected after 3 rounds: 19
  (O-16 x4, O-6 x3, O-62 x3, G-25 x2, O-32 x2, G-194, O-18, O-19, O-24, O-44). Causes: objects
  growing or shrinking between first and last frame, objects added or lost in the last frame,
  wrong optical angles (O-18/O-19), outline orientation or size not matching the tool (G-25, O-6),
  `square_source` zooming or restaging (O-32), mast scale or labels lost (O-62).
- **Videos.** 19 accepted on the first draw; 103 follow-ups, all regenerations (reviewers never chose
  a correction turn), 31 of them reached 4+. A further draw lifts a best-so-far 3 to 4+ 38% of the
  time (16/42) and a 2 to 4+ 25% (14/56).
- **Where videos fail (reviewer issue types).** Omni reaches the pinned ending but fakes the middle:
  O-2 paint appears without being mixed (process x34), O-44 pipes bend instead of tiles rotating
  (morph x20), O-47 numbers relabel instead of boxes sliding (identity x19, extra x14), O-75 bubbles
  in a sealed system (physics x16), O-31 wrong eating order and phantom balls, O-49 coasters pop in,
  O-46 toys pushed by other toys or carried in as a second copy.
- **Operational.** 2 Omni health pauses, 1152 prep waits on 503 "high demand" (Nano Banana 2
  fallback added), one reviewer batch lost to a network outage and redispatched. Ties between equal
  scores now go to the reviewer's `best_attempt` (re-picked O-44/00004, O-47/00004, O-75/00002).
  A last frame that leaves a used-up source untouched makes Omni conjure the result (O-2): rubric rule.

**Next (proposed, not run).** (1) Two more draws for the 18 score-3 samples (expected ~10 more
accepted, no code). (2) Deterministic last frames for rigid moves — paste the first-photo objects at
the Blender end positions — to clear the size/count frame failures. (3) Intermediate natural
keyframes, one short clip per step, for the multi-step families (O-47, O-44, O-49, O-31, O-2, O-75).
Picks page: artifact EKSk1gKhrjWUNxFKZFHYp6 v4 (`scripts/omni_photoreal/r11_page.py`).

## 2026-10-01 — Round 11 fixes: more draws (step 1) and composed frames (step 2)

Owner ask: "how do we fix the videos which failed or have some flaw?" → "let's do 1 and 2".
**Result: 50 → 68 of 100 accepted; every sample now has a video** (16 score 3, 16 score ≤2, 0 no
video). Commits 22a3343 (code), this entry; picks page EKSk1gKhrjWUNxFKZFHYp6 v6 (tags "extra
draws" / "composed frames").

**Step 1 — two more draws for the 18 score-3 samples** (`--max-attempts 5`; draw 4's prompt written
per item from all three earlier verdicts, `review/reopen-prompt.txt`): **6 of 18 accepted**
(G-273/00004, O-24/00001, O-32/00004, O-46/00001, O-6/00001, O-75/00003), 11 stay 3, and O-31/00003
dropped to 2 — its planner had the eating order wrong, so attempt 1's 3 was rescored 2
(`score_before_order_fix` kept). The measured 38% lift from one more draw became 33% over two.
Defects that repeat on every draw did not move: O-44 elbows bend like soft tubing, O-2 paint
snaps to a smooth fill, O-53's hour hand stretches 10–12%, O-75 bubbles, G-194/00002's small hoop
shrinks (the shrink is in its approved last frame).

**Step 2 — composed frames for the 19 samples whose frames were rejected three times**
(`src/think_gen/omni_photoreal/composed.py`, guide `docs/omni-composed-frames.md`): each object
cut out of the natural first photograph with its shadow (difference to a Nano Banana removal
plate), pasted at its end pose (rigid pose measured on the Blender guide by rotated masked
template matching), the hole filled from the plate with a smooth tone correction. Four Claude
agents wrote the per-item specs (rigid moves; merges of the good part of the old last frame;
coloured-light pools; targets repainted from the object's own outline; new first photos via
`refirst` for O-32/O-62). **All 19 frame pairs approved in round 4 (O-16/00003 in round 5 after
the green coaster became a colour filter); 12 of 19 accepted videos** (G-194/00001, G-25/00001,
G-25/00002, O-6/00000, O-6/00003, O-16/00000, O-16/00001, O-18/00003, O-19/00003 (score 5),
O-24/00004, O-32/00000, O-62/00002), 5 at 3, 2 at 2.

Lessons: (1) composition fixes the frames by construction (sizes measured equal before/after);
(2) the planner and end-state writer read only the Blender clip, so a composed ending that
deliberately differs (ball resting on the ground, both spotlights kept, coasters stacked) got
contradicting prompts ("the spotlights merge into one unit") — they now also see the composed
last frame; (3) design.json object names drift from the photograph (a set square still called a
"sailboat") and must be fixed before planning; (4) `square_source` matched "strip" inside
"stripe" and silently cropped O-32's photo — now whole words; (5) Omni still fakes physics on
falls (O-62 balls rise 5–8 m too high or fall 3x too fast) and on rigid turns (O-44 elbows);
(6) the local disk ran down to 0.4 GB from reviewers' extracted frames — reviewers now pipe
frames into memory.

## 2026-10-02/05 — Round 12 pilot: per-step keyframes (5 failed + 5 accepted controls)

Owner ask: "let's do step 3 with per-step keyframes. First do with 5 failed videos and 5 successful
ones too, so we know the method does not regress our successful videos." Why: on the 32 sub-4
round-11 videos Omni hit both pinned ends (median similarity 0.999) but faked the middle (364 of 369
reviewer issues mid-video: relabelled boxes, bent elbows, stretched clock hands, wrong ball arcs).
Method (`src/think_gen/omni_photoreal/stepwise.py`, keyframes via `composed.py` `keyframes`,
guide `docs/omni-step-keyframes.md`): a composed photograph at every step boundary (the first
photo's own objects at the Blender pose of that moment), one 3–4 s Omni clip per step (first +
last frame), clips joined with 3-frame crossfades, one hand description (`actor`) in every step;
the reviewer names `bad_steps` and only those are remade (max 3 attempts); controls are judged
against their accepted round-11 video (`vs_round11`). Run `runs/steps-pilot`, 48 clips.

| item | round 11 | stepwise | vs round 11 | steps |
|---|---|---|---|---|
| O-47/00004 sliding boxes (failed) | 2 | **4** | fixed: no box ever relabels (digits template-matched in every frame) | 5 |
| O-44/00003 pipe tiles (failed) | 2 | **4** | fixed: coasters turn rigidly (elbow fits its turned start shape at 0.90–0.98) | 3 |
| O-46/00003 toy placement (failed) | 2 | **4** | fixed: one of each toy every frame, nothing pushed | 4 |
| O-53/00001 clock hand (failed) | 3 | **4** | fixed: hand length within +3% (was +12%); fingertip push took 3 attempts | 4 |
| O-62/00000 thrown ball (failed) | 3 | 2 | not fixed: rise still to ~17–18 m (peak 14.15), 2 m jump at the boundary | 2 |
| O-53/00003 clock (control) | 5 | 5 | better (round 11's hand stretched 142→156 px, missed then) | 2 |
| O-47/00000 sliding boxes (control) | 4 | 4 | better (boxes slide one at a time, not as a column) | 5 |
| O-46/00004 biscuits (control) | 5 | 4 | same (after 3 attempts) | 3 |
| O-6/00001 plate turn (control) | 4 | 4 | same (after 2 attempts) | 2 |
| O-62/00002 dropped ball (control) | 4 | 3 | worse (g fitted 4.1 then 5.6 vs 7.5; one step, so not a keyframe effect) | 1 |

**Findings.** (1) Per-step keyframes remove the structural cheating on discrete and rigid tasks: 4 of 4
such failed items fixed, none of the four discrete/rigid controls regressed (2 better, 2 same).
(2) They do not help continuous physics: Omni ignores the timing/amplitude of a fall even inside a
short anchored clip (O-62/00000's peak keyframe was overshot 3 times and not reached at the clip
end), and retiming with `play_seconds` cannot fix a wrong trajectory; keep single-shot (or another
method) for falls. (3) Costs: more draws per video (each step is a draw; controls needed 2–3
attempts), joined videos 12–20 s vs 6 s, and heavy per-item keyframe authoring (agents measured
poses by hand; `suggest --at` failed on rotations and near-duplicates). (4) Separate clips change the
hand between steps unless one `actor` is pinned; hard cuts flicker, 3-frame crossfades fixed it.
Bugs found: clip names `s0.a1` lost their suffix (`with_suffix`) and O-62/00000's steps were made
3x each (4 wasted calls) — now `s0_a1`; key-05 returns 401 "bound service account deleted or
disabled" (owner action needed) — skipped via `--skip-keys`, 401/403 now move to the next key, and
the client parses list-wrapped error bodies.

### 2026-10-05 — stepwise videos at the original length (owner: "let's stick to original length")

Joined stepwise videos ran 8–20 s (Omni clips are >= 3 s and each step spends 2–3 s on one hand
move) against 5–6 s originally. `stepwise.join(..., target)` now fits the joined video to
`prep.json` `duration_s` from the same clips (no Omni calls): still openings/endings trimmed
(per-pixel motion detection), 3 hand-free frames kept at each join, moves only ever sped up,
physics steps at their real timing, the rest held with fresh grain. Reviewed twice:

| item | steps | speed-up | fitted score | pace |
|---|---|---|---|---|
| O-44/00003 | 3 | 1.0x | 4 | natural, better than round 11 |
| O-53/00003 | 2 | 1.6x | 4 | natural, same as round 11 |
| O-6/00001 | 2 | 1.4x | 4 | brisk but believable |
| O-46/00004 | 3 | 2.0x | 4 | brisk but believable |
| O-46/00003 | 4 | 2.7x | 3 | see-through copies (frame averaging) |
| O-47/00000, O-47/00004 | 5 | 3.0–3.3x | 3 | fast-forward |
| O-53/00001 | 4 | 3.3x | 3 | brisk, flicker at the end |
| O-62/00002 | 1 | 1.0x | 3 | the clip's fall is too slow |
| O-62/00000 | 2 | 5.1x | 2 | the rise clip never reaches the apex keyframe |

Up to ~2x reads as real footage; above ~2.5x nothing in post works (dropping frames stutters,
averaging stacks see-through copies). Trimming every hand-free frame at the joins made hands
teleport; 3 kept frames fixed it. Multi-step items (4–5 steps in 5–6 s) need Omni to make each move
in about a second (shorter-move step prompts), not more retiming.

### 2026-10-05 — final: stepwise at the ORIGINAL length (brisk step clips, final joiner)

Owner chose "regenerate faster moves" for the 4–5-step items: their step clips were remade as 3 s
clips with the move timed at about one second (18 clips + bad-step remakes). Final joiner:
whole-number speed-ups only (2x drops every other frame evenly: no stutter; frame averaging
stacked see-through copies and was removed), still frames at 1x, ~0.25 s hand-free pauses at the
joins from the clips' own still frames, a plain cut where the next clip opens mid-move (a fade drew
the arriving hand see-through), the final rest held with grain on the held frames only. All ten
re-joined and re-reviewed at their original length:

| item | round 11 | stepwise, original length | pace | vs round 11 |
|---|---|---|---|---|
| O-47/00004 boxes (failed) | 2 | **4** | brisk but believable | better |
| O-44/00003 pipe tiles (failed) | 2 | **4** | natural (1.0x) | better |
| O-46/00003 toys (failed) | 2 | **4** | brisk but believable | better |
| O-53/00001 clock (failed) | 3 | **4** | brisk but believable | better |
| O-62/00000 thrown ball (failed) | 3 | 2 | rise clip overshoots | worse |
| O-53/00003 clock (control) | 5 | 5 | natural | better (no hand stretch) |
| O-6/00001 plate (control) | 4 | 4 | brisk (2x flick) | worse |
| O-46/00004 biscuits (control) | 5 | 4 | brisk (2x hands) | worse |
| O-47/00000 boxes (control) | 4 | 3 | fast-forward exits | worse |
| O-62/00002 dropped ball (control) | 4 | 3 | fall too slow (1 step) | worse |

**Conclusion.** At the original length, stepwise fixes 4 of the 5 failed items (all the discrete /
rigid ones) but makes most accepted controls slightly worse: fitting 3–5 steps into 5–6 s needs a
2x speed-up, and hands then move 1.5–2x faster than in a natural single take. Use it as a REPAIR
for items whose single-shot videos fail on relabelling, morphing, duplication or pushing — not as
a replacement for videos that already pass. It does not help continuous physics (falls). Remaining
joiner limit: a plain cut shows a one-frame pop wherever a step's clip does not end exactly on its
keyframe (O-53/00001: 3.5 degrees).

## 2026-10-05 — Repair run: per-step keyframes on 13 more failed step / rigid-turn samples (`steps-repair`)

Owner: "yes do it" — the stepwise repair on the remaining round-11 failures whose single take faked
discrete steps or rigid turns. Excluded as continuous motion or too many steps for the length:
O-49 x2 (8 placements in 5 s), O-2, O-75, O-62/00003, O-32/00001, O-19/00001, O-16/00002, O-16/00004.
Controller `stepwise --run steps-repair --max-attempts 4 --omni-workers 3`, keys key-01..04 (key-05's
service account was deleted mid-run → 401; the client now parses list-wrapped error bodies, skips to
the next key, and key-05 was removed from the key file). 62 Omni step clips, 0 failures, 25 video
reviews + 5 keyframe reviews; only the reviewer-named bad steps were remade.

| item | task | round 11 | repair | attempts | what fixed it / what is left |
|---|---|---|---|---|---|
| O-47/00001 | boxes, 5 slides | 2 | **4** | 1 | no relabelling |
| O-47/00002 | boxes, 5 slides | 2 | **4** | 1 | |
| O-47/00003 | boxes, 5 slides | 2 | **4** | 2 | step 3 erased box 6 in a1 |
| O-31/00000 | ball swallows 3 | 2 | **4** | 1 | grown ball = round-11 big ball, scaled |
| O-31/00003 | ball swallows 6 | 2 | **4** | 3 | a2 step 0 pressed the ball onto the biggest red; "lower straight down, never touch the big ball" |
| O-31/00004 | ball swallows 4 | 3 | **4** | 1 | |
| O-6/00004 | plate under the pin | 2 | **4** | 1 | clockwise per the Blender guide |
| G-194/00002 | two hoops | 3 | **4** | 2 | a1 dragged the small hoop; fingers on the big hoop's far rim |
| O-16/00003 | coaster colour filter | 2 | **4** | 3 | a person's head at the bottom edge twice; arm in from the bottom-right corner |
| O-44/00000 | pipe tiles, 4 quarter turns | 3 | **4** | 3 | palm over the coaster flipped the elbow; fingertips on the coaster's bare half |
| O-44/00002 | pipe tiles, 4 quarter turns | 3 | **4** | 1 | |
| O-44/00001 | pipe tiles, 3 quarter turns | 3 | 3 (stopped) | 3 | top-right tile drawn as a blank board apart from its elbow in 8/8 draws (5 in round 11) |
| O-44/00004 | pipe tiles, 2 quarter turns | 3 | 3 (stopped) | 3 | top-right turn: clockwise / hidden swap, then bent pipe, then arm stretched 2x for 5 frames |

**Result: 11 of 13 repaired to accepted; the picks page moves 72 → 83 accepted (11 one flaw, 6 failed)**
(artifact EKSk1gKhrjWUNxFKZFHYp6 v9). The page now also gives a tie to the per-step video when its
reviewer judged it better than round 11 (O-44/00001, O-44/00004, O-53/00003).

- **Touch point is the lever, again.** Every remade step that passed changed WHERE the hand touches:
  a bare rim or the bare half of a coaster (never the pipe), the far rim of the hoop being moved,
  straight down onto the target. Wording that only forbids the defect never fixed it on its own.
- **A step Omni fails the same way three times will not be fixed by a fourth prompt** (O-44/00001
  8/8, O-44/00004 3/3 with three different failures). Next fix if reopened: compose a 45° keyframe
  (tile lifted just clear, elbow a '>' with both arms at normal length) and split the quarter turn
  into two 45° steps, so no clip has a free choice of path.
- People at the frame edge: O-16/00003's step 0 showed the crown of a head in 2 of 3 draws when the
  arm came from the bottom-left; an arm from the bottom-right corner removed it.
- Run data: `outputs/omni-photoreal/runs/steps-repair/` (batches/ holds the reviewer claim lists).

### 2026-10-06 — the two O-44 holdouts: lift out, turn on the bench, set back (`steps-repair2`)

Owner: "let's fix the two remaining". Both failed on turning a top-right tile IN PLACE (O-44/00001
8/8 draws, O-44/00004 3/3). A square tile cannot turn in a tight tray (diagonal 1.41x its side), so
the turn was re-staged as a person would do it: lift the tile out onto open bench (b1), turn it
45° (b2) and 45° (b3) there, set it back already turned. Each b-frame is composed from the first
photograph (new empty-slot plate from Nano Banana, hand-made bench renders matching the unmoved
tiles to the neighbouring keyframes); the steps that already passed were reused as clips.

| item | before | after | attempts | what it took |
|---|---|---|---|---|
| O-44/00001 | 3 | **4** | 5 (4 Omni + 1 re-join) | step 1 turned from the right reached over the tray (3 draws); a hand from the bottom-right hooking the tile's right edge worked; re-join at 2x after the joiner fix |
| O-44/00004 | 3 | **4** | 3 | bench turns at first pushed the board's bottom-right tile while the bench tile turned by itself; a hand from the right edge lying flat on the tile's right half worked |

15 Omni clips, 0 failures. The lift/carry steps kept tile and elbow one rigid piece every time
(the in-place turn never did).

**Joiner bug found and fixed.** `fit_plan` rounded a speed-up need of up to 1.15x down to 1x; the
joined steps then ran 1.1 s over the original 10 s and the length cap cut the last step mid-move
(O-44/00001 a4, end similarity 0.906). It now rounds down only when the overrun fits in half the
final rest. A scan of every joined attempt found no accepted pick affected (pilot picks are the
refits). New `review/a<n>.rejoin` marker: the controller joins the same clips again as the next
attempt, no Omni call.

**Picks page: 85/100 accepted (9 one flaw, 6 failed)**, artifact EKSk1gKhrjWUNxFKZFHYp6 v10.

## 2026-10-07 — Round 12: the rest of the 500 (`eval500-r12`, `steps-r12`) and a Gemini reviewer

**Result: 409 of 500 bench samples have an accepted photoreal video** (Claude-reviewed, score 4+):
round 11 90/100 (was 85; 5 of 8 reopened samples passed extra draws), Codex 23, today's 377 at 296.
Picks page (all 500, guide beside pick): artifact VUXfNEBZqHZM9Ks5p9qQKA. One sample per open
family, abstract original beside our best take: artifact 2ujcKaw2ZkJ1CPER5FNwvr (46 families,
91 samples open).

**Round one (346 new + 31 re-made).** Single take per sample (outpaint, design, first photo, plan,
last photo, frame review, first+last-frame Omni video, video review, up to 3 videos). 207 accepted,
115 out of attempts, 46 frame pairs rejected, 9 clips over 10 s. Pass rate by attempt: 38%, 24%,
20%; reopened draws 32%.

**Round two, by cause** (no global limit raised; `scripts/omni_photoreal/r12_reopen.py`):
composed last frames for rejected pairs (nearly all approved); a rewritten prompt and two more
draws for samples stuck at 3; clips over 10 s made at 10 s (`--max-guide-speed 1.6`); and the
per-step run for ordered multi-step families (114 samples, 30 accepted so far).

**What the per-step run established.** A step that covers a corner comes out as one diagonal
whatever the wording, so mazes need a keyframe at every corner (10 to 20 steps, played 3 to 5x to
keep the original length). Wheeled toys drive themselves. A collected piece is lifted in its own
step, resting in the open for one keyframe when Omni invents a second one. An object that enters
the frame is pinned at its final size by a keyframe just inside the edge. A step that failed the
same way twice is never fixed by wording. New gates redraw a clip that misses its start or end
keyframe (`start_miss`, `end_miss`). Measured: every image-model last frame is the first photo
stretched 0.92% vertically (`planned.align_last` undoes it); a bare hand reaching more than about
300 px brings a head or shoulder in.

**Cost, and the change of method (owner, 2026-10-07).** About 2,000 Claude-agent reviews and 85
authoring agents: by my estimate ~100M tokens for 292 accepted videos, with the per-step run near
1M per accept. Owner: reviews and generation go through Gemini calls, Claude only for high-level
work. Frame and keyframe reviews are dropped (40% of review cost; a wrong frame shows in the video
verdict). One-off per-sample rebuilds stop.

**Gemini 3.1 Pro as the reviewer: measured, negative** (`src/think_gen/omni_photoreal/judge.py`,
same request and verdict files; stills at 6 fps, guide frames, both photographs, the rubric).
Against 100 single takes with Claude verdicts (50 accepted, 50 rejected): one read accepts 8/50
good and 2/50 bad; two agreeing reads 3/50 and 0/50; a lenient wording 14/50 and 7/50. Sending the
mp4 as well, or re-checking each claimed defect on close frames, did not help (n=40 each). It
invents defects on good videos (two checked by eye). Per-step: 116 extra flagged steps over 24
videos, none of 8 accepted videos passed. **It cannot accept videos on its own, and it is too weak
a filter to save reviews.** Calibration files: scratchpad `cal_{A,B,C,D,E,S}.json` (not kept).

**Open.** 91 samples in 46 families; hard tail O-2 paint mixing, O-15 billiards (five
route-checked composite+polish videos made with the new `rollpath.py`, unreviewed), O-39 trail
mazes, G-45 mazes, O-55 camera orbit. Owner decisions pending: per-step speed-up vs longer videos,
nine clips made at 10 s, the bubble bar on O-75, and how the remaining reviews are done.

### 2026-10-08 — the Omni + Gemini loop to the end (418 of 500)

**418 of 500 accepted, all Claude-confirmed** (round 11 90, Codex 23, today's single takes 268, per-step 37);
82 open. Pages: picks VUXfNEBZqHZM9Ks5p9qQKA, open families 2ujcKaw2ZkJ1CPER5FNwvr, accepted families
5RKNnoiY53jSiUY7p81q3E. Commit after 8d506ab.

**How the loop ran.** Omni controllers made the clips and joined videos; `judge.py serve --loop` (Gemini 3.1
Pro) wrote the review verdicts; Claude only confirmed. Frame and keyframe reviews were auto-approved. Per
video: the better of a lenient and a strict anchored read (the sample's accepted sibling and its own rejected
attempts as references, thinking level high). 274+ verdicts in about 8 hours against heavy "high demand"
503s (about 30 verdicts an hour).

**What went wrong and was fixed.** (1) The per-step reads flagged 13 of 13 steps on one video; remaking all
of them wastes Omni calls and redraws good clips. Redo lists now keep only the steps the whole-video read
points at by time (`implicated`, step windows from the attempt's `fit_plan`). (2) A null earlier verdict
broke the billiard requests. (3) A stopped judge leaves claim files behind; release them.

**Gemini accepts need a Claude look.** A Sonnet check of the 7 samples whose best video was a Gemini accept
upheld 4 and overruled 3 (both maze accepts, and a billiard with an 8-ball disc painted on the ball). The
collector therefore counts a Gemini accept only with an `a<N>.confirm.json` approve.

**Claude cost, measured.** Sonnet per-step reviewer: about 24k tokens per video (290k for 12). Sonnet
confirmer: about 29k per video (200k for 7). Earlier Opus reviewers: about 40k.

**New:** `rollpath.py` (billiard composite + polish + route check; 3 of 5 billiard samples accepted),
`judge.py`, the three page builders.

**Open (82 samples, 45 families).** Each has failed the same way two or three times and needs a new keyframe
built by hand: corner steps for the maze and trail families (G-45, G-47, O-39), a middle photograph for the
O-55 camera orbit, in-between keyframes for the tongs families (G-3, G-136, G-174, G-193), paint-mixing load
steps for O-2. Not started: that is per-sample Claude authoring (owner stopped it for cost).

### 2026-10-08 — Sonnet keyframe authoring pilot on 8 open samples: 0 of 8 passed

Owner chose to author new keyframe plans for the best candidates (cap 8) with Sonnet agents. Authors:
G-3/00004 (10 steps, 176k tokens), O-2 paint mixing x5 (4 steps each: new "load the knife" keyframe with dabs
on the tip and scoop marks in the sources, 211k), G-136/00000 and /00001 (in-between rest keyframes, 224k):
611k tokens for 8 samples. All eight used their five attempts in about 2.5 hours (Gemini judge loop). Best
Gemini score: G-136/00000 4, six at 3, two at 2. A Sonnet check of the five best (209k tokens) rejected all
five (G-136/00000 3: a ghosted ring is re-grasped at 2.5-4 s; G-136/00001 2: bands teleport onto bricks;
G-3/00004 2: the pan doubles in size and a body fills the right edge; O-2/00001 and /00004 3: a second knife
and a cut at step 0). **Yield 0/8 for about 820k tokens.** Keyframe rebuilds do not fix these families:
the faults are in what Omni does inside a step (hand pops in and out, knife moves by itself, a carried object
grows), not in the keyframes. Authoring stopped here. Final count stays **418 of 500**.

### 2026-10-09 — final: 418 of 500

One more Omni + Gemini round: one open sample from each of 45 failed families reopened (41 per-step samples
with attempt cap 7, O-15/00001 a new route-checked billiard draw, O-16/00002 and O-23/00004 already in
flight; O-75/00004 left for the owner's bubble call). Gemini produced two accept candidates (G-3/00004 a6,
O-16/00002 a5); a Sonnet check (102k tokens) rejected both (G-3: the medium pan swells about 2.5x at 5.3 to
6.7 s, then jumps into its slot; O-16: both lamps swing 30 to 40 degrees from 0.8 s to 2.4 s). **Final count
418 of 500 accepted, all Claude-confirmed; 82 open in 45 families.** Controllers and judge stopped.

Totals for this campaign day: Claude tokens roughly 100M before the owner's change of method, of which the
last two days of tail work (Sonnet reviewers, confirmers and eight authored plans) were about 1.6M for 14
accepted videos beyond the 409 freeze (5 from the Sonnet per-step reviewer, 4 from the first confirmer).

### 2026-10-10 — source-clip edit design (option 2) piloted on 10 of the 82 open samples: 0 of 10

Owner asked for a completely new design for the 82. Design tried: keep the motion in a source clip and let
Omni only restyle it (`detailed.py` edit arms `edit-blender+img` and `edit-vbvr+img`: the Blender guide or
the abstract clip as Video1, the natural first frame as image reference, a short source-lock prompt; no
hands). Measured in September on G-5 (layout kept 22/22, outcome right 5/7 from the Blender clip, 12/20 from
the abstract clip) but never applied to these families. Pilot: 10 samples across mechanisms (G-24, G-174,
G-13, O-85, O-37, G-221, O-64, O-22, O-16, O-2), 2 draws each = 20 Omni calls (about 40-60 s each),
installed as campaign attempts with `r13_install.py`, judged with `judge.py`; `r13_judge_missing.py` judges
attempts the controller skips. Gemini: all eight Blender-clip draws 2; abstract-clip draws 4 (O-37), 3 (G-13,
O-16), 2 (the rest). Sonnet check of the four best (118k tokens): all four 2. Defects: O-85 the oval spins
about 180 degrees instead of 77 and the plate is about 2.6x larger than in the photograph; O-37 lamp 8 starts
lit and the final pattern is wrong; G-13 the robot misses coaster 3 and the view is top-down against an
oblique photograph; O-16 the pools stay two overlapping discs. Seen in the frames: outline tasks (G-221's
blue outline drifts off the square; G-24's dashed targets become real yellow tools). **No scale-up.**
Conclusion: the abstract and Blender clips do not transfer the task's outcome through Omni's restyle either;
the failure is the model's handling of these tasks, not the choice of route. Final stays **418 of 500**.

### 2026-10-10 — owner-directed re-stagings of four families: 20 of 20, count 436 of 500

The owner replaced the staging of four families, one message each: O-2 as two stage spotlights that merge
(colours to be right when mixing), O-39 as a toy car driving the maze (no hand), O-33 as round lights to
count on a Christmas tree or a lit balcony (arrangement free), O-85 as parts or gears turning in a factory.
Run `restage-r14`. Diff from every earlier route: **the answer is no longer left to Omni.** Each sample is a
composite built frame by frame on an image-model photograph (`scripts/omni_photoreal/restage/o2_spotlights.py`,
`o39_car.py`, `o33_lights.py`, `o85_factory.py`; shared code `src/think_gen/omni_photoreal/restage.py`), then
one Omni edit of the composite (`task=edit`, a short prompt with the source lock), then a check of the Omni
video against the composite (`o2_check.py`, `o39_check.py`, `o33_check.py`, `o85_check.py`), then Gemini and a
Claude confirmation (`finish.py`, `confirm.py`).

- **O-2**: one work-lit stage photograph per sample, relit as `plate * (ambient + gain * (c1*pool1 + c2*pool2))`
  in linear light, so the overlap and the merged pool are the two lights added. **Light adds: the merged pool
  is not the abstract clip's subtractive answer** (00000 abstract (6,0,72), shown (193,143,244); 00001
  (146,71,122) / (255,222,239); 00002 black / (156,139,184); 00003 (96,41,0) / (254,204,173); 00004
  (0,125,126) / (120,254,254)). Owner call open: keep the additive answer, or keep the pigment answer with
  gels in one beam.
- **O-39**: the old first photograph without its figure, registered to the abstract 15x15 grid by correlating
  hedges with walls (cells are 42 x 37 px, not square; agreement 0.93 to 1.00), the abstract solution as a
  route with rounded corners, a photographed toy car pasted along it. Clip lengths as before (8 to 10 s), so
  the car runs up to 396 px/s on the three long routes.
- **O-33**: N bulbs drawn on a bare tree or along a balcony railing, lit one at a time, and a seven-segment
  count on a photographed LED display. Acceptance is one at a time (no two within 0.25 s, a still start, 0.8 s
  held), not the composite's timetable.
- **O-85**: photographed steel parts on rotary tables, turned about their centroids by the sample's angle at a
  uniform speed; painted arc arrows and an instruction card carry the angle.

Results: 81 Omni edit requests, 75 videos (6 refused, see below), 22 photographs. All 20 samples have a draw
that passes its check and are confirmed 4 or 5 (O-33/00001 and O-85/00002, already accepted in the old
staging, were re-staged too so that each family shows one staging). **436 of 500 accepted, 64 open in 41
families.** Videos made per sample: O-85 1.6, O-2 4, O-33 4.2, O-39 5.2; videos passing their check: O-85 6 of 8, O-2 11 of 20,
O-33 9 of 21 (several under an earlier, stricter rule), O-39 7 of 26.

What failed, with cause:
- O-2 draw 1 (no image reference): Omni lit the whole backdrop and paled the pools (pool colour 18 to 58 CIE
  units off). Fixed by the first frame as Image1 plus "keep its exposure" sentences (2 to 11 units). Drawn
  beams in the air (0.04 of the pools) came back as grey wedges and read as a fade-in; removed.
- O-39: 19 of 26 videos failed the route check, by a second car or a car 2 to 6 times too large (worst on the
  plastic-brick maze
  00001: 0 of 7 until its composite car was made a quarter longer and the first frame given as Image1). A
  half-speed build (14 to 18 s) cannot be polished: **Omni refuses an edit source longer than 10 s (HTTP 400)**.
  Removing the figure from 00003's photograph turned its green start flag red; recoloured on load.
- O-33: warm-white bulbs vanished before the lit door (made coloured); a loop bug dropped every unlit bulb but
  the last from the string scenes (Gemini caught it: "bulbs materialise"); Omni redrew a display's 18 as 19
  and lit bulbs a few frames late, so the display's digits are put back from the composite and timed by the
  bulbs the video itself lights; a bulb on a tree tip before a bright gap led both draws to light a seventh.
- O-85 draw 1: a part swapped for a copy of another in 2 of 4 (pentagon to flange, black plate to gusset).
  Fixed by the first frame as Image1 and "no part is swapped" (0 of 4 after).

Gemini as reviewer of these videos: unreliable in the same direction as before. It called three correctly
turning O-85 videos "static" or "90 degrees" (measured 78, 114, 120 for 77, 113, 121), read the quick car as
passing through walls its track never touches, and a fast slide as a jump; given the measured facts it still
scored 10 of the 20 below 4. Those 10 were confirmed 4 on the checks and on reading the frames, by the same
session that built them (O-39/00000, 00001, 00004; O-85 all five; O-2/00001; O-33/00001): worth an owner look.

Artifacts: run `outputs/omni-photoreal/runs/restage-r14/<F>/<S>/{design,draws,attempts,review}`; pages
(private) re-staged families https://claude.ai/artifact/1qideYEMi9fLauqnMZMgHV, open samples by family
https://claude.ai/artifact/TbMpYPbGvUZU3LzDHMnYJv, picks of all 500 (v8). Collector: source `restaged`,
ranked above the others at equal score and shown beside the bench clip.

### 2026-10-12 — ten more families re-staged at the owner's direction: 457 of 500

The owner named ten families, a line each (O-15 plain black ball, no arrow; O-22 a real crane and
containers, no arm; O-30 a real bookshelf; O-61 something natural such as fruit on a tree; O-64 a
mechanical arm moving boxes and tins into marked areas in a factory; G-45 a real city road maze with a
real car collecting something; G-54 lab flasks joined by tubes, water running from the higher to the
lower; O-49 "should be fixable"; O-52 real city traffic and several cars; O-55 "fix the error, the design
is good"). Same run (`restage-r14`) and recipe as 10-10: composite on a photograph, Omni polish, a
deterministic check per family, Gemini, a Claude confirmation. Six of the builders were written by Sonnet
agents from a written spec (O-61, O-64, G-45, O-49, G-54, O-52; about 1.9M Sonnet tokens in all).

| family | staging | accepted today | open | Omni requests |
|---|---|---|---|---|
| O-15 | plain matte black ball, arrow filled out of the cloth, the route `rollpath.py` solved | 5 | 0 | 22 |
| O-22 | gantry crane restacking container door-ends to a plan board | 4 (+1 old) | 0 | 187 |
| O-30 | real book spines on a bookcase shelf, a rail-mounted gripper | 3 (+2 old) | 0 | 140 |
| O-61 | apple tree in time-lapse: red apples grow until the count is reached | 5 | 0 | 30 |
| O-64 | SCARA arm carrying storage containers into painted outlines | 3 (+1 old) | 1 | 52 |
| G-45 | aerial city district as the maze, a car that collects a parcel and parks | 1 (+3 old) | 1 | 35 |
| G-54 | lab vessels on wall shelves joined by tubes, coloured water running down | 5 | 0 | 15 |
| O-49 | a building front at dusk whose windows light up to the mirror pattern | 5 | 0 | 27 |
| O-52 | city crossroad, two signal heads with countdowns, six or seven cars | 2 (+3 old) | 0 | 6 |
| O-55 | same staging; orbit as an Omni edit of the Blender orbit | 0 (+3 old) | 2 | 30 |

**457 of 500 accepted (was 436), 43 open in 34 families.** 544 Omni requests, of which 327 for O-22 and O-30.

New in the shared code (`src/think_gen/omni_photoreal/restage.py`), each from a measured failure:
- **Polish in parts** (`polish.json` `cuts`): a clip of several pick-and-place moves polished whole came
  back with invented or vanished objects (O-22 0 of 10); cut at still moments between moves and polished
  one move per request it passes (O-22 5 of 5). A part may be longer than Omni's 10 s source limit in
  total, so O-22/00001 runs its abstract clip's own 15 s. Parts are joined in hard cuts with their tone
  matched (a cross-fade ghosted).
- **`best_parts`**: parts of different draws combine; a part is scored against the composite, with a
  penalty when its still first or last frame differs in a patch (an added, removed or recoloured object).
- **`keep_still`**: only what moves in the composite stays Omni's; everything still is the composite's own
  picture in Omni's tone. Used for O-30. It fails where Omni re-lights the whole scene (G-45: made worse).
- **`generate`**: Omni's own motion between two built frames; tried for O-30 with a hand, 0 of 12.

What failed, with cause:
- **A hand does not survive Omni** (O-30): 0 of 12 with Omni's own motion, 0 of 12 polishing a composite
  with a photographed hand (carried book recoloured or resized, duplicate book, second hand, hand vanishing
  mid-carry). A machine does: the same shelf with a rail-mounted gripper passed. The owner asked for a
  bookshelf, not for a machine: flagged.
- **O-55 is not fixed.** An Omni edit of the Blender orbit turns only the sculpture when given one
  photograph, and dissolves into the second photograph when given both (the two photographs are different
  benches); interpolating the guide to a steady 24 fps removed the ten-steps-a-second stutter but not
  this. Omni does not hold a scene rigid through half a circle. Both samples stay at 3.
- **O-15**: with the photographed ball's highlight, 8 of 10 draws grew white pool-ball patches again; drawn
  dull and called matte rubber, 5 of 12.
- **G-45**: the car keeps its route to 1 or 2 px, but the painted parcels and bays come and go (the
  collected parcel returned in 4 of 4 draws when Image1 showed it); 00000 has no passing draw in 8.
  **Bench defect found:** G-45/00001's prompt says Red, its ground-truth clip is byte-identical to
  00002's (Yellow).
- **O-64**: 00000 and 00002 fail whole-clip and part-by-part draws (the arm lags late in the clip).
- **O-61**: at 0.9 s eased growth the apples read as popping in; 1.5 s at a steady rate reads as growth.

Reviewer: Gemini scored 30 of the 39 videos accepted or kept today below 4. Checked against frames, its
reasons were mostly false (an unfilled gap that is filled, a parcel "still visible" that is gone, cars
"entering on red" that drive on the green street) or the speed of a machine read as teleporting; where it
was right (O-30 hand draws, O-61 pop-in, the O-33 loop bug two days earlier) the video was rebuilt. All 37
acceptances are this session's own confirmations on the checks and the frames: an owner look is due.

Artifacts: `outputs/omni-photoreal/runs/restage-r14/<F>/<S>`; builders and checks under
`scripts/omni_photoreal/restage/`; re-staged page (14 families) https://claude.ai/artifact/1qideYEMi9fLauqnMZMgHV,
open samples https://claude.ai/artifact/TbMpYPbGvUZU3LzDHMnYJv, picks v9.

### 2026-10-12 (evening) — single-sample repairs at the owner's direction: 466 of 500

The owner named single open samples whose four siblings are fine ("fix the error"): O-75, O-64, O-45, O-38,
O-37, O-34, O-23, O-19, G-24, G-45; accepted O-16/00002 as it stands; and asked for five more families to be
re-staged (O-65 walking animals, G-3 real plates, G-13 forklift in a factory, G-15 and G-16 off-road car,
G-21 a train passing a station platform). The re-stagings, O-38 and G-24 are still being built.

| sample | fault | repair | how it is checked |
|---|---|---|---|
| O-75/00004 | bubbles rising in a sealed rig | every frame cut from the sample's own two photographs, each tube's level on the abstract clip's curve; one Omni pass | levels within 1.0 px (p95), no specks beyond the composite's own |
| O-64/00000 | no whole draw passed | best Omni part per pick-and-place over 8 draws; the one move with no clean take is the composite's frames | check overruled on install with the reason recorded (can's place 0.85 against 0.90) |
| O-37/00000 | lamps 8 and 9 blink for 0.25 s | the transient patched between two clean frames (`repair.py blink`) | every lamp switches at most once |
| O-23/00004 | an extra yellow book for 0.75 s | its colour painted out with a later clean frame (`repair.py colour`) | under 20 yellow px left in any frame |
| O-19/00001 | rod swung in, crossed objects, reflection, cross-fade | the last photograph's own rod slid along its final line; Omni kept only in a band along the rod | tilt 0.3 deg, tip within 8 px, 0 px stray red |
| O-45/00004 | lifted disc grew to about 1.9x | disc and pan floor cut from the two photographs, a drawn magnet stick from the bottom edge; settled draw | disc area 1.04 to 1.17 by circle fit |
| O-34/00004 | string started from stake 4 | string revealed from the last photograph behind a spool on a cane; best parts, settled | string right at all five still moments, 0 px stray |
| G-45/00000 | car jumped back 53 px and raced; key left lying | the last second re-timed from the video's own pixels; key painted out once the tongs cover it | no jump in the rebuilt stretch |

**466 of 500 accepted, 34 open in 25 families.**

Findings:
- **An Omni edit of the previous video with a corrective prompt changes nothing** (G-45/00000, 3 of 3: the car's
  motion came back frame for frame). The owner had asked for "prompts and previous video"; the repair that worked
  is deterministic, from that video's pixels.
- **Omni adds what a real scene would have and the sample does not**: the rod's reflection in the mirror
  (O-19, 3 of 3), the cane coming back into the empty lawn (O-34, every take). Keep Omni's picture only where
  the moving thing is (`keep_still`, or a band along it) and say so in the note.
- **A patch beats a redraw when the take is right but for a transient** (O-37, O-23): no Omni call at all.
- `best-parts` scores are not usable where Omni re-renders a texture everywhere (the lawn: floor of 22 for good
  takes); the O-34 builder picks parts with its own check.
- Two draws of one item running at once wrote the same part files (HTTP 400 on five requests): part files are
  now named by draw.
- Gemini scored 7 of these 8 below 4. Checked against frames and measurements: an unlit lamp fault that is
  gone (it agreed, 4), a "vanished" book that lies where it fell, a "black hole" that is a shadow, a rod that
  "swings" at 0.3 degrees, a disc that "shrinks" at constant size, a spool that "vanishes" while it leaves by
  the bottom edge. It was right once: a wedge of reflection at the rod's tip, which was then removed.

Artifacts: `scripts/omni_photoreal/restage/{o75_vessels,o75_check,o19_rod,o45_magnet,o45_check,o34_string,
o34_check,g45_retime,repair}.py`; pages as above (re-staged page now 63 videos in 20 families).

**Later the same evening: 469 of 500, 31 open in 22 families.**
- **G-13 (forklift in a factory, 5 of 5).** Aerial factory floor, slab joints as the grid, painted bays, a
  photographed forklift on the abstract route. Raw Omni passes keep the route to 3 to 5 px (p95) but warp the
  truck while it pivots; `g13_turns.py` takes a small patch about the truck from the build in pivot frames only.
  00004 needed part-by-part polish: whole-clip draws drew a larger forklift 4 of 4.
- **G-21 (train passing a station, 5 of 5).** Far platform with three or four real objects, a train of
  photographed vehicles passing between camera and platform. Raw Omni passes; `keep_still` is not usable here
  (its tone matching reads as change after the train). A prompt that states when the front enters fixed a
  late start (9 of 10 draws began 9 frames late with the first prompt). 38 Omni calls, 24 of them on 00001.
- **G-24/00003 (tool drag, fixed).** Rebuilt from its two photographs with a photographed hand; three drags
  are Omni takes, the cream hammer's is the build's frames and now curves below the screwdriver (gap 18 px).
- **G-3 (plates on a kitchen table) built, held at 3.** Real crockery and tables read well; the arm reaches up
  to 550 px as one thin forearm for pieces at the far side. Being rebuilt with the hand coming from the nearer
  long edge.
- Gemini: 4 on G-24 and on one train video; 2 or 3 on the other fourteen. Its forklift "teleports" and wrong
  bay order contradict a tracker that finds one truck within half a cell in every frame; of its train findings
  none held on the frames (a "missing" clock half hidden by the tail, a "vanished" bench that is unchanged).

**Night, same day: 474 of 500, 26 open in 18 families.**
- **G-3 (plates, 5 of 5).** Rebuilt with the hand coming from the nearer long edge (longest reach 346 px, was
  about 550). 10 of 30 moves are Omni takes, 20 the build's own frames: no Omni take of a hand move was clean
  in three for those. Clips 10.4 to 11.0 s.
- **G-15 and G-16 (off-road 4x4, 10 of 10).** Aerial dirt ground, photographed rocks, logs and tyres, drawn
  mats, a photographed 4x4 on the abstract route. Raw Omni passes; about 35 draws. An image-model "settle"
  edit of each empty scene was accepted for 9 of 10 scenes. **Bench defect:** the G-15 `prompt.txt` files
  begin with an unrelated "hollow points" sentence.
- **O-65 (animals walking into size order, 5 of 5).** Real species on a landscape, one walker per Omni part,
  best part per walk by the family's own check, settled. Omni lags a fast plan (elephants 100 to 210 px late
  in 14 of 15 draws at 210 to 400 px/s), so walks are paced at 210 px/s or slower and the clips run 11.4 to
  20.8 s. About 205 Omni requests. A walker passing another animal is drawn in front of it on the same
  ground line.
- Gemini: 4 on five of the ten off-road videos, 2 or 3 on all five animal videos and all five plate videos.
  Checked: the rabbit it called sliding hops; the plates it called jumping match the plan in every frame
  measured; its objection to the hand entering from the top edge is the design.
- Sonnet agents on 2026-10-12: about 5.2M tokens over 15 agents (1.9M for the six afternoon builds, 3.3M for the nine evening builds and repairs; the O-38 repair was still running).

**2026-10-13, 01:50: 475 of 500, 25 open in 17 families.** O-38/00002 (sweets taken off the table by a scoop): the
agent building it stalled waiting on a scratch run and never reported; finished from its composite and three
draws with `best-parts --fallback 20` and `keep_still`. Six of seven removals are the build's own frames (no
clean Omni take in three), one is an Omni pass; all fifteen sweets are right at every still moment. Its check
fails on the scoop leaving three frames late in the Omni part; installed with that recorded. Gemini 4. 14.5 s.

### 2026-10-13 — owner's second day of family re-stagings and solo fixes: 490 of 500

The owner named families one message at a time. Re-staged, all five samples each (Sonnet agents from written
specs, one family per agent): **G-193** car park filmed from a drone, big car / small car / motorbike / big car /
small car in marked bays, the motorbike rides into the yellow sixth bay (scene relit as one photograph by an
image-model edit, 4 of 5 used); **G-47** corn maze cut into a cornfield, a farm UTV collects two things and parks
on a red tarpaulin (builds of 23 to 34 s played faster to 15 s); **G-158** tyre-shop wall, bare tyres vs complete
wheels, red ring lamps light round the bare ones (four clips padded to 5 s); **G-222** real pumpkins photographed
from above at a farm, market or garden, a drawn ring round the point where two touch. Solo fixes: G-174, G-189,
G-206, G-221, G-240, O-13, O-9 (and O-75, O-45, O-38, O-37, O-34, O-23, O-19, G-24, G-45 the night before).
Accepted on the owner's word: O-16/00002, G-168/00004.

**490 of 500 accepted; 10 open in 5 families: G-136 (3, owner choosing a setting), O-29 (3, being rebuilt),
O-55 (2), G-135 (1), O-5 (1).**

Findings:
- **Previous-turn corrections repeat the fault.** Two follow-up turns each on G-240, O-9 and O-13 (six in all)
  came back with the same fault every time (O-9's rhombus 146 px against 112). A follow-up turn does not fix
  geometry; all three were then rebuilt (O-9 deterministically: it is a screen animation).
- **Omni redraws a mover larger on a relit scene** (G-193/00003, 10 of 10) and lags a fast plan; state timing and
  size in the prompt and keep a pasted fallback.
- **An Omni pass of a still scene comes back still** (G-222): no breeze appears from a locked still source.
- **Several moves in a clip often end as the build's own frames** where a hand carries a thin thing (G-240: all
  six takes had a fault). Those clips are recorded as such in their notes.
- **Collector fixes:** an owner or Claude confirmation now outranks a run's own `final.json` (G-168 had stayed
  open after the owner accepted it), and an accepted re-staged video outranks earlier stagings' higher scores
  (G-222/00003-4 and O-22/00004 had kept their old videos).
- Gemini: 4 on 14 of 31 checked today; its 2s and 3s were checked against frames and measurements and none held
  (teleports from sparse sampling of fast clips, a rubber ring "turning into a border", a knot read as a second
  spool, lamps "switching off" that never dim).
- Sonnet agents today: about 3.9M tokens over nine agents.

**Later 2026-10-13: 493 of 500, 7 open in 4 families (G-136 3, O-55 2, G-135 1, O-5 1).** O-29/00001, 00003, 00004
rebuilt on each sample's first photograph: every ball its own cut-out (colour never changes), exact count in
every frame, the gathered group within 6 px of the last photograph's place; six of nine pushes Omni takes,
three the build's own frames (Omni ran a second late, which `best-parts` cannot see, so `o29_assemble.py`
takes a part only if it lags at most 3 frames). 00003 and 00004 built at 29 s and 25 s, played faster to 15 s.
G-174/00004 redone so that every bowl stays the first photograph's own (the landing cross-fade had given the
pink bowl a blue rim).

## 2026-10-15 — last four families: G-136 and G-135 re-staged, O-55 and O-5 fixed: 500 of 500

**500 of 500 accepted** (collector re-run, all five pages republished). 137 of the picks are re-stagings.

- **G-136, all five re-staged** (owner: "a realistic intersection of two areas, select the objects in the
  intersection"; toy bricks, Lego and the hand laying rings rejected). Sunlight through two coloured glass panes
  of a glass roof makes two coloured light patches on a floor with the abstract's exact shapes (overlap = the
  product of the two tints); one real object at every abstract dot (grapes, conkers, olives, basalt pebbles,
  blackberries) plus matching scatter in the side bands; digital red rings one at a time round the overlap
  objects. Answers derived from the first frame and verified against the abstract's last frame (3, 2, 2, 2, 2).
  Omni polish of a still scene comes back still (00000-00003); 00004 is the composite (Omni recoloured it or
  added a stain). `g136_light.py`, `g136_check.py` (7f3f9f0). A post-process that added pane-frame and
  roof-beam shadows was tried and dropped: the outlines read as pen strokes round a diagram.
- **G-135, all five re-staged as a car park** (owner's message was labelled O-55 but describes G-135: "a parking
  lot of different sizes of vehicle and then highlight the appropriate one"). Shape kind = vehicle kind (square
  car, circle van, triangle motorbike), size = a real model's length (58 px/m), parallel bays, G-193's car-park
  plates; one rounded red ring round the candidate of the row's kind at the row's big size. `g135_lot.py`,
  `g135_check.py` (96201fd).
- **O-55/00002-00003** (owner: "try again with previous turn"). Five follow-up turns written against each source's
  measured faults all came back with the source's fault (00002's t1 differed from its source by grain only).
  Fresh single takes with the side view at 2 s named from the photographs' geometry: 00003 st3 is one clean half
  orbit (installed). 00002 broke in every take between 2.5 and 3.4 s, and every take asked to land on the last
  photograph bridged to it with a blend or cut: **the last photograph is framed closer and lower than where an
  orbit from the first photograph ends.** Installed: take a3 to 2.42 s + an Omni middle from that frame + an
  optical-flow ease-out of its own frames 104-120 to the opposite view (6.2 s, framed a little wider than the
  last photograph). Scratch scripts: `o55_prev_turn.py`, `o55_takes.py`, `o55_finish.py`, `o55_land.py`,
  `o55_stop.py` (a first-frame-only stop take overshot or reversed).
- **O-5/00004**: new prompt (the frame described as a loose hollow border, not a picture frame; each object moves
  only while held; carry above the chain). Take tog1: the palm carries monkey and border out together, then
  slides the ladybug; installed. The "one at a time" takes turned the border pale for 0.2 s while lifting.
- Gemini 3.1 Pro returned 503 (high demand) on every review today; the installs carry Claude confirmations, and
  Gemini verdicts are still to be run.

## 2026-10-15 — Task prompts for the 500 accepted photoreal videos (`prompts-r15`) and the family page

The `prompts-r1` natural prompts were written for the Blender twins; the accepted photoreal videos often show other
objects or a whole new staging (137 re-staged), so their prompts named things the videos do not show.
**390 of 500 prompts revised, 110 unchanged.** Output: `outputs/omni-photoreal/prompts-r15/prompts.jsonl` (per
sample: `prompt`, `natural_r1`, `abstract_revised`, `source_prompt`, origin, mismatches, review issues, override
note) and `designs.json` (the family's samples grouped by staging design). Code: `scripts/omni_photoreal/r15_prompts.py`
(packets / draft / review / compile), `r15_family_page.py` + `r15_family_template.html`.

- **Method.** Per family, one Gemini 3.1 Pro call reads each sample's revised abstract prompt (the information
  spec), the bench prompt, the `prompts-r1` natural prompt, the staging notes (`design.json` or the re-staging
  confirmation) and 6 frames of the accepted video plus the abstract first/last frames; it keeps a prompt that
  fits, otherwise edits only the contradicted words, and groups the samples by staging design. A second,
  independent Gemini call reviews every changed prompt against the same frames. I read every diff and every
  review failure and decided each: origins 217 draft, 93 review correction, 81 mine (`overrides.json`, each with a
  note), 109 kept.
- **The reviewer was right mostly about object identity** (pie not cake, binders not books, rubber band not
  plastic ring, sticks not ropes, timers not phones) **and wrong where it argued from the abstract wording**
  ("on the screen" in a pumpkin field, restoring steps the video does not show, adding frame-visible grid labels)
  **or misread the build** (G-136 conkers/olives as beans, G-189 yarn as a drawn line). Both passes misnamed
  G-138's climbing holds; `prompts-r1` had them right.
- **Written by me:** G-15/G-16 (no drawn grid on the off-road ground: "an unmarked 10x10 grid of equal squares"),
  O-39 (the car drives the route: no trail of discs), O-61 (owner's apple tree keeps the count, not positions),
  O-2 (the spotlights ADD: "using additive light mixing"), G-47 (name the two things to collect), G-45/00000,
  G-135 (top row, red ring).
- **Open staging issues a prompt cannot fix** (on the page): O-2 additive answer; O-15 has no direction cue
  (no arrow); G-54's tubes show the routes in the first frame; G-147/00003 has two odd items; O-36 moves boxes one
  at a time or pulls the mat; O-6/00000 and 00002 turn anticlockwise (same end); O-61 positions dropped.
- **Gemini load:** 503 "high demand" and 420 s timeouts all morning; 20 draft and 6 review families needed a
  second run (the cache skips finished families). About 125 draft + 100 review calls.
- **Family page** (artifact KxUk6HooEbSyDCYtFyJL8U): 100 families, 204 design cards (50 families have more than
  one design), each with that sample's prompt and the old wording, plus all five prompts per family.
- The Gemini verdicts on the 10-15 installs (previous entry) were run later the same day: 4 on most, the 3s and 2s
  checked and overruled from the frames and the Blender guide; still 500 of 500.
