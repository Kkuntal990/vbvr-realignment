# Experiments

Run log for think-gen training/eval. One entry per run, newest first.

Each entry records (per `CLAUDE.md` conventions): final metrics, what worked /
what failed + root cause, and artifacts (output dir on the PVC, wandb run, k8s
YAML, commit). Keep it concise; note only config diffs from the prior run.

---

## 2026-08-19 — VBVR-Natural v6: 20 bench items x 5 natural stagings (100 clips)

- **Goal:** widen the natural-domain set from one family x 3 stagings to **5 families x 5 stagings**, and deliver prompt-paired stills for review.
- **Result:** **100/100 renders pass verification, 0 failures.** Zero manifest-invariant failures — every bounce count, endpoint, collection route, Snell angle and maze solution exact. O-17 hue recovered to **max 10.4 deg, mean 5.5 deg** (tolerance 12).
- **Config diffs from the v3 video batch:** stills (first/mid/final) not clips; `--num-samples 4`, all 5 families; 25 variants; 10-shard CPU Indexed Job. **Camera is the abstract original's: straight-down ortho at the same per-family ortho_scale (11.2-11.4).**
- **CAMERA CORRECTION (owner, same day).** The first pass rendered at an 18 deg tilted perspective. That is wrong for an item-matched benchmark: the twin then differs from its original in *projection* as well as domain, so the pair stops being an instrument. Re-rendered all 100 under ortho.
  - **Consequence, and it is structural:** G-12's lattice spans the whole world square and the abstract camera frames exactly that square, so a natural twin at the same camera has **~0.6 world units of margin** for scene context. Racking/trees/benches were rebuilt as edge treatments (safety kerb, grass verge with trunk bases, jersey barriers, ward skirting, gondola deck) inside that band; O-17's bench props moved from 6.0-7.4 to 5.1-5.4. Realism now has to come from surface materials, markings and object identity — not surrounding scenery.
  - `key_points_pixels` in each manifest gives the render-pixel location of the answer points; it differs from the abstract metadata pixel by exactly `WORLD_SIZE / ortho_scale` (O-15/00 final centre: abstract 376.3 px -> render 392.5 px). Both are recorded so an evaluator can map between them.
- **New assets:** 6 Poly Haven HDRIs + 17 ambientCG 1K-JPG PBR sets (CC0), 150 MB, staged to the PVC workspace.
- **Three probe rounds, each found a defect the settings did not show:**
  1. **Texture scale was per-object, not per-world-unit.** A repeat count tuned on a 10-unit table turned a 44-unit floor into boulders. `SURFACE_FOR_VARIANT` now stores **tile size in world units** and each call site divides by its own span.
  2. **Every prop sat outside the frustum.** The frame showed exactly the +/-5 play area, so all racking, trees, bench props and mounts were invisible. Added `FAMILY_HALF_WIDTH`; distance is derived as `half_width * focal / 18`. Widening then made the area lights camera-visible -> `visible_camera = False`.
  3. **Aquarium rim trim was a slab, not a frame** — a full-area box directly between an overhead camera and the water. First/final delta 0.114 flagged it as static.
- **Two latent bugs fixed in `bake_animation`:** it tracked only MESH objects, so **G-12's and O-39's agents (meshes parented to an EMPTY) would have baked frozen** under motion blur; and it keyframed every object, which is untenable now that a corn maze carries ~1000 props. It now samples the callback to find what actually moves (7/72 for G-12, 4/29 for O-15).
- **Finding worth keeping — chroma, not hue, is what restaging costs.** Comparing absolute RGB was the wrong test (rendered pixel = albedo x irradiance; it flagged all five O-17 stagings at distances 67-172 when every one was within 3.4 deg of correct hue). Hue survives everywhere; **saturation does not, and it is domain-ordered**: printing ink 0.83-0.86, pigment swatches 0.82-0.86, ink petri dish 0.67-0.78, watercolour wash 0.60-0.72, artist paint 0.59-0.73 against an abstract answer of 1.00. A colour-thresholding evaluator will need a per-domain floor, which is the concrete form of the "86/100 evaluators hardcode colour" problem.
- **Finding — the prompts still describe the diagram.** 90 highlighted phrases across the 20 prompts name the abstract rendering rather than the task ("enters glass from air", "green circular marker", "diamond reward items", "red flag"). Four of O-18's five stagings contradict their own prompt text. **VBVR-Natural needs a per-domain prompt rewrite; the renders alone are not a benchmark.**
- **Artifacts:** `/outputs/theme-smoke/v6/` (100 renders, manifests, prompts) - `k8s/job-theme-v6-{probe,full,fix}.yaml` - `scripts/themes/{render_real_variants_blender,build_variant_gallery,verify_variant_renders}.py` - gallery <https://claude.ai/code/artifact/f0942487-d546-4a9d-b3d6-f41193a476d5>
- **VIDEO PASS (same day):** all 100 items re-rendered as full clips — **8,195 frames, 100/100 pass, 0 failures**, 327 MB at `/outputs/theme-smoke/v6-video/`. Verifier gained a clip gate (frame count vs source GT, motion_blur + animation_baked, and a segment-wise motion check across the timeline, not just first-vs-final).
- **GPU render lane, and the bottleneck was not the GPU.** Moved off CPU onto generic `nvidia.com/gpu` (L4 / V100 / 1080 Ti / TITAN Xp — off the A100 quota, no tolerations, `uicnrp-fiona2` excluded by affinity for its NVML mismatch). First GPU attempt still took **15.7 s/frame, barely better than CPU**: Cycles was sampling on the GPU but **denoising on the CPU** with OpenImageDenoise. Setting `denoiser = "OPTIX"` + `denoising_use_gpu = True` took it to **0.64 s/frame — ~25x**. The whole 100-clip run finished in **26 minutes** against an estimated 4+ hours on CPU.
- **Two device bugs fixed while there:** `prefs.devices` lists the same card once per backend, so the old code enabled it as both CUDA and OPTIX — now only entries matching the active backend are enabled; and a GPU request that enables no device now **raises instead of silently rendering on CPU**, which is the failure mode that would otherwise cost hours and be visible only in a manifest read afterwards.
- **Nautilus flake:** 3 of 10 shards lost every retry to `UnexpectedAdmissionError`. Jobs now omit `--overwrite` so a completed, probe-valid clip is reused and a re-run resumes rather than restarting.
- **Not done:** the natural-domain EvalKit detection layer, the O-8 T3 predicted-null family and the recolour control arm.

---

## 2026-08-21 — VBVR-Natural v7/v8: 10 natural stagings x 20 samples x 5 families (1,000 clips)

- **Goal:** after the owner judged only 4 of 25 stagings acceptable, rebuild against VIPE's actual method and widen to **10 non-overlapping stagings per family**.
- **What VIPE actually does** (arXiv:2607.25537, Google DeepMind): element-wise substitution, not restyling — *"Replace the white circle with a small red billiard ball. Replace each black line by a wooden shelf board of exactly the same length, orientation, and placement."* The four stagings that worked (corn maze, billiards, construction yard, container yard) were exactly the ones where a primitive had been replaced by an object class that really occupies that footprint. The rest kept the primitive and changed its material.
- **Result: 1,000 clips (10 variants x 20 samples x 5 families), 1000/1000 verified clean.** All five families 200/200. The only render defect found at scale was O-39 library_stacks under-lighting (mean luminance 26 against a [70, 200] band); fixed by a 3.1x environment strength and lighter shelf timber, then re-rendered.
- **Galleries:** G-12 <https://claude.ai/code/artifact/a60ac41c-0f24-4750-afd7-b9d94af67758> - O-15 <https://claude.ai/code/artifact/32837f40-28d5-4fcd-98d9-796c61f428e2> - O-17 <https://claude.ai/code/artifact/fe95d608-9f4f-43c2-acfa-d8e7156040a7> - O-18 <https://claude.ai/code/artifact/ec2767c7-b3db-481a-aa93-22cbf37eda78> - O-39 <https://claude.ai/code/artifact/38c1b346-da65-4490-bf10-2fa80a7e2b60>. Options menu: <https://claude.ai/code/artifact/7d09370b-4879-4e5b-b244-6e64c0af7b4c>
- **FINDING — transmissive vs reflective staging is a real trade-off, measured over 200 O-17 renders.** Transmissive stagings (filter lightbox, stained glass, gels, microscope slide, wrappers, OHP, petri) hold chroma (saturation 0.80-0.99) but **drift the mixture hue: mean 10.0 deg, max 26.4 deg**. Reflective stagings (ink rollers, watercolour, tie-dye) hold hue (mean 6.4, max 13.4) but **lose chroma, down to 0.42**. A colour-thresholding evaluator cannot have both; it needs a per-domain calibration. This is the concrete form of the "86/100 evaluators hardcode colour" problem.
- **O-18 now sets the medium's IOR to the sample's own n_glass**, so anything seen through it bends by exactly the number the prompt states, and the beam is a real light in a bounded scattering volume rather than an emissive rod. Bounded on purpose: a world volume would make Cycles march the whole scene.
- **PERF — the GPU was never the bottleneck; two other things were.**
  1. **Denoising ran on the CPU.** OptiX sampling with OpenImageDenoise on 8 cores measured **15.7 s/frame, barely better than pure CPU**. `denoiser = "OPTIX"` + `denoising_use_gpu` took it to **0.64 s/frame, ~25x**.
  2. **Scene build, not rendering.** The hedge issued ~3,800 `bpy.ops` calls per clip and never finished a frame. Linked duplicates sharing one mesh datablock cut the worst shard 392 s -> 186 s.
- **Also fixed:** `prefs.devices` lists one card once per backend, so the old code enabled it as both CUDA and OPTIX; a GPU request that enables no device now **raises rather than silently rendering on CPU**.
- **Recurring defect class, three times now: a solid disc placed over the subject.** The aquarium rim trim, the fresnel barrel and the OHP's moulded rings were each modelled as a filled cylinder at the subject's radius, directly between an overhead camera and the scene. Check this first on any backlit rig.
- **Verifier corrections, all of which were the checker being wrong, not the renders:** descriptive fields (`transmissive_staging`) were being read as failed invariants; a 1e-5 deg Snell tolerance was measuring the metadata's own six-decimal rounding; and the motion floor was calibrated on scenes with large moving objects, flagging a small robot crossing dark solar panels as frozen. The gate still catches both real failures it exists for (a never-baked clip at ~0.000 and the occluded aquarium at 0.114).
- **Nautilus:** GPU jobs are rejected while account utilisation is low, so a second job cannot overlap a large one; `UnexpectedAdmissionError` repeatedly killed whole shards, so jobs omit `--overwrite` and resume.
- **Artifacts:** `/outputs/theme-smoke/{v7-video,v8-video}/` - `k8s/job-theme-v{7,8}-*.yaml` - `scripts/themes/{render_real_variants_blender,build_variant_gallery,verify_variant_renders}.py`
- **Still open:** the prompt-vocabulary problem (90 phrases still describe the diagram), the natural-domain EvalKit detection layer, the O-8 predicted-null family, and the recolour control arm.

---

<!-- Template
## YYYY-MM-DD — <run name>

- **Goal:**
- **Config:** model, framework, key flags (diffs from prior run only)
- **Artifacts:** `/outputs/checkpoints/<run>/`, wandb `<url>`, `k8s/<job>.yaml`, commit `<sha>`
- **Metrics:**
- **Result:** worked / failed + root cause
-->

## 2026-08-10 — ⚠ CORRECTION: every score below predates the 2026-08-03 EvalKit re-score. The reorg verdict INVERTS.

- **Why this entry exists.** The entries below were written 08-01/08-02 against the *old* scorer. The
  `/outputs/eval/*.results.log` files were all re-scored **2026-08-03** and **every number moved**. Reading
  the stale entries led to a wrong headline in `docs/dataset-realignment-plan.md` (since fixed). The logs on
  the PVC are authoritative; the numbers in the entries below are **not**. Nothing was re-run — this is a
  re-read of the corrected logs.

- **Corrected VBVR-Bench `mean_score` (500 samples, from the re-scored logs):**

  | Run | log | ID | OOD | **Overall** | old Overall | Δ |
  |---|---|---|---|---|---|---|
  | Base TI2V-5B (zero-shot) | `ti2v5b-base-native-full` | 0.3339 | 0.2713 | **0.3026** | 0.2955 | +0.0071 |
  | 5B full-FT | `ti2v5b-fullft-24990-native` | 0.6594 | 0.4987 | **0.5791** | 0.5636 | +0.0155 |
  | 5B LoRA r32 (orig prompts) | `ti2v5b-lora-100k` | 0.6631 | 0.5101 | **0.5866** | 0.5704 | +0.0162 |
  | 5B LoRA, **reorg** / stock bench | `reorg-lora-s24990` | 0.6623 | 0.4848 | **0.5736** | 0.5289 | +0.0447 |
  | 5B LoRA, **reorg** / reorg bench | `reorg-lora-s24990-rp` | 0.6417 | **0.5437** | **0.5927** | 0.5461 | +0.0466 |
  | A14B dual-expert LoRA | `a14b-vbvr-100k` | 0.7054 | 0.5469 | **0.6261** | 0.5739 | **+0.0522** |

- **INVERSION 1 — the prompt rewrite is a WIN, not a trade.** On matched prompts the reorg run scores
  **0.5927 vs the 0.5866 baseline** (old numbers said 0.5461 vs 0.5704, i.e. a loss). OOD **0.5437 vs 0.5101
  (+6.6%)** is the best of any 5B run; In-Domain gives up 0.0214. The 08-02 entry's "the rewrite does not pay
  for itself on the headline metric" is **retracted** — it does.
