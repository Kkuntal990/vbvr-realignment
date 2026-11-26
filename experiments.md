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

## 2026-11-16 — Blender 1M training set: phases 0–2, four pathfinder families (worktree `../vbvr-blender-train`)

- **Goal:** build the framework of `docs/blender-train-1m-plan.md` end to end on four
  pathfinder families (O-53 parametric-ready, G-15 card path + route, O-23 physics, O-12
  sample-specific) before any family is scaled. Owner decisions D1–D8 not yet answered; the
  plan's recommended defaults were used (512², Cycles 32 spp, one natural clip per VBVR clip).
- **Config:** Blender 4.3.2 Cycles 32 spp + OptiX denoise, 512², native frame count / 16 fps;
  eval scene code vendored from closure bundle `b463e186…`; generic GPUs ≤ 48 GiB, 2 CPU /
  8 Gi per pod; runtime libs from `/outputs/blender-train-1m/tools/runtime-libs.tar.gz`
  (`f3743ba5…`).
- **Artifacts:** code `src/think_gen/blender_train/`, `scripts/blender_train/`, tests
  `tests/blender_train/` (14 pass); G1 reports `outputs/blender-train-1m/g1/<F>.json`; probe
  runs `/outputs/blender-train-1m/runs/{pf-probe1,pf-probe2,o23-probe3,o12-probe5}` (final versions)
  with local copies, `verify.json` and `sheet.jpg`; Job manifests `k8s/blender-train/`.
  Nothing committed.
- **G1 (task record vs 200 staged source clips, 4 negative controls on 20):** O-53 200/200,
  G-15 200/200, O-23 200/200, O-12 198/200 (two small T-shapes just under the agreement bar);
  all controls rejected. O-12 needed three library fixes found by G1: crescents are drawn by
  over-painting (outline by fill colour), the reference must come from the largest scale,
  and compound symbols carry internal outline seams.
- **Render probes (8 clips each, verifier + controls):** O-53 8/8, G-15 8/8, O-23 8/8,
  O-12 8/8 on the final design versions; 0 blind controls.
- **Cost:** 0.24–0.48 s/frame including build, Bullet bake and mask pass (V100, 2080 Ti, A10);
  GPU utilisation 36–72 % with one Blender process per pod (O-23's CPU physics is lowest).
- **Worked:** state from parameters reproduced the source exactly once each family's
  conventions were measured (G-15 BFS order L,U,D,R matched 200/200 tracked routes; frame
  counts are exact formulas). The G1 controls caught two blind spots in the gate itself.
- **Failed, root cause, fix (all before scale):** mask colours written linear → 0 px masks
  (sRGB→linear); conda ffmpeg without libx264 and an apt snapshot missing `/etc/alternatives`;
  O-23 branch yaw sign mirrored → every clip refused by the outcome check (none shipped); long
  O-23 chains still moving at the clip end (time scale 1.8); fallen phone hidden behind the
  next one at a one-height gap (gap 1.75 heights); G-15 robot 20–23 px at 512² (0.78 cell);
  O-12 colour identity sampled steel parts and clipped highlights (declared paint parts,
  −0.8 EV, centred softbox, chromaticity test with a relabel control); exposure leaking into
  the mask pass; O-53 design re-adding the time v8 removed (v8 prompts + must-match rules).
