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

## 2026-09-01 — CORRECTION to nb-v1, and ltx-v1-h100 (LTX-2.5, 4 families)

### The nb-v1 verdict above is WITHDRAWN: the gate was blind on that item

The entry dated 2026-08-31 reads "the model under test failed the item 2/2". **That is not
supported.** The CCNF control battery had never been run on these inputs
(`/outputs/natural-alt/` held only `input` and `runs`). Run 2026-09-01, it reported
**O-24__nb 7/10 with BOTH positive controls rejected** — `natural_positive`, a clip
composited to show the EXACT correct answer, got the same G3 message as every generated
clip. A gate that rejects a known-correct clip cannot distinguish right from wrong, so the
nb-v1 clips were never evidence about the model.

**Root cause is an ALL-ONES mask, not an empty one.** `readout_o24` does not read the
layout's detector spec; it calls `hsv_ranges_for`, which reads `hsv_lo`/`hsv_hi` off the
layout OBJECTS. A photographic plate's objects carry `"hsv": None` (wood has no hue), so
the fallback `(0,0,0)-(180,255,255)` fires and matches **399360 of 399360 px**. One
component covers the frame, no pose resolves, every domino reads STANDING. An all-ones mask
is worse than an empty one: it looks valid.

Fix (`has_colour_key` + `background_body_mask`, commit b805632): LAB distance from a
domino-free background made by inpainting the bodies out of frame 0 — sound because G2b
already guarantees a locked camera. **Chosen by measurement against the known answer:**
background difference recovered `fallen {1,2}` exactly (84/81 deg for the pair, 0.2-0.5 for
the six standing); Otsu-on-L read all eight as fallen and was rejected.

After: **O-24__nb 9/10, every testable control correct** (remaining failure is a missing
abstract twin CLIP, not a gate defect). **O-15 / O-32 / G-21 unchanged at 29/29** — they
declare real colour keys and keep the HSV path. **STILL OPEN:** the `hsv_ranges_for`
fallback is unguarded for every other family; the next photographic plate hits this trap.

### ltx-v1-h100 — LTX-2.5, 4 families x 2 seeds, 8/8 generated, 0/8 ACCEPT

Model swapped because a benchmark run only on a weak generator cannot separate "the
instrument works" from "the model is bad". Wan2.2 is absent from the current Artificial
Analysis i2v top seven; LTX-2.5 is in it. `Lightricks/LTX-2.5-Diffusers`, 832x480x81,
H100-80GB (opportunistic), ~90-105 s/clip after a ~7 min warmup clip.

| family | plate | camera shift px | failure |
|---|---|---|---|
| O-32 ramp | composite | **0.23 / 0.31** | ball rolls but **never comes to rest** — endpoint off 111.5 / 122.4 px, still drifting 24.8 / 30.9 px over the last 8 frames |
| O-24 dominoes | photo | 0.51 / 0.47 | topples correctly then the falling dominoes **vanish** (area < 50% of initial); 3-8 correctly untouched across the gap |
| G-21 curtain | composite | 1.56 / 0.78 | curtain **grows to 1.96 / 1.93x** instead of dropping; revealed disc falls to 0.11 of initial area |
| O-15 billiards | composite | **15.91 / 8.98** | does not attempt the task — pans the camera, reinterprets the scene |

- **Through-line is object non-conservation, not bad physics.** Only O-32 keeps its object
  intact, and there the error is a clean replicated physics failure of exactly the kind this
  benchmark exists to measure. Contrast Wan on the same O-24 plate: over-cascade.
- **Two hypotheses formed during the run and abandoned:** camera drift does NOT track plate
  realism (the composite ramp held steadier than the photograph), and billiards' instability
  looks scene-specific, not plate-specific. Do not quote either.
- **G-21's background gates are near-vacuous** — only 0.083 of the frame lies outside its
  declared motion tube (bar 0.1). The gate says so itself; do not weight its G2b flag.
- Every verdict was read from generated pixels by the repaired readout
  (`detection: layout+bgdiff` on O-24), which did not exist that morning.
- Artifacts: `/outputs/natural-alt/runs/ltx-v1-h100/` (+ per-clip `gate_ccnf.json`,
  `gate_summary.json`), `k8s/natural-alt/job-ltx-families-h100.yaml`, commits 93496d6
  (backend) .. 0239538.

**Bring-up cost, five sequential blockers, ~1 h each:** repo `gated=auto`; torch 2.4.0
cannot import the pipeline (diffusers 0.40.0 needs `torch>=2.6` — the project-standard
`pytorch:2.4.0` image is a Wan-era pin that will block every newer family); `LTX2Pipeline`
is TEXT-to-video and has no `image` param (use `LTX2ImageToVideoPipeline`); PyAV required
(the i2v path h264-recompresses the plate at `image_crf`); and **48 GB cards OOM** — the
staged transformer is ~38 GB bf16 with no quantized variant, and `enable_model_cpu_offload`
swaps whole COMPONENTS, so 42.73 GiB was allocated on a 44.39 GiB card. **A100/H100-80GB
only**; the opportunistic H100 lane scheduled in ~12 min against 60+ min unscheduled on
priority-0 A100. Own-goal worth remembering: `cat file | head -N` under `set -o pipefail`
SIGPIPEs and failed the job AFTER a clean "8 generated, 0 failed", triggering a full re-run.

---

## 2026-09-04 — Google-only two-stage natural pipeline (gpipe-v1): 3/5 answers survive, up from 0/5

**Result: the owner's recipe — first-frame edit → reference-guided v2v — holds the answer
on 3 of the 5 smoke families when the inputs are built the way plan C1–C4 says, versus
0/5 for the same video model six hours earlier with a generation-style caption and no
reference.** The model did not change. The inputs did. Code on `natural-alt-ff`:
`scripts/natural_alt/{edit_prompts,run_google_pipeline,google_client}.py`; outputs local
under `/tmp/gpipe-v1/` (plates, `omni/`, `sbs/`, `reports/`, `answer_check.json`).

**Recipe.** Stage 1: `gemini-3-pro-image` (Nano Banana Pro) edits the natural-v9 render's
`first_frame.png` — NOT the abstract frame — into a photographic plate; 2 candidates,
ranked by dilated-Canny edge IoU against the render and by the manifest's
`key_points_pixels` measured with the video gate's own patch arithmetic. Stage 2:
`gemini-omni-1.1-flash` receives the render clip (padded 16:9, cropped back after) as the
edit target, the chosen plate padded identically as `<IMAGE_REF_0>`, and a four-clause
prompt (change materials → keep camera/layout/objects → protect the named answer marks →
add nothing) with framing and task vocabularies banned by test. 1080p requested so the
square content is not downsampled to 720². Gate: `check_guided_answer.py`, SSIM ≥ 0.50 /
colour Δ ≤ 40 on 48-px patches at the final-frame key points. Cost ≈ $4.50.