- **INVERSION 2 — the Knowledge collapse never happened.** Per-category Knowledge: baseline 0.5212 → reorg
  **0.5450** (stock) / **0.5443** (matched). The old logs showed 0.3332/0.3164 and the 08-01 and 08-02
  entries built a whole mechanism on it ("stripping law names removes information those tasks are scored
  on"). That mechanism is **retracted in full** — Knowledge *improves* under the rewrite. The residual
  stock-bench loss is now in **Perception** (0.5122 → 0.4657), consistent with a mild prompt-distribution
  mismatch rather than capability loss.
- **INVERSION 3 — the A14B pipeline gap vs the paper is gone.** Ours **0.6261** vs the paper's matched-100k
  **0.623**. The 07-09 entry's "~7.9% relative below the paper … our pipeline underperforms the paper's joint
  training by a real margin" is **retracted**; at 100k we now match it. The "model scale buys almost nothing"
  reading also changes: A14B **0.6261** vs 5B LoRA **0.5866** is +0.0395 (+6.7% relative), not the +0.6% tie
  previously reported.
- **What this says about method, and it is the durable lesson:** a scorer change moved results by +0.007 to
  +0.052 and **flipped the sign of two conclusions**. Deltas of the size we routinely interpret (0.5791 vs
  0.5866 vs 0.5927 all sit inside 0.014) are not readable without (a) a pinned/verified scorer version and
  (b) a measured seed-variance noise floor, which we have **never** run. Treat both as prerequisites.
- **Still open (unchanged by the re-score):** the reorg comparison varies leak content *and* prompt style
  together; `scripts/data/prepare_vbvr_reorg_bench.py --use-original` isolates the leak-strip. Eval-only.
- **Artifacts:** logs `/outputs/eval/{ti2v5b-base-native-full,ti2v5b-fullft-24990-native,ti2v5b-lora-100k,
  reorg-lora-s24990,reorg-lora-s24990-rp,a14b-vbvr-100k}.results.log`; analysis in
  `docs/dataset-realignment-plan.md` §0.1.

## 2026-08-02 — [SUPERSEDED — see the 2026-08-10 correction above; these numbers are pre-re-score] CONTROL (matched prompts): Knowledge does NOT recover → the rewrite is a real trade, not a mismatch artifact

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

## 2026-08-01 — [SUPERSEDED — see the 2026-08-10 correction; pre-re-score] VBVR-Reorganized LoRA: VBVR-Bench `mean_score` — **0.5289** (−7.3% vs the matched 0.5704), and it is almost entirely one category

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

## 2026-07-09 — [SUPERSEDED — see the 2026-08-10 correction; pre-re-score, A14B is actually 0.6261] In-house Wan2.2-I2V-A14B dual-expert LoRA: VBVR-Bench `mean_score` (vs paper's matched-100k comparator)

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

## 2026-06-20 — [SUPERSEDED — see the 2026-08-10 correction; pre-re-score] Phase 5 COMPLETE: base vs full-FT vs LoRA VBVR-Bench `mean_score` (the baseline result)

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

## 2026-06-19 — [SUPERSEDED — see the 2026-08-10 correction; base is actually 0.3026] Base TI2V-5B VBVR-Bench `mean_score` (native res, leaderboard-protocol)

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


---

## 2026-08-20 — Prompt de-leaking sweep: 41 slotted + 30 constant-prompt families; v3 built

**What ran** (all restricted to families VBVR-Reorganized never rewrote — scope rule):

| job | instrument | scope |
|---|---|---|
| `k8s/job-legibility-eligible.yaml` | grouped first-frame legibility, k-way | 41 families / 88 field-slot pairs |
| `k8s/job-blind-probe-rest.yaml` | blind solvability | 6 PR families the `--min-bits 7.0` rule skipped |
| `k8s/job-const-disclosure.yaml` | **new** 3-arm disclosure probe | 30 constant-prompt families |
| `k8s/job-blind-ab.yaml` | **new** paired acceptance test | the 11 edited families, reorg vs v3 |

**Result — `/outputs/vbvr-v3/Wan2.2-TI2V-5B/metadata.csv`, 11,000 prompts / 11 families**
(G-18, G-16, G-137, G-138, G-146, G-162, G-19, G-22, G-30, O-25, O-3). 88,958 rows byte-identical
to reorg; zero rows skipped, zero new defects, 500 pre-existing defects repaired. Corpus share
1% → 11%; still under the 4.4pp MDE.

**What worked**
- Legibility verdicts: 38 REDUNDANT / 20 GUESSABLE / 14 NEEDED / 16 UNRELIABLE. 16 families
  cleared the strict bar; 11 survived the referential check.
- **k-way instead of always-4-way** unlocked 12 IF families whose slot vocabularies are 2–3
  values and were previously skipped for want of 3 distractors. Chance is 1/k and the verdict
  thresholds are stated relative to it.
- **G-16 blind 0.500** — a confirmed leak at 5.10 bits, i.e. below the old selection threshold.
  The bits↔blind correlation (r=+0.68) ranks families but does not license skipping the tail.
- Phrase rules beat slot edits wherever template dominance < 1.0 (G-16 0.55, G-30 0.82).

**What failed, with root cause**
- **Constant-prompt probe, run 1: invalid.** `minimal` arm (first frame, no task text) hit
  0.83–1.00 on 12 of 21 families ⇒ the forced choice was solvable by scene matching, no
  headroom for the prompt. Cause: a 60-clip distractor pool holds no near-twin of a randomly
  generated scene. Fix: pool 300, `first_frame_gap` recorded, hard CEILING verdict at
  `minimal ≥ 0.70`. **Numbers from run 1 must not be quoted.**
- **Rewrite pass at 2048 thinking tokens: 27/30 PARSE_FAIL**, each silently making
  `goal == full`. Third occurrence of the token-budget failure mode (512, then 640, now 2048).
  Fix: 8192, parse the whole reply, last-marker match, line-anchored rewrite, abort above a
  third fallback rate.
- **Two phrase rules under-matched** and the validator refused the rows rather than shipping
  them: G-137 232/1000 (enumeration missing "triangle" — recovered slot examples list only the
  first five values alphabetically) and G-30 184/1000 ("a horizontal bar chart" is two words).
- **O-52 is out of scope for the blind probe** — parse coverage failed at 640, 2048 and 3072
  tokens (0.57/0.43 at 3072). Stop retrying.
- `--families` did a substring match, so "G-16" silently pulled in G-160/G-162/G-165. Replaced
  with exact family-code matching plus `--families-file`.

**Five cleared families REFUSED on the referential condition** — the probe correctly found the
value on screen, but the value is the instruction: G-2 (which pair to swap), G-34 (the colour
*order*), G-4 (the selection predicate), plus O-53 (clock time, 0.609 vs 0.476 across two runs,
both straddling the bar) and O-8 (owner revert stands).

**Not yet answered:** the paired acceptance test (`blind_ab`) and the constant-prompt re-run
were still in flight at time of writing. v3 is a validated *rewrite*, not a result.

Artifacts: `outputs/analysis/{legibility_eligible,blind_probe_rest,edit_report_v3,edit_evidence,goal_overrides}.json`,
`outputs/analysis/edit_examples_v3/`. Review page: `prompt-edits-v3` artifact.

### 2026-08-20 (cont.) — acceptance test + constant-prompt verdict

**Paired acceptance test** (`k8s/job-blind-ab.yaml`, `outputs/analysis/blind_ab.json`), reorg vs
v3 on identical items: **6 of 11 families de-leaked with the sighted arm holding** — O-25
−0.517, G-137 −0.483, G-19 −0.367, G-22 −0.217, G-30 −0.183, G-146 −0.133 (sighted deltas
−0.034 to +0.050). 4 read NO_CHANGE (blind already at chance in this draw). G-18 flagged
TASK_DAMAGED (blind 0.567→0.271, sighted 0.617→0.450); **the frame was checked directly and the
task is well-posed** — exactly one square contains the agent — so the sighted drop is the
probe's forced-choice format losing a candidate-matching shortcut that has no analogue in
training. The `sighted_delta <= -0.15` rule conflates "ill-posed" with "text also helped
candidate identification"; treat it as a flag to inspect, not a verdict.

**⚠ The unchanged-prompt control was VACUOUS here** — the edit touches 100% of each edited
family's rows, so no within-family byte-identical control exists. Reported as +0.000 because
`n_changed == n`, which is not evidence. A live control needs unedited families in the run.

**⚠ Blind-probe per-family estimates are unstable across item draws.** G-16's unedited prompts
read **0.500** in `blind_probe_rest` and **0.217** in `blind_ab` arm A — same instrument, same
prompts, 3 of 60 items in common, non-overlapping 95% CIs. G-18 by contrast reproduced
(0.517 → 0.567). The binomial SE understates the true uncertainty because distractor difficulty
dominates. **The "G-16 confirmed leak" claim is withdrawn** and every single-draw number in the
leak table is provisional. Paired designs are unaffected — which is why `blind_ab` was built
paired rather than as a re-run.

**Constant-prompt disclosure probe: measured negative on the fix.** Pool 60 → 300 moved the mean
minimal arm **−0.015** (0.753 → 0.738), ceiling count unchanged at 12/18 matched families. The
ceiling is intrinsic to drawing distractors from other clips. Of 25 families: 13 CEILING, 5
UNRELIABLE, 7 interpretable, 3 of those incoherent (goal arm below the no-prompt floor). Net
actionable: G-163 discloses (+0.400). **Next step is a generator-built discriminator
(counterfactual outcomes of the same first frame), not more probe tuning.**

Still open: replication of the acceptance test under seed 20260821 (`k8s/job-blind-ab-rep.yaml`).

**Replication (seed 20260821, `k8s/job-blind-ab-rep.yaml`): 7 of 11 families de-leak in BOTH
draws.** Mean paired blind delta O-25 −0.533 / G-137 −0.442 / G-19 −0.367 / G-18 −0.317 /
G-22 −0.292 / G-30 −0.167 / G-146 −0.117, sighted holding throughout. Cross-draw agreement on
the per-family delta is 0.000–0.150. G-18 read DE_LEAKED on the second draw, confirming the
first draw's TASK_DAMAGED flag was a threshold artifact. G-16, O-3, G-138 and G-162 show no
de-leak — their prompts were not leaking, so those four edits are harmless housekeeping.
Absolute blind LEVELS moved up to 0.20 between draws and the instability is concentrated in
exactly those four families; G-16 now reads 0.500 / 0.217 / 0.417 across three draws.

### 2026-08-21 — v4: six more families probed, two kept, one reverted

Paired A/B on the 6 candidates (`k8s/job-blind-ab-new6-gen.yaml`, `outputs/analysis/blind_ab_new6.json`):
**G-1 −0.283** and **G-25 −0.242** de-leaked with the sighted arm holding; G-12 (+0.063) and
G-40 (+0.017) read no change; O-30 and O-36 came back UNRELIABLE at 0.72 parse coverage.

**O-30 reverted** — uninterpretable numbers, sighted −0.148 just under the damage flag, and a
borderline referential read ("Place each book" can include the already-shelved books). O-36 kept:
also uninterpretable, but every block moves so the colour selects nothing.

**Final v4: `/outputs/vbvr-v4/`, 16 families / 16,000 prompts**, 9 confirmed de-leaks,
dose 2,760 leak-clip equivalents (2.76% of corpus). Verified: 99,958 rows, identical keys, zero
overlap with reorg-touched families, zero defects, max 906 chars.

**Infra notes.** The h100 quota reads 0/0 but is scoped `PriorityClass NotIn [opportunistic]`,
so H100 IS usable with that class — it was tried, sat Pending 30 min, and fell back to A100. A
Nautilus **account-wide low-utilization throttle** denied every GPU Job AND bare Pod for ~30 min;
our probes caused it by holding a GPU through long CPU-only decode phases. Qwen3-VL-8B does not
fit a 24 GB card (vLLM: "No available memory for the cache blocks") — use L40/RTX-A6000 via
generic `nvidia.com/gpu` + product affinity. Do not estimate free capacity from
`kubectl get pods -A`: RBAC hides other tenants and it produced "16 free nodes" against the
scheduler's correct "Insufficient nvidia.com/a100" on 26.

**Free CPU-only check — no evidence the model exploits prompt leaks.** Correlating per-family
blind solvability against base->LoRA gain over the 11 families with both measures:
**r = +0.006** (95% CI [-0.60, +0.60]); leaky families gained LESS (+0.277) than clean ones
(+0.376); the single largest gain (+0.792) was **G-131, a zero-bit control family**. Weak
evidence — the CI is uninformative and measurement error in the leak axis biases r toward zero —
but it is the only direct read available, and it does not support the premise. The v4 training
run is the proper test.

### 2026-08-21 — Realism route: G-buffer export built, DiffusionRenderer probe staged

Component 3. The route changed on evidence: **VIPE (arXiv:2607.25537) never renders** — its
look comes from a Gemini ideator writing element-wise substitution prompts, a Nano Banana
editor producing 5 candidates, and a VLM filter. Its ablation is the one that adjudicates our
pipeline: scene consistency climbs 0% → 59% along a realism ladder, but the **"unnatural
textures" arm (3D structure without photorealism) gained almost nothing** — which is exactly
where our Cycles renders sit. Plan: `docs/realism-upgrade-plan.md`; survey:
`docs/vipe-quality-survey.md`.

**Phase 0 — G-buffer export (`--aov`) built and validated on CPU** (`k8s/job-aov-smoke.yaml`).
Writes `frame_%04d.<label>.png` for basecolor / normal / depth / roughness / metallic, matching
DiffusionRenderer's `VideoGBufferDataset`, which selects passes by filename substring and
accepts LDR only. Roughness and metallic are not stock passes — every material gets a
`ShaderNodeOutputAOV` driven from its Principled BSDF. Confirmed on O-39: metallic peaks at
153/255 = 0.6, exactly `agent_dark`'s value.

**Two defects the smoke test caught, both silent-failure class:**

1. **Depth wasted 90% of its 8-bit ramp.** The auto window was camera-distance ±several metres
   while these top-down scenes are near-flat, giving **19 distinct depth values across a whole
   billiards frame** (range 0–110). Now measured from the mesh bounding box: **30–235, 80% of
   the ramp.** Blender's Normalize node is NOT the fix — it rescales per frame, so the same
   surface changes grey between frames.
2. **The motion-vector pass was solid black.** Vectors are signed; an 8-bit PNG clamps every
   negative component to zero. Now written as 32-bit `.exr`. Also: **Cycles cannot produce the
   vector pass while motion blur is on** — it writes zeros silently, so the renderer now says
   so out loud.

**Phase 0 — trajectory gate** (`scripts/themes/gate_trajectory.py`): CoTracker3 seeded at the
manifest's `key_points_pixels`, endpoint error against the analytic path, reported as measured
numbers with a visibility floor rather than a bare boolean. O-39 recorded **no pixel key points
at all** — added, so both navigation families gate identically. O-17 (colour) and O-18 (angle)
report `skipped` with a reason; their answers are not trajectories.

**Infra: the transformer-engine build is the setup's fragile step.** First attempt failed
because it diverged from the repo's own Dockerfile — missing the triton header symlink and an
added `--no-build-isolation` — and the error was **hidden by my own `| tail -30`**. The rebuild
follows the Dockerfile exactly, logs in full to the PVC, and **checkpoints the conda env before
attempting TE**, so a TE failure no longer discards 40 minutes of completed conda solve and pip
install. Setup is CPU-only by design: holding a GPU through a ~1 h CPU build is what tripped the
account-wide low-utilization throttle previously.

**Gate validated on the Cycles renders — and it is PAIRED, not absolute.** Two runs over 60
v7 clips (`k8s/job-gate-trajectory.yaml`, `outputs/analysis/gate_trajectory_v7*.json`):

| Family | Absolute-mode result |
|---|---|
| O-15 | **19/20 pass**, endpoint error 0.0009–0.0032 of the frame diagonal |
| G-12 | **15/20**, misses at 0.11–0.42 |
| O-39 | **0/20 — unmeasured**: the v7 manifests predate the key-point fix |

**G-12's misses are NOT render defects.** The failing final frames were checked directly:
the agent (grey bar + gold beacon) is sitting on the goal pad in every one. It is a grey
object crossing a lattice of near-identical grey panels — the classic low-contrast,
repetitive-background tracker failure — which is why `solar_farm`/`seed_tray` read 0.39–0.42
while `container_slots` reads 0.03 and O-15's bright ball on green felt reads 0.001. **An
absolute gate would therefore fail a quarter of good G-12 clips on the instrument's
limitations alone**, so `--candidate-root` adds a **paired** mode: track the same seed patch
through reference and candidate and compare the two tracks to each other, so tracker weakness
is common-mode and cancels. Same reasoning that made `blind_ab` paired; it was not optional
there either.

Two further fixes the first run forced. **`--limit 60` returned 60 G-12 clips** — the tree
sorts by family, so O-15 and O-39 went entirely unmeasured while the report read as a full
sweep; the limit now round-robins across families. And **single-point tracking was bimodal**
(lock on at ~0.001 or lose it entirely at >0.1, nothing between), with one clip tracked to
0.0064 thrown away because its lone point read as occluded; it now seeds a 9-point patch and
takes the per-frame median over whichever points survive.

**O-39 did NOT need a re-render, and it is not trackable either way.** `build_o39` published
no `key_points`, so `scripts/themes/backfill_keypoints.py` recomputes them from the clip's own
metadata (start cell), the manifest's `computed_final_cell` and the recorded ortho camera —
verified against a G-12 manifest that already carries key points at **0.000 px drift** before
writing, then applied to 200 clips. With points in place O-39 read 20/20 FAIL at a suspiciously
uniform 0.49–0.57 — **identical to four decimal places across five visually different stagings
of the same sample**, which is not how a tracking failure behaves.

Checking the frames settled it, and corrected a wrong first reading of mine: the O-39 agent is a
smooth red vehicle and it **does** reach the goal; the green blob left on the start cell is the
static start marker, not a stranded agent. The tracker had simply latched onto that static
marker. The failing error was exactly the start-to-goal distance.

**That exposed a hole in the paired design and forced a positive control.** A tracker stuck on
the same static scenery in both clips reports zero divergence and passes everything — the
`control_delta = 0.000` vacuity all over again. `tracked_travel_frac` now compares total tracked
displacement against the displacement the agent is known to make, and anything under 0.25 is
reported **unmeasured, never pass and never fail**. Final absolute-mode read over 60 v7 clips:

| Family | Result | Median `tracked_travel_frac` |
|---|---|---|
| O-15 | 19/20 pass | 4.76 |
| G-12 | 15/20 pass | 2.80 |
| O-39 | 18 unmeasured / 2 fail | **0.00** |

So CoTracker point tracking is a usable instrument for O-15, marginal for G-12, and **useless
for O-39** — small, smooth, low-texture agents on cluttered ground. O-39 needs a different
detector (its agent colour is in the metadata) before any generated O-39 clip can be certified.

**Setup complete; the CPU-only transformer-engine build worked.** `env.tar.gz` (6.0 GB),
`repo.tar.gz` and both 27 GB checkpoints are on the PVC. Two things made it work where the
first attempt failed: following the repo's own Dockerfile exactly (the **triton header
symlink** was the missing one, and `--no-build-isolation` had to go), and putting the conda
`cuda-toolkit`'s **stub `libcuda.so` on the link path** — TE links against a driver library
that a CPU node does not have. Worth knowing for next time: TE ships the heavy CUDA kernels
as a **prebuilt 123 MB manylinux wheel**, so only the small torch binding compiles, ~6 min.

**O-17's answer colour is NOT a physical blend of its inputs — measured, and it changes what
any restyling arm may do.** Over 5 samples the recorded mix is unrelated to a multiplicative
blend, and **4 of 5 zero the red channel outright**:

| A | B | recorded mix | multiplicative |
|---|---|---|---|
| 213,78,56 | 239,120,112 | **0,144,161** | 200,37,25 |
| 201,158,58 | 57,73,105 | **0,27,94** | 45,45,24 |
| 233,216,229 | 189,157,106 | **0,30,53** | 173,133,95 |
| 141,138,204 | 117,61,236 | **106,140,0** | 65,33,189 |

Any editor or neural renderer told to make the scene realistic will render the colour the
mixture *should* be, destroying the label while appearing to improve the image. The mixed
patch must be **copied, never derived**, and instructions must also forbid "correcting"
colours that look wrong for the material (one input is a near-white pink). This is now the
stated reason O-17 is carved out of the neural-appearance route.

**Deliverable shipped: ready-to-paste edit instructions for all 50 stagings** plus 10 new
higher-apparentness domain proposals — `docs/vipe-instructions/<family>.md`, published as
the `Natural Staging Edit Instructions` artifact. Built by a 12-agent workflow: one author
per family reading the actual builders, then an adversarial pass per family whose only job
was to find wording that would destroy the item. The new domains hit the VIPE apparentness
bar directly — macro ESD matrix tray under a pick-and-place nozzle (G-12), populated PCB
shield cans (O-15), rock thin section under crossed polars (O-17), fibre-alignment laser
into a chip facet (O-18), routed hardwood ball-maze board and a drone shot of a scrap-metal
baling yard (O-39). The O-17 author also independently flagged that **four of that family's
ten existing stagings are the same object class four times** — a backlit translucent disc
with a different material name — which is the owner's "still abstract" complaint, measured.