| family | verdict | structure / colour Δ per key point | 09-04 morning, no reference |
|---|---|---|---|
| O-18 aquarium_tank | **SURVIVED** | entry 0.63 / 17 · end 0.94 / 13 | ray deleted; 0.03 / 110 |
| O-15 air_hockey_table | **SURVIVED** | 0.93 / 6 · 0.94 / 9 | 0.05 / 78 · 0.07 / 101 |
| O-39 cattle_pens | **SURVIVED** | 0.88 / 29 · 0.84 / 6 | layout redrawn; 0.09 / 16 · 0.56 / 76 |
| G-12 allotment_plots | LOST | start 0.32 / 47 · goal 0.84 / 62 | 0.04 / 116 · −0.08 / 91 |
| O-17 candy_wrappers | LOST (negative control) | 0.74 / 198 | 0.70 / 122 |

- **O-18 is the finding.** The refraction ray, which the reference-free run deleted
  outright, holds entry point, angle, bend at the surface and endpoint, while the tank
  gains real glass walls and reflections. The protect clause named it "the most important
  thing in the image"; the plate pinned frame 0. Both were absent this morning.
- **O-17 failed exactly as predicted**: the non-physical cyan merged ball became a single
  pink wrapped candy — a realistic editor physically corrected the label. The gate caught
  it at colour Δ 198. It stays in the set as the control that proves the gate can fail.
- **G-12 is a near-miss with a known cause.** My `EditSpec` described the start pad as "a
  green disc"; the render has a green **square**, and the model faithfully made it a disc
  (structure 0.32). The goal-cell miss is a brightness shift on the white cart sitting on
  the pink target, not a moved answer. Spec corrected in this commit; not re-run.
- **Stage 1 was conservative.** The chosen plates barely differ from the renders (warmer
  wood, more texture) — the strict keep clause holds geometry but caps the realism gain.
  That is the right dial to loosen next, because a plate is gated before any video spend.
  O-39's runner-up plate added tyre-track mud through the corridors: better realism, but
  it traces walkable lanes; the edge-IoU ranking happened to prefer the safe one.
- **What this does not say.** n=5, one draw, no seed control (Omni has none). The gate
  reads the final-frame answer only; motion correctness needs `gate_structure` and paired
  CoTracker, not yet run on these clips. 1080p output means the crop-back upscales
  1080→1024 content, so residual softness is not the model's.
- Two API facts learned: `gemini-3-pro-image` returns `image/jpeg` only (a `png`
  `mime_type` is a 400); and an Omni interaction accepts video + image documents + text in
  one input list, refs addressed as `<IMAGE_REF_0>` — the recipe is native on the API.

**Next:** re-run G-12 with the corrected spec (~$1); loosen the stage-1 change clause one
notch and re-gate the plates; run `gate_structure` + paired CoTracker on the 3 survivors;
then O-24 and the annotation families under the same recipe.

---

## 2026-09-04 — gpipe-v2: v2 prompt grammar + re-staged variants: gate 4/5, but the gate is blind to two failures it should see

**Result: 4/5 by `check_guided_answer` (was 3/5), realism visibly up, and two semantic
failures the key-point gate cannot see.** Same recipe as gpipe-v1 (NB Pro plate of the
render's first frame → Omni Flash with the plate as `<IMAGE_REF_0>`), three inputs changed:
the prompts, three stagings, and the runner now hands each spec exactly the variant it
describes. Outputs `/tmp/gpipe-v2/`; code on `natural-alt-ff`.

**What changed and why.** (1) The abstract VBVR originals were watched frame by frame
before writing a word — v1's prompts had never looked at them. (2) Prompts follow Google's
own guidance for each model: Nano Banana Pro's "Using the provided image, change only X to
Y. Keep everything else exactly the same"; Omni's stated input roles, **timed motion
clauses** (`[0.2-4.8s] …`), an explicit **final-frame clause**, and the closing "Keep
everything else the same" — with their warning that over-description causes unintended
changes, so one sentence per clause. The v1 task-word ban became an *instruction*-word ban
("simulate", "predict", "Snell"): describing motion and end state is now required, not
banned. (3) Owner's staging rules applied: O-15 air_hockey_table → **ice_rink** (named
tabletop trap; boards are an intrinsic boundary), O-18 aquarium_tank → **optical_bench**
(the experiment the abstract depicts), O-17 candy_wrappers → **filter_lightbox** (wrappers
do not merge; overlapping colour filters on a light table are the one real process where
an overlap takes a new colour). Cost ≈ $4.50.

| family (variant) | gate | structure / colour Δ | what the eye sees that the gate does not |
|---|---|---|---|
| O-18 optical_bench | SURVIVED | 0.93 / 24 · 0.88 / 31 | best clip so far: laser body, real glass edges, beam glow; refracted segment holds angle and endpoint |
| O-15 ice_rink | SURVIVED | 0.85 / 34 · 0.87 / 36 | skate scratches, six rebounds, correct rest point; the centre line's black gap was filled |
| O-39 cattle_pens | SURVIVED | 0.94 / 10 · 0.87 / 2 | trail present but looser than the guide's; start marker recoloured green (my scene text said green; the render's is pink at frame 0 — matches the guide's *final* frame, which is what the gate reads) |
| G-12 allotment_plots | **SURVIVED — wrongly** | 0.93 / 18 · 0.96 / 9 | cart goes green pad → pink plot, BUT **all three white markers are still present in the last frame**. The collect events never happened. The gate has only start/goal key points and cannot see it. |
| O-17 filter_lightbox | LOST (control) | 0.94 / 171 | colour corrected to brown as a real filter would (expected); AND the discs stop **partially overlapped**, not merged at the midpoint — a motion-endpoint failure the prompt explicitly forbade |

**Readings.**
- The v2 grammar and the re-stagings are a real improvement on appearance and on the
  things the gate measures — G-12's disc/square error is gone, O-18 is convincing.
- **The key-point gate is now the bottleneck, not the model.** It certifies final-frame
  patches at two points. It cannot see a marker that should have vanished (G-12), a merge
  that stopped short (O-17), or a trail that is roughly-but-not-exactly right (O-39).
  Exactly the class of miss `experiments.md` already records for masked-VACE ("mask IoU
  and centroid checks cannot certify … whether motion looks physical").
- Timed clauses did not force event timing: "each white marker vanishes the moment the
  cart reaches its plot" was ignored outright. Omni has no adherence knob to turn.

**Next, in order.** (a) Extend `key_points_pixels` per family with *absence* points (G-12
reward cells must read as background at the end) and *event* points (O-17 midpoint must
read as one disc) — cheap, and it makes the gate honest for these two. (b) Run
`gate_structure` + paired CoTracker on all five for motion fidelity. (c) Only then judge
realism, on clips that are semantically right.

---

## 2026-09-05/06 — Three approaches over 50 stagings: the pipeline, the pilot, and what Google's outage left

**Owner asks (2026-09-05):** stop invented / non-physical objects; follow VIPE's
piece-by-piece first-frame editing; 10 very different stagings per family (50); use the
abstract clip as the video guide and find better control; finalise three approaches and
produce 150 videos (50 each). Branch `natural-alt-ff`, commits c604ccc..b757318.

**Built.** `abstract_state.py` (the abstract clip as state: saturation mask, hue-peak
component splitting, tracks with movers-claim-first, the motion tube), `vipe_plate.py`
(VIPE's verbatim element-wise template + a HARD gate: edge IoU, vision-model count + box
vs expected centroids assigned by colour set and pick rule; three plates per staging;
final plate = first plate + flat final shapes retextured), `compose_deterministic.py` (A2:
plates + abstract masks/tracks, plate-derived footprints, colour-seed object test),
`gate_objects.py` (nothing extra / missing / lingering, every frame, against the abstract
state), `enforce_objects.py` (A3's enforce half), `ideate_variants.py` + `variants50.py`
(50 stagings), `run_three_approaches.py` (A1 abstract-guided Omni, A2 composite, A3 Omni
polish + enforce; four-way comparisons; plate/arm reuse). Calibration battery is now
`tests/test_abstract_pipeline.py` (633 → 640 tests).

**The gate was calibrated before any spend** and it earned its keep: it found and forced
fixes for an arrow travelling with a ball, a tracker identity swap between a vanishing
diamond and a same-hue agent, a growing beam shifted with its own centroid, red/orange
merged by adjacent-bin hue splitting (agent vanished on reaching the red goal), a merge
handler that painted background over a passing agent, plate objects larger than their
abstract discs (robot left on its pad, only its centre travelling), and footprints bloated
by a subtly regenerated background. Positive control: all five families' composites of
their own abstract frames ACCEPT; negatives (added object, lingering marker, missing mover)
REJECT; null re-encode ACCEPT.

**Pilot (first variant per family), what landed:**

| staging | plates | A2 | A1 | A3 raw → enforced |
|---|---|---|---|---|
| G-12 warehouse_agv_floor | 2/3 first PASS | **ACCEPT 24/24** | Omni 500 ×2 | **REJECT 10/24** (re-instated a collected parcel) → **ACCEPT 24/24** |
| O-15 curling_house_stone | 3/3 PASS once the arrow mapped to nothing | **ACCEPT 20/20** | not run | not run |
| O-17 lighting_gel_light_table | first PASS; final failed twice under the old placement prompt | — | — | — |
| O-18 refraction_tank_milk | first plates near-perfect; counter reads the faint sub-surface glow as a second beam | — | — | — |
| O-39 corn_maze_flags | 3/3 correct count+position, all failed the old 0.12 edge floor (corn texture); passes under 0.05 | — | — | — |

**Findings that matter.**
- **A generative pass, however small, re-introduces objects.** Omni asked only for shadows
  and motion blur on a correct composite put back a parcel collected 30 frames earlier
  (it was told to match the first frame, and the first frame has the parcel). Enforcement
  — composite pasted back wherever an object ever existed — is not optional for A3.
- **Asking a model to PLACE objects from a diagram fails; asking it to RETEXTURE shapes
  already in place is the VIPE principle and works** (two large overlapping gels for one
  small disc, twice, before the change).
- **Annotations map to nothing.** O-15's arrow became a broom whose head travelled with the
  stone; the motion shows the direction.
- **Google's Gemini stack was degraded all evening**: text models 503/504, the image model
  500 intermittently, Omni 500 on every attempt (12 min each) and one 401 mid-call with a
  valid key. Retries, model fallbacks, per-request timeouts and resume-without-repaying are
  in; none of it makes Omni answer.

**Not delivered: 150 videos.** Two gated A2 clips and one gated A3 clip exist; A1 has no
output because Omni never completed a call. The full run is ~$90 and resumes for pennies;
it needs a stable Omni. Cost so far ≈ $12.

**Next:** rerun O-17/O-18/O-39 plates under the current code (retexture finals, glow-
tolerant counter, 0.05 edge floor) → 5/5 A2; then A1/A3 when Omni is up; then the 50.

**Update 2026-09-06 02:00 — pilot A2 is 5/5 ACCEPT** (G-12 24/24, O-15 20/20, O-17 20/20,
O-18 18/18, O-39 24/24) after: retexture-only final plates with a flat-pasted fallback
(O-17's teal is copied, never derived — the model recolours it to orange every time), and
thin appearing objects gated on count ≥ 1 without a position test (O-18's correct beam had
failed on the abstract ray tracking as two fragments). Comparisons: `/tmp/three/sbs/`.
A1 still 0 (Omni), A3 enforced 1/1 where Omni answered (G-12).

## 2026-09-07 — O-17 on the Omni recipe, step by step (owner-supervised)

**Owner decisions:** the merged colour follows *physics*, not the abstract's teal (VBVR's
O-17 formula is neither additive nor subtractive); plate positions need only be close, the
*video* must follow the abstract; old opaque variants (floats, stones, mats) are out — only
translucent media or light can mix.

**Recipe that worked (V3, stage spotlights):** Nano Banana Pro first plate in two passes
(element-wise VIPE substitution → "change only the flat discs into lit pools, keep everything
else"), a **final plate built deterministically** from the first plate (both discs cut out,
moved to the abstract end centre, colour mixed by regime), guide = abstract clip **+ 1 s hold
on the last frame**, Omni Flash edit with **both plates referenced** (`<IMAGE_REF_0>` start,
`<IMAGE_REF_1>` end). Measured: V2 (one plate, no hold) ended with the two pools offset;
V3/V4 (hold; two plates / one plate) both ended on ONE pool at (320,568)/(318,568) vs target
(316,567), area 1.01–1.02× a single pool; V1 (physics-corrected additive guide instead of the
abstract clip) ballooned the merged pool ×2.6 up-right — the abstract clip is the better guide.
Files `/tmp/omni_steps/O-17/step{1,2,3}`; `google_client.restyle_video` now takes a list of
references.

**Three more themes** (`scripts/natural_alt/o17_themes.py`: glass filters on a light panel,
sunglass lenses on white tile — subtractive, ground×T1×T2; clay discs — pigment, mean colour on
the disc's texture): plates built and gated. Two gate lessons: **Nano Banana added a third lens**
and the position-only gate passed it → exact-count check added; a geometric ground fill breaks
structured grounds (tile grout) → ground plate now comes from a Nano Banana removal pass,
validated to have no coloured blob left. **Videos pending: Omni returned "high demand" 500s /
spurious 401s on every attempt for >1 h** (retry loops running). Spend today ≈ $4.

## 2026-09-08 — O-15 on the Omni recipe: the abstract clip cannot guide a small fast ball

**Measured on dek-hockey rink (Nano Banana plate, green street-hockey ball), ball tracked
against the guide every 0.2 s:**

| guide / references | mean err | max | within 60 px |
|---|---|---|---|
| abstract clip + first & final plates (the O-17 recipe) | 415 px | 884 | 4/31 |
| abstract clip + 6 keyframe plates at every wall contact, timed clauses | 364 px | 841 | 4/31 |
| **photographic composite as the guide** (plate's own ball along the abstract track), Omni polish | **30 px** | 63 | 30/31 |
| same + realism pass + baked contact shadow, polish told shadow is final | **28 px** | 53 | 31/31 |

Omni holds geometry when the moving object is large and legible (O-17's 237 px discs); a 60 px
ball on a white field it re-invents, starting position included, and extra references act as
style anchors only. So for O-15 the guide must already be photographic and exact; Omni owns only
spin/blur. Asking Omni for a "contact shadow" produced a DETACHED shadow under the resting ball
(ball reads airborne) — the shadow is now composited deterministically and declared final.

Gate lessons: the all-colour count fails on a rink (yellow kick-plate; red/blue markings) → per-hue
gates (`hue_blobs`), arrow check only within 150 px of the ball, ground-plate leftover check on
the ball's hue only. The ball sprite is its green pixels (hue ≥45, eroded 2 px), not a padded
circle — a circle carried a piece of the boards; contacts are snapped to the plate's own board
edge since photographic boards are thicker than the abstract border. Code:
`scripts/natural_alt/o15_theme.py` (`--composite --realism`). Outputs `/tmp/omni_steps/O-15/`.

## 2026-09-08 — O-39 (maze path, the one OOD family of the five) on the composite-guide recipe

**Staging:** hedge maze from above; the abstract's 88 yellow markers become the mown stripe a
white robotic lawnmower leaves from its green charging pad to the red flag — same cells, same
per-frame reveal schedule (read from the abstract clip's marker count), mower rotated to heading.
`scripts/natural_alt/o39_theme.py --polish`.

**Measured:** hedge structure matches the abstract walls (texture gate: 114/114 wall cells hedge,
0 solution cells blocked — brightness CANNOT separate hedge from grass here, V 82 vs 78, Laplacian
std 111 vs 55 can). Enforced polish vs composite: mower mean 34 px / max 52 px, 0/28 sampled
frames with an extra white object, trail exact by construction.

**Defects caught:** Nano Banana relocated the charging pad while removing the mower → ground =
first plate with the mower inpainted from its own pad (NB removal only locates the footprint);
generic ground prompt "remove the two round coloured objects" would have removed pad + flag →
per-family `instruction`; mown look needed ×1.65 brightness + 0.7 saturation to be legible;
**Omni added a SECOND mower in the polish, twice**, and parked it on the mown trail when the
trail was in the allowed region → enforcement = Omni pixels only in a 70 px halo around the real
mower, composite elsewhere. Omni also returned 403 permission_denied twice (new error class;
key/models check fine) before accepting on the third try.

## 2026-09-08 — Omni error-reduction plan, Stage 0: the end-state read was passing a wrong clip

**Plan:** `docs/omni-error-reduction-plan-2026-09.md` (survey + three stages, written before
spend). **Stage 0 = wire gates, re-score, no spend.** Code (commit 1d760d3): `gate_track.py`,
`score_clip.py` (objects → track, one verdict), `judge.py`, `ablation_omni.py` (Stage 1),
`production_omni.py` (Stage 2); `google_client.restyle_video` gains `<FIRST_FRAME>`/`<LAST_FRAME>`
roles + `[# Sources]` declaration, typed `video`/`image` inputs, `video_config.task`, and
`continue_video` (one stateful correction turn); both theme runners now call `score_clip`.

**The finding that motivated it (measured this morning on the V3 recipe's own outputs):** the
O-15 dek_hockey Omni clip ends 29 px from target and passes `end_state`, yet its frame 0 puts
the ball **486 px** from the first plate, the track has 35 direction changes against the guide's
4, and the position error is 210–786 px for 75 % of the clip. The three O-17 theme clips are
correct (end 315–321 vs 316 px; background < 1 px shift in the disc-free border strips).

**Track gate, calibrated (all three must hold):** O-17 glass_filters / sunglass_lenses /
clay_discs **ACCEPT**; O-15 dek_hockey **REJECT** (frame 0 486 px, mean 488 px, max 889 px);
A2 composites G-12 / O-15 / O-17 **ACCEPT**; O-18 **UNMEASURABLE** (both objects line-like) —
unmeasurable is never a pass. Calibration battery `tests/test_gate_track.py` (7 tests: re-encode
accepts, plate offset accepts, video offset from the plate rejects, wrong start / wrong path with
right ends / jitter reject, beam skipped).

Six gate defects found and fixed on the way, each on a real clip: (1) the tracker must go by
**colour alone**, not change-vs-ground — a re-staged clip differs from the ground plate
everywhere; (2) tile grout showing through a translucent lens split its mask into three blobs →
morphological close (12 px @1024); (3) the abstract tracker's merge product is born as a
12-px sliver → frames under 50 % of the track's max area are not measured; (4) a 60 px plate
offset is a plate property, not motion error → error is relative to where the plate put the
object, `frame0_px` is measured against the plate's own object; (5) Omni's polish shifted the
ball's colour 43 Lab units → reseed from the clip's frame 0, but only when the plate colour
finds nothing (a wide tolerance merged O-17's two clay discs); (6) `gate_objects` flagged the
clay disc's frame-0 **shadow** as an extra object 60 px past the 40 px halo → halo sized from
the plates' measured footprint; plus a 12 px edge margin for pad/crop codec slivers.

**Stage 0 re-score of the other session's O-15 composite-guide clips** (same instrument): the
keyframe-plates clip is the worst (ball found in 15 % of frames, frame 0 250 px off) — the
control the plan predicted; `omni_polish` / `omni_polish_real` are **near the bar, not over
it**: mean error 52 / 48 px against 40, frame 0 40 / 48 px against 30, plus missing-object
frames at t=8. The composite guide is the strongest O-15 route measured so far by an order of
magnitude (48 px vs 488 px); it is not yet a pass.

**O-39 v2 (owner review 2026-09-08: "other mowers coming into frame; grass should be longer;
cut should be a line, not circles").** Strict per-frame count showed the halo-enforced clip still
had a 2nd white object in 7/112 frames (raw polish 82/168). v2: long-grass Nano Banana edit on the
accepted plate (gated: structure unchanged, mower in place); cut = continuous stripe swept by the
mower's width along the path with the mower moving smoothly (linear fit to the reveal count);
enforcement = tight halo AND per-frame acceptance only when Omni's halo holds exactly one mower
(82 polished / 30 fell back). **Final: 0/112 frames with >1 white object.** `--v2 --polish`.

## 2026-09-08 — Stage 1: the information ablation. No prompt arm makes Omni follow six rebounds

**Design** (`scripts/natural_alt/ablation_omni.py`, outputs `/tmp/omni_ablate/`): O-15
dek_hockey × five arms, O-17 glass_filters × two arms, **4 draws each, identical plates and
guide**, scored by `score_clip` (object gate → track gate; pre-declared bars mean ≤ 40 px,
max ≤ 80, frame-0 ≤ 30, end ≤ 40, reversals ±1). Winner = best track-gate pass rate, must
beat A by ≥ 2 of 4. Cost ≈ $20 (28 draws).

| family | arm | change from V3 | pass | mean path error per draw (px) |
|---|---|---|---|---|
| O-15 | A | V3 as run (`<IMAGE_REF_0/1>`, long prompt) | **0/4** | 445 · 515 · 550 · 392 |
| O-15 | B | + `<FIRST_FRAME>`/`<LAST_FRAME>` roles, typed inputs, `task=edit` | **0/4** | 312 · 400 · 147 · 360 |
| O-15 | C | B + minimal prompt (3 sentences, no negatives) | **0/4** | 213 · 219 · 383 · 165 |
| O-15 | D | B + integer-second timed clauses at the rebounds | **0/4** | 379 · 329 · 214 · **62** |
| O-15 | E | six keyframe plates (control) | **0/4** | 240 · 334 · 332 · 213 |
| O-17 | A | V3 as run | **4/4** | correct |
| O-17 | C | minimal prompt + roles | **4/4** | correct |

**Verdict, by the rule written before the run: no arm beats A, so the fix for trajectory
families is not prompt information.** Every O-15 draw in every arm fails the object gate as
well (extra blobs, the ball missing from its abstract position in most checked frames).
Readings that survive n=4:

- **Shorter beats longer, but not enough.** C's median error is 216 px against A's 480 —
  the direction Google's own guidance predicts — and still five times the bar. D's fourth
  draw (62 px mean, 126 max, frame 0 36 px) is the closest any abstract-guided O-15 clip
  has come; one draw in twenty is not a recipe.
- **Frame roles are not the lever.** With the final gate, A also starts on the plate in
  3 of 4 draws; this morning's 486-px wrong start was a single-draw event. `<FIRST_FRAME>`
  costs nothing and is kept (the `edit` task rejects `aspect_ratio`, learned the hard way).
- **Keyframes do not help** (E: 0/4, errors like the others), as KeyFrame-Compass predicted
  for Omni; the plan's "more references hurt" control held.
- **O-17 is unaffected by any of it**: 8/8 across A and C. For families whose motion is one
  event, the minimal prompt is adopted (tie → shortest).

**Consequence for Stage 2.** Arm C for O-17-class families. O-15 stays in the Stage 2 pilot
only to record its yield and exercise the correction turn; by the plan's < 25 % rule it is
not an abstract-guided Omni family. The strongest O-15 evidence today is the other session's
**composite-guide** route (48 px mean under the same gate, still over the bar), and after
that LTX-2 latent keyframe guidance.

## 2026-09-08 — Stage 2 pilot: best-of-4 with gates first; the gates caught two new defect classes

**Protocol** (`scripts/natural_alt/production_omni.py`, outputs `/tmp/omni_prod/`): per staging,
m = 5 Nano Banana Pro first-plate candidates under the runner's hard gate → **listwise VIPE
filter** (`judge.pick_plate`) among passers → ground/final plates → **4 Omni draws, arm C**
(minimal prompt + `<FIRST_FRAME>`/`<LAST_FRAME>` roles, `task=edit`) → `score_clip` (object
gate → track gate) → **listwise realism ranking among passers only** (`judge.rank_realism`)
→ one correction turn iff 0/4 pass on a single defect class. Cost ≈ $30.

| staging | plates ok / 5 | judge moved the pick | video pass | verdict |
|---|---|---|---|---|
| O-17 glass_filters | 4 | no | **2/4** | ACCEPT (best = draw 3 by realism) |
| O-17 sunglass_lenses | 1 | no | **1/4** | ACCEPT (draw 1) |
| O-17 clay_discs | 2 | no | **3/4** | ACCEPT (draw 1); first attempt lost to editor 500/401s, then all five plates were rejected by the extra-blob count until its floor became disc-sized (wood grain read as blobs; commit 9932866) |
| O-15 dek_hockey | 3 | no | **0/4** | REJECT; no correction turn (failures span two classes: extra objects, frame 0) |

**What the pilot found — the gates were still too narrow, and two draws proved it.**
- **An accepted glass_filters draw un-merged its discs during the 1 s hold.** Both gates
  walked the abstract timeline and stopped at its last frame; the hold was never looked at.
  Fixed (commit 64ee615): `gate_objects` now checks the hold — silhouette-vs-ground XOR
  ≤ 0.30 × final object area and area ratio within 20 % between the end of the abstract
  timeline and the last frame. Calibrated on the un-merging draw (XOR 0.44, area ×1.21 →
  REJECT) against clay's colour-settling hold (XOR 0.24, ×0.93 → pass) and clean clips
  (0.00).
- **A glass_filters draw rendered the red filter 66 Lab units darker than the plate**, so the
  tracker gave up and reported "not found". Now the tracker reseeds on a 60/90 ladder and
  reports `colour_shift_lab` with a **50 bar** — for O-17 the disc colour *is* the answer's
  input, so this is a real reject with a measured reason, not a tracker miss.
- The listwise plate filter agreed with the position gate's pick in every staging it saw
  (4, 1 and 3 passers). No evidence yet that it adds anything over the deterministic pick.
- **Yield on the family that works is 25–75 % per draw** (glass 2/4, sunglass 1/4, clay 3/4), so best-of-4 is doing real work:
  both O-17 stagings shipped a gated clip; a single draw would have shipped an un-merged
  one. On O-15 the abstract-guided recipe is 0/4 again (mean 96–453 px), consistent with
  Stage 1; the family is not an abstract-guided Omni family.

**Instrument note.** `production_omni` distinguishes `PLATE_ERROR` (the editor did not
answer) from `PLATE_FAIL` (candidates gated out) since this run — the first clay attempt was
mislabelled as the latter.

## 2026-09-09 — owner review: rover instead of the mower; clay must really mix

**O-39 rover.** Nano Banana will NOT respect a placement box: asked to replace the mower / fill a
flat grey rectangle, it drew a rover 2 cells wide over the hedge in 10 of 10 draws (structure
gate: 4–10 wall cells opened). Fix: render the rover ALONE on plain grass (a generation on a blank
green canvas), cut it out by non-grass pixels, scale it to 92% of the pathway width and place it
by code on v2's mower-free long-grass ground; no removal pass needed. Composite = rover sprite +
shadow along the path with heading, continuous flattened track; Omni polish (wheels, rocker
flex); enforcement = tight halo, per-frame acceptance by normalised correlation ≥0.5 against the
composite's rover (39 polished / 73 fell back). `o39_theme.py --rover --polish`.

**O-17 clay v2.** Three reference plates — start, pressed-and-marbled (flat placement at 78% of
the approach, retextured), fully blended (built from the mid plate's OWN clay pixels resized to
the abstract radius and colour-pulled to the mean, then only seam-smoothed; a flat-disc
retexture came back 1.9× / 7.4× too big) — and a three-phase timed prompt on the abstract-clip
guide: slide [0–2.8 s], press/squash/marble [2.8–4.9 s], one kneaded disc [4.9–5.9 s]. Result:
the discs meet, the seam squashes and marbles, and they knead into one disc; end blob (329,584)
vs target (316,567), area 1.5× one disc (a kneaded lump is thicker and spreads). `o17_clay_v2.py`.

## 2026-09-09 — Owner rule: the strict gates rejected decent clips. Lenient scoring, and ten new families

**Owner (2026-09-09):** "The rejection is too strong. I think they are decent videos. The only
constraint is that the video shows the final state of the problem properly from the initial
state and in a naturally possible way without irregularities." Pixel-accurate trajectories are
not required. Also: five more families, then five more, all different from every family tried.

**Lenient mode is now `score_clip`'s default** (strict kept behind `--mode strict`). A clip
fails only for: starting > 60 px from the plate; ending > 60 px from the abstract end; an object
found in < 50 % of frames; an object > 50 Lab from its plate colour; an object moving > 25 px
during the hold; an ADDED object of an existing colour at the end (counted in the clip alone —
blobs of each object's colour ≥ half the object's own size, blobs at alive objects excluded);
a vanished object still standing. Path error and reversal counts are notes. Objects that leave
through the frame edge may rest there (O-62's ball). **Comparisons against the Nano Banana
ground plate are not a sound basis for "something appeared"** (a re-rendered wall, a travelling
shadow): dropped. Calibration under lenient: O-17 3/3 ACCEPT, the wrong-start O-15 clip REJECT,
the composite-guide O-15 clip ACCEPT; the un-merging glass draw is the one known miss.

**Generic runner** (`scripts/natural_alt/generic_theme.py`): one staging spec per family —
element-wise substitutions that keep each object's hue (the gates track by colour), kinds
mover / static / annotation / exiter / vanisher, hue plate gate + listwise VIPE judge, editor
ground plate with inpaint fallback, deterministic final plate by displacing each mover's
plate-minus-ground sprite, upscaled copies of sub-1024 abstracts, arm C draws, lenient scoring.
Plate-gate lessons, each a false rejection on a correct plate: pastel objects need S > 35 and
a ±12 hue tolerance; the extra-blob count is advisory (wood grain, linoleum flecks, a plate's
rim); an object blob is at most 6× its abstract area and is found on a rising saturation
ladder (a yellow cork coaster is one region with a yellowish birch table at S > 35).

**First five** (`/tmp/omni_gen`, ≈ $20): O-27 marbles→chalk circles **2/4**, G-24 tiles→pencil
outlines **2/4**, O-62 ball toss by a tape measure **3/4**, G-8 parcel under the mat **2/4**,
G-5 three objects→star stickers **3/4**. The rejections are the ones the eye makes: a duplicated
marble, tiles still sliding in the hold, a parcel overshooting, a ball starting elsewhere.
**Second five** (in progress): G-273 buoyancy in two jars (2/2 so far), O-43 sinking
odd-one-out, O-32 ball on a curved rail, G-21 tray over three objects, O-46 shape sorter.
Rejected as families: O-31 (black eater untrackable, identical red balls), O-24 (dominoes
change colour as they fall), O-64 (cartoon faces fragment into a dozen tracks), G-25 (1.7 s,
under Omni's 3 s minimum). Gallery: the "Ten New Families" artifact.

## 2026-09-09 — "worlds": every staging placed in a real setting (owner, after the creative page)

`scripts/natural_alt/worlds.py`. The accepted task plate sits in a 1024 window of a 1536
canvas; Nano Banana outpaints the surroundings (same top-down camera, same scale); the task
window is pasted back byte-exact; the validated composite guide is pasted frame-by-frame into
the same window (motion/timing/end state unchanged); Omni polishes; inside the window the guide
wins (O-39/O-15) or, for the abstract-clip route (O-17), Omni's window is accepted and the end
state gated. Nine worlds: O-39 manor garden / farm field / theme park; O-15 school yard / sports
park / rooftop; O-17 kitchen table / pottery studio / art classroom. **All nine delivered.**

Gates that earned their keep: **registration** (ORB+RANSAC similarity of the task plate inside
the world) caught Nano Banana shrinking the maze to 69% in the farm world — redraw passed at
1.00; a hue-only "no second mover in the border" gate rejected wooden chairs and a stained apron
as clay → clay gate now requires saturated AND round AND disc-sized; the outpaint prompt carries
a per-world `avoid` clause (no red fruit/crayons/other clay near a clay task). O-17 world end
states: classroom 15 px from target; kitchen 188 px, studio 183 px (Omni let the merged lump
drift/grow in those two — the abstract-clip route has no composite to enforce against).

## 2026-09-10 — the method generalised: one runner, three NEW Out-of-Domain families

`scripts/natural_alt/family_pipeline.py` + `family_specs.py`. The three hand-built families
agreed on one method, so it is now data-driven: a `FamilySpec` names the scene, the static
structure and each `Element` (hue window, min area, what the abstract draws, what it becomes),
and the runner does state → plate → ground → composite → Omni → enforce → aspect crop.
**Latent state comes from the abstract clip alone** (per-frame hue-blob centroid per element),
so a family needs no generator metadata — which is what let three new families join today.

New families, all **Out-of-Domain**, each a different KIND of task from the first three:

| family | task | staging | result |
|---|---|---|---|
| **O-46** shape sorter | match + insert, 3 movers in sequence | wooden puzzle tray, felt-lined recesses | 84/85 frames polished, corr 0.90, end 2.1–4.1 px |
| **O-27** two targets | 2 movers at once, each to its own bay | warehouse floor, painted dashed drop bays | 42/42 polished, corr 0.80, end 1.0 / 1.4 px |
| **O-62** gravity | vertical free fall, portrait, mover LEAVES frame | sports-hall wall, painted metre markings | 18/56 polished, end state correctly ABSENT |

All three plates passed the gate on the first candidate pair (element position error 1–13 px).

**Three defects the new families exposed, all fixed in the runner:**
1. A non-square source stretched under a 1:1 plate → `square_pad` / `square_map` place the
   content centred at a known scale, and `crop_to_source` crops the deliverable back.
2. The diff-based sprite carried the ground plate's pale halo along with the mover (O-62's ball
   towed a white smudge) → sprite is now the object's OWN hue, interior filled (a specular
   highlight was punching a hole), with the diff mask only as fallback.
3. **Omni redrew the ball ~1.8x larger in some polished frames.** Two new guards: the composite
   always owns the object's core (Omni may only touch the ring around it), and a per-frame
   colour-footprint size check rejects a frame whose mover differs by more than ±60%.
4. `check_final` now expects ABSENT for a mover whose track legitimately ends off-frame,
   instead of reporting an infinite error.

### 2026-09-10 — trajectory rule: the gate now scores "replicate the abstract trajectory, not the pixels"

Owner rule (2026-09-09 evening): *follow the final goal of the VBVR prompt and video; it need
not be pixel-accurate, but the trajectory and the video must be natural and physically
possible — the best way is to replicate the VBVR trajectory even if it is not pixel accurate.*
`score_clip --mode trajectory` is now the default (lenient and strict kept). A clip passes when,
per object: it starts within 60 px (of a 1024 frame) of where the plate put it, ends within 60 px
of the abstract end, **visits every waypoint of the abstract path in order** (start, each
reversal, end — within 160 px, a sixth of the frame), never teleports (peak speed ≤ 4× the
abstract's, floored so a still object's jitter is not a ratio), adds at most 2 reversals to the
abstract's, is at rest over the last 6 frames, keeps its colour, is present in ≥ 30 % of its
clean abstract frames; a still object may wander ≤ 80 px; nothing is added or left behind.
Reversals need a 40 px retrace (prominence), so a rolling marble's highlight jitter is not a
reversal and a rebound always is. Waypoint search continues through the hold (a late arrival
counts), and takes the first approach within radius, not the closest (the closest let a late
near-pass claim an early rebound).

**Calibration set behaves as the eye does:** O-17 glass / sunglass / clay 3/3 ACCEPT, the
wrong-start O-15 clip REJECT (5/6 waypoints, one rebound 800 px off), the composite-guide O-15
clip ACCEPT (worst rebound 141 px), the four O-15 production draws REJECT (rebounds 465–822 px
off, or still moving at the end). The un-merging glass production draw stays the one known miss.

**Instrument defects the rule exposed, all in the tracker, all fixed and covered by the tests:**
(1) an occluded object's colour tracker latched onto whatever else carried its colour (G-21's
tray: a still object read as a 450 px teleport) → per-object jump cap = 60 px slop + 4× the
abstract's clean-frame peak speed per natural frame since last found (a still object's allowance
never grows with the gap); (2) two touching same-hue discs became one blob whose centroid was
neither disc (O-17) → frames where two co-alive tracks coincide are not measured; (3) a merge
product seeded from the final plate is the colour of a parent and, looked for from frame 0,
locked onto that parent → late-born objects are looked for only from a fifth of the clip before
their abstract birth, and are not anchored to the first plate; (4) an object split into two
abstract tracks by an occluder is one natural object → tracks only count as merged while both
are alive in the abstract; (5) `max_speed` divided by the frame gap, so an occlusion is not a
jump; (6) a slow slide (G-8's parcel, ~1 px/frame over 170 frames) is a mover by path length
(≥ 40 px), not by speed; (7) an object that tips as it sinks (O-43) moves its centroid 55 px
in a frame — the speed rule applies to movers only.

**Ten-family yields under the trajectory rule (best-of-4, `/tmp/omni_gen`), every family has
an accepted draw:** O-27 marbles→chalk circles 2/4 · G-24 tiles→outlines 4/4 · O-62 ball drop by
a tape measure 1/4 · G-8 parcel under the mat 1/4 · G-5 objects→star stickers 4/4 · G-273
buoyancy in two jars 4/4 · O-43 sinking odd-one-out 3/4 · O-32 ball on a curved rail 3/4 · G-21
tray over three objects 3/4 · O-46 shape sorter 2/4 — **27/40**. What the rule rejects that
lenient passed: the parcel that slides off-frame and comes back to the right spot (G-8 draw 0,
was ACCEPT); the ball that is tossed up before it falls when the abstract just drops it (O-62 ×3);
a shape-sorter piece that slides away, vanishes and a copy appears elsewhere (O-46 draw 2). What
the rule passes that lenient rejected: tiles that arrive late and settle (G-24 ×2), a marble
whose path curves (O-27 draw 0). The one rule-vs-eye disagreement: G-21 draw 3 — Omni's tray
uncovers the pieces a second late and grows as it moves; the eye would pass it, the rule rejects
on presence (20 %) — left standing. Gallery: the "Ten New Families" artifact (trajectory verdicts).

### 2026-09-12 — the three original families on the generic recipe: maze 4/4, refraction 2/4 (4/4 at 3°), bouncing ball 0/4

Owner asked for the maze, ball-bouncing and refraction families through the same generic
runner (`generic_theme.py`), unchanged in method: Nano Banana first plate → ground plate →
deterministic final plate → abstract guide + hold → Omni edit with both plates, four draws,
trajectory gate. Two element kinds were needed because those families are not "coloured
blobs that move": **trail** (O-39's path dots: late-born markers of one hue, absent from the
first plate, stamped on the final plate with a Nano Banana sprite of one lit floor light —
the sprite's bright core is hole-filled after the hue cut) and **beam** (O-18's rays: never
asked of Nano Banana, which cannot place a line; removed from the first plate and drawn as a
glow along the abstract mask on both plates; gated by an end-state beam check — angle and far
end of the bright core of the ray's hue in the last frame vs the abstract, 2° / 80 px, because
the track gate skips thin objects).

**O-39 needed a layout rebuild.** Nano Banana simplified the 15×15 maze (wall IoU 0.72 vs the
abstract) and scattered unlit lights over the floor, so the lit route landed on walls. With
`layout="dark_walls"` the chosen plate is rebuilt on the abstract's exact dark mask from its
own textures (walls inpainted out of the floor, the plate's wall pixels where the masks agree,
its median wall colour elsewhere, a drop shadow, token and flag re-pasted), polished once by
Nano Banana, and kept only if wall IoU ≥ 0.90 (rebuilt 0.927, polished 0.916; polished
chosen). **Result 4/4 ACCEPT**: the lights come on in the abstract's order and the whole
route is lit at the end. The gate here is weak by construction — only the token, the flag and
the end colour count are measured, not the order of lighting — the eye confirmed draw 0.

**O-18: 4/4 within 3°, 2/4 within 2°.** Refracted beam measured at 1.0–2.9° error against the
3.8° answer (incident 6.9°); the far end 8–48 px off. First pass of the check measured the
whole red-fluorescent block (66° off): a natural beam is its bright core (V > 220, no
saturation floor), the block is not. With a 4° tolerance an unbent beam would pass, so 2°.
Draws 2 and 3 accepted; the beam's own instrument noise is about 1°.

**O-15: 0/4**, as with every abstract-guided attempt: the ball rebounds six times but off
different walls in a different order (3–5 of 6 waypoints, misses 180–700 px) and is still
moving at the end. This is the known result — O-15 only held under the composite
(photographic) guide of 2026-09-08, not the abstract guide the generic recipe uses.
Outputs `/tmp/omni_gen/{O-15/dek_rink,O-39/light_maze,O-18/laser_block}`; gallery: the
"Ten New Families" artifact, three sections appended.

---

## 2026-09-17 — real-omni-v3: three VIPE-grade stagings per family, and the first live plates

**What changed since the last entry.** Two separate defects were behind the owner's verdict on
the previous Omni videos ("not enough variations in background or objects and details"), and
they are fixed by different means.

**The diversity defect, counted.** The prior campaign's 201 delivered plans put **79% of scenes
on a table, desk or board**; 86% were a drafting, craft or studio interior; "drafting" appears
in 86 plans and "a wooden drafting table" verbatim in 15; **zero scenes were outdoors**, one was
a kitchen, one a sport. Its anti-repetition control was a **string-identity check on the
setting's NAME**, which 100 uniquely-worded inspection benches pass trivially. Prompt length was
never the problem — 166 words median — but composition was: **8.5% preservation tokens against
0.7% descriptive ones**, a named object subtype in **1 plan of 201**, construction features in 3,
use marks in 3 of 253 submitted prompts, a lighting direction in 1.
(`docs/real-omni-v3/research/prior-campaign-diagnosis.md`.)

**The fix, in three parts.** (1) `Element.detail` plus `Staging.setting/lighting/props/style/
motion_detail`, composed in the design brief's order. (2) **Three stagings per family**, not
three draws — Omni exposes no seed parameter at all, so a "seed" could never have been a
variant; the work unit is the (item, variant) pair, 500 × 3 = 1500. (3) `bench500_lint.py`,
which checks the **scene** and never the name: surface-noun caps, a 30/300 material cap,
archetype floors on the five axes the prior campaign scored ~zero on, and per-element
construction/use-mark/lighting requirements. Run against the old 13-family pilot it reports 78
errors.

**THE FIRST LIVE PLATES, G-8/00000, and the four defects they found.** Three runs against the
real API before anything scaled:

| run | change | plate candidates passing |
|---|---|---|
| 1 | rich prompt, container objects | **0/3** |
| 2 | + "fills the whole shape as one solid area … never a hollow outline, ring, frame or rim" | **0/3**, but 4 of 5 tracks improved to 2–15 px |
| 3 | + "that surface runs past all four edges", solid objects, marker split out with `min_area` | **4/4**, best candidate 0.9–3.3 px |

1. **Filled shapes came back hollow** — every shape a frame of the right colour round a
   background-coloured middle. `gate_first` wants a hue blob ≥ ¼ of the abstract area, so the
   green rectangle returned `inf` on 3 of 3.
2. **An open container is the same trap in different words.** My own detail clause said "seed
   trays holding compost level with the cell tops"; a container's interior IS the ground. The
   linter now warns on every container noun.
3. **"Filling the whole frame" was not enough** — the model built a raised seed bed with a
   timber surround and a concrete floor visible around it.
4. **One generic element swallowed a marker.** `match: "still"` bound three shapes of 10–18k px
   AND an 816 px red star sitting on one of them — a **27× area spread** — and the plate came
   back with no star, 239 px out.

Two further code defects surfaced the same way: a `match: "each"` element repeated its whole
clause once per bound track (≈700 words on G-8 for no added information, and four independent
edit operations where one would do), and an **unbound moving track is a prompt problem even
when the gates ignore it** — G-8 reads "track the movement with the green border", and the
border bound to nothing, so the plate has no border for the prompt to refer to.

**Prompt budget, researched not guessed.** `gemini-3-pro-image` rewards description (~300 words,
cap 400); `gemini-omni-1.1-flash` is explicitly anti-detail (~75 words, cap 120) because the
plates already carry appearance. What degrades a multi-instruction edit is **dependency between
clauses, not clause count** — ComplexBench-Edit measures parallel three-step 51.76 against
three-chain 17.54 — so extra words go INSIDE an existing operation, never into a new one. The
preservation lock is **bracketed**, once at the front and once at the end, because Google's edit
formula preserves last, fal's framework preserves first, and arXiv 2507.16240 measures attention
thinning over later clauses. (`docs/real-omni-v3/research/model-prompting-limits.md`.)

**Measured constraints that shaped every spec.** Only **20 of 100 families keep every hue across
all five samples**; the other 80 must bind `hue: null` with a motion-class match. **70 of 100
change their moving-object count between samples**, so elements must be written for the family's
rule rather than for sample 00000. The old 13-family pilot registry is wrong by this measure —
its G-8 spec binds two hues present in only 3 of 5 samples.

**Props are not free.** The claim that static scenery costs nothing because `gate_objects`
measures extras against the clip's own frame 0 is **refuted**: in `trajectory` mode that count is
never read (`score_clip.py:107-124`), and eleven other mechanisms reject on props — colour
collision at the end, track theft, seed poisoning, lingering, sprite contamination into the
answer frame, ground-removal failure, occlusion, `dark_walls` erasure, mark spill, plate-gate
confusion and motion. The positive budget has six conditions
(`docs/real-omni-v3/research/gates-rulebook.md` RULE 9.3).

**Infrastructure.** `api_key()` reads a `GOOGLE_API_KEYS_FILE` pool and picks by
`JOB_COMPLETION_INDEX`, so one process holds one key for its whole life and an interaction
resumes on the key that created it; job completions must stay a multiple of 5. All five stored
keys verified live against `gemini-3-pro-image`. `bench500_allocate.py` gives each family a
private, disjoint pool of settings by **augmenting-path matching** — the greedy version left 13
families with nothing while 96 settings went unused. `bench500_packets.py` writes one planning
packet per family. Artifacts: `docs/real-omni-v3/`, `k8s/job-natural-bench500-v3.yaml`,
commits `4f1d07b`..`ae4b358`.

**THE LIBRARY WAS 48 SLOTS SHORT, AND THE SHORTFALL WAS PROPORTION, NOT VOLUME.** The v1 merge
audit (`research/setting-library-audit.md`) computed a **ceiling of 252 of 300** assignable
slots from 360 settings — more settings than slots, in the wrong places. Six catalogues were
authored as six equal blocks of 60, but the family distribution over the 17 mechanic classes is
not uniform: CONTACT and ROUTE hold 120 settings against 60 slots while SELECT is 48 short, and
`appearance-transform` failed the 3× rule outright (17 settings, 21 slots), `optics` failed it
once the colour filter was applied. The merge also found **1 hard `domain_tag` collision**, 15
cosmetic-duplicate groups (32 settings staging one domain under different names) and 10
shared-apparatus groups, all resolved into exclusion groups of which a campaign may spend at
most one member. Colour supply is thin in exactly two hues, **cyan 253/360 and magenta 273/360**.
Batch 2 authored **75 further settings aimed only at the deficient classes** — 40 marking, 15
shape, 12 transform, 8 optics — and `setting-library-v2.json` merges to **435**. That closes it:
the allocator now assigns **300 of 435 with 0 families short and 135 in reserve**.

**Diversity is now the allocator's PRIMARY ordering key, and it was free.** Matching alone makes
the 300 settings pairwise distinct ACROSS families and says nothing about whether ONE family's
three differ from EACH OTHER — O-27 drew "Brickworks kiln-car stack" and "Garden wall brick
course", one 215 × 102.5 × 65 mm glazed brick staged twice. The within-family preference (object
head noun, then authoring-group prefix) rode UNDER the demand key, which was the wrong order:
the demand key is the least-constraining-value half of a heuristic that only protects a GREEDY
assignment, and this allocator is not one. The augmenting-path search is order-independent for
matching size, so it — not demand — is what delivers the 0-short guarantee. Measured on the real
inputs (435 settings, 100 families, `--pool 3`), demand-first and diversity-first both assign
**300 with 0 short**, and the variety differs: **7 families repeat an object head noun and 62
draw all three stagings from one authoring group under demand-first, against 4 and 44 under
diversity-first**. Same coverage, materially more variety, so diversity leads and demand stays as
the third key. Byte-identical `allocation.json` across two separate processes. Three smaller
defects fixed with it: `--pool` defaulted to 6 while the real run uses 3; the module's worked
example named the v1 library and omitted `--class-map`, so it did not reproduce the shipped
allocation; and the short-family check compared against a hardcoded 3, so at `--pool 2` every
family reported short.

**`bench500_assemble.py` verified, and it was silently lossy in two places.** The ideation →
registry join had never been run. Driven against a synthetic 100-family ideation set it behaves
as designed — a good set writes 100 families / 300 stagings that round-trip through
`bench500.load_specs` as 300 specs with variant ids A/B/C, and a duplicate `domain_tag`, a
family with 2 stagings, or a staging missing `motion` each refuse to write anything and exit 1.
Two defects were not visible from reading it: **two ideation files claiming one family** (a
repair file saved beside the original) took the earlier file's three stagings out of the campaign
through a plain dict assignment, with the family counts still looking right; and a staging with
**no `domain_tag` at all** fell back to its `key` and sat out the 300-way distinctness check
entirely — which is the one rule the assembler exists to enforce. Both now refuse. A malformed
JSON file refuses with a message instead of a traceback. `tests/test_bench500_assemble.py`,
10 cases, all asserting the output file's ABSENCE rather than the return code.