**The adversarial pass found 101 problems and is the reason that deliverable is usable.**
Per family: G-12 11, O-15 36, O-17 23, O-18 13, O-39 18 — including three outright
DESTROYERS. The clearest: G-12's "every bay that is empty now must stay empty, with nothing
parked, painted or marked on it" is **literally true of the start and goal pads**, both of
which hold nothing, so a competent editor strips their paint and the answer (final cell) is
gone. Also caught: reward-count wording that inflated 3 rewards to 6 by including the two
pads and the agent marker; and **three stagings that hung the load-bearing hue on a face
with zero area under a dead-overhead camera** (solar_farm's vertical pennant, seed_tray's
on-edge tag, data_centre_floor's 0.03-wide bezel), which makes `reward_order`
unrecoverable — moved to an upward-facing surface in each case.

**Colour-based agent detector built and tested** — `scripts/themes/detect_agent.py`,
`tests/test_detect_agent.py`, 3 tests passing. `track_point_by_colour()` is a positional
drop-in for the gate's `track_point()`, taking a `ColourAgentModel` where the CoTracker
predictor goes. Its important property is the failure mode: when the colour is absent it
returns the seed with zero confidence, which trips **both** `MIN_VISIBLE_FRACTION` and
`DEAD_TRACK_FRACTION`, so a missing agent can never be reported as a pass. It deliberately
never returns NaN — every comparison against NaN is False, so a NaN endpoint would slide
past the tolerance check as a pass.

**A caution on verifying agent output:** my first check of this detector reported it broken
on an unmistakable positive control. The bug was in MY test — I indexed `frames[90:120, ...]`
on a `(T, H, W, 3)` array, slicing the TIME axis with pixel coordinates and drawing nothing.
Corrected, the detector tracks 132.0 px against an expected 132. The test file now carries
that trap as a comment, because a clip with nothing drawn in it is indistinguishable from a
detector that cannot see.

## 2026-08-21 — untouched-pool selection + constant-prompt goal-arm recheck

**Task:** divide the 55 families / 55,000 rows untouched by both reorg and v3/v4 (15 PR /
40 IF) and select ≥10 for a v5 revision, using existing probe evidence plus any cheap
targeted probes.

**Run: `const-disclosure-recheck`** (k8s/job-const-disclosure-recheck.yaml, one L40 on the
48GB generic lane, ~50 min wall). The 4 non-CEILING DISCLOSING families from v2, n=60,
fresh seed 20260821; hand-authored imperative goal arms for G-13 (v2's auto arm had placed
the agent at the red END point and stated no task) and G-8 (v2's was a declarative
end-state); G-32/G-163 re-drawn with v2 arms byte-identical. Results
(`/outputs/analysis/const_disclosure_recheck.json`):

- **G-163 CONFIRMED on a second independent draw: disclosure +0.424** (v2: +0.400, n=30),
  cov 0.98. goal == minimal at 0.491 — the frame alone poses this task; the shipped
  prompt's +0.42 is pure disclosure. The only replicated constant-prompt rewrite target.
- **G-13 NULL with a repaired goal arm**: min 0.407 / goal 0.373 / full 0.356 — the v2
  "+0.19 disclosure" was entirely the broken goal arm. Dropped.
- **G-8 CLEAN**: spec +0.101, disclosure −0.117. The prompt is not disclosing. Dropped.
- **G-32 UNMEASURABLE**: goal 0.233 vs minimal 0.483 (spec −0.250) — replicates v2's −0.29
  with the SAME hand-authored goal text on a fresh draw. Adding a legitimate task statement
  reproducibly scores below no-text-at-all: with a prompt the model attempts path reasoning
  and fails; without one it scene-matches. Instrument artifact, family unmeasured-not-null.

**Selection (10) for v5, referential reads done against full templates:**

| tier | family | edit | evidence |
|---|---|---|---|
| de-leak | G-39 | left/right ×3 → "its current object"/"the other object" | final frame stated in text; 2 objects + visible box ⇒ well-posed (G-1/G-18 pattern) |
| de-leak | O-37 | on-colour ×4 + transition-rule sentence deleted; goal spec KEPT | sighted 1.00 (some lights start lit); dom 0.29 ⇒ phrase rules |
| de-leak | O-34 | dot count + "(1→2→3→…→N)" both deleted | each copyable from the other; "numerical order" keeps the task |
| de-leak | G-143 | box count → "several" | sighted 1.00, blind at k=2 chance |
| de-leak | G-163 | constant prompt → its goal-only rewrite | disclosure +0.42/+0.40 on two draws |
| hkeep | G-49, G-50 | shape counts (G-138 class — honest expectation: no measurable de-leak) | sighted 0.96/0.84 |
| hkeep | G-27 | layout clause only; 'LG'/'Beijing'/'Apr' REFUSED (instruction params) | sighted ~1.00 on layout slots |
| hkeep | O-4 | collapse triple restatement to one occurrence | self-redundant class |
| cond. | O-55 | absolute angles → relative respec ("rotate 180° keeping elevation") | needs owner sign-off: values NOT frame-legible (sighted 0.27), but a relative spec preserves well-posedness by construction |

**Refused:** G-14 (visiting order IS the instruction — G-34 precedent; description copy is
self-redundant with kept copy ⇒ zero dose), G-6 (position selects the object — G-2
precedent), G-11/G-9/G-26/G-29 (NEEDED), O-30 (stays reverted), G-43/O-19/O-47/O-53/O-8/
O-52 (generator-change bucket). Skipped: legibility re-probe of UNRELIABLE slots (sighted
already too low to flip to deletable) and fresh single-draw blind sweeps (unstable; the
paired A/B post-edit is the gate).

**Next:** phrase rules for the 9 firm families → v5 metadata → paired blind A/B **with
unedited families included so the unchanged-prompt control is live** (v3/v4 lesson).

Training: both lora-v4 arms (A100 + H100 race) still Pending at ~3.5h; race monitor active.

**PROBE, first run — three findings from reading the tool's real argument surface, one of
which corrects the plan.**

1. **`--num_video_frames` accepts a fixed set: {1, 9, 17, ..., 57, 65, 73, 81, 89, ..., 121}.**
   **81 is supported.** Our clips are 80 frames, so the "57-frame granularity needs
   overlap-window blending" line in `docs/realism-upgrade-plan.md` is **WRONG and withdrawn** —
   a single 81-frame pass covers a whole clip with one frame to spare. No seam, no retiming.
2. **`--height` and `--width` are explicit arguments**, so the square 1024 resolution is set
   directly and the loader's 704x1280 centre-crop default is never reached.
3. **`inference_forward_renderer.py` imports `nvdiffrast`, which is NOT in the repo's
   `requirements.txt`** — the forward pass dies with `ModuleNotFoundError` on an environment
   built exactly to their own spec. The inverse renderer has no such dependency and ran fine.
   Split into `k8s/job-dr-forward.yaml`, which installs nvdiffrast, banks it back into
   `env.tar.gz`, and forward-renders from the G-buffers the inverse pass already wrote —
   so the expensive half is not paid for twice.

Both passes also expose **`--seed`** and `--num_gpus`. The seed matters more than it looks:
every comparison this project trusts is paired, and a neural render that cannot be made
deterministic across arms would reintroduce exactly the run-to-run variance that the
`blind_ab` and unchanged-prompt-control lessons exist to remove. Pin it explicitly in any
A/B, and record it, the same way `--gpu-type` is recorded.

Dumping `--help` to the PVC before doing any work is what surfaced all of this, and cost
seconds. The README documents none of it.

**Measured cost, and it makes the case for Phase 1b stronger than the accuracy argument
alone.** The inverse renderer runs **one full generation pass per G-buffer per clip** —
basecolor, normal, depth, roughness, metallic — at **~1 min 47 s each**, so **~9 min per
clip** and ~90 min for the 10-clip probe on one L40. GPU sat at 100% with **26,469 MiB**
resident, matching the documented ~27 GB peak almost exactly and confirming a 24 GB card
would have OOM'd.

The consequence: **Phase 1b skips the inverse pass entirely**, because Blender supplies the
G-buffers. It pays only the forward pass, one generation per clip instead of six. So exact
buffers are **~5-6x cheaper as well as geometrically exact** — at 500 bench items that is
roughly 15 GPU-hours rather than 75. The round-trip was always meant as a GO/NO-GO and a
format oracle, never the production path, and the cost curve now says the same thing.

**A missing link between their own two stages.** The inverse renderer emits
`<tag>.<label>.mp4` — one MP4 per G-buffer — but `VideoGBufferDataset` selects passes by the
`.<label>.` substring and accepts **only still-image extensions, never mp4**. Nothing in the
repo or README bridges the two. `k8s/job-dr-forward.yaml` now rebuilds the handoff as one
directory per clip of `frame_%04d.<label>.png` (ffmpeg substitutes `%04d` anywhere in the
pattern, so the label can follow the number) and aborts loudly if the conversion yields
nothing.

**A liveness trap worth remembering: a `tee`'d log on cephfs is NOT a progress signal.**
The probe's `/outputs/.../inverse.log` sat unchanged for 50 minutes and looked hung. It was
not — checking the pod directly showed the GPU at 100% and output files being written one
minute earlier, eight clips deep. The pipe buffers and cephfs flushes lazily, so the log
lagged reality by most of an hour. **Judge liveness from the artifacts the job is producing
(or `nvidia-smi` in the pod), never from a tee'd log**; the same reasoning as "compute, never
estimate", applied to progress rather than to scores.

**THE PROBE LOST 95 MINUTES OF GPU WORK TO `set -o pipefail` + `find | head`.** Worth
recording precisely, because the repo's conventions *mandate* pipefail and this is its
sharp edge. The script ran the full inverse pass, wrote all 50 G-buffer clips, printed
`=== inverse output tree ===`, and died on the very next line:

    find "$SCRATCH/inverse" -maxdepth 3 | head -40

`head` exits after 40 lines, `find` takes SIGPIPE and returns non-zero, `pipefail`
propagates that to the pipeline, and `set -e` ends the run — **one line before the `cp`
that would have saved the output**. The log confirms it exactly: 195 lines total, the tree
header at line 155, then 40 lines and nothing. `FORWARD` never appears.

Two compounding mistakes made it expensive rather than annoying:

1. **The output lived in an `emptyDir`.** When the pod died, 95 minutes of generation died
   with it. The inverse now writes **straight to the PVC** — it is ~200 MB, and cephfs
   handles that fine. Never stage irreplaceable GPU output somewhere a pod restart erases.
2. **`cp` was the recovery step and it came last.** Anything that expensive must be durable
   the moment it exists, not at the end of a script that can still fail.

Fixes applied: a `peek()` helper replaces every `producer | head`; the inverse writes to the
PVC; **nvdiffrast is installed UP FRONT** so both passes run in one job; and the clip set is
cut 10 → 6 (still spanning all five families) since the inverse costs ~9 min/clip. Also
learned: the inverse already emits `gbuffer_frames/<tag>/NNNN.NNNN.<label>.jpg`, which is
**already** the `.<label>.` naming the forward loader globs for — the MP4-to-frames
conversion I built for `job-dr-forward.yaml` was never needed.

## 2026-08-21 — v5 built: the 10 untouched-pool families; paired A/B launched with live controls

**Owner approved all 10** (including O-55 after the 1000/1000 structural verification that
every clip is exactly a 180° rotation with constant elevation, so a relative respec is
well-posed by construction).

**Build:** `/outputs/vbvr-v5/Wan2.2-TI2V-5B/metadata.csv` — 99,958 rows, keys identical,
**v5 vs v4 = exactly 10,000 rows / 10 families** (G-39, O-37, O-34, G-143, G-163, G-49,
G-50, G-27, O-4, O-55); v5 vs reorg = 26,000 rows / 26 families; zero skipped rows, zero
defects introduced, zero leftover instance values (checked by regex per family), max 906
chars. Report: `edit_report_v5.json`. Built by `apply_prompt_edits.py` from the reorg base
with all 26 families' rules in one deterministic pass.

Build mechanics worth keeping:
- `prompt_fields_reorg.json` covered only the 47 PR families — all 10 new families are IF,
  so the fields index was regenerated with `--all-classes` on the reorg base
  (`prompt_fields_reorg_all.json`, `masked_slots_reorg_all.json`; 80/100 families byte-exact
  single-template).
- `PHRASE_EDITS` now accepts **callable replacements** (re.sub semantics) — needed for
  G-49/G-50's singular/plural openers ("The scene shows a geometric shape." vs "…geometric
  shapes.").
- Variant traps caught by the pre-build survey, not the validator: O-37's colour can be
  "gold/yellow" (209 rows — `[\w/]+`, not `\w+`); G-27's table type is multi-word ("usage
  statistics") with a pre-existing "a inventory" defect whose article is preserved as-is
  (letter-based repair would emit "an usage", which is wrong).
- G-27 edit is the layout clause ONLY; the 'LG'/'Beijing'/'Apr' cell labels stay (they are
  the instruction). O-4 collapses 843→355 chars of triple restatement. O-55 386→291 and
  repairs the pre-existing missing period ("rotation Create"). G-163 is the first
  `CONST_REWRITES` entry (214→158 chars, goal-only).

**Acceptance: `blind-ab-v5`** (k8s/job-blind-ab-v5.yaml, 48GB L40/A6000 lane, n=60,
arm A = v4, arm B = v5, seed/model-load shared). **The unchanged-prompt control is LIVE
for the first time**: G-14, G-6, G-2 ride along byte-identical and must read 0.000
exactly. Until it reports, **v5 is an unvalidated rewrite, not a result**. Honest
expectations: G-39/O-37/O-34/G-143 should de-leak; G-49/G-50/O-4 are housekeeping
(self-redundant or G-138-class); G-163's win is already measured by the disclosure probe
(blind A/B is chance-vs-chance for a constant prompt — its sighted arm is the guard);
O-55's blind delta should be small (angles barely help a blind reader anyway).

### 2026-08-21 — Phase 1a result: NO-GO for the DiffusionRenderer round-trip

`k8s/job-dr-probe.yaml`, 6 clips spanning all five families, one L40, ~90 min.
Artifact: `Cycles vs Neural`. Outputs: `/outputs/theme-smoke/dr-probe/{inverse,forward}`.

**The neural re-render is not more photographic, and it destroys the task in 3 of 6 clips.**

| Clip | Outcome |
|---|---|
| **O-39 corn_maze** | **Maze erased.** Every hedge wall replaced by a uniform field of scattered dots. The maze IS the question; nothing left to score |
| **O-18 fog_tank** | **Hallucinated.** Clean dark scene + red beam + glass block → greyscale smoke and rubble; the block is gone |
| **O-17 filter_lightbox** | **Colour inverted.** Two dark maroon discs → pale cream ellipses. Colour IS the answer here |
| G-12 construction_yard | Content survived; softer, not more real |
| O-15 billiards_table | Content survived; ball blurrier, materials unchanged |
| O-39 container_yard | Content survived |

**All six were stretched from square 1024² to 1280×704** despite `--height`/`--width` existing —
circles became ellipses and the geometry no longer matches the source item. A config error on my
part, and it confounds the geometry read (though not the erasure or hallucination, which are
content failures).

**What it rules out, and what it does not.** It condemns the **round-trip**, not route R1 as a
whole. The damage originates in the **inverse** step guessing geometry and materials from pixels
and guessing badly — a hedge maze read as flat ground, a glass tank read as smoke. **Phase 1b
skips that step**: Blender hands over exact G-buffers, so estimation error is structurally
impossible. But the prior is now materially worse, because even where content survived the output
is *softer*, not more photographic. DiffusionRenderer is a **relighting** model; nothing in its
objective makes a synthetic-looking scene look real, and this probe is evidence it does not.

**Recommendation: do not spend more GPU on the round-trip.** Two ways forward, in order of
expected value: (1) re-run Phase 1b properly — exact Blender G-buffers, square resolution pinned,
on the two families whose content survived (G-12, O-15) — as a clean test of whether the forward
model adds realism when the geometry is correct by construction; (2) promote the **first-frame
editing route (R2)**, which is where VIPE's own measured gains come from and which we can already
drive by hand through the published instruction set. If (1) also reads soft, R1 closes and R2/R3
carry the component.

### 2026-08-21 — First hand-edited frame: the editing route WORKS, and one clause was too weak

Owner returned an edited O-39 corn maze (`filter_lightbox`-style hand edit through a subscription
image tool, no API). Verified against ground truth rather than by eye:

| Invariant | Result |
|---|---|
| **Maze walls** | **98.2% cell agreement (221/225)** vs the grid extracted from our render; the 4 diffs are 3 border-corner sampling artifacts + 1 explained below |
| **Green start marker** | cell (4.96, −0.02) vs render (5.04, −0.02) — **exact** |
| **Goal marker** | disc on the true goal cell (10,12); the centroid read (8.57, 11.42) only because the flag banner biases it upward — checked by crop |
| **Agent** | **MOVED ~2.5 cells**, render (5.02, 0.08) → edited (6.15, 2.58) |

**Realism: a clear win.** Real maize rows, tilled earth with tractor ruts, aerial-photo lighting.
This is the first output in the project that reads as a photograph rather than a re-skin, and it
came from the route with actual measured evidence behind it (VIPE +18pp), not from rendering.

**The one defect was a wording bug, and the fix generalises.** The marker clauses said *"in the
same cell and on the same spot it occupies now"*; the agent clause said only *"sitting entirely
inside its corridor cell"* — satisfiable by **any** corridor cell, so the editor chose one. All
**11** O-39 agent clauses (it appears as "small red vehicle", "small dark cylinder", "small agent
object", "small agent vehicle") are now anchored the same way as the markers. G-12 was already
safe: its agent clauses say "the small marker standing on the green bay/slot/cell", which anchors
it by construction.

**Two measurement traps hit while verifying, both my own:**
1. A green-channel wall segmentation gave **11.6% agreement** — the inverse of the truth. Walls
   are DARKER than paths in our render but GREENER than paths in the edit, so the feature flipped
   polarity. Luminance has consistent polarity in both and gave 98.2%. **Anchor a segmentation on
   a cell whose class you can verify by eye** (here, the known top-border wall row).
2. Cell (5,2) read as a wall in the edit and, walled, makes the maze **provably unsolvable** (BFS:
   the true 88-step solution passes through it). Cropping it showed the "wall" was the **red quad
   bike** — the agent's dark body read as vegetation by a luminance threshold. A defect that would
   have been reported as fatal was an artifact of my own detector.

**Re-edit PASSES, and the earlier percentages were my misalignment, not the edits.** Fitting
the cell grid (offset + scale) instead of assuming it:

| Frame | Wall agreement vs TRUE grid | Agent cell | Verdict |
|---|---|---|---|
| our Cycles render | **100.0%** | (5.02, 0.08) | reference |
| edit #1 | **100.0%** | (6.15, 2.58) | walls perfect; **agent moved 2.5 cells** |
| edit #2 (anchored clause) | **99.6%** — 1 cell, (14,14) | **(4.72, 0.33) → cell (5,0)** | **PASS** |

Edit #2's single mismatch is the **outer-border corner** (14,14); BFS confirms the shortest path
is **88 cells either way**, so it cannot change the answer. Start marker (4.88, −0.01) and goal
disc both land on their true cells. **The frame is item-matched and is now on the PVC** at
`/outputs/theme-smoke/edited-frames/O-39_00_corn_maze/first_frame_edited.png`.

**So the wording fix worked and edit #1's walls were never wrong.** My span estimate (WORLD/ortho)
was ~3% off, which pushed border cells outside their sample windows and manufactured the corner
"mismatches" — and, on edit #1, the (5,2) "missing wall" that BFS declared fatal. **Fit the
sampling geometry to the image before reporting a defect from it**: three separate alarms today
(inverted polarity, the agent read as a wall, the border corners) were all my instrument.

## 2026-08-21 — blind-ab-v5 draw 1: 5 de-leaks, and the live control catches instrument noise

**Headline: the unchanged-prompt control, live for the first time, read NON-ZERO on
byte-identical prompts** — G-14 −0.133, G-2 −0.067, G-6 +0.017. Mechanism: vLLM continuous
batching is not run-to-run deterministic; the two arms batch different prompt sets, numerics
diverge, and a 2048-token thinking chain amplifies one token flip into a different answer.
So even the PAIRED design carries ~±0.13 non-prompt noise at n=60, and G-14 was labeled
DE_LEAKED with zero text changed. **A single paired draw is not a verdict either — the v3/v4
two-draw protocol is mandatory, not prudent.** Replicate launched (`blind-ab-v5-rep`, seed
20260822).

Draw-1 verdicts (`blind_ab_v5.json`, arm A = v4, arm B = v5, n=60, cov 1.00 everywhere):

| family | blind Δ | sighted Δ | read |
|---|---|---|---|
| G-49 | **−0.217** | +0.033 | de-leak, beyond control noise. The "G-138-class housekeeping" expectation was WRONG — its shape count was a real leak (blind_a 0.467) |
| O-34 | **−0.217** | +0.000 | de-leak, beyond control noise |
| G-39 | −0.117 | −0.033 | de-leak, marginal (inside |0.133| control band) — rep will adjudicate |
| G-50 | −0.100 | +0.017 | de-leak, marginal — rep |
| O-37 | −0.100 | −0.156 ⚠ | de-leak marginal; sighted flag is the G-18-class artifact: **verified 24/24 first frames contain a lit light**, so the colour is frame-visible in training and the drop is the forced-choice losing a colour-matching shortcut |
| G-143 | +0.050 | +0.025 | no leak to remove |
| O-4 | −0.093 | −0.017 | no change (as predicted: kept occurrence still copyable) |
| O-55 | **0.000** | **+0.117** | angles never helped blind readers (0.20 both arms); sighted IMPROVED with the relative respec. Harmless cleanup, task intact |
| G-27 | −0.033 | +0.001 | no change — **and blind stays 0.93–0.97**: the leak lives in the table-type word and the 'LG'-style labels we correctly refused to delete (they are the instruction). G-27 is intrinsically text-solvable; its fix is generator-side |
| G-163 | −0.033 (chance→chance) | **−0.300** ⚠ | JUDGMENT CALL — see below |

**G-163 is the one open call.** For a constant-prompt family the blind arm is vacuous and
the sighted A/B is effectively full-vs-goal, i.e. it re-measures the DISCLOSURE — and it
reproduces it a third time (+0.400, +0.424, now 0.300). Under the disclosure decomposition
that drop is the removable part being removed, which is the point of the edit. But
goal==minimal in both disclosure draws means the instrument cannot PROVE the short prompt
still poses the task; only the semantic read says so (it names the digits, the mark, and the
exclusivity). Recommend KEEP; flagged TASK_DAMAGED by a rule written for slot deletions.

**Dose if the marginals replicate:** 217+217+117+100+100 = **751 leak-clip equivalents**
(strong-only: 434), on top of v4's 2,760.

### 2026-08-21 — First natural-domain clip, and it was composited rather than generated

`scripts/themes/compose_natural_clip.py`; artifact `Natural Corn Maze`. **96 frames @ 16 fps,
built on a laptop in 6 seconds, no GPU.**

**The reframe: for a static-background family, generation is the wrong tool.** O-39's scene never
moves — only the agent and which route lamps are lit. A video model would regenerate the maze 96
times to animate one small vehicle, which is exactly how the DiffusionRenderer round-trip erased
it. Appearance comes from the hand-edited frame; motion comes from the simulator's own 88-cell
route and the renderer's own timeline. **Geometry cannot drift because nothing regenerates it.**

Verified: agent at **(5,0)** on frame 0 and **(10,12)** on frame 95 — true start and goal — with
every sampled frame on the true route (frames 25/50/75 land on path cells 22/47/72).

**A THIRD editor defect, worse than the moved agent, and my first verification missed it.** Our
render's frame 0 has **0 lit lamps**; the returned edit had **80**, scattered over 62 cells
including outside the maze. In this family the amber lamps ARE the route-reveal mechanism, so
lighting them all hands over the answer. The instruction says *"replace each amber stake … in
exactly the same cells"* but **never says what to do when there are none** — so the editor
invented them. The composer masks all 80 and re-lights them on the true schedule, which repairs
the leak from a flawed frame.

**Checking only what you thought of is not verification.** I checked walls, agent, start and goal,
and declared PASS. The leak was in a channel I had not enumerated. Any future frame gate must
check *every* mutable element the family defines, not the ones that came to mind.

**Threshold lesson:** amber blobs ≥25 px (at 1024) isolate exactly the 80 lamps; my initial ≥6
caught **5,134** blobs because maize tassels are the same colour. Over-detection happened to be
harmless — healing a tassel with its neighbours' median puts corn back — but it also meant the
"lamp sprite" was a tassel clump, which scattered amber over the field until the threshold was
fixed. **Separate a signal from its look-alikes by measuring the size distribution**, not by
picking a threshold that seems reasonable.

**OWNER DECISION 2026-08-21: G-163 KEPT; all 10 v5 edits accepted as built.** v5
(`/outputs/vbvr-v5/Wan2.2-TI2V-5B/metadata.csv`) is the current training dataset. The
replicate draw (`blind-ab-v5-rep`) continues for the record — it firms up the marginal
deltas for reporting but no longer gates shipping.

**Agent compositing took four passes; recording what actually mattered.** The first version
pasted an unrotated 23x23 sprite behind a radial alpha and it read, correctly, as "very
different and odd". In order of measured impact:

1. **Rotate to face travel.** A vehicle sliding sideways is instantly wrong, and neither the
   composite nor `build_o39` itself rotates the agent — worth fixing in the renderer too.
2. **Mask against LOCAL ground, not a radial falloff.** At 28 px the vehicle is all
   silhouette; feathering it destroys the subject. Alpha now comes from colour distance to
   the median of the sprite box's own border ring.
3. **Size the sprite box by CELL, not by red pixels.** The red mask finds only the body —
   wheels, dark trim and the vehicle's own shadow fall outside it, and leaving them behind
   stranded a ghost agent on the plate.
4. **Heal by copying neighbouring ground, not a flat median.** A median fill printed an
   obvious brown rectangle on tilled earth; a donor patch with a feathered seam keeps the
   ruts and disappears.
5. **Motion blur made it worse and was removed.** The agent crosses a whole cell per frame,
   so spreading it over 5 sub-positions at 1/5 opacity erased it into a smear. GT gets away
   with blur because it renders a solid object; alpha-compositing at reduced opacity does not
   reproduce that.

### 2026-08-21 — Render realism stack: 2 of 4 components earn their place

Built Tier 0 + Tier 1 from `docs/render-realism-plan.md` and isolated each component on one
clip (O-39 corn maze, 3 probe frames, CPU, ~80 s per arm; `k8s/job-realism-ab.yaml`).
Artifact: `Realism Stack Results`.

| Arm | Frame mean | Read |
|---|---|---|
| base (ortho, shipping) | 71.0 | baseline |
| + perspective nadir | 70.5 | **parallax appears** — stands show their sides |
| + sun (0.526°) | 63.3 | **directional cast shadows — biggest single jump** |
| + camera response | 59.5 | subtle, positive |
| + surface wear | 88.7 | **regression — washes the ground pale** |
| perspective+sun+lens | 53.2 | **recommended** |
| all four | 68.4 | wear still lightens the ground |

**New default: `--camera perspective --camera-tilt 0 --sun --camera-response`.** Still looks
straight down, so the matched-pair constraint holds, and key points stay exact because
`project_world_to_pixel` resolves through the live camera rather than assuming ortho.

**Surface wear is a design fault, not a tuning miss, and the reason generalises.** It keys on
mesh **pointiness**, which finds sharp convex edges — but our geometry is cones and spheres,
**convex everywhere**, so it painted whole objects. First attempt: frame mean **71 → 171**,
1st percentile **9 → 86**. Narrowing the ramp (0.52–0.62 → 0.60–0.72) and cutting strength
(0.55 → 0.18) recovered most of it; it still lifts the ground +17.7. Left OFF by default.
Its premise applies to hard-surface variants (containers, shelving, PCB) and is untested there.

**Two further defects found by rendering, both invisible in code review:**
1. **Adding a sun to an already-lit scene double-exposes it.** `add_sun` now demotes the
   existing area lights to 35% and the world background to 55% — outdoors the sun IS the key
   and the sky is ambience.
2. **Per-instance jitter on a UNIQUE object shifts the whole frame.** "Per instance" on a
   single large ground plane means one draw from the jitter range applied to the entire
   surface. Now gated on a material dressing ≥8 objects.

**Also fixed: `setup_aov_compositor` cleared the node tree without adding a Composite node**,
so `write_still` would have rendered nothing on any `--aov` run. No shipped data is affected
(v7/v8 rendered without `--aov`), but every AOV render would have been black.

**The gap to the photoreal reference is now geometry, not lighting.** Ours is cones; the
reference is maize plants. That is Tier 2, and this result is the argument for funding it —
the cheap levers are spent.

---

## 2026-08-21 — Tier 2: real plant geometry on O-39 corn_maze (`--real-geometry`)

**Result: the maze survives at 100.0% cell agreement and the frame stops reading as cones.**

Tier 0/1 (perspective + sun + camera response) had exhausted the cheap levers; the residual
gap to the hand-edited reference was diagnosed as *geometry*, not lighting. Tier 2 tests that
diagnosis directly: `maize_plant_template()` replaces `cone_template` with a tapered stem plus
8 curved quad-strip blades placed on the golden angle (2.399 rad), joined into a single mesh so
it still instances. Gated behind `--real-geometry` / module-level `REAL_GEOMETRY`; renders in
1m58s on CPU, i.e. free.

**The first render destroyed the task, and it is the same failure our own edit instructions
forbid.** Unclamped, blades reached 0.41–0.63 world units against a 0.667-unit cell, so they
arched across the corridors: **11.1% cell agreement, 87 of 111 corridors read as wall.** A
prettier plant that closes the maze is a worse artifact than a cone. Fixed by clamping
`max_reach=cell*0.25` at the call site in `build_o39`.

**Then the measurement lied, and the lie was worth 35 points.** Re-measured with a luminance
threshold the clamped render read **65.3%** — but the corridors were visibly open, merely in
shadow, and luminance cannot separate shadowed bare earth from dark canopy. Switching to
**green-minus-red**, with polarity anchored on the known top-border wall row rather than
assumed, resolved it:

| arm | feature | cell agreement | corridors read as wall |
|---|---|---|---|
| tier2 (`--real-geometry`) | green-minus-red | **100.0%** | 0 / 111 |
| best (Tier 0/1) | green-minus-red | 100.0% | 0 / 111 |
| base (v7 shipped) | green-minus-red | 98.2% | 0 / 111 |

**Two lessons, both already paid for once in this project.** (1) Every realism upgrade needs a
task-preservation gate run *before* it is judged on appearance — the leaf clamp is the geometry
analogue of the "sitting entirely inside its corridor cell" clause we had to tighten for human
editors. (2) **Segment on the feature that separates the classes, not the one that is
convenient**, and anchor its polarity on a known-label region: green-minus-red is the third
instrument this month whose default reading was an artifact (cf. the wear SCREEN blow-out and
the 11.6% green-channel inversion).

Artifacts: `scratchpad/realism/tier2.png`, `tier2_cmp.png` (base | best | tier2 | reference).
Code: `scripts/themes/render_real_variants_blender.py` (`maize_plant_template`, `--real-geometry`).

**Not yet done:** Tier 2 is one family, one variant. Extending it needs slot→asset indirection
so each variant names its own plant/prop generator; and `--wear` is still off by default,
untested on the hard-surface variants (containers, shelving, PCB) where its convex-surface
premise actually holds.

## 2026-08-21 — blind-ab-v5 replicate (seed 20260822): 4 de-leaks confirmed, and the control floor is higher than the DE_LEAKED bar

Two-draw means (draw1/draw2 → mean), sighted arm holding in every confirmed case:

- **CONFIRMED: G-49 −0.217/−0.200 → −0.208 · G-39 −0.117/−0.283 → −0.200 · G-50
  −0.100/−0.250 → −0.175 · O-34 −0.217/−0.133 → −0.175.**
- **O-37 −0.100/−0.133 → −0.117: suggestive but NOT separable from the control floor**
  (see below). Its draw-1 TASK_DAMAGED flag did not replicate (−0.156 → −0.102) — the
  G-18 pattern, with the mechanism already verified (24/24 first frames show the colour).
  Edit stays (harmless, principled); its dose is not counted as confirmed.
- Nulls replicated as null: G-143, O-4 (d1 −0.093 flipped to +0.042 — noise, as predicted
  for a self-redundant deletion), O-55 (blind ~0, sighted positive both draws), G-27.
- G-163: blind chance→chance both draws; sighted −0.300/−0.517 — the disclosure removal,
  fourth and fifth observations of the same signal. Kept per owner decision.

**THE CONTROL FINDING, sharpened: a two-draw MEAN on byte-identical prompts reached
−0.120 (G-2: −0.067/−0.173; draw 2 alone labeled this untouched control DE_LEAKED).**
G-14's draw-1 false positive (−0.133) vanished (+0.017) as diagnosed; G-6 read ~0 in both.
Consequences: (1) single-draw |noise| up to 0.17 at n=60; (2) the DE_LEAKED threshold
(−0.10) sits BELOW the observed two-draw control floor — a mean must clear ~**−0.15** to
be called confirmed. (3) Retro-application to v3/v4's nine "confirmed" families: eight
clear the new bar comfortably (O-25 −0.533 … G-30 −0.167); **G-146 (−0.117) drops to
suggestive** — those runs had a vacuous control, so this floor was invisible then.

**Dose: v5 adds 758 confirmed leak-clip equivalents** (G-49 208 + G-39 200 + G-50 175 +
O-34 175; +117 more if O-37 is counted). Project total ≈ 2,760 − 117 (G-146 demoted)
+ 758 ≈ **3,400 ≈ 3.4% of corpus**.

Artifacts: `blind_ab_v5.json` / `blind_ab_v5_rep.json`, `k8s/job-blind-ab-v5{,-rep}.yaml`.

### Tier 2 full clip rendered and verified in pixels (2026-08-21)

The realism sweep only ever rendered `--probe` frames, so no Tier 2 *video* existed. Rendered
the full 96-frame O-39/00 corn_maze clip: `k8s/job-tier2-video.yaml`, one GPU, **8m22s** wall
(OPTIX; a 32-core CPU job launched as insurance was measured at 12 s/frame ≈ 20 min and was
deleted once the GPU job landed first). Output
`/outputs/theme-smoke/tier2-video/O-39/00/variants/corn_maze/ground_truth.mp4`, 1024², 16fps,
96 frames — matching the source exactly.

Verified against the analytic ground truth, not by eye:

| check | result |
|---|---|
| maze cell agreement, frame 0 | **100.0%** (225/225), 0/111 corridors occluded |
| maze cell agreement, frame 95 | 99.6% (the agent itself occupies one corridor cell) |
| agent start cell | **(5,0)** = expected start |
| agent resting cell, frame 95 | **(10,12)** = expected goal (366 changed px vs 110 in the neighbour) |
| cells the agent enters that are WALLS | **0** |
| tracked motion frames | **88** = `path_length` 88 exactly |
| goal marker placement | within **0.15 cells** of the analytic goal centre |

**Two polarity traps in one measurement, both caught only because a known label was
available.** (1) The projection must be taken at the play plane **z=0.18**, not z=0 — using
z=0 puts every cell ~4 px off; confirmed by reproducing the manifest's own
`key_points_pixels` to <0.05 px. (2) **`grid == 1` is CORRIDOR, not wall.** Assuming the
obvious polarity gave a perfect inversion — 0.0% agreement, all 114 walls read as corridor —
and the manifest's own `wall_cells: 114` is what resolved it. This is the third instrument
this month whose default reading was an artifact; the pattern is now unmistakable: **anchor
polarity on a region whose label you already know, every time.**

**Still not run on this clip:** `scripts/themes/gate_trajectory.py` (CoTracker3). The
frame-difference tracker above is cheaper and was sufficient to show zero wall entries, but it
skipped 5 intermediate cells, so it is a coarser instrument than the gate and does not replace
it for the paired runs.

---

## 2026-08-22 — `blind-ab-v5-rep` (seed 20260822): the replicate, and a wider control band

Draw 2 of the paired v5 acceptance A/B, 87 min, `outputs/analysis/blind_ab_v5_rep.json`.

**The live control is the headline, and it is worse news than draw 1.** Three unedited
families ride along byte-identical. Across the two draws they read:

| family (0 prompts changed) | draw 1 | draw 2 |
|---|---|---|
| G-14 | −0.133 | +0.017 |
| G-2  | −0.067 | **−0.173** |
| G-6  | +0.017 | −0.017 |

So the non-prompt noise floor on a *paired* single draw is **≈ ±0.17**, not the ±0.13 draw 1
implied. G-2 moved −0.173 with zero text changed and was labelled DE_LEAKED for it. **Any
per-family delta smaller than ~0.17 in a single draw is not a de-leak**, and the two-draw
protocol is doing exactly the job it was added for.

**Cross-draw reads (draw 1 → draw 2):**

- **Clear of the control band in both draws: G-39 (−0.117 → −0.283) and G-50 (−0.100 → −0.250).**
  Both were "marginal, awaiting the replicate" after draw 1; both got stronger, not weaker.
- **G-49 (−0.217 → −0.200)** and **O-37 (−0.100 → −0.133)** replicate in sign and rough size,
  but O-37 sits inside the control band and G-49 only just clears it.
- **O-34 weakened (−0.217 → −0.133)** and is now inside the band. Its draw-1 status as one of
  the two clean de-leaks does not survive.
- Null as expected: G-143 (0.000), O-4 (+0.042), O-55 (+0.067), G-27 (−0.050, blind stays
  0.93–0.98 — its leak is in the table-type word and the 'LG'-style labels that ARE the
  instruction, generator-side fix only).

**⚠ G-163 needs re-examination by the owner.** Blind chance→chance as designed, but the
sighted arm fell **0.950 → 0.433, i.e. −0.517**, against −0.300 in draw 1. The 2026-08-21
KEEP decision was taken on the −0.300 figure and on the semantic read that `goal == minimal`
makes the flag uninterpretable. Two draws now agree the sighted damage is large and the
second is materially worse. This is the one v5 family where the shipped rewrite may actually
have removed the task rather than the disclosure.

---

## 2026-08-21 — natural-v9: all 50 natural stagings rendered (5 families x 10 variants)

`k8s/natural-v9/cpu/` (50 jobs), output `/outputs/theme-smoke/natural-v9/`. All 50 clips
rendered, no failures, ~45 min wall. Artifact: `Fifty Natural Stagings`.

**Stack applied to all 50:** perspective camera at nadir, physically sized sun (0.526 deg)
over the HDRI, and the lens/sensor response. This is the generic half of the Tier 0/1 stack.
**Tier 2 real geometry is NOT in this set** except `O-39/corn_maze` — `--real-geometry` is a
no-op for the other 49, which still build from primitives. Do not describe these as 50 Tier 2
clips.

**A REAL BUG CAUGHT BEFORE THE RUN: `--camera-response` was ungated for O-17, whose answer IS
a colour.** The chain's dispersion splits R/G/B spatially, its bloom lightens and its vignette
darkens by position — each moves the scored quantity. Identical in class to the AgX view
transform that invalidated O-17 once already; the view transform was gated, the lens chain was
not. Now gated on `COLOUR_ANSWER_FAMILIES` exactly like `--wear`, and the manifest records the
**effective** value (`lens_chain`) rather than the flag that was passed. Recording the flag
instead of the effect is how a gate becomes invisible later.

**Render economics, measured:** 11 s/frame on 32 CPU cores vs ~3 s/frame on a GPU — but the
GPU lane queued 4 of 5 family jobs for over 10 minutes, so **one CPU job per variant beat
waiting for GPU slots on wall-clock**. Per-clip render times: G-12 6m21s, O-39 6m17s (96
frames), O-17 9m22s, O-15 12m36s (80 frames), O-18 ~30m (70 frames) — O-18 is 2x the rest
because `transmission_bounces = 12` is mandatory there.

**Two operational traps.** (1) `--shard-index N` without `--num-shards` is rejected by the
validator, and sharding happens AFTER the `--variants` filter, so a one-variant job must use
`--shard-index 0`; all 41 first-attempt jobs died in 0.4 s. (2) Three Fullerton CPU nodes back
off pulling the pytorch image — two O-18 jobs sat in `ImagePullBackOff` for 7 minutes until
those hosts were excluded by name.

**⚠ Task preservation is measured for exactly 1 of 50 clips** (the corn maze). For the other 49
the answer is preserved *by construction* in the renderer, which is an argument, not a
measurement. Until each family has a gate like the maze's — project the latent state, sample the
render, compare to the analytic answer — this is a set of renders, not a benchmark.

## 2026-08-21 — O-39 natural clip: Blender agent layer (shadow + tyre ruts)

**Result: shipped.** The composited corn-maze clip now carries a ray-traced cast shadow and
tyre ruts that accumulate along the route. Artifact: `agent-layer` (Corn Maze Agent Layer).

- Code: `scripts/themes/render_agent_layer.py` (new), `scripts/themes/compose_natural_clip.py`
  (`--agent-layer`), `k8s/job-agent-layer.yaml`; `build_o39_vehicle` extracted from `build_o39`
  so there is one definition of the agent.
- Runs: `agent-layer-smoke` (3 frames), `agent-layer-v2`, `agent-layer-v3` (96 frames, 96 spp,
  OptiX on a 2080 Ti, ~7 min). Layers on the PVC at `/outputs/theme-smoke/agent-layer-v{2,3}/`.

**THE HEADLINE FINDING: do not render our agent. It is a primitive.** The v2 smoke rendered
*correctly* — placement exact (strong alpha centroid (84.4, 389.3) vs projected start cell
(85.3, 390.1)), headings right (π/2 north for `(5,0)→(4,0)`) — and looked far worse than the
sprite: a pale pink rounded rectangle with four blue-grey blobs. That is what `build_o39`
builds. The body is emissive (`emission_strength=0.8`) so its shading flattens, and the wheels
are `metallic=0.6` so under an overcast HDRI they mirror the sky. **Correct lighting does not
make a primitive photoreal.** Fix: `--hide-vehicle` sets `visible_camera=False` on the body,
keeping shadow rays; the plate supplies appearance. The ortho straight-down camera makes
in-plane sprite rotation *exact*, not approximate. Sprite headings are read from the layer's
sidecar so shadow and body cannot disagree.

**Measured:** worst placement error 1.09 px against a 61 px cell; rut band 30 px vs 28.6
predicted (two segments, verified — a merged-looking band was tile downscaling); rut tone
v2 (103.9, 90.8, 77.8) vs earth (96, 79, 58) = LIGHTER/wrong → v3 (70.4, 60.7, 49.4) = darker,
against a predicted (69, 58, 43); 87/87 rut pairs revealed, accumulation monotonic.

**Five defects, all found by looking at crops, not by the instruments:**

1. **Double unpremultiply.** Blender's 8-bit PNG writer already unassociates alpha
   (`oiio:UnassociatedAlpha=1`), so a `PREMUL_TO_STRAIGHT` node divides by coverage twice.
   Removed. **A double unpremultiply is exactly as wrong as none.**
2. **46% of the parked tractor survived the heal** — the box was centred on the largest RED
   blob, which finds only painted body, not dark wheels/cab. In layer mode the remainder is a
   second stationary vehicle in all 96 frames.
3. **The first fix was worse.** A whole-cell box swallowed the green start marker (which the
   layer never re-renders, so it is gone for good) and the colour-only donor search reached
   across the 1-cell corridor and **pasted a corn plant into it** — an obstacle in open
   ground is an answer change, not a cosmetic one. Now: tight silhouette box, donor from a
   cell the grid proves is open, marker saved and restored byte-for-byte.
4. **A green crescent rode along with the tractor** — the tight box clips the marker plate the
   vehicle is parked on. Marker region is cut out of the sprite alpha.
5. **Ruts lightened the soil.** A "dark soil" albedo of (46,34,24) is not dark once LIT. The
   layer's lighting matches our render; the plate is the editor's *darker* reinterpretation, so
   **no albedo tuned against the former lands on the latter.** Near-black (10,8,6) at alpha 0.32
   can only darken, whatever the sky does.

**Instrument errors of my own, both caught by looking:** a "vehicle-ish" detector reported 86%
of the tractor uncovered while actually keying on shadowed corn (13,799 px is not a vehicle);
and a rut-vs-earth tone probe sampled its reference inside the corn wall's shadow and reported
LIGHTER for the corrected layer. The clean test was paired: same pixels, ruts absent vs present.

**Also fixed in the compositor:** `--offset` was applied to the lamps but not the layer
(silently desynchronising vehicle from trail); the sidecar check compared only shape, and every
O-39 sample is 96 frames at 1024²/16fps/11.2 so a layer from a *different sample* was accepted —
now checks family/variant/sample_index/grid_sha256/path_length; the BFS route and the recorded
route are compared cell-by-cell, not only by length; the job verifies zero-based `agent_%04d.png`
names rather than counting 96 files; sprite alpha now comes from the detection silhouette
(colour-distance-to-border kept a rectangle of soil that slid down the corridor).

**Measured and deliberately NOT changed:** the layer's faint alpha tail (1–8, 1.77% of frame)
shifts a plate pixel by 1.87/765 mean, 7.31 max — under 1% per channel. The 9–32 band is the
real penumbra. Flooring the alpha would clip a soft shadow to remove something invisible.

**Next:** G-12 is also a static grid with a moving agent and should need no new work. O-15,
O-17 and O-18 are genuinely dynamic — no static plate to composite onto — and need the VACE
route (`docs/vipe-quality-survey.md` R3), gated by CoTracker3.

---

## 2026-08-23 — O-15 `factory_floor`: proving the "crop of a place, not a bounded object" staging

Owner's diagnosis, and it is the right one: **the background is still abstract.** Every v9
variant is a bounded rectangle with a rim, centred and axis-aligned, filling the frame. That
is a plan view of an object, not a photograph of a place. Owner constraints: prove it on ONE
variant, and **do not change framing or resolution.**

Built `O-15/factory_floor` to three rules — (1) one continuous slab running off all four frame
edges, no table and no border; (2) the slab's own detail (expansion joints, painted runs)
rotated **7° off the frame axes** so the nadir view stops reading as a plan; (3) the reflecting
boundary made of floor guide rails that **cross at the corners and continue out of frame**
rather than mitring into a picture frame. Rails sit exactly on ±boundary, so the trajectory is
untouched. Object re-dressed as a stacking tote, launch implement as a pneumatic kicker.

**AN ANSWER-BREAKING BUG, CAUGHT ONLY BECAUSE IT WAS MEASURED.** `tote_lip` was built one box
*larger* than the tote body (`radius x 2.58` vs `2.45`), so from a nadir camera the dark rim
completely covered the coloured top face. Answer-colour pixel count:

| staging | answer px | note |
|---|---|---|
| billiards_table (reference) | 2226 | compact 54x54 blob |
| factory_floor **v2** | **362** | **84% of the answer colour gone** |
| factory_floor v3 (lip rebuilt as 4 perimeter bars) | 3264 | above reference; tote top > ball silhouette |

This generalises and needs to become a permanent gate: **any domain-realistic re-dress of the
moving object risks occluding the colour the evaluator thresholds on.** Count answer-colour
pixels per variant and fail below a fraction of the abstract staging. Nothing upstream of the
render would have caught this — it looked fine.

**THE STRUCTURAL LIMIT, now quantified.** `boundary = |px_to_world((60,60))[0]| = 4.414` and
`FAMILY_HALF_WIDTH["O-15"] = 5.45`, so the reflecting boundary sits at **81% of the way from
frame centre to frame edge**. Any *hard* marking of it therefore draws a rectangle across 81%
of the frame, which the eye reads as a border no matter what material it is made of. Two
iterations of flattening the rails (round pipe -> wide flush channel) reduced but did not
remove this. **Under fixed framing, a hard boundary cannot stop looking like a frame.**

**What that implies, and it is the owner's own golf example:** the escape is a **soft
boundary** — a material transition with an irregular edge (fairway -> rough, slab -> gravel,
mown -> unmown) instead of a rail. That reads as terrain rather than a border. Open question
it raises: whether a specular rebound off a soft edge is legible enough for O-15, or whether
soft boundaries only suit the families where the wall is not itself the physics (G-12, O-39).

Also fixed this pass: joints rendered *lighter* than the slab because a proud bar catches sky
specular — dropped to value 26 at roughness 0.98 and thinned; place-cues were bunched on one
edge and now cross all four.

---

## 2026-08-23 — O-39 natural-realism arms: Arm C selected; VACE is no-go

**Owner selection: Arm C.** One matched O-39 item was held to the exact 15x15 maze and
88-cell route while appearance and motion construction were varied. Arm C combines an
appearance-only photographic plate edit with the deterministic Blender shadow/rut layer.
It is the strongest visual result and is now the baseline for the next family pilots.

- Arm A: edited plate plus flat sprite. Endpoint displacement 776.7 px versus 792.4 px
  expected; visually weakest motion layer.
- Arm B: validated plate plus physical shadow/rut layer. Endpoint displacement 793.0 px
  versus 792.4 px expected (0.08% error).
- Arm C: less-procedural image edit plus the same deterministic physical layer. The plate
  gate scored 222/223 non-object cells (99.55%); the sole disagreement is an allowed outer
  border sample. The start and goal cells are deliberately ignored because their objects
  occlude the substrate.
- Arm D: Wan2.1-VACE-1.3B refinement of C on an A100 (30 steps, CFG 5, structure scale 1,
  seed 20260823; 125.253 s). All three sampled frames scored 223/223 topology cells, but the
  result is softer, greener, less photographic, and changes the vehicle appearance. **No-go:**
  structural preservation alone does not compensate for worse realism.

The colour tracker cannot certify C or D because the realistic vehicle is no longer the
renderer palette's saturated red (C measured fraction 0.07; D 0.07). A paired CoTracker gate
was submitted using C as the trusted reference; A100 remained pending, H100 has zero namespace
quota, and the requested final fallback is queued on A6000. This does not affect the selection:
D already fails the visual-quality objective, while C's trajectory is supplied by the checked
96-frame deterministic layer (family, variant, sample, grid hash, path length, and route are
identity-gated before composition).

---

## 2026-08-24 — two staging gates built, and the first one says only 6 of 40 stagings pass

Every judgement about the natural stagings so far has been an eyeball, which is exactly what
this project keeps getting burned by. Two gates now replace that.

### Gate 1 — `scripts/themes/gate_answer_colour.py` (CPU, ~5 min for all 50)

Most VBVR evaluators threshold on colour, so a staging is only valid if the answer-carrying
object still presents its metadata hue as one compact unoccluded blob. **The abstract render of
the same item is the reference** — the colour is correct there by construction — so everything
is a ratio against it rather than a threshold invented for the occasion. Matching is on HUE
with saturation/value floors, because the view transform moves value and saturation far more
than hue. Three frames per clip: an object can be clear at its start and covered at rest.

Four verdicts, separated because they need different fixes: `OCCLUDED` (blob shrank),
`DISTRACTOR` (blob fine, scenery shares the hue), `SATURATED` (the answer colour matched a
quarter of the frame in the staging but not the abstract), `UNMEASURABLE` (the reference itself
resolves nothing).

**Result over 40 measurable variants (O-18 carries no colour objects): 6 OK, 18 OCCLUDED,
6 DISTRACTOR, 10 SATURATED.** Concretely, and all genuine:

- **G-12's tan reward (255,180,100) saturates against the ground** on allotment_plots,
  construction_yard, seed_tray and solar_farm — soil and gravel are that hue. Its lavender
  reward (200,150,255) reads **0.00–0.01 of the abstract everywhere**: effectively not rendered.
- **O-15 foosball_pitch**: a green ball on a green pitch. **billiards_table**: the green cushion
  pads share the ball's hue, 85% of matching pixels outside the ball.
- **O-39 corn_maze / hay_bale_maze / cattle_pens / library_stacks**: the crop and straw match
  the yellow path colour, and hay_bale_maze/library_stacks also swamp the red end marker.
- **O-17 tie_dye_fabric**: the maroon cloth is the answer colour.

**TWO INSTRUMENT BUGS FOUND AND FIXED BEFORE BELIEVING ANY OF IT.** (1) The saturation sentinel
`-1` was folded through `max(0, -1)` in the per-symbol reduction, turning every saturated symbol
into a silent `OCCLUDED` — the first run reported 28 OCCLUDED, of which 10 were saturation
wearing the wrong label. (2) `blob_ratio` took `min()` across symbols with no check that the
**reference** could resolve that symbol; O-39's `path` is the solution polyline, which the
renderer deliberately never draws, so its hue swept up half the frame and condemned the variant.
The reference now decides measurability and unresolvable symbols are excluded and listed.
Both are covered by regression tests.

Open policy question the gate cannot answer: **whether O-39's `path` needs to be visible at
all.** The abstract draws it; the natural stagings do not. If it is not part of the answer it
should be dropped from the colour set rather than excluded case-by-case.

### Gate 2 — `scripts/themes/gate_scene_reality.py` (one L40/A6000)

Asks a VLM (a) to name what the image shows in six words and (b) to classify it three ways:
photograph of a real place / CGI of a real place / abstract diagram. Headline is
`place_rate` = P(either of the first two). **The abstract twin of every item is measured as a
live control and must land on "abstract diagram"** — if it does not, the question is not
discriminating and no staged number in the run is interpretable. A paired 2AFC against the
abstract twin was considered and rejected: any render beats a white-on-grey diagram, so it
would be a ceiling test.

Design constraints, all previously learned the hard way: `max_tokens` 2048 with the whole reply
parsed and the LAST match taken (a truncated thinking block never closes `</think>`); option
order shuffled per item (the model favours first and last); accuracy over PARSED replies with
coverage reported beside it.

25 unit tests across both gates. Gate 2 is queued for a GPU; first ask was 48Gi/80Gi which
would not schedule, now 32Gi/40Gi across L40/L40S/A6000/A40/A10.

---

## 2026-08-24 — Arm C generalized to four families (12 photographic composites)

The earlier assumption that O-15, O-17, and O-18 necessarily required VACE was wrong. The
selected O-39 Arm C construction now works across **G-12, O-15, O-17, and O-18** by separating
each sample into a motion-free photographic plate and an exact task-bearing RGBA layer. The
image editor is never asked to invent a trajectory or answer; the original family renderer
supplies all moving objects and O-18's static optical givens frame-for-frame.

Three real-world stagings were completed per family: allotment/market/solar grid; billiards/
air hockey/robot vacuum; watercolour/stained-glass/Petri surface; and aquarium/windscreen/pool
optics. All **12 clips are 1024x1024 at 16 fps** with the source family frame counts (G-12 96,
O-15 and O-17 80, O-18 70). Composition reports bind the family, sample, variant, source
metadata, plate, layer manifest, render manifest, and final MP4 by identity fields and hashes.

Implementation: `scripts/themes/render_foreground_layer.py`,
`scripts/themes/compose_plate_foreground.py`, `scripts/themes/validate_o18_plate.py`, and
`k8s/natural-foreground/job-gallery-a6000.yaml`. Despite the historical filename, the job now
accepts the broad fallback GPU pool requested by the owner and all four indexed workers ran on
**NVIDIA RTX A4000** GPUs. Total wall time was 17m33s, including image installation and four
parallel family workers.

Three construction failures were caught before accepting the batch: the container's Conda
ffmpeg lacked normal libx264 options, the Blender glare chain replaced transparent alpha with
opaque black, and a generic shadow catcher darkened most of the photographic plate. The final
pipeline uses `/usr/bin/ffmpeg -nostdin`, explicitly reattaches RenderLayers Alpha after camera
response, and omits the full-frame shadow catcher.

Validation: every final MP4 and plate matches its composition-report SHA-256; all media probes
match the expected resolution, fps, and frame count; the O-18 material-interface gate passes
all three plates at **10 px, 1 px, and 0 px displacement** under a 12 px limit; `ruff` passes;
and the repository test suite is **49 passed**. Review gallery:
`outputs/natural-realism-gallery/index.html`. These are construction-smoke candidates, not yet
benchmark-admitted: human realism/legibility review and the family gates still decide which
stagings advance.

---

## 2026-08-25 — S0: the structure/identity gate, calibrated — and it fails all four VACE-A14B clips

**Owner directive:** focus on approach 3 (v2v), refresh the literature, start the smoke.
Plan written to `docs/v2v-smoke-plan.md`. This entry covers S0, the shared judging harness,
built first because the parallel session's VACE-A14B smoke had already generated four clips
whose report says `"status": "generated_not_gated"` and whose only semantic checks were
ad-hoc (an HSV ball tracker, a final-frame hue patch, and one eyeball note).

**New code:** `scripts/themes/gate_structure.py` (gate), `scripts/themes/make_corruptions.py`
(negative-control battery), `tests/test_gate_structure.py` (13 tests; suite 49 → **62 passed**).

### What it measures, and why these two things

Arm C is built as an **edited static plate plus an analytic RGBA foreground**
(`arm_c.composition.json: construction`). Two properties follow by construction, so two
things are measurable without any new ground truth: outside the moving object's travel tube
**the background is frozen**, and the moving object **has one appearance**. Neither existing
gate sees either — `gate_trajectory` asks only *where* the agent is (an agent can follow the
exact route through a scene whose walls have moved) and `gate_answer_colour` asks only about
final-frame hue blobs. Both measurements are paired against the reference clip, so the
instrument's own weakness cancels; the tube is derived from the reference so a candidate
cannot widen its own tube to hide damage.

### Calibration first — and it found three defects, two in my own instrument

Controls: `null` (re-encode only, must read OK), `bg_drift`, `bg_erase`, `bg_recolour`,
`identity_smear`. **6 of 7 controls now land correctly.** Getting there took three fixes:

1. **A colour-only repaint is invisible to a structural gate.** `bg_recolour` (+14,−10,+8)
   moved SSIM by **0.0002** (0.99684 vs 0.99704). Two causes compounded: SSIM is *designed*
   to be insensitive to a constant offset, and that shift is nearly luminance-neutral in
   greyscale (≈ −0.8). This is the **Arm D "softer, greener" failure**, and it would have
   passed. Fixed with an explicit `colour_delta` term and a `BACKGROUND_RECOLOUR` verdict —
   deliberately generous, because a Class-R realify pass is *meant* to change appearance.
   The original `bg_repaint` control was also mis-specified as a structure test; it was
   split into `bg_erase` (a blurred block — the real DiffusionRenderer maze-erased mode,
   which SSIM catches at 0.920) and `bg_recolour`.
2. **The identity metric was measuring the scenery.** A 51 px patch centred on the agent is
   mostly the ground it drives over: reference drift read **8.68**, and a total identity
   collapse read **8.54** — *lower*. Compounding it, greying a pixel toward the mean of its
   own channels preserves that mean by construction, so a mean-RGB descriptor is blind to
   precisely the corruption it exists for. Fixed by restricting to the object silhouette and
   adding **saturation** to the descriptor.
3. **The ratio bar was borrowed from the wrong measurement.** Unlike the background, the
   identity floor is not encode noise — a composited sprite genuinely varies through
   shading, specular and antialiasing (5.98 on G-12's cart, 8.78 on O-15's ball). A severe
   smear reads **1.72×**, so the inherited 3.0 bar caught nothing. Set to **1.5** from the
   measured separation (null 0.99–1.00 vs smear 1.72). A uniform restyle does not trip it:
   the quantity is deviation *across frames* from the clip's own mean.

**The one remaining control miss is characterised, not unknown:** `identity_smear` on G-12
reads 1.06 and is NOT caught, because G-12's agent is a *steel* cart already near-grey, so
"blend toward grey" is a weak corruption there. On O-15's saturated green ball the identical
corruption reads 1.72 and IS caught. Desaturation-type smear on a near-grey object is below
this instrument's sensitivity — say so rather than quoting 7/7.

### ⚠ THE CONFOUND THAT NEARLY MANUFACTURED A RESULT: resolution

The VACE clips are **512²**; Arm C is **1024²**. The first version upscaled the candidate and
reported `BACKGROUND_MISMATCH` on all four. Then the control: round-trip the reference
through 512 and back — **no model, identical content** — SSIM **0.747** (G-12) and **0.873**
(O-15), both under the 0.95 bar, both labelled `BACKGROUND_MISMATCH`. The gate was scoring
resampling loss. Fixed by comparing at the **smaller of the two native resolutions**,
downscaling the reference instead of upscaling the candidate; a natively-512 reference then
reads **OK at SSIM 0.974 / 0.984**. Same class of error as the H100-vs-A100 arm and the
reorg GPU artifact: **an arm that differs in more than the intervention.**

### Result — all four VACE-A14B clips FAIL, at matched resolution

| clip | verdict | SSIM | res floor | colour Δ | bg drift (cand/ref) | id ratio |
|---|---|---|---|---|---|---|
| G-12 solar_farm | **BACKGROUND_DRIFT** | 0.661 | 0.974 | 21.08 | 5.294 / 0.005 = **1017×** | 1.29 |
| O-15 billiards | **BACKGROUND_MISMATCH** | 0.866 | 0.984 | 8.79 | 0.957 / 0.002 | 0.88 |
| O-17 watercolour | **BACKGROUND_MISMATCH** | 0.674 | — | 11.33 | 1.722 / 0.001 | 1.30 |
| O-18 aquarium | **BACKGROUND_MISMATCH** | 0.860 | — | 4.73 | 1.003 / 0.001 | 1.12 |

Every clip scores below its own resolution floor, and **all four score below `bg_erase`
(0.920) — a control with a third of its scene deliberately blurred into mush.** G-12 also
moves a provably-frozen background 1017× more than the reference. **Identity passes on all
four** (max 1.29 < 1.5): the eyeballed "black/white identity smear" on G-12 does not survive
as a separate finding — that clip's background is drifting so hard the whole frame is
compromised.

**Reading, and its limits.** This does not say VACE-Fun-A14B is a dead route: the run was
512², 16 steps, on a 3090 with a 19.6 GiB cap — far off the model's operating point. It says
the *shipped smoke outputs* are inadmissible, and that the gate now distinguishes "prettier"
from "same scene" without an eyeball. Class-R routes (Editto, SeedVR2) are next and should
be judged with exactly this instrument.

**Artifacts:** `outputs/analysis/gate_structure_calibration.json`,
`gate_structure_calibration_o15.json`, `gate_structure_resolution_control.json`,
`gate_structure_vace_a14b.json`; controls under `outputs/gate-calibration/`.

## 2026-08-26 — Route ALT launched: CCNF+ (physics-CAUSE-conditioned natural-first via Goal Force)

**Why a third line.** Blender, image editing and v2v restyling of the composite are the two
running lines' territory (Editto Class R, Go-with-the-Track Class M) and all judged "not much
success" by the owner. A 7-angle literature sweep (physics-grounded I2V, object insertion /
layered compositing, trajectory world models, natural-first readout, real-footage datasets,
captured-reality rendering, domain LoRAs) → 3 designed routes → 3 adversarial judges picked
the only mechanism in which **none of our motion, pixels, tracks or masks enters the
generator**: **Goal Force** (brown-palm/goal-force, MIT, CVPR'26) — a 10-layer physics-impulse
ControlNet on Wan2.2-I2V-A14B. The model gets the accepted natural plate + an impulse derived
from the abstract twin's latent state + an outcome-free caption; the final state is READ OUT
from the pixels and the clip is natural GT only if it equals the twin's answer. Spec:
`docs/natural-route-alt.md` (worktree `think-gen-natural-alt`, branch `natural-alt-route`).

**Arms per item** (same plate, same seeds): CAUSE ×8 (true impulse), WRONG-CAUSE ×4
(counterfactual impulse, same caption), NO-CAUSE ×4 (controlnet off = plain Wan2.2 I2V
best-of-N — what the cause channel must beat). Items: **O-24** wood_dominoes (primary;
Goal Force's training domain; answer = chain stops at #2), **O-32** tabletop_raceway (red
ball endpoint), **G-21** warehouse_door (OOD cause: push a roller door down; permanence),
**O-15** billiards (pre-declared KILL TEST: 6 frictionless bounces).

**Pre-registered rules** (frozen before any clip is judged): PROMOTE a family iff CAUSE ≥ 2/8
with WRONG < CAUSE and NO-CAUSE < CAUSE; K1 = 0/16 CAUSE passing G3 on O-24+O-32 closes the
class; K2 WRONG ≥ CAUSE voids the family (readout blind or cause inert — reported as SUSPECT
even at CAUSE 0/8); K3 CAUSE ≤ NO-CAUSE everywhere ⇒ the cause channel adds nothing. No GT
ever from the model under test; a Wan-family GT score is a self-consistency bound until the
non-Wan Force-Prompting/CogVideoX arm runs. O-17 excluded by construction.

**Instrument, calibrated first.** `scripts/natural_alt/gate_ccnf.py`: G1 anchor SSIM ≥ 0.85
(pad columns excluded), G2 shadow-aware chroma background (CIELAB a/b MAD ≤ 3 outside the
declared tube + key-light lobe, no blob > 1000 px), G2b camera lock ≤ 0.5 px (per-axis
weighted-median phase correlation — the magnitude-median estimator was biased +0.76 px on a
flat tabletop and would have rejected a locked clip), G2c intruder (≥ 4 REAL frames), G3
family readout (O-24 per-domino principal-axis angle + persistence + fall order + standing
crop SSIM; O-32 endpoint/path/at-rest; G-21 door monotone + exit + 3 objects unmoved; O-15
wall-contact order + endpoint), G4 answer hue. Battery on the real inputs
(`outputs/analysis/natural_alt_controls.json`, freeze SHA db3abab): **39/39 correct** — plate-
repeated, abstract GT, natural positive (affine warps of the plate's own crops), shadow-sweep
all read as they must; shifted_endpoint / time_reversed / bg_drift / bg_recolour / intruder /
missing_object all caught. **G-21's intruder control is NOT TESTABLE**: its door-sweep tube
leaves only ~4 % of the frame outside, so G2/G2b/G2c are near-vacuous on that family and the
report says so (`background_outside_fraction`). One instrument defect caught by the battery:
the O-15 ball against the top rail splits into two colour fragments 14 px apart and read as
"two balls" — fragments within 2 r of the main blob are now merged (two real balls cannot be
closer than one diameter). No threshold was changed to make a control pass.

**Verified conventions (from the goal-force source, not its README):** `coordy` from the
BOTTOM, angle CCW from +x in y-up space, force 30–400 / mass 1–4 overrides on the validation
dataset, plates STRETCHED to 832×480 unless pre-fitted (we pre-fit: centre-band crop for the
1254² plates, BORDER_REPLICATE pad for O-15's square table), 81 frames @ 15 fps. Provisional
magnitudes 200/250/300/350 (calibration job pending). The O-15 CAUSE blob leaves the frame
at ~30 % of its travel (recorded per clip as `blob_end_in_frame`).

**Launched:** `stage-goal-force` (ckpt 7.55 GB sha256 e36c14c6…, repo 2d0209d) ✓;
`ccnf-env-probe` (CPU import + dry-run probe); `ccnf-smoke-idx` (Indexed 4/4, broad bf16
lane, 120Gi host RAM, run `smoke-v1`, seeds 20260826…). Index 0 (O-24) scheduled within a
minute. Gates/report/gallery run afterwards via `k8s/natural-alt/job-ccnf-gates-cpu.yaml`
(aborts unless the control battery is 100 %). Results: to be appended below.

**Env probe (CPU, 2026-08-26 12:12Z) — PASSED, and it earned its keep.** First smoke pod (an
A10) died at import: the runner's `wandb`/`controlnet_aux` shims were bare `ModuleType`s with
`__spec__ = None`, and `transformers` calls `importlib.util.find_spec("wandb")` at import ⇒
`ValueError`. Fixed (`ModuleSpec` on each shim, regression test, commit 015789e). Re-probe:
vendored diffsynth imports on the image's **torch 2.4.0 / transformers 4.57.6, no fallback**;
`ControlSignalDataset_Balls` built control videos for 4 families × 3 arms (12/12 dry-run
reports). **Coordinate convention verified on pixels** by decoding the control videos: O-24
blob starts (102,202) on domino 1's upper half and travels right to (350,202); G-21 (414,64)
door centre → (414,396) down; O-32 (284,308) ball → (553,417) along the track tangent; O-15
starts on the ball (241,156) and leaves the frame by frame ~25 at magnitude 350 (calibration
job `ccnf-calibrate` queued to sweep angle/magnitude on O-15). Smoke relaunched 12:18Z
(`ccnf-smoke-idx`, 4 pods pending on the broad bf16 lane).

**First GPU attempt (L40 46 GB, 12:58–13:10Z) — CUDA OOM on clip 1, root-caused in the vendored
code.** `enable_vram_management()` with its defaults sets `vram_limit = total − 0.5 GB` and
fills the card with parameters (two 14B experts + two ControlNet copies), leaving 533 MiB
when 480p×81 attention asked for 864 MiB. Fix (83ba066): `--vram-reserve-gb` (default 16;
env `VRAM_RESERVE_GB`) hands DiffSynth `vram_limit = total − reserve` so the overflow
streams from the 120Gi host RAM; the budget is recorded per clip (`vram_limit_gb`); a family
aborts after 2 consecutive OOMs instead of failing all 16 seeds; `empty_cache()` between
clips. Relaunched 13:2xZ (`ccnf-smoke-idx` + `ccnf-calibrate`). Expect slower clips on
24 GB cards (≈8 GB of resident parameters) than on 44 GB (≈28 GB).

**First results, 2026-08-26 23:51Z (11 CAUSE clips across 4 families, all on A10s at ~75 min/clip).**
**O-24 seed 20260826 is the first ACCEPT: every gate passes** — domino 1 tips into 2, both fall,
the gap stops the chain, 3–8 stand (readout fallen {1,2}, standing crop-SSIM 0.96–0.99, G1
0.977, chroma MAD 1.1). A generator that was shown only the plate and an impulse produced the
twin's answer with natural contact physics. One seed is not a PROMOTE (bar: ≥ 2/8 with WRONG
and NO-CAUSE strictly lower). **O-32 0/5**: every seed duplicates the ball and ignores the
dashed tiles — the `tabletop_raceway` plate carries no physical rail, a staging defect for a
cause-driven model, not a seed effect. **O-15 0/4** (the pre-declared kill test): scene,
camera and colour hold in every seed, the ball rolls up the cue line and stops — natural
friction versus the frictionless six-bounce rule, exactly as predicted. **G-21 0/1**: door
bottom edge non-monotone, door still 42 % visible at the end (OOD cause). Review page with
every clip: the `CCNF Smoke Review` artifact.

**O-24 reaches 2/2 CAUSE accepts (seed 20260827, 01:05Z) — the CAUSE-side PROMOTE bar is cleared.**
Second seed is independently correct: domino 1 rotates about its base edge, strikes 2, both land
flat, 3–8 stand untouched across the gap (readout fallen {1,2} / standing {3..8}, zero ambiguous,
standing crop-SSIM 0.979–0.988; G1/G2/G2b/G2c/G3 all PASS, G4 not applicable — O-24 has no colour
answer). Two independent seeds landing exactly on the twin's answer, from a generator given only a
photograph and an impulse, is the result this route was built to test. **It is not yet a PROMOTE:
the rule is CAUSE ≥ 2/8 AND WRONG < CAUSE AND NO-CAUSE < CAUSE**, and neither control arm has
produced a clip — `ccnf-o24-controls` (WRONG idx 0, NO-CAUSE idx 1) has been GPU-pending for ~1 h.
Running tally: O-24 2/2 · O-32 0/6 (unchanged signature: duplicate ball, track ignored) ·
O-15 0/5 (friction, as pre-declared) · G-21 0/2 (door barely moves).

---

## 2026-08-27 01:55Z — CCNF+ PAUSED by owner; jobs deleted, all artifacts preserved

**Final state of run `smoke-v1` (CAUSE arm only — no control arm ever got a GPU):**

| family | gated | accepted | failure signature |
|---|---|---|---|
| **O-24** dominoes | 2 | **2** | — correct chain-stop at #2 on both seeds |
| O-32 rolling ball | 6 | 0 | ball duplicates + ignores the dashed tiles (G2+G2c+G3, one seed also G4) |
| O-15 billiards | 6 | 0 | rolls up the cue line and stops; ≤1 rail contact, never 6 (G3 only — scene, camera and colour hold in every seed) |
| G-21 occlusion | 2 | 0 | door creeps a few px, still 42 % in frame at the end (G3) |

**2 of 16 clips, 1 of 4 families. 20.1 GPU-hours, 75.3 min/clip mean, every clip on an A10.**
Macro pass@1 across families 0.250, family-clustered 95 % CI [0.00, 0.75]. Every family is 0/n or
n/n, so **best-of-N is UNMEASURED, not refuted** — testing test-time search needs a family with
acceptance strictly between 0 and 1 and none exists yet. `report_ccnf` reads K0 TRIGGERED (controls
missing) / K1 NOT_TRIGGERED / K2 NOT_TRIGGERED / K3 PENDING. **No PROMOTE and no kill: the
pre-registered rules need WRONG and NO-CAUSE, and neither produced a single clip in 100 min of
GPU-pending.** Nothing here is a verdict on the route.

**The honest read.** The only family that works is Goal Force's own training domain (its card:
12k Blender dominoes + balls + plants). The three failures have three different causes, and at
least one is ours: of O-32's five available plates, `physics_ramp` and `wooden_marble_run` have a
real physical channel and we ran `tabletop_raceway`, one of the three that are blue dashes painted
on flat ground. G-21 likewise had `theatre_curtain` available and we ran a rigid roller shutter.
A physics-conditioned generator can only follow a constraint that exists in the pixels. **The
re-stage test — same items, plates we already hold, no new model — is the cheapest way to learn
whether 1/4 is the route's ceiling or our staging error, and it is the first thing to run on
resume.** O-15 stays failed by design and keeps earning its place as the negative control.

**Preserved on the PVC (nothing was deleted but Job objects):** 18 clips under
`/outputs/natural-alt/runs/` (16 smoke + 2 calibration), fitted inputs for all four families,
`/outputs/think-gen-src-natural-alt` at 83ba066, and weights — goal-force 7.1 G, **Cosmos3-Nano
33 G**, **MAGI-1 4.5B 42 G**. Resume is cheap: `run_ccnf_smoke.py` skips any clip that already has
a candidate plus a `generated` report.

**Two corrections to `docs/model-family-decision.md`, both found by reading the staged checkpoint
rather than the model card's prose, and both had already been repeated to the owner:**
1. **Cosmos3-Nano is native 24 fps, not 16** (`transformer/config.json` `base_fps: 24`; every card
   example uses 24; "16 fps" appears nowhere in its 1007-line README — the survey almost certainly
   misread the aspect list "16:9, 4:3, 1:1, …").
2. **Cosmos3-Nano decodes through the VAE of the model under test** — `vae/config.json` reads
   `"_class_name": "AutoencoderKLWan", "_name_or_path": "Wan-AI/Wan2.2-TI2V-5B-Diffusers"`. The
   transformer tower is an independent NVIDIA pretrain and that is where the physics prior lives,
   but **"independent family" is a claim about the generator, not the whole stack**, and the
   dataset card must say so. The empirical discharge (per-item agreement between two arms) is
   unaffected.

**Also landed, untested against a GPU:** a `Backend` protocol (`scripts/natural_alt/backends/`)
with `goalforce` / `magi` / `cosmos` implementations, `render_prefix_frames.py`, `report_passk.py`
(unbiased pass@k + two-family agreement with Cohen's kappa), and probe manifests. The refactor was
verified not to change the shipped `gen_report.json` contract: **zero fields renamed or dropped,
two added** (`backend`, `backend_family`) — the latter fixing a defect where the two-family
independence claim could never have been discharged because the backend family never reached disk.
MAGI-1 needs a subprocess wrapper (its pipeline imports flash-attn/flashinfer/triton at module
scope with no SDPA fallback) and **has no negative-prompt channel**; its VAE's 4x temporal
compression means the analytic prefix must be 4 or 8 frames, not the 5 the decision doc assumed.

---

## 2026-08-27 — Masked natural-proxy VACE smoke: mixed, 1/2 accepted

**Question.** Can VACE improve only nuisance realism around task objects while an accepted
deterministic natural proxy continues to own trajectory, timing, identity, count, and the
static scene? This tests the proposed repair to full-frame VACE, not a new trained model.

**Intervention relative to `natural-vace-50`.** The accepted proxy is supplied as VACE's
video condition, a framewise white halo is the only editable region, the task-object core is
black/protected, and the generated halo is hard-composited over the exact proxy. Everything
outside the halo is restored byte-for-byte before encoding. The smoke uses official
`Wan2.2-VACE-Fun-A14B` / VideoX-Fun commit
`6f3fb60dad9b6a60ff6f962e62cffa11cafb084b`, one matched seed (`20260827`), 16 steps,
CFG 5, VACE context scale 1, BF16, 832×480, and A100-SXM4-80GB model CPU offload. Sixteen
steps deliberately match the prior batch; 50-step A40 sequential offload was aborted after
measuring **114.4 s/step** (~95 minutes per clip), because that would change compute budget
and make a two-clip smoke needlessly slow.

| family | frames / fps | generation | verdict | decisive measurements |
|---|---:|---:|---|---|
| O-15 billiards | 80 / 16 | 458.448 s | **REJECT** | editable p95 Δ **72** (>48); editable Δ>32 **20.39%** (>10%); core p95 Δ **43**; mask IoU min **0.1777**; extra-mask max **0.7796**; 33 component-count mismatches |
| O-24 dominoes | 99 / 15 | 649.514 s | **ACCEPT** | editable p95 Δ **21**; editable Δ>32 **3.23%**; core p95 Δ **8**; mask IoU min **0.9868**; coverage min **0.9873**; centroid p95 **2.48 px**; zero component-count mismatches |

Both clips pass the exact H.264/yuv420p resolution, frame-count, and FPS contract. The
pre-encode hard composite reports zero change outside the mask. A decode/re-encode positive
control and the exact proxy pass the gate; thresholds therefore are not merely rejecting
codec noise.

**What worked.** Dominoes remains visually and semantically aligned while gaining local
shading. The method is viable for larger, slow, separated rigid objects. A gate defect found
during the run was fixed: selecting the "largest" component makes the centroid jump between
equal-sized dominoes, so multi-object state now uses the centroid of the complete task mask
and separately checks component count.

**What failed and why.** Around the small fast billiard ball, VACE paints a broad grey patch
and extra green pixels. Restoring the original ball core does not remove the generated ghost
beside it, and H.264 chroma blocks leak the bad halo back into the protected core. Narrow
masking therefore constrains *where* an error can occur but does not guarantee that the edit
is a plausible contact shadow. This arm must not be scaled unchanged. Next test: restrict
generation to a directional contact-shadow band that excludes the object's full perimeter,
or reject generated pixels by a learned/photometric local-compositing gate before encoding.

**Artifacts:** `outputs/masked-vace-smoke/index.html`, `quality_gate.json`,
`run_report.json`; code in `scripts/themes/{prepare,run,gate,build}_masked_vace_smoke.py`;
launch manifests in `k8s/natural-vace/job-masked-vace-smoke-*.yaml`. Branch/worktree:
`natural-domain-gates` / `think-gen-natural-domain-gates`. No training was performed.

### Human-review correction (same day): 0/2 release accepts

The automated O-24 accept above was overturned in side-by-side human review.  It preserved
the indexed domino masks but still had a visible generated outline around the pieces, and
the proxy's interpolated fall looked mechanically implausible.  This is exactly the kind of
failure that mask IoU and centroid checks cannot certify: those measurements establish
*where* a blue component is, not whether its boundary, contact, collision, or angular motion
looks physical.  The release result for this arm is therefore **0/2**, with both clips kept
only as negative references.

The corrective smoke removes generative pixels from every task-object neighbourhood:
O-15 is an exact rolling 3D sphere on the stored six-bounce polyline; O-24 keeps photographic
dominoes 3-8 and gives dominoes 1-2 bottom-edge hinges, gravity-shaped angular motion, and a
contact-supported non-intersecting final pose. Contact
shadows are rendered physically rather than synthesized as an editable halo.  Code and job:
`scripts/themes/{prepare,render,gate,build}_physical_transfer_smoke*` and
`k8s/natural-foreground/job-physical-transfer-smoke.yaml`.

---

## 2026-08-28 — ENDPOINT CONDITIONING: the endpoint is solved, the interpolation is a lerp

**restage-v1 first (0 of 13), because it localised the failure.** Re-running the two failing
families on plates that carry a real physical constraint did NOT rescue cause-conditioning — but on
`O-32__physics_ramp` (a real curved rail) seed 27 read **max_path_error 98.6px against a 128.07px
tolerance: the ball followed the rail**, failing only on endpoint (98.6 > 64) and at-rest. Three
seeds lost the ball entirely; G-21's occluder never exits on either new plate (0.95–0.99 of initial
area at the end). So a plate that carries the constraint fixes the PATH and cannot fix the FINAL
STATE — a ball rolling up a curved ramp rolls back, and "at rest at the top" is not a stable state.

**endpoint-v1 pins the two frames EvalKit actually scores.** `render_answer_frame.py` composites the
answer as a single still (total reuse of `ccnf_make_natural_controls.build_frames(...)[-1]`, asserted
byte-equal by test) and it is passed as `end_image` to the vendored Wan pipeline. Arms: `endpoint`
(controlnet OFF, pure first-last-frame) and `endpoint_cause` (both).

| family | arm | endpoint px | path px | rest px | final-vs-answer PSNR | final-vs-plate PSNR |
|---|---|---|---|---|---|---|
| O-32__physics_ramp | endpoint ×3 | **0.85 / 0.90 / 0.85** | 17–21 | 29–37 | 37.0 | 27.5 |
| O-32__physics_ramp | endpoint_cause | **0.59** | 16.6 | 20.3 | 36.5 | 27.5 |
| O-15 | endpoint ×2 | **1.12 / 0.76** | — | — | 34–35 | 33 |

Tolerances: endpoint 64.04 · path 128.07 · rest 4.80. **Endpoint error collapses 98.6px → 0.59–1.12px
— ~100× better and ~60× inside tolerance, on every clip, both families, both arms, every seed.**
G1/G2/G2b/G2c/G4 PASS on all six. `final-vs-answer` beats `final-vs-plate` by 9.5 dB on O-32, and the
generated final frame reproduces the **TELEA inpaint smear** from the answer frame — an artefact with
no physical cause, i.e. direct proof the model is copying the pinned frame.

**`has_image_pos_emb=False`**: Wan2.2-I2V-A14B never runs the CLIP image-embedding branch for
`end_image`; the frame reaches the model **only** through the VAE channel (`vae_input` concat +
`msk[:,-1:]=1`). That path is competent. The code path existing was not proof — the pixels are.

**What still fails is the same thing in both families, and only G3: the model lerps between the two
pinned frames instead of doing physics.** O-32's ball glides up the rail and jitters at the top
(rest_spread 29–37px vs 4.80); adding the impulse cuts that ~40% and gives the best endpoint, so it
helps without fixing. O-15's ball drifts smoothly diagonally with 0–2 wall contacts where 6 are
required.

**⚠ THE FAMILY SELECTION WAS WRONG, and this is the finding that governs what to run next.** The
scoring argument for endpoint conditioning is that 65 of 100 EvalKit families never read a mid-clip
frame — but **per `evaluator_audit.json` neither O-15 nor O-32 is one of them; both are `all_frames`.**
`report_endpoint` correctly reports "relaxation applies to 0 of 6 clips". So the technique is
validated MECHANICALLY on families whose interpolation is scored, which is the hardest possible case
for it. The seven themeable families that are both endpoint-only and free of a raw-pixel-vs-GT check
are **G-3, G-29, O-18, O-19, O-38, O-39, O-55** — and we already hold plates or renders for O-18,
O-39 and O-55. That is the next run.

**Infra notes.** The generic bf16 lane sat saturated for 170 min with zero progress: `kubectl top`
shows **104.8 GiB RSS** on an identical pod, so the 120Gi request is correctly sized and ~57 lane
nodes were simply short on memory. Moved to the A100 lane (priority 0, no priorityClassName, no
tolerations, 3 of 8 idle A100s) — scheduled in 16 min, built in 31. Staged to an isolated
`/outputs/think-gen-src-endpoint` because `stage_natural_alt.sh` `rm -rf`s a path a live
`ccnf-restage` pod was reading. And `ccnf_postprocess.ARM_ALIASES` silently dropped the new arms,
blanking the gate/report/gallery chain with no error — fixed; **an arm the postprocessor does not
know is invisible rather than failing loudly.**

---

## 2026-08-28 — No-halo deterministic physical transfer: 2/2 automated provisional passes

**Corrective construction.** No generative model is allowed in a task-object neighbourhood.
The environment is a clean photographic plate. O-15 is a 3D phenolic ball whose centre
follows the stored six-bounce polyline exactly and whose rotation is distance/radius (rolling
without slipping). O-24 keeps the original photographic dominoes 3-8; only 1-2 are 3D. Each
uses a true bottom-edge pivot and an accelerating fall. After first contact, domino 1's angle
is solved every frame from
`gap*cos(theta2) + height*sin(theta2-theta1) - width = 0`, so the cuboids touch but never
cross. Domino 2 stops at the preserved wide gap. Shadows are Cycles contact shadows, not
diffusion halos.

Both clips were rendered at 832x480, 64 Cycles samples, CRF 12/yuv420p on the available
Apple M2 Pro Metal GPU after the non-H100 Kubernetes pool remained pending for 28 minutes.
The unused queued duplicate was deleted. O-15 took **216.737 s** for 80 frames at 16 fps;
O-24 took **202.774 s** for 99 frames at 15 fps.

| family | exact contract | halo/static gate | motion/state gate | automated result |
|---|---|---|---|---|
| O-15 | endpoint error **0 px**; **6** bounces | coloured-halo fraction **0.000**; static p99 delta **9** versus plate-only codec null **8** | analytic path and roll | **PROVISIONAL PASS** |
| O-24 | fallen **{1,2}**; standing **{3-8}** | photographic static-region p99 delta **1** | final angles **71.87° / 84.00°**; causal start order; max angular steps **0.115 / 0.294 rad**; settled last-10 step **0 / 0** | **PROVISIONAL PASS** |

"Provisional" is intentional: the final gate still requires a person to reject any visible
outline, hovering, intersection, or unnatural contact. Review page:
`outputs/physical-transfer-smoke/index.html`. No training was performed.

---

## 2026-08-29 — Three new OOD families built from bench metadata, not generators

**Why this route exists.** Only five upstream generators were ever cloned
(`outputs/theme-smoke/repos/`) and `VBVR-DataFactory` now reports `public_repos: 0`, so the
five-family scope was an accident of what happened to be mirrored, not a decision. The bench
itself carries complete latent state for **three more families — G-167, O-65, G-218**, five
samples each, 15 `metadata.json` in total, all under `Out-of-Domain_50`. Fields are complete
and identical across all five samples of each family, so analytic reconstruction needs no
generator.

**The framing correction.** Of the five families already built, **only O-39 is an OOD bench
family**. G-12 and O-17 are not bench families at all; O-15 and O-18 are In-Domain. Since the
project endpoint is the OOD mean, four-fifths of the existing natural-domain work cannot move
it. Each of the three new families is OOD and each clip is a twin of an actual bench item.

**G-167 and G-218 are a cheaper class than anything built so far: a static scene whose answer
is an annotation.** Measured on the abstract GT, **0.16%** and **0.23%** of pixels ever
change, and all of it is the marker appearing. The marker lands exactly on the metadata-derived
point — G-167's GT circle at (473,303) is the midpoint of `edges[0]` (473.16, 303.45); G-218's
at (381,350) is `vertices[2]` with `largest_angle_idx=2`. No physics to re-derive and no edited
plate, so these render straight to video rather than through the plate/foreground split.
O-65 is the harder class: 7.9% of pixels move and the answer is the final arrangement.

**Measured: which EvalKit detector survives a natural domain.**

| family | detector key | natural-domain result |
|---|---|---|
| G-167 / G-218 | HSV red `S>100,V>100`, largest contour | **survives** — exactly 1 red contour, **3.65 px** from the recorded key point at 1024 (full credit ≤ 30 px) |
| O-65 | `S>30,V>30`, any contour ≥300 px | **unusable** — the ground becomes the largest contour |

The O-65 number is the general one: the abstract GT has median saturation **3** and passes
**3.4%** of pixels through that gate; a natural snow plate — the most desaturated real surface
available — has median **30** and passes **43.3%**. No photographic surface reaches S=3, so no
staging can satisfy this detector. It is reported `DETECTOR_UNUSABLE` and the answer is read
from the manifest's `key_points_pixels` instead. Anchoring to the instrument's own floor also
matters here: the stock detector finds only **4 of the 5 animals in its own abstract GT**,
missing the near-white panda at S≈14.

**Two build traps, both caught by measurement rather than eyeball.** `pbr_or(..., tint=)`
MULTIPLIES a scanned albedo, so tinting near-black `Rubber004` rendered an orange fox as a
black blob and destroyed the very colour the evaluator reads — answer-bearing colour must come
from `mat_principled` with the metadata RGB, as O-17 already does. And a concave polygon needs
`bmesh.ops.triangle_fill`: an n-gon renders unreliably and a fan from vertex 0 spills outside
G-167's arrowhead outlines.

**A third trap, and the one worth carrying forward: verify THROUGH THE CODEC.** The answer
marker is a thin ring, and at a tube of 0.17x its radius the band is ~6px -- which h264/yuv420p
chroma subsampling severs. The red pixel count barely moves (1005 vs 977) but the external
contour area collapses from the whole disc (**4059**) to slivers (**340/270**), and EvalKit
scores contour area on the mp4. An uncompressed probe still cannot see this: it passed
hedge_triangle 5/5 while the encoded clips failed 3/5 from the identical source. The
renderer's `first_frame.png` / `final_frame.png` are `extract_frame`d from the encoded video
and are the honest source; `probe_*.png` are not. Fixed by taking the tube to 0.30x radius --
the OUTER radius, which is what the evaluator's `30 < r < 55` spec term measures, is unchanged
because `add_marker_ring` takes `marker_radius - thickness` as its major radius. The verifier
now records `frame_source` per clip and warns when any verdict rests on an uncompressed probe.

A second defect the gate caught first: `hedge_triangle` at 0.34 x 0.42 was twice the bulk of
any other variant, and under the perspective camera (~20 degrees off nadir at the frame edge)
it occluded a ring sitting 0.02 above it. Marker clearance now scales with the edging height
(`MARKER_CLEARANCE_FRACTION = 0.55`) instead of a constant, which fixes the whole variant table
rather than the one entry that happened to fail.

**Correction to the O-65 claim above.** "No photographic surface reaches S=3" is wrong:
`ceramic_tray` reads **0.018-0.031** gate coverage, BELOW the abstract GT's 0.034. It still
fails the stock detector, but by the opposite mechanism -- it over-segments each figure into
head/ears/muzzle and returns 6-9 blobs for 3-5 animals, where `snow_field` returns 13-24 by
merging the ground. Both are failures of "any saturated pixel" as a key; the conclusion stands
and the reason first given was incomplete.

**FINAL RESULT — 45/45 clips verified, every one judged on encoded frames:**

| family | verdict | detail |
|---|---|---|
| G-167 | **15/15 OK** | marker is the unique red region and lands on the answer |
| G-218 | **15/15 OK** | ditto, after the clearance and thickness fixes |
| O-65 | **15/15 OK_VIA_KEY_POINTS** | answer read from the manifest; stock detector unusable |

Across all 30 annotation clips the marker error is **max 2.62 px, mean 1.40 px** against a
30 px full-credit bar, and the marker radius lands at **35.0-37.8 px** inside EvalKit's
`30 < r < 55` window. Review page: the `VBVR-Natural: three Out-of-Domain bench families`
artifact. Code:
`scripts/themes/render_real_variants_blender.py` (builders `build_g167` / `build_g218` /
`build_o65`), new `scripts/themes/verify_annotation_families.py`, job
`k8s/natural-foreground/job-ood-families.yaml`, source staged to the isolated
`/outputs/think-gen-ood-src` so the concurrent `armc-newfam` job was not disturbed.

---

## 2026-08-30 — Physically rich families: dominoes (O-24) and a real corn maze (O-39)

**Why this was needed.** The eight families built the day before were all selected by
*evaluator transferability*, and that criterion silently selects for one visual form: a
static scene whose answer is a drawn annotation. Eight families, all shapes-on-a-ground
with a red ring, none involving motion. Correct by construction and monotonous to look at.

**O-24 domino chain gap analysis — the first family here whose answer is a physical outcome
rather than a mark, and the first seen from the side.** It is an In-Domain bench family with
no shipped metadata, so the state is recovered from the abstract frames: domino positions
from the blue upright faces, and the break point from the first pivot gap wider than the
domino height.

- **The verification metric had to change, and the first one was wrong.** Counting FALLEN
  (red) dominoes read 5/5 as a mismatch, because fallen dominoes topple onto each other and
  merge into a single contour and the generator's own "TOO FAR!" caption is red as well.
  Counting the dominoes still STANDING is exact: predicted vs observed is 6/6, 4/4, 4/4,
  7/7, 3/3 across the five samples.
- **Resting angles are solved, not tweened.** Working backwards from the last faller through
  `gap*cos(theta_next) + h*sin(theta_next - theta) - w = 0` gives each domino the angle at
  which it exactly touches the next. Manifest checks on all five: every break gap exceeds
  the domino height (1.25-1.40 vs 0.85), every faller rests past 50 deg, every stander sits
  at exactly 0 deg, and the angles descend correctly from 86 deg at the last faller to
  ~69 deg at the head of the chain.
- Variants: wooden dominoes on oak, slate tiles, books, standing bricks.

**Two rendering defects, both diagnosed from the material audit rather than by eye.**
`Wood067` measures **V=55** — a near-black wood — so tinting it left the first domino renders
unreadable; `Wood048` at V=176 fixes it. And the standard key rig is aimed for a nadir view,
so at a 76-degree camera tilt every domino FACE sat in shadow; a camera-side fill is both the
fix and how a table-top scene is actually lit.

**O-39 maze re-rendered.** The maze clips on the PVC were from `review-v3`: flat green boxes
on a stone texture at 512px, i.e. the re-skin failure, not a natural scene. Re-rendered as
corn/hedge/hay-bale at 1024 with `--real-geometry`, which builds actual maize plants; the
result carries thousands of individual plants with cast shadows over a soil path.

Code: `build_o24` and `domino_rest_angles` in `render_real_variants_blender.py`,
`recover_domino_chain` + `TWO_FRAME_RECOVERIES` in `recover_bench_state.py`, jobs
`k8s/natural-foreground/job-domino.yaml` and `job-maze.yaml`.

---

## 2026-08-31 — nb-v1: first end-to-end natural-domain eval clips (frontier-editor plate)

**Result: the pipeline closed end-to-end, and the model under test failed the item 2/2 —
the first scored natural-domain datum.** Wan2.2-I2V-A14B (nocause i2v, 50 steps, cfg 5.0,
seeds 20260830/31) from the Nano-Banana-edited O-24 plate over-cascades both times: the
right-hand group of six topples with no cause reaching it (seed 31 even invents extra
dominoes bridging the 200px gap). Expected: chain stops at #2 (gap 200px > body 170px).
gate_ccnf G3 rejected both from generated pixels via layout-box detection (wood dominoes,
no colour key — SAM readout still wanted before scale).

- Plate: `O-24__nb` — Nano Banana web edit of the abstract frame, gated 8/8 dominoes,
  max residual 27px = 0.7 widths, staging physically realisable (validate_cascade_staging).
- What worked: motion quality came free with a photographic conditioning frame (VIPE's
  realism-bias result reproducing here); the outcome gate read a wrong answer out of
  generated pixels with zero pipeline involvement in the motion.
- What failed: the model's physics — over-cascade, consistent across seeds.
- Artifacts: `/outputs/natural-alt/runs/nb-v1/`, job `k8s/natural-alt/job-ccnf-nb-o24.yaml`,
  commit 62cdfa3..HEAD; billiards candidates 0/5 accepted so far (ball placement drift
  1.8–6 radii); maze untested.

---

## 2026-09-01 — DAR smoke: first-frame anchor plus dense state control

**Result: FAILED — the proposed deterministic-animation-reconstruction route runs end to
end technically, but the 100-step smoke model ignores the state timeline.** Twelve
held-out 81-frame clips were generated at 512×512 for four families and three natural
variants each: O-15 (billiards, air hockey, bowling), O-24 (wooden dominoes, slate tiles,
brick row), O-17 (ink rollers, watercolour paper, petri dish), and O-39 (corn, hedge, and
hay-bale mazes). Every output decodes as H.264 with exactly 81 frames.

- **Conditioning:** the natural first frame plus a 33-channel timeline: the public
  VideoX-Fun 24-channel Plücker camera representation and nine deterministic-renderer
  G-buffer channels (tracking RGB, normalized world position, and surface normal).
- **Model:** `alibaba-pai/Wan2.2-Fun-5B-Control-Camera`, VideoX-Fun pinned at
  `6f3fb60dad9b6a60ff6f962e62cffa11cafb084b`. The existing 24-channel adapter slice was
  copied exactly, the new nine-channel slice was zero-initialized, and the adapter plus
  rank-256 LoRA (`q,k,v,ffn.0,ffn.2`) was trained for the smoke test.
- **Data/compute:** one matched training state per family/variant (12 clips total), with a
  separate held-out state for every review case. Training and four-way inference used RTX
  A6000 GPUs; inference used 50 denoising steps, CFG 3, and matched seed 42. No H100 was used.
- **Failure diagnosis:** the 81 frames are distinct because their texture flickers, not
  because the task state moves. In the O-15 billiards probe the target moving-object signal
  spans hundreds of pixels, while the generated ball remains within roughly 3×5 px of its
  starting position. A five-frame strip confirms that the reference ball traverses the
  table while the generated object stays fixed. The public 24-channel input describes the
  locked camera and is therefore static; every object-motion signal lives in the nine new,
  initially zero-weight channels. Twelve training clips and 100 updates were insufficient
  to make the model use them, so it copied the first-frame layout and produced noisy drift.
  Do not scale, tune seeds, or present these clips as motion-bearing results.
- **Artifacts:** local review page `outputs/dar-smoke/index.html`; PVC sources under
  `/outputs/dar-smoke/{data,render}`, checkpoint
  `/outputs/dar-smoke/checkpoints-a6000/dar-adapter-100.safetensors`, LoRA
  `/outputs/dar-smoke/checkpoints-a6000/checkpoint-100.safetensors`, and generations under
  `/outputs/dar-smoke/results`. Code lives in `scripts/dar/` and `k8s/natural-dar/` on
  branch `natural-alt-route`.

---

## 2026-09-01 — V-RGBX forward-renderer smoke: released zero-shot alternative

**Result: FAILED — the released forward renderer produces 49 valid video frames, but it
does not preserve the answer-bearing ball or its trajectory. Do not expand this route.**
This was a deliberately single-clip gate on O-15 billiards after the DAR route failed;
there was no training and no H100 use.

- **Model:** official `aleafy/V-RGBX` forward-renderer checkpoint (2,838,522,864 bytes),
  repository commit `4de559b89f3ea469fc4659fc0d4adf47d1b708d3`, built on
  `Wan2.1-T2V-1.3B`. Inference ran for 50 steps on one NVIDIA A10 at the model's native
  49 frames and 832x480 resolution.
- **Conditioning:** an existing reviewed Arm-C natural first-frame anchor plus exact
  deterministic per-frame albedo and camera-normal controls. The Blender renderer was
  constrained to the same 49-frame start/bounce/end state timeline. An initial perspective
  control render was rejected before inference because its wide-frame camera cropped
  boundary bounces; the accepted orthographic input aligned the initial ball to the anchor
  within about 7 px and kept the final hold visible.
- **Objective result:** container and timing checks pass (49 frames, 832x480, 15 fps), but
  the green-ball detector succeeds in only **1/49 frames (2.04%)**. That lone detection is
  **157.8 px off the expected path**, endpoint error is undefined, and measured motion
  extent is **0.0x** versus the required >=0.70x. Verdict: `MOTION_REJECT`.
- **Visual failure:** instead of transporting the small green ball along the supplied
  trajectory, the output turns it into a large pale vertical artifact that changes position
  and shape across the table. The natural table appearance is recognizable, but task state,
  identity, and geometry are not preserved. This is not an evaluation-ready VBVR transfer.
- **Artifacts:** `outputs/vrgbx-smoke/index.html` shows deterministic target and rejected
  candidate side by side; `gate.json` contains the full measurements. Reproducible code is
  in `scripts/vrgbx/` and `k8s/natural-vrgbx/` on branch `natural-alt-route`.

---

## 2026-09-01 — V-RGBX corrected-settings audit and four-channel smoke

**Result: MOTION_PASS but VISUAL REJECT — correcting the invocation makes V-RGBX follow
the O-15 ball trajectory, but it still does not produce an evaluation-grade natural video.**
The final clip is useful evidence that the prior near-static failure was partly our setup,
not proof that this model is a viable ground-truth generator.

- **Two configuration bugs were found and removed.** `--edit_type normal` does not mean
  "use normal conditioning": it makes frame zero normal and excludes normal from the
  random choices for the other 48 frames. It was removed. Separately, omitting
  `--material_path` and `--irradiance_path` silently loaded the repository's Banquet demo
  videos; the resulting dining-room generation was quarantined under
  `direct-invalid-defaults`. Empty paths are now explicit for the two-channel arm.
- **The temporal input was corrected.** The old 80-to-49 linspace sampling compressed the
  whole trajectory to 37.3 px/frame. This smoke uses native contiguous frames 0-48 at
  16 fps (20.35 px/frame mean) and therefore asks the model to reproduce a motion closer
  to its training distribution.
- **Official sanity check passed.** On the released Banquet sample, the same environment,
  weights, precision and command reconstruct the scene closely from the four supplied
  modalities. This rules out a broken installation or incompatible checkpoint.
- **Corrected direct albedo+normal:** 49 frames at 832x480, BF16, 50 steps, seed 42,
  reference enabled, no edit type. It improved to 73.47% ball visibility, 7.44 px median
  trajectory error and 13.16 px endpoint error, but failed the >=80% visibility gate.
- **Official RGB-to-X then X-to-RGB:** the pinned inverse renderer first predicted albedo,
  normal, material and irradiance from the deterministic natural target; the forward
  renderer then consumed exactly those four videos plus the reference image. On one A10,
  BF16, 50 steps, seed 42, it passed the motion gate: **93.88% visibility, 5.31 px median
  error, 18.01 px p90, 3.56 px endpoint error, and 0.883 motion-extent ratio**.
- **Why the final verdict is still reject:** frame inspection shows a persistent white
  cue/streak attached to the green ball, intermittent deformation, and changes to the
  table framing and texture. The trajectory detector correctly measures the green object's
  path, but it cannot certify object identity or artifact-free pixels. This clip must not
  be treated as natural VBVR ground truth.
- **Artifacts:** `outputs/vrgbx-corrected-smoke/index.html` contains the official sanity
  pair, deterministic target, direct result, four inverse modalities, mixed conditioning,
  and final RGB-to-X-to-RGB video. Reproducible manifests live in
  `k8s/natural-vrgbx/job-corrected-*.yaml`; preparation and review code live in
  `scripts/vrgbx/`. No H100 was used.

---

## 2026-09-01 — deterministic task layer over appearance-only natural plate

**Result: construction and motion PASS on 5/5; visual quality is mixed and remains REVIEW.**
This route removes video diffusion entirely. An image editor receives a task-free static
plate, while every answer-bearing object, identity, geometry and frame state is rendered
analytically from the matched VBVR item and alpha-composited over the edited plate.

- Families/variants: G-12 allotment plots, O-15 billiards table, O-17 watercolour paper,
  O-18 aquarium tank, and O-39 corn maze. Layers were rendered at 1024 square and 16 fps
  on non-H100 GPUs; final lengths are 96, 80, 80, 70 and 96 frames respectively.
- The fail-closed construction gate passes every clip: family/variant/source identity,
  task-only foreground scope, plate and encoded resolution, FPS/frame count, layer/render
  hashes, composition provenance, analytic family invariants, and visible encoded motion.
  First-to-middle / middle-to-final mean pixel deltas are G-12 0.742/0.502, O-15
  0.963/0.581, O-17 4.200/4.313, O-18 1.437/1.011 and O-39 1.363/1.202.
- Visual review: O-15 is the strongest result; G-12 and O-39 are coherent but retain
  renderer-made grid/plant geometry. O-17 preserves the merge and final colour but its
  pigment carriers look synthetic. O-18 preserves the ray timeline, yet the interface and
  apparatus are not visually convincing enough. No clip is automatically admitted.
- Artifacts: `outputs/deterministic-plate-smoke/index.html` and `gate_report.json`.
  Reproducible code is in `render_foreground_layer.py`,
  `compose_plate_foreground.py`, `gate_deterministic_plate_smoke.py`, and
  `k8s/natural-foreground/job-deterministic-plate-{smoke,compose}.yaml` on branch
  `natural-alt-route`.

---

## 2026-09-01 — render-realism arms A/B/C, and a 2AFC instrument that mostly measured itself

**Result: `--wear` is unmeasurable with this judge; Infinigen organics are a split
decision — a win on corn maze, a regression on hedge maze.** Three arms rendered from the
same latent state, same camera, same 1280x720/80 frames; arm A and arm B in ONE pod so
code and GPU are identical between them, arm C pinned to the same GPU product
(Tesla V100-SXM2-16GB) read out of the A/B pod's own Cycles banner.

- Arms: `base` (sun, camera response, asset tier v2, real geometry) · `wear` (the same
  plus `--wear`) · `infinigen` (wear plus Infinigen organics, O-39 only). Outputs under
  `/outputs/theme-smoke/realism-v2/{base,wear,infinigen}`; 10/10/2 clips.
- **The 2AFC's main comparison is dominated by position bias and carries no signal.** The
  judge (Qwen3-VL-8B-Thinking) picked image A in **53 of 60** judgements (88.3%). Eight of
  ten clips read `ab=0.0, ba=1.0` — picked A in BOTH orders — which balances to exactly
  0.500 and *looks* like "no difference" while being "no measurement". The overall 0.417
  must not be quoted. Order balancing is what exposed this; a single-order run would have
  produced a confident, meaningless number.
- **The two clips that escaped the bias both preferred `base` over `wear`**, unanimously
  in both orders: O-24 slate_tiles and wooden_dominoes (rate 0.000). That is the one family
  where `--wear` visibly changed the render — it removed the wood's varnish sheen. Small
  (n=6 per clip) but order-consistent, which is what makes it credible.
- **Absolute anchor, vs the hand-edited corn-maze photo** (accuracy at finding the real
  photograph; 1.000 = trivially detectable, 0.500 = arrived): base 0.833, wear 0.917,
  infinigen 0.667, all n=12 coverage 1.000. Only **infinigen** has zero position bias, and
  on the corn_maze clip alone it reads **0.333 in both orders** — the judge picked our
  render as the photograph two thirds of the time. Cleanest number in the run; n=6.
- **A design flaw in the anchor:** the reference is a CORN maze photo, so the hedge_maze
  comparisons (1.000 in all three arms) confound domain with realism and are not evidence
  about realism. Only corn_maze is domain-matched.
- **Arm C's first render came back near-black.** The material log added to
  `infinigen_template()` showed why: the bush arrived carrying `shader_random_bark_mat` —
  the bark, not foliage — and the maize a single `shader_monocot` slot, because the bake's
  join collapses multi-material assets to one slot. Fixed by taking geometry from Infinigen
  and materials from our own stack, which is what the realism plan wanted from Infinigen.
- **Infinigen helps where the object IS the plant and hurts where our primitive was a
  coverage trick.** Corn maze gains real maize blades. Hedge maze regresses to bare brown
  box tops: `leaf_template` is a flat plate that TILES a box, and a bush scaled to that
  plate's bounding box covers far less in plan view because much of the bbox is sparse
  outlying branches.
- **Open, and blocking any ship of arm C for O-39:** arm C's corn walls read sparser than
  base. The drawn answer is safe (reconstructed analytically), but whether the scene still
  poses a legible maze is unmeasured — no cell-agreement checker exists in the repo, and
  the 2AFC asks about photographic-ness, not solvability.
- Infra measured: the A100 lane sat **Pending 60 minutes** ("0/529 nodes available", all
  tainted or out of CPU; tolerations forbidden). Narrowing the generic lane to 48GB cards
  left ONE candidate that failed on "Insufficient memory". Every card >=24GB plus 16Gi host
  RAM schedules immediately. Also: re-staging `/outputs/think-gen-realism-src` `rm -rf`s the
  directory a RUNNING job reads its script from, and killed the A/B pod mid-run — arm C was
  given its own staging path.
- Artifacts: gallery `claude.ai/code/artifact/6e21d8b2-35c8-4aaf-b3b1-aa2538349685`;
  reports `/outputs/analysis/realism_2afc_*.json`; assets `/outputs/assets/infinigen`
  (3 maize 109-178k verts, 3 bushes 75-108k verts). Code: `realism_2afc.py`,
  `bake_infinigen_assets.py`, `build_realism_gallery.py`, `infinigen_template()`, and
  `k8s/natural-realism/*.yaml` on branch `natural-alt-route`.

---

## 2026-09-03 — LTX-2.3 Union-Control smoke with separated appearance and motion

**Result: 2/2 videos generated; abstract-style leakage is fixed, while one of two clips
still has a scene-persistence failure.** This is the LTX analogue of the successful
VACE/Wan2.2 conditioning design: the natural photograph is the frame-zero appearance
anchor, and the full VBVR timeline reaches the model only as monochrome Canny control.
Raw abstract RGB is never supplied to the generative model.

- **Model/config:** official Lightricks LTX-2.3 22B distilled checkpoint plus the official
  LTX-2.3 Union-Control IC-LoRA (`ref0.5`), 512x512, full two-stage 8+3 denoising steps,
  control strength 1.0, CPU block streaming, explicit overlapping VAE tiles, and official
  FP8-cast weight storage. One RTX 3090 was used; no H100 was used.
- **Runner bugs found:** the custom runner initially omitted the official CLI's
  `torch.inference_mode()` contract. This caused inflated VRAM and then failed at stage-1
  step zero because inference tensors were used by an autograd-tracked forward. Wrapping
  only `pipe(...)` was insufficient because video decoding is a lazy iterator; consuming
  it in `encode_video(...)` must remain in the same inference context. Both operations are
  now covered. The earlier 16/24 GB OOM diagnoses were therefore not valid model-capacity
  measurements.
- **Container checks:** O-18 is H.264/yuv420p, 512x512, 57 frames at 16 fps; O-32 is
  H.264/yuv420p, 512x512, 81 frames at 16 fps. Reported generation times were 202.66 s and
  197.46 s after the shared pipeline was initialized.
- **Visual result:** O-18 is the clear pass: natural steel/glass appearance persists from
  first through final frame and the refracted ray grows along the controlled direction.
  O-32 remains natural and moves the red ball along the blue controlled path, but invents
  a much larger white raceway after frame zero. It is therefore a useful partial success,
  not evaluation-ready ground truth.
- **Artifacts:** `outputs/natural-frontier-ltx-ic-smoke-fp8/index.html`; reproducible code
  in `scripts/natural_frontier/*ltx_ic*` and jobs in `k8s/natural-frontier/` on branch
  `natural-frontier-v2v`.
## 2026-09-03 — O-32 LTX IC-LoRA candidate rejected

Human review marks the LTX-2.3 Union-Control O-32 `tabletop_raceway` candidate **FAIL**.
The red ball approximately follows the controlled J-shaped trajectory, but a large
flower-like raceway structure appears after frame zero with no support in either the
natural reference or the Canny sequence. This separates two measurements that must not be
collapsed: trajectory adherence partially passed, while scene/identity preservation failed.

The next control source should be a complete deterministic **Arm C natural clip**, not Canny
derived from abstract RGB. Arm C currently exists for G-12, O-15, O-17, and O-18; O-32 needs
the same edited-plate plus analytic-foreground construction before this test can be run.
Background motion is not categorically forbidden in the target domain. Future gates therefore
compare task-bearing objects, counts, geometry, trajectory, timing, and endpoints against Arm C,
while allowing coherent unrelated motion that does not occlude the task or introduce answer-like
distractors.

---

## 2026-09-03 — high-quality natural anchor + natural Arm C RGB conditioning

**Result: O-32 smoke ACCEPT.** Replacing abstract/Canny conditioning with a complete
deterministic natural Arm C RGB timeline prevents the prior flower/raceway hallucination while
preserving the intended ball trajectory and red/blue task colours.

- The frame-zero anchor is a new photorealistic image edit constrained to exactly one red ball,
  nine separate blue guides, the original J geometry, and a locked overhead camera. The abstract
  VBVR clip is used only to extract temporal progress; no abstract pixels reach LTX.
- The Arm C control is 81 frames at 832x480 and 16 fps. It moves the natural ball along the exact
  temporal progress of the VBVR ground truth while keeping the natural plate and guide geometry
  fixed. The full RGB control carries both motion and colour; the photo anchor is applied last at
  strength 1.0.
- LTX-2.5 ran for 30 steps at control strength 0.90 and guidance 3.0 on one RTX 4090 with
  sequential CPU offload. Generation took 1049.24 seconds after model loading and peaked at
  10.803 GiB allocated VRAM. No H100 was used.
- The family-scoped deterministic gate passed every check: ball present in 81/81 frames, 0.412 px
  median trajectory error, 1.277 px p95 error, 0.117 px endpoint error, 0.0165 ball-radius CV,
  0.841 minimum fixed-guide IoU, 0.033 guide-area CV, and median RGB errors of 13.46 (red ball)
  and 15.94 (blue guides). Sampled frames show no invented track or repeated pattern.
- Background variation is recorded only as a diagnostic, not a rejection rule, because future
  natural scenes may contain coherent ambient motion such as people or cars.
- Artifacts: `outputs/natural-frontier-armc-rgb/index.html`; generation report and
  `quality_report.json` under the O-32 `motion_0p90` result. Reproducible preparation, generation,
  gate, and gallery code is in `scripts/natural_frontier/` on branch `natural-frontier-v2v`.

---

## 2026-09-03 — Arm C-derived sparse motion with an independent photographic anchor

**Result: realism improved on all five clips, but exact VBVR task fidelity failed on all five.**
Arm C RGB was deliberately withheld from LTX. Family-specific trackers extracted only task-object
coordinates, registered them to a high-quality natural first frame, and encoded them using the
official LTX-2.3 Motion-Track-Control sparse-track representation. The photograph supplied
appearance and colour; Arm C supplied motion coordinates only.

- A first run at IC-LoRA attention 0.5 failed immediately: the positive prompt mentioned unwanted
  concepts such as colored trails, lines, splines, and duplicates in negated phrases. LTX rendered
  those concepts as visible paths and repeated rovers. That batch was stopped after G-12.
- The corrected run used purely positive scene descriptions and attention 0.35, with motion-guide
  strength 1.0. All five outputs are H.264/yuv420p, 81 frames at 16 fps; four are 768x768 and O-32
  is 896x512. One RTX 3090 was used; no H100 was used.
- G-12 retains one realistic rover without track leakage, but task markers drift. O-15 retains one
  realistic ball without track leakage, but the cue sweeps and six reflections are not reproduced.
  O-17 remains photographic but does not finish as one merged pool. O-18 remains photographic but
  moves the emitter instead of growing the refracted segment. O-32 moves the ball along the route,
  but green objects appear at the lower edge.
- Conclusion: separating appearance from Arm C motion fixes the earlier loss of realism and makes
  the control genuinely non-pixel-dictating. Sparse point trajectories alone are nevertheless
  under-specified for exact VBVR ground-truth generation, especially object-state changes,
  collisions/reflections, optical growth, and preservation of non-tracked objects.
- Artifacts: `outputs/natural-frontier-motion-track-clean/index.html`; reproducible preparation,
  generation, and gallery code is under `scripts/natural_frontier/`, with the clean 3090 job in
  `k8s/natural-frontier/job-ltx23-motion-track-clean-3090.yaml`.

---

## 2026-09-04 — Pretrained full-video transfer comparison: setup, not results

- New worktree `../vbvr-natural-domain-v2v-codex`, branch
  `natural-domain-v2v-codex`, based on `natural-frontier-v2v` at `f9680c6`.
  Existing uncommitted implementation was copied without modifying its source.
- Prepared G-12, O-15, O-17, O-18 and O-32: photographic first-frame anchor,
  full Arm C RGB, full sharp edges, separate low-frequency appearance control,
  and original abstract ground truth. All original temporal frames survive;
  added terminal padding is recorded. Registration remains approximate/unreviewed.
- Planned one candidate per family from Cosmos3-Nano native transfer, Aleph 2.0,
  and Kling 3.0 Omni. Hosted providers are blocked on credentials and budget;
  neither has been invoked. This is a pipeline comparison, not a model-only ablation.
- Cosmos framework pinned to `0fe093eafbac390ffb7906a6f4ed9f558fe42c4c`.
  CPU dependency installation and CLI import passed after correcting TE CUDA
  library-search environment paths. Guardrails remain enabled. Shared-storage
  installation/packing was too slow, so runtime supports a validated internal
  environment stream with a pinned local-build fallback.
- A100 requests remained pending and were canceled before running. Current
  job `natural-v2v-codex-cosmos3-flex48-v3` queues one 48 GB Ampere/Ada GPU
  (2 CPU/64 GiB RAM). No H100 or duplicate render job. GPU execution/memory fit
  unvalidated; **0/15 new model outputs**, no quality or semantic success claim.
- Ten preparation tests passed; new preparation/gallery/tests passed Ruff.
  FFprobe verified matching full-video/control frame counts and review codecs.
  Artifacts: `outputs/v2v-comparison/index.html`, `docs/v2v-codex-comparison.md`,
  `scripts/natural_frontier/{prepare_v2v_comparison,build_v2v_comparison}.py`,
  `k8s/natural-v2v-codex/`. Historical LTX/VACE clips are labeled as historical.

## 2026-09-05 — Cosmos decoder repair and monitored recovery (in progress)

- Previous v3 obtained an NVIDIA L40 (46,068 MiB), loaded weights, and failed
  on the first control-video decode: TorchCodec's CUDA wheel could not load
  `libnppicc.so.12`. No videos were produced. CLI import alone was insufficient.
- Replaced only TorchCodec `0.10.0+cu128` with the official CPU-index `0.10.0`
  wheel (`--no-deps`). PyTorch remains `2.10.0+cu128`; generation stays on GPU.
  Cosmos's pinned control reader already defaults to CPU. No control, model,
  prompt, duration, guidance, or guardrail setting changed.
- CPU preflight v6 passed complete decoding of all 15 RGB/edge/appearance
  streams, including expected dimensions, frame counts and 24 fps. Earlier
  preflight attempts caught a wheel naming mistake and macOS metadata sidecars;
  the latter now have a regression test. Eleven local tests pass.
- A100 v4 request was canceled while pending; one flex48 v4 job is now queued.
  No H100, no duplicate inference jobs. Runtime repeats the real-media check
  before loading weights. Output sampling remains unvalidated.
- Logs and CPU report are retained in `outputs/v2v-comparison/diagnostics/`.
  Scripts: `bootstrap_cosmos_transfer.sh`, `preflight_cosmos_transfer.py`.
  Run monitored to completion at the user's request; update below when finished.

### v4 execution outcome / v5 recovery, 2026-09-05 local time

- First-available scheduling selected two RTX 3090s on
  `hcc-chase-shor-c4705.unl.edu`; queued A100/flex48 alternatives were canceled.
  A shared nonblocking file lock prevents simultaneous rendering. Lock contention
  and release were verified on the task PVC before submission.
- Real-media preflight passed in the GPU container. Native FSDP=2, CP=2, CFGP=1
  loaded the model (~17.8 GiB/card); slow checkpoint reads took about 7.5 minutes.
  First transfer failed while uploading normalized controls with a CUDA driver
  unknown error on both ranks. It was not a demonstrated memory-capacity failure.
  No videos were produced; diagnostics preserve the failed run log.
- The log also exposed a definite **1-fps anchor timing bug**: native transfer
  prioritizes the media's FPS, and a PNG is reported as 1 fps. Thus it described
  145 frames as 145 seconds despite the sample's declared 24 fps. Corrected v5
  uses a lossless, one-frame FFV1/MKV carrier at 24 fps. The actual photograph is
  unchanged; only one frame is conditioned, and all motion controls are unchanged.
- Pixel-exact anchor regression and the other local tests pass (12 total). Runtime
  now validates the native anchor loading path, in addition to all 1,851 video
  frames across the 15 source/control streams.
- v5 switches to the standard CUDA allocator as a diagnostic remedy and tests
  actual-size control uploads under 17 GiB/card dummy residency after NCCL setup,
  before checkpoint loading. Allocator root cause is not yet established.
- v5 candidates: `natural-v2v-codex-cosmos3-race-a100-v5`,
  `natural-v2v-codex-cosmos3-race-flex48-v5`, and
  `natural-v2v-codex-cosmos3-race-dualflex-v5` (3090/4090/A10/A5000/L4/5000 Ada).
  Still queued as of this entry. No H100, no training, no hosted calls, no new videos.

### v5/v6 updates — still in progress

- v5 started on two RTX 3090s but rejected the FFV1/MKV photo carrier in media
  preflight: it did not satisfy the exact one-frame/24-fps assertion. Returned
  metadata was not logged, so its precise discrepancy remains unmeasured.
  No checkpoint load or GPU upload preflight occurred in this attempt.
- v6 restores the original PNG. `run_cosmos_transfer.py` narrowly wraps the
  transfer reader: still-image FPS becomes undefined (0), allowing the existing
  native fallback to use sample FPS=24. Frame tensors and actual video timebases
  remain unchanged. This wrapper is used by both preflight and inference.
  Eighteen local tests pass, including four image extensions and video FPS
  preservation at 1, 16 and 24 fps.
- The next worker was rejected by the node's GPU plugin before startup:
  `NVLink ... GPU is lost`. Excluded `hcc-chase-shor-c4705.unl.edu` via task
  affinity; no node-level admin changes. This hardware evidence may explain the
  earlier CUDA driver error; the allocator was not established as its cause.
- Current candidates: `race-a100-v6`, `race-flex48-v6`,
  `race-dualflex-v6-safe`, all under prefix `natural-v2v-codex-cosmos3-`.
  Shared batch lock remains enabled. Awaiting another GPU assignment.

### v6/v7 execution and v8 memory recovery — 2026-09-05 local time

- v6 media and GPU-upload pressure checks passed, but native inference's NVML
  CPU-affinity hint was incompatible with the container cpuset (`EINVAL`). The
  wrapper now intersects that hint with the already-allowed CPU set, falling
  back to that allowed set if the intersection is empty. It never broadens CPU
  access. Native distributed initialization is now included in GPU preflight.
- Twenty-one regression tests pass; scoped Ruff checks pass. CPU-native media
  integration also passed for all five original PNG anchors and all 15 videos.
- v7 on two RTX 3090s (`ry-gpu-03.sdsc.optiputer.net`) passed every preflight,
  initialized native FSDP=2/CP=2, and loaded the checkpoint. The actual transfer
  prompt now correctly states **6.0 seconds, 24 FPS, 640x640** for G-12.
- Actual VAE encoding then ran out of memory on both 24 GiB cards: 824 MiB
  allocation requested with only 227 MiB free. This is a confirmed capacity
  failure, unlike v4's unknown driver error. No generated videos yet. Failed
  log: `outputs/v2v-comparison/diagnostics/generate-v7-vae-oom.log`.
- v8 retains the validated code and all sample settings, and queues A100-80GB,
  single 48GB, and four-card 24GB native FSDP=4/CP=4 candidates. The shared lock
  allows only one batch generator. No H100, quantization, resolution reduction,
  shorter clips, or dropped controls. Awaiting allocation and actual sampling.

### v8 upload failure / v9 storage-layout diagnostic

- v8 obtained four RTX 3090s on `k8s-chase-ci-07.calit2.optiputer.net` and passed
  media/NCCL/dummy-pressure preflights. Weight residency dropped to ~10 GiB/card.
  Checkpoint load completed, but all ranks failed at real-control `.cuda()` with
  `cudaErrorUnknown`, before VAE encoding. No capacity error was reported.
- Preserved `diagnostics/generate-v8-upload-failed.log`. The cause is still
  undetermined; do not label this node broken solely from that error.
- Earlier pressure checks uploaded contiguous dummy float32 buffers; actual
  native controls are normalized BF16 tensors with permuted storage. v9 now
  decodes and uploads both real G-12 control streams under the same pressure,
  verifying bit-identical round trips. A transfer wrapper canonicalizes storage
  with `.contiguous()` and asserts logical pixel equality before the native
  builder. It preserves shapes, values, prompts, controls and model operations.
- v9 adds synchronized diagnostics immediately before/after transfer upload
  and `CUDA_LAUNCH_BLOCKING=1` for error localization. This is a diagnostic
  remedy, not a proven root-cause fix. Twenty-two tests and scoped Ruff pass.
- A100/flex48/quad24 v9 candidates queued with the same shared lock. Quad24
  softly prefers the two nodes where prior actual-upload/native-init probes
  passed, without reservations, tolerations or node-level administration.

- Scheduling follow-up: quad24 v9 reduced host request to 2 CPU/32 GiB after
  observing ~20 GiB host residency in v8, then started on
  `hcc-chase-shor-c4709.unl.edu`. A two-48GB generic fallback was also tried
  while waiting, but stayed pending and was canceled once quad24 started.
- **Concrete scheduling mismatch found:** the live cluster advertises A6000
  as `nvidia.com/rtxa6000` and A40 as `nvidia.com/a40`, unlike the older generic
  resource note. Added dedicated manifests and an untested Blackwell 96GB
  option (`nvidia.com/rtx6000bw`). Corrected A6000 scheduled immediately but
  exited on the existing batch lock. Other pending alternatives were canceled.
  This validates scheduling only; no extra inference ran on A6000.

- v9-mem32 runtime: full native media checks plus real normalized-control upload
  round trips passed on all four cards. Model load completed at 05:59:32 UTC.
  Pre-transfer CUDA synchronization and pixel-equality checks passed; all four
  ranks emitted `REAL_TRANSFER_UPLOAD_PASS`. VAE encoding passed and the sampler
  started at **06:00:19 UTC**, UniPC shift10/50steps. GPU utilization later rose
  to ~90–100%; native progress bars can be suppressed in timed sections, so
  utilization alone is not a per-step progress measure. No clip saved yet as
  of 06:13 UTC. The earlier CUDA upload cause is not uniquely isolated because
  both node and storage-layout/debug configuration changed between attempts.

- **First success, 06:28 UTC:** G-12 completed 50 sampling steps in 27m23s.
  The buffered progress-bar line only appeared after completion; it contains
  all 50 steps. The quiet log did not indicate a demonstrated deadlock.
  Native diffusion cache remains at its defaults, visibly reusing some steps.
  Local MP4 passes full decode and exact expected technical metadata:
  H.264/yuv420p,640x640,145 frames,24 FPS,6.041667s. Contact-sheet review shows
  motion, but the rover is a simplified white block; the anchor itself also
  uses a block proxy. Do not label this a realism/semantic quality-gate pass.
- Gallery rebuilt with 1/5 Cosmos candidates; O-15 started at 06:29 UTC. The
  other providers remain blocked on credentials, and historical LTX/VACE clips
  are context rather than matched new ablations. Monitoring continues.
- Prepared (local only, not staged into active v9) explicit sampler step-start
  logging for future retries. Twenty-four unit tests pass, including preservation
  of the native step callback. No active sampler behavior changed.

- Live-progress discovery: `kubectl logs` buffers the carriage-return progress
  line until its final newline. Read `tail -c 220` of
  `/outputs/natural-v2v-codex/logs/generate-v9-quad24.log` through CPU helper
  `think-gen-mon` for current steps; do not infer a stall from that log stream.
- **Second success, ~06:49 UTC:** O-15 completed 50 steps in 18m45s. Local full
  decode passes; H.264/yuv420p,640x640,121 frames,24 FPS,5.041667s. Contact sheet
  shows clear ball motion but varying outline/highlights, not a fidelity pass.
  Black final contact-sheet tile is unused layout space (five sampled frames),
  not a black video frame. Gallery rebuilt with 2/5 Cosmos videos. O-17 sampler
  started at 06:50:48 UTC; monitoring continues.

- **Third success, ~07:10 UTC:** O-17 completed sampling in about 19 minutes.
  Full local decode passes, H.264/yuv420p,640x640,121 frames,24 FPS,5.041667s.
  **Task fidelity FAIL:** final colour is pale pink instead of required cyan
  RGB[0,144,161]; a dark patch also appears during overlap. This conflicts with
  both the source Arm C endpoint and the verified original generator metadata.
  The output is retained and visibly marked failed, not silently replaced.
- Reference audit found that four legacy `abstract_ground_truth.mp4` files
  were themed Blender outputs. Attached actual parameter-matched generator
  originals for G-12/O-15/O-17/O-18 via `attach_vbvr_originals.py`; original
  metadata/task/parameters/seed/Git match. Original frame counts/dimensions/FPS
  and full browser-copy decoding were checked. Prior mislabelled baselines
  remain available under historical context. This changes review inputs only,
  not the running generation's controls.
- O-32's supplied baseline is visually abstract and its SHA-256 matches the
  Arm C manifest's source provenance, but generator metadata is unavailable.
  None of these smoke examples is established as a member of the held-out
  500-example test set. Gallery labels preserve these distinctions.
- Gallery now displays provider-specific completion and per-clip review notes.
  Thirty-one scoped unit tests pass. O-18 began sampling at 07:11:51 UTC;
  O-32 remains next in the same batch. No hosted provider has been called.

- **Fourth success, ~07:29 UTC:** O-18 sampled in 16m21s. Local full decode
  passes: H.264/yuv420p,640x640,105 frames,24 FPS,4.375s. Sampled frames show
  the extending white ray and an Arm C-like tank scene with changed shading;
  no obvious extra task objects in these samples. Exact refraction angle,
  timing and endpoint remain unscored. O-32 passed transfer upload and started
  as the final item. Gallery now contains four Cosmos outputs.

- **Fifth success, 07:50:19 UTC:** O-32 sampled in 19m18s. Local full decode
  passes: H.264/yuv420p,832x480,125 frames,24 FPS,5.208333s. Sampled frames show
  the broad J-shaped ball path and retained photographic source appearance;
  exact trajectory, contact dynamics and guide identity remain unscored.
- **Batch finished:** Kubernetes reports `Complete=True`, completionTime
  `2026-09-06T07:51:17Z`, for `natural-v2v-codex-cosmos3-race-quad24-v9-mem32`.
  All five per-family output records report success. Four RTX 3090s, no H100,
  no training. All five candidates were copied locally and fully decoded.
- This is 5/5 Cosmos, not 15/15 across providers. Aleph/Kling were not called;
  credentials/access and spending approval are unresolved. O-17 is explicitly
  marked fidelity-failed; no output has been accepted as natural ground truth.
- Exact executed scripts are preserved in `diagnostics/active-v9-code` and
  active-runtime media preflight in `diagnostics/preflight-gpu-v9.json`.
  The local-only sampler logging hook was not used in the successful run.
