# Model-Family Decision — VBVR-Natural (Component 3)

**Date:** 2026-08-27 · **Status:** decision, owner-approvable · **Supersedes:** the implicit "stay on Wan + Goal Force" default in `docs/natural-domain-transfer-plan.md`

Six scouts swept open-weight video, commercial video APIs, image editors, physics/motion-control mechanisms, the physics-benchmark evidence base, and licences. This document is the decision that falls out of their evidence. Every load-bearing number below is tagged VERIFIED (read from a primary source by a scout) or INFERRED.

---

## 1. Recommendation at a glance

| Stage | Chosen family + checkpoint | What it replaces | Decisive evidence | Licence verdict for a released benchmark | Cluster lane |
|---|---|---|---|---|---|
| **1. Plate / first-frame edit** | **Qwen-Image-Edit-2511 driven by a rendered structure channel** — `DiffSynth-Studio/Qwen-Image-Blockwise-ControlNet-Depth` (+ `-Canny`, `-Inpaint`), with `Qwen-Image-EliGen-V2` regional masks where object count must be pinned | The 2025 Nano Banana / imagegen-v1 prose-instruction pass | GEditBench v2 (arXiv:2603.28547, 16 models, human-aligned Elo): Qwen-Image-Edit-2511 Overall **1038**, tied with FLUX.2 [klein] 9B (1039) for best open source. And the reason to stop using prose at all: GPT Image 1.5 posts **IF 1260 (best by 134 Elo) with VC 846 (worst of 16)** — instruction-following and scene-preservation are anti-correlated over a text channel. VERIFIED | **Apache-2.0** on editor, ControlNets and the EliGen LoRA. Ship. No output clause, no attribution burden, no propagation | 48 GB (A6000 / L40S / A40) under DiffSynth; layer-by-layer offload reaches the 24 GB lane |
| **2. Natural GT video** | **NVIDIA Cosmos3-Nano (16B)** as the shipped different-family arm · **MAGI-1 4.5B** as the fast insurance arm · **Wan2.2-I2V-A14B + Goal Force retained as the control arm** | Wan2.2-I2V-A14B as the *sole* GT source | Physics-IQ Verified (arXiv:2606.18943) i2v: Cosmos3-Nano **30.3–31.2**, Wan 2.2 14B **32.2 ± 0.6**, Wan2.2-**TI2V-5B 27.7 ± 0.9** (the model under test, rank 10/12). The 30–34 band is one statistical tie (see §2.2). Cosmos wins on family independence, format and licence, not on physics. VERIFIED | Cosmos: **OpenMDW-1.1** — affirmatively disclaims outputs, global, no compete-training clause. Ship, with the attribution string **"Built on NVIDIA Cosmos"** and **no guardrail bypass** (bypass auto-terminates the licence — VERIFIED). MAGI-1: **Apache-2.0**. Wan+Goal Force: **Apache-2.0 + MIT** | Cosmos3-Nano: 48 GB lane *pending a VRAM/driver spike* (§5). MAGI-1 4.5B: 24 GB lane, runs on our existing image. Wan A14B: 24 GB CPU-offload (~75 min/clip) or 48 GB |
| **3. Motion / physics control** | **Exact-verifier best-of-N (primary)** · **5-frame analytic motion prefix (secondary)** · **Goal Force impulse ControlNet retained on the Wan arm** | "one seed and hope the physics prior lands on our answer" | Best-of-N is measured at **+4.1 to +14.5 pp** on Physics-IQ (Wan2.2 38.3→44.4 WMReward; Cosmos3-Super 43.8→48.9; MAGI-1 24B 30.2→38.6 and 50.01→64.50 GeoPhys). The best *model swap* available to us is **≤2 pp and sign-unstable.** Prefix conditioning: MAGI-1 **v2v 48.4 vs i2v 30.2** in the same family. VERIFIED | Our own code. GeoPhys is MIT-on-release but unreleased — we reimplement, and our verifier is *exact* rather than learned | CPU gates + whichever generation lane |

**The one-line summary:** move the shipped GT arm off Wan for **validity, format and licence** — it buys no measurable physics, and saying otherwise would be inventing a result. The largest real gain available is not a model at all; it is **best-of-N against the analytic answer we already hold**, which no published pipeline can do and we can.

---

## 2. Why, per stage

### 2.1 Stage 1 — plate / first-frame edit

**Top 3 (measured, GEditBench v2, March 2026 — the only current independent head-to-head):**

| Rank | Model | Overall | IF | VC (scene preservation) | Licence |
|---|---|---|---|---|---|
| — | Nano Banana Pro (`gemini-3-pro-image`) | **1096** | 1126 | **1108** | proprietary; SynthID on every pixel; "may not use the Services to develop models that compete" |
| 1 (ship) | **Qwen-Image-Edit-2511** | 1038 | 1095 | **972** | Apache-2.0 |
| 2 | FLUX.2 [klein] 9B | 1039 | 1083 | 1019 | FLUX.2-dev **Non-Commercial**; "may not use the Output to train… a model competitive with a FLUX [dev] Model" |
| 3 | Step1X-Edit v1.2 | 996 | 909 | 1067 | Apache-2.0, but 42–50 GB for one image, and its VC is the benchmark authors' **under-editing** signature |

**Why Qwen wins:** FLUX.2 [klein] 9B beats it by **1 Elo point**, inside any bootstrap CI — so the quality question is a tie, and the tiebreak is that only the Qwen stack is Apache-2.0 across editor, ControlNets and LoRA. It also runs in DiffSynth-Studio, the toolkit already driving WAN here, on the SDPA path with no apex and no flash-attn source build — the exact hazard that killed SeedVR2 on py3.11.

**Why the structure channel is the actual recommendation, not the model:** Qwen-Image-Edit-2511's own measured weakness is on our axis (**VC 972**, mid-pack — it drifts what you did not ask it to change, which is precisely what destroys an item-matched twin). We do not have to accept that, because we are not in the position the benchmark assumes: **we hold the exact geometry** — the VBVR latent state and the Blender scene. So the layout should enter as a rendered depth or canny map and per-entity masks, not as prose the model must reconstruct. This is also the only route that addresses the raceway defect directly: "blue dashes on flat grey" has no physical constraint in it because no text instruction was ever going to put one there; a depth map rendered from an actual grooved run with a rail forces the constraint into the pixels the video model sees.

**What would have to be true for the runner-up to win:** FLUX.2 [klein] 9B takes stage 1 if (a) counsel reads "may not use the Output to train, fine-tune or distill a model competitive with a FLUX [dev] Model" as not reaching a released benchmark that strangers will fine-tune on — and it is worth noting Bongard-RWR+ (ICLR 2026) *did* ship a publicly released Flux.1-dev-generated benchmark (VERIFIED) — **and** (b) a measured VC gap over Qwen appears on our own plates. Both are testable; neither is assumed.

**Where evidence is absent:** the ControlNet and EliGen adapters carry **no published adherence metric anywhere** — the cards are qualitative and trained on only 60k BLIP3o images. This is an unmeasured mechanism with a strong prior, and this project's record is that unmeasured mechanisms fail in ways nothing upstream predicts. It must be gated by our own silhouette-masked structure/identity instrument before any production run. Use **Nano Banana Pro as a ceiling probe** on the same plates — it converts a licence problem into a measurement asset, and Nano Banana 2's native 512-square is the only documented native-512 square generation in the field.

### 2.2 Stage 2 — natural GT video

**Physics-IQ Verified, i2v (the only instrument whose conditioning matches ours: one frame in, 5 s predicted, scored as motion-mask IoU against a real second take). VERIFIED, read off the leaderboard by two independent scouts:**

| Model | Score | Status for us |
|---|---|---|
| MiniMax H3 (FL2VA) | **39.8 ± 0.3** | Weights licence lists the **United States** among Excluded Territories — no grant at all. API is a separate, more permissive instrument (§4) |
| Cosmos3-Super-Image2Video (64B) | **39.5 ± 0.8** | NVIDIA's own card: "does not fit on a single smaller GPU"; needs 4–8 H100/H200 or a B200. We have no such lane |
| Grok Imagine Video 1.5 | 34.8 ± 0.6 | closed; consumer ToS requires prior permission to publicly share Output |
| HunyuanVideo 1.5 | 33.4 ± 0.8 | licence forbids distributing Output outside a territory excluding the EU/UK/Korea, and forbids using Output "to improve any other AI model" |
| **Wan 2.2 14B (incumbent)** | **32.2 ± 0.6** | Apache-2.0, ships, but Wan-family |
| CogVideoX-5B | 31.8 ± 1.5 | hard-locked 720×480 / 49 frames / 8 fps — cannot express our items |
| Kandinsky-WM-1.0-I2V-5s-PH | 30.8 ± 0.5 | MIT tag, 2B — but embeds the **HunyuanVideo VAE**, so the MIT claim is not clean (§7) |
| **Cosmos3-Nano (16B)** | **30.3 ± 0.6** (one scout read 31.2) | **the pick** |
| MAGI-1 24B | 30.2 ± 1.1 i2v / **48.4 ± 1.1 v2v** | Apache-2.0; the v2v column is the mechanism finding, not a number we can quote for i2v |
| **Wan2.2-TI2V-5B** | **27.7 ± 0.9** | **the model under test** |
| Sora 2 | 26.5 ± 0.8 | Videos API shuts down **2026-09-24**, and it scores *below the model it would be generating GT for* |

**The finding that governs this whole section: the feasible field is one statistical tie, and the benchmark cannot resolve it.** Physics-IQ Verified re-scored six models and moved Wan 2.2 from 1st to 3rd (Kendall τ = 0.46 against the original), with per-model σ of 0.5–1.8. The cleanest proof is Cosmos3-Nano vs Wan 2.2 14B: **Nano wins by +1.9 on the original scoring and loses by 1.9 on Verified.** Nothing under ~3 pp is real. So physics score cannot pick the winner and we should stop pretending it can.

**Top 3 for us, decided on what actually differs:**

1. **Cosmos3-Nano.** A genuinely independent pretrain (NVIDIA Mixture-of-Transformers, not the Alibaba DiT lineage that most of the 2026 open ecosystem forks from). **Native 1:1 aspect, native 24 fps, 5–400 frames** — the only candidate that covers our square 512–1024 px plates and our 40–209-frame items with zero crop, stretch or resample, a class of error this project has already been burnt by. OpenMDW-1.1 is the only licence in the survey that *affirmatively* addresses outputs: "This agreement does not impose any restrictions or obligations with respect to any use, modification, or sharing of any outputs generated by using the Model Materials" (VERIFIED) — strictly cleaner than Apache-2.0, which is merely silent. It also accepts **up to 5 conditioning frames**, which is the mechanism in §2.3.

   > **CORRECTED 2026-08-27, from the staged checkpoint itself.** Two claims in the paragraph
   > above were wrong as first written, both verified against
   > `/outputs/models/Cosmos3-Nano/` rather than the model card's prose:
   >
   > 1. **Native fps is 24, not 16.** `transformer/config.json` says `base_fps: 24`, all four
   >    inference examples in the card pass `"fps": "24"`, and its diffusers snippet ends
   >    `export_to_video(result.video, ..., fps=24)`. The string "16 fps" appears nowhere in
   >    the card. The error most likely came from the aspect-ratio list in the same sentence
   >    that supplies "Max number of frames = 5" — "16:9, 4:3, 1:1, 3:4, 9:16". `CosmosBackend`
   >    uses 24 (`NATIVE_FPS = 24`); this doc was the thing that was wrong.
   > 2. **The VAE is Wan's.** `vae/config.json` reads
   >    `"_class_name": "AutoencoderKLWan", "_name_or_path": "Wan-AI/Wan2.2-TI2V-5B-Diffusers"`.
   >    So Cosmos3-Nano decodes through the VAE of the model under test. The transformer tower
   >    is an independent NVIDIA pretrain and that is where the physics prior lives, but
   >    **"independent family" is a claim about the generator, not about the whole stack**, and
   >    the latent space and pixel decoder are shared with Wan2.2-TI2V-5B. This does not
   >    weaken §3's empirical discharge — which is per-item agreement between two arms, not an
   >    architectural assertion — but it must be stated on the dataset card, and
   >    `CosmosBackend.spec.notes` carries it into every clip's provenance so a run cannot
   >    lose it.
2. **MAGI-1 4.5B.** Apache-2.0. `python 3.10.12 / torch 2.4.0 / CUDA 12.4` — byte-identical to our base image. Runs in 24 GB. Arbitrary resolution, 720×720 default. This is the arm that produces a non-Wan number *this week* while the Cosmos environment spike runs. Caveat stated plainly: the MAGI numbers everyone will cite (48.4 v2v, 64.5 with BoN) come from a multiframe setting conditioned on **real preceding video**; in our i2v setting the 24B scores 30.2 and the 4.5B has no published standalone i2v number at all.
3. **Wan2.2-I2V-A14B + Goal Force, retained as the control arm.** Not demoted — see §6.

**What would have to be true for the runner-up to win:** MAGI-1 4.5B takes the shipped slot if the Cosmos environment spike fails (py3.13 / CUDA 12.8–13 against our py3.11 / cu124, plus a gated guardrail repo) *or* if Cosmos3-Nano's ~32 GB bf16 footprint does not in fact fit the 48 GB lane — scouts disagree here: one computes ~32 GB and says it fits an A6000/L40S, the other notes NVIDIA's recommended-hardware matrix lists H100 / RTX Pro 6000 / B200 for Nano and **omits A100 entirely.** That is the first thing to measure, not to argue about.

**Where evidence is absent, stated rather than ranked around:** LTX-2/2.5, Seedance 2.5, Kling 3.0, Veo 3.1 and Gemini Omni Flash have **no measured physics number on any of Physics-IQ, Physics-IQ Verified, VideoPhy-2 or WorldModelBench.** Arena ELO measures aesthetic preference, and Physics-IQ's own headline finding is that visual realism does not imply physical understanding. Several of them (Seedance's native 1:1 at 960×960, Kling's 1-second-step duration enum, Veo's `lastFrame`) have the *best format fit in the field* — and format fit is not evidence of physics. They are not ranked here because there is nothing to rank them on.

**One calibration everyone should internalise: Physics-IQ's ceiling is 100.0 (a real second take of the same experiment) and the best model on earth scores 39.8.** Every candidate, Wan included, reaches roughly one third of physical ground truth. Per-clip gating and best-of-N are not a crutch for a weak model that a better model will remove; they are permanently load-bearing.

### 2.3 Stage 3 — motion / physics control

**Ranked by measured effect size, which is the only honest ordering:**

1. **Exact-verifier best-of-N. +4.1 to +14.5 pp measured** (Wan2.2 38.3→44.4 WMReward; Cosmos3-Super 43.8→48.9; Sora 2 42.3→46.4; Cosmos3-Nano 40.2→43.8; MAGI-1 24B 30.2→38.6, and 50.01→64.50 with GeoPhys). Against a ≤2 pp, sign-unstable model swap, **test-time search beats model choice by 2–7×, and it composes with any base.** And we are in a strictly better position than any of those papers: GeoPhys and WMReward rerank on a *learned generic plausibility score*; we hold the analytic answer state for every item, so our verifier is **exact**. A rejection loop over N seeds gated on "does the final state equal the abstract twin's answer" dominates a learned physics reward. The structure/identity gate is already built; the dominoes item already passed every gate on seed 1.
2. **Analytic motion prefix instead of a bare plate.** Within one family, on one benchmark, MAGI-1 scores **v2v 48.4 vs i2v 30.2** — a motion prefix roughly doubles physical accuracy over a still. Cosmos3-Nano accepts up to 5 conditioning frames. We can render the first 5 frames from the stored latent state and the natural plate using the **Class-1 analytic sprite composite we already built** — the route the owner correctly called "exact but lifeless." Five lifeless frames is not a deliverable; it is a *boundary condition*, and lifelessness is irrelevant in a prefix that gets trimmed. This is the cheapest re-use of dead work available to us. It also attacks the raceway failure from the other side: five frames of a ball already rolling along a real track is a far stronger physical constraint than any static image of dashes on grey.
3. **Cause conditioning — Goal Force (retained) and PhyCo (probe only).** **PhyCo** (CVPR 2026, ControlNet on Cosmos-Predict2-2B) is the only released generator conditioning on **friction and restitution** as continuously dialable inputs, which is *exactly* the mechanism of the billiards failure — real friction contradicting the abstract frictionless 6-bounce rule, a failure Goal Force cannot address because it gives you an impulse but not the medium it acts through. PhyCo also holds the only head-to-head force-adherence number in the literature: **15.2° mean force-direction angular error vs Force Prompting's 40.5°**. But its code, weights *and* simulator are **CC BY-NC 4.0** (VERIFIED from the raw LICENSE files), so it cannot ship. Run it as a friction/restitution **ceiling probe**; the shippable version is a clean-room retrain (§5, phase 5).

**What would have to be true for a different mechanism to win:** endpoint (first+**last**-frame) conditioning would beat all of the above, because it turns "did the prior land on our answer" into "did it interpolate faithfully between two frames we control" — and we can render the answer frame analytically. Three commercial models expose it (MiniMax H3 `end_image_url`, Kling v3, Seedance 2.5) plus Veo's native `lastFrame`. **No shippable open-weight model in the survey exposes a terminal-frame condition.** That asymmetry is the single most valuable thing this survey found and it is currently unexploitable in the shipped arm — see §7.

**Explicitly closed:** trajectory/point-track control (PhysCtrl, PhysisForcing, Go-with-the-Track) is the copy-this-motion surface the thesis rejects, and we already measured 2/50 acceptance on the VACE-Fun full-frame arm. WASD/game-action control (Matrix-Game 2.0) cannot express "strike this ball at this angle" and is Wan-derived besides. Text-entry pipelines (PhysVid, PSIVG) cannot take our plate at all. StreamForce and PhyParam are unreleased **and built on Wan2.2-TI2V-5B, literally the model under test** — keep StreamForce's four-channel masked force tensor `(mask, magnitude, cos θ, sin θ)` as the reference encoding if we build our own.

---

## 3. The validity argument

**The rule:** GT must not come from the model under test, Wan2.2-TI2V-5B, or the accepted GT is by construction the evaluated family's easiest mode.

**Three facts sharpen the rule rather than dissolve it.**

1. Our current GT generator is **Wan2.2-I2V-A14B**, not TI2V-5B — a 27B MoE sibling, listed as a *separate* entry on Physics-IQ Verified precisely because it is a different model (32.2 vs 27.7). So the violation was never "GT from the model under test" literally; it was **shared-prior dependence**: same pretraining lineage, same VAE family, same failure modes.
2. The validity objection and the quality objection now point the same way, which is new. At **27.7, Wan2.2-TI2V-5B is the weakest physics engine among all models we could run**, and its deficit to the feasible alternatives is above the ~3 pp noise floor. A different-family GT arm is no longer only a methodological nicety.
3. But moving to Cosmos buys **validity, format and licence — not measured physics.** Cosmos3-Nano (30.3) is inside the same tie band as Wan 2.2 14B (32.2). Anyone who reads this document as "we upgraded the generator" has misread it.

**How the choice discharges the rule:** by running **both arms on the same items with the same exact verifier** and reporting per-item agreement. Family independence is not established by asserting that Cosmos is a different vendor; it is established by showing that the natural bench scores the same whether its GT came from a Wan-lineage generator or an NVIDIA-lineage one. If the two disagree per-item, we have found a shared-prior artefact and we report it. If they agree, the shared-prior dependence is *bounded empirically* and both arms are usable. This arm runs regardless of which family wins (§6).

**The caveat the paper carries under the new choice**, to be written into the dataset card verbatim rather than buried in a limitations paragraph:

> The natural-domain ground-truth clips are **model-generated, not filmed.** Every accepted clip passes an analytic final-state check derived from the stored VBVR latent state — answer preservation is by construction, not estimated from pixels — plus a silhouette-masked structure/identity gate. GT was generated by **two independent model families** (NVIDIA Cosmos 3 and Wan 2.2 + Goal Force) and per-item agreement between them is reported. Ground truth was **not** generated by any Wan2.2-TI2V checkpoint. Scores are not comparable across visual domains; each is anchored to its own measured floor and ceiling. On Physics-IQ, the strongest video generator measured reaches ~40% of the score a real repeat take achieves, so these clips are physically plausible *as gated*, not physically correct in general.

---

## 4. Licence traffic light

**The filter that does the work.** A released benchmark is redistributed pixels that strangers will train on. So the binding test is not "may we generate this?" — nearly every vendor grants that — but **"does anything follow the video into a stranger's hands?"** Four clause-types fail that test, and output-*ownership* clauses, which everyone reads first, discriminate between almost nothing.

### 🟢 GREEN — ship GT/plates from these

| Family | Licence | Operative clause | Obligation on us |
|---|---|---|---|
| **NVIDIA Cosmos 3 / Cosmos-Predict / Cosmos-Transfer** | OpenMDW-1.1 | "does not impose any restrictions or obligations with respect to any use, modification, or sharing of any **outputs**"; commercial + non-commercial; global | Attribution: **"Built on NVIDIA Cosmos"** on a related page/doc. **Do not bypass or disable the safety guardrail** — bypass auto-terminates the licence. Request access to the gated `nvidia/Cosmos-1.0-Guardrail` repo rather than passing `enable_safety_checker=False` |
| **Qwen-Image-Edit-2511 + Blockwise ControlNets + EliGen-V2** | Apache-2.0 | no output clause | none on outputs |
| **Wan2.2 (all) / Wan2.1-VACE** | Apache-2.0 | "We claim no rights over the your generated contents" | none on outputs |
| **Goal Force ControlNet** | MIT | none | notice only if we redistribute the code |
| **MAGI-1 (24B / 4.5B / distills)** | Apache-2.0 | no output clause | none |
| **LongCat-Video, Step-Video-TI2V, Open-Sora v2** | MIT / MIT / Apache-2.0 | none | none — but all three are unmeasured on physics |

### 🟡 AMBER — usable, caveat goes in the dataset card

- **FLUX.2 / FLUX.1 Kontext [dev]** — outputs are expressly commercial-OK ("You may use Output for any purpose"), but: *"You may not use the Output to train, fine-tune or distill a model that is competitive with the FLUX.1 [dev] Model."* That covenant travels with the pixels into the hands of every downstream fine-tuner. Precedent exists both ways (Bongard-RWR+ shipped a Flux.1-dev benchmark at ICLR 2026). FLUX.2's own licence text is **gated (401)** — the clause above was verified only for FLUX.1.
- **LTX-2.x** — "Licensor claims no rights in the Output" (§5), but §6 mandates preserving any watermark / latent disclosure on pain of revocation, §1.5 sweeps anyone who trains on our outputs into "Derivatives of LTX-2.x", and §2.2 restricts a ≥$10M-revenue entity to non-production R&D. Three live ambiguities and no physics number — not worth resolving.
- **CogVideoX / Stability** — output-permissive ("IP rights of the generated content belong to the user"), gates bind model use not our users. Format-disqualified anyway.
- **Kandinsky-WM-1.0** — MIT *tag*, but the stack embeds the **HunyuanVideo VAE** and Qwen2.5-VL, whose licences are not MIT and are not restated on the card. Amber until provenance is read, not green.

### 🔴 RED — probe only, never ship a pixel

- **Google Veo 3.1 / Gemini Omni Flash / Nano Banana Pro** — Google is the *only* vendor with an affirmative right to **publish benchmark results** (Cloud SST §7, conditional on replication info + reciprocity — worth remembering for the paper regardless of GT choice). But "You may not use the Services to develop models that compete with the Services" plus mandatory SynthID on every pixel makes the shipped artefact untenable. Note also: **Veo 4 does not exist**, and Google's frontier video model is Omni Flash (I2V arena 1180 vs Veo 3.1's 1085) — but both are 16:9/9:16 only, so both letterbox our square plates, and neither has a physics number.
- **Runway (Gen-4.5, Aleph 2.0)** — §5(viii) forbids using the Services "including… Outputs" to "create, train, develop, or improve similar or competitive products or services", directly or **indirectly**. Purpose restriction, not a pricing tier; money does not fix it. One ceiling-probe clip of Aleph 2.0 on the raceway plate, output stays in the lab.
- **MiniMax H3 weights** — the community licence's Excluded Territories name **the United States**; a US lab has no grant to use the weights. *The API is a different instrument*: MiniMax's platform ToS grants output ownership with **no compete-training clause and no benchmark clause** — the best position in the closed set, and the only closed model whose physics (39.8) resolvably beats our incumbent. Permissive *by silence*, not by clause; that is a 10-minute counsel read, not a plan rewrite. **Route direct to `platform.minimax.io`** — going through fal (§13(a)) or Runway (§5(viii)) re-imports a compete-training prohibition its own terms do not impose.
- **OpenAI Sora 2, Kling, Seedance/BytePlus** — ToS unreadable in this pass (403 / HTTP 446 / clauses deferred to unpublished service-specific terms). **An unreadable ToS is blocking, not permissive.** Sora is moot anyway: the Videos API and every `sora-2*` alias shut down **2026-09-24**, replacement column blank.
- **PhyCo (code + weights + sim)** — CC BY-NC 4.0. Probe and method-development only.

### ⚫ BLACK — do not even probe

- **Luma Ray** — §3.4(g) forbids "publish benchmarks or performance information about the Services", and §4.7(g) forbids using Output to "create, **test**, train, or otherwise develop any artificial intelligence or machine learning models." The word *test* forecloses even a private, never-published probe. Publishing what we learned **is** the deliverable. Close the file.
- **HunyuanVideo / HunyuanVideo-1.5** — §5(c): Output may not be used, reproduced, distributed or displayed outside a Territory **excluding the EU, UK and South Korea**; §5(b) forbids using Output "to improve any other AI model." Verified identically in v1 and v1.5, so this is family-wide, not a legacy quirk. Widely misreported as Apache-2.0 — it is not.

### 🚨 Immediate action — Editto is running right now and cannot ship

**Editto / Ditto-1M is CC BY-NC-SA 4.0** on the repo, the weights *and* the dataset (VERIFIED on all three), plus "provided for academic research purposes only." NonCommercial would bar industrial labs from using our benchmark; ShareAlike would force the benchmark itself under copyleft. Whether ShareAlike legally reaches model *outputs* is genuinely unsettled — which is exactly why it must not be load-bearing under a public release we cannot recall. **Editto stays valid for method development** (proving sim2real restyle preserves the task); it cannot produce shipped pixels. Decide this before more GPU hours accrue against unreleasable output.

**Safe harbour if quality ever forces us onto a restricted family:** WorldModelBench ships prompts and initial frames plus an eval script and **no generated video at all.** We can release plates, abstract twins, the eval layer and the generation recipe, and let users generate GT themselves. Upstream is clean either way — VBVR itself is Apache-2.0, so nothing copyleft propagates from the source benchmark.

---

## 5. Migration plan

### What survives a family switch untouched

- **The gates.** They are family-agnostic CPU readouts that only see MP4s — silhouette-masked identity, saturation-aware colour, SSIM compared at the **smaller** native resolution. Zero change. This is the single best architectural decision already in the pipeline and it is why a family switch is affordable at all.
- **The per-family input dirs** — plate and layout survive as-is.
- **The `run_ccnf_smoke.py` shell** — per-family loop, seed handling, output naming, gate invocation, manifest writing. Survives.
- **The analytic answer-state reconstruction** in the v3 Blender renderer. Survives, and becomes *more* important: it is the exact verifier and the source of the prefix/answer frames.

### What needs a new adapter

The seam to cut is the model call, which today is `ModelConfig` paths pinned to the PVC inside the vendored goal-force DiffSynth fork. Introduce a backend protocol:

```
Backend.generate(plate_png, prefix_frames|None, prompt, seed, num_frames, size) -> mp4_path
```

- `GoalForceWanBackend` — wraps today's call; consumes the existing **force CSVs**, which become one backend's private input rather than a pipeline-level concept.
- `CosmosBackend` — `Cosmos3OmniPipeline` via diffusers; takes 1 or up to 5 conditioning frames; set aspect 1:1, fps 24, frame count from the bench item.
- `MagiBackend` — `--mode i2v --image_path`; frame counts quantised to 24-frame chunks (our 40–209 range maps to 2–9 chunks; record the trim).

Two new renderers, both fed by the stored latent state, both small:
- `render_prefix_frames(item, plate, n=5)` — the Class-1 analytic sprite composite, trimmed to 5 frames.
- `render_answer_frame(item, plate)` — the terminal state, for the exact verifier now and for endpoint conditioning if a shippable model ever exposes it.

Plus `select_best_of_n(candidates, item)` — exact final-state check first, then the existing structure/identity gate, then a naturalness tiebreak.

### Weights to stage on the PVC

| Repo id | Approx. size | For |
|---|---|---|
| `nvidia/Cosmos3-Nano` | ~32 GB bf16 (bf16 **only** — FP8/FP16 unsupported) | shipped GT arm |
| `nvidia/Cosmos3-Edge` | ~8 GB bf16 | 24 GB-lane volume / cheap N; unmeasured physics, so draft-only |
| `nvidia/Cosmos-1.0-Guardrail` | small, **gated** | required by the generator; request access, do not disable |
| `sand-ai/MAGI-1` (4.5B + 4.5B-distill) | ~9 GB + distill | fast non-Wan arm |
| `Qwen/Qwen-Image-Edit-2511` | ~40 GB bf16 (20B) | plates |
| `DiffSynth-Studio/Qwen-Image-Blockwise-ControlNet-{Depth,Canny,Inpaint}` | ~2 GB each (1B) | plate structure channel |
| `DiffSynth-Studio/Qwen-Image-EliGen-V2` | ~0.4 GB (0.2B) | per-entity masks |
| *(retained)* `Wan-AI/Wan2.2-I2V-A14B` + goal-force ControlNet | already staged | control arm |

### Environment risks and mitigations

| Risk | Detail | Mitigation |
|---|---|---|
| **Cosmos version jump** | NVIDIA specifies **Python 3.13 + CUDA 13 (12.8 min)** against our `pytorch/pytorch:2.4.0-cuda12.4-cudnn9-devel` base. This is a *larger* jump than the one that killed SeedVR2 | Separate container image; `uv venv --python 3.13` (uv manages the interpreter, so py3.11 in the base image is not the blocker); check the **node driver version first** — cu128 needs ~570+; fall back to `uv pip install --torch-backend=cu126`. Time-box the spike to one day |
| **Cosmos VRAM / lane** | Scouts disagree: ~32 GB bf16 "fits a 48 GB card" vs NVIDIA's matrix listing H100 / RTX Pro 6000 / B200 for Nano with **A100 absent** | Measure it. One 189-frame 480p 1:1 clip on an A6000 or L40S. If it OOMs, try Edge 4B for volume and Nano on a contended A100 for the shipped set |
| **Cosmos guardrail** | Gated repo; one scout notes it can be disabled with `enable_safety_checker=False`, another notes **bypassing a guardrail auto-terminates the OpenMDW licence** | **Do not disable it.** Request repo access. If access is refused, Cosmos is not shippable and MAGI-1 takes the slot |
| **apex / flash-attn** | The SeedVR2 failure class | Cosmos defaults to PyTorch SDPA (no apex, no flash-attn source build). MAGI's MagiAttention is Hopper-only and explicitly "not necessary" elsewhere. Qwen/DiffSynth is SDPA. **None of the recommended stack requires a source build** — this was a selection criterion, not a coincidence |
| **MAGI-1** | none material | `python 3.10.12 / torch 2.4.0 / CUDA 12.4` — our exact base image; a prebuilt `sandai/magi:latest` also exists |

### Order of work — fastest first number first

| Phase | Work | Lane | First number |
|---|---|---|---|
| **0 (today, no new deps)** | Build `select_best_of_n` with the exact final-state check on top of the **existing** Goal Force arm. Re-run dominoes / billiards / raceway at N=1 vs N=8 | existing | **Accept rate vs N.** This is the largest measured lever in the whole survey and it costs no new model, no new image, no new licence |
| **1 (day 0–1)** | Re-render the raceway plate with `Qwen-Image-Blockwise-ControlNet-Depth` from a depth map of an actual grooved run with a rail; regenerate 5 seeds on the unchanged Goal Force arm | 48 GB | **Is raceway a plate defect or a model defect?** T2VPhysBench's prompt-hint ablation says prompting will not fix it, so the answer is almost certainly "plate" — but it is one afternoon to know |
| **2 (day 1–3)** | `MagiBackend` on the existing image, 4.5B, 720×720, 24 GB lane | 24 GB | **First non-Wan GT number**, on our own five families |
| **3 (week 1)** | Cosmos environment spike → `CosmosBackend`, native 1:1 / 24 fps / native frame count | 48 GB (spike) | **Shipped different-family arm.** Paired against the Wan arm on identical items |
| **4 (week 1–2)** | `render_prefix_frames`; A/B plate-only vs 5-frame prefix on Cosmos, same seeds | 48 GB | **Does a motion prefix fix billiards?** MAGI's v2v/i2v gap predicts yes |
| **5 (week 3+, optional)** | Clean-room retrain of a PhyCo-style property-map ControlNet (friction / restitution / force) on Cosmos-Predict2.5 or Cosmos 3, trained on **our own** Blender sim data — we uniquely know the ground-truth friction, restitution and impulse for every item | 4×H100-class for training | The only route to a **shippable** friction/restitution knob. ~4×H100 at ~45 GB/GPU per PhyCo's own training config |

---

## 6. What we keep

**Goal Force on Wan2.2-I2V-A14B stays, and not as a consolation prize.**

- It is the **only force-impulse conditioning surface that exists** on a top-tier open base with released weights and a shippable licence (MIT ControlNet over Apache-2.0 base). Nothing in the commercial lane offers force or action conditioning at all; the only genuine trajectory control found anywhere was legacy Kling v1.6's `dynamic_masks`, which is the copy-this-motion surface we reject and was dropped in v3.
- Its **goal-force channel** is uniquely aligned with our task: we know the required final state and can specify it directly rather than solving for the impulse that produces it. That is why dominoes passed on seed 1.
- On the only independent 2026 physics audit, **nothing open-weight beats Wan 2.2.** Every recommendation in this document trades measured physics for validity, format and licence. That trade should be made deliberately, not in the belief that a better generator is out there.
- Licence-wise it is the cleanest stack in the audit and needs no counsel read.

**Qwen also stays**, notwithstanding the owner freeing us from it — because the constraint that made Wan a problem does not apply here. Qwen-Image-Edit is an image editor, not the model under test, and it produces the *input* the model under test consumes, not the ground truth it is scored against. There is no validity argument against it, and at Apache-2.0 with a 1 Elo deficit to the best open editor there is no quality argument either.

**The arms that must run regardless:**

1. **The paired two-family GT arm** — Cosmos (or MAGI) vs Wan+Goal Force, same items, same seeds where seeds are meaningful, same exact verifier, per-item agreement reported. This exists precisely to break the shared-prior dependence and it is not optional; without it the different-family claim is an assertion.
2. **The recolour control arm** and a **T3 predicted-null family (`O-8`)** — already identified as gaps in the plan. Without both, a uniform shift cannot be told from a pipeline artefact.
3. **A ceiling probe on ~20 items** through the best measured model we may legally probe (MiniMax H3 direct, or Grok Imagine 1.5), first-frame-only and with `end_image_url` where available, `prompt_expansion_mode: disabled`, fixed seed. ~$20 and one afternoon. This tells us whether our failures are model-capability failures or scene-specification failures — the most decision-relevant question we can buy cheaply.
4. **Abstract-only negative controls** for the ~66 intrinsically-abstract families, unchanged.

---

## 7. Open questions and cheap probes

| # | Question | Why it matters | The measurement that settles it |
|---|---|---|---|
| 1 | **Does Cosmos3-Nano fit a 48 GB card?** Scouts disagree (~32 GB computed vs NVIDIA's matrix omitting A100) | Decides whether the shipped arm lives outside the contended A100 quota | One 189-frame 480p 1:1 generation on an A6000/L40S. Record peak VRAM and wall-clock. **Do this first — it gates phase 3** |
| 2 | **Do the Nautilus node drivers support cu128?** | Cosmos's py3.13/CUDA-13 stack is the only serious env risk in the plan | `nvidia-smi` on the target nodes; if <570, pin `--torch-backend=cu126` and re-test |
| 3 | **Is the Cosmos guardrail obtainable?** | Bypassing it terminates the OpenMDW licence, so "just disable it" is not available to a shipping arm | Request access to `nvidia/Cosmos-1.0-Guardrail`. If refused within a week, MAGI-1 takes the shipped slot |
| 4 | **Does best-of-N with the exact verifier actually lift accept rate, and how fast?** | It is the largest measured lever in the survey and the cheapest to test | Accept rate at N ∈ {1,2,4,8,16} on the three current items, existing Goal Force arm. **Zero new dependencies — run it today** |
| 5 | **Is raceway a plate defect?** | Determines whether stage 1 or stage 2 owns the failure | Depth-conditioned plate re-render, 5 seeds, unchanged generator. Prediction: fixed. T2VPhysBench shows detailed physical hints do *not* reduce violations, so a prompt fix is predicted to fail — run that as the control |
| 6 | **Does a 5-frame analytic prefix fix billiards?** | The mechanism bet of the whole plan | Paired A/B on Cosmos: plate-only vs 5-frame prefix, identical seeds, identical gates. MAGI's v2v 48.4 / i2v 30.2 predicts a large effect |
| 7 | **Can Kandinsky-WM-PH generate square, and is its MIT tag clean?** | A 2B MIT model at 30.8 would be ~7× cheaper per sample than anything else here, which converts directly into more N | (a) Pass `height=width=768` to the diffusers pipeline and look at the output. (b) Read the component licences of the embedded HunyuanVideo VAE — if Tencent terms attach, the MIT tag is not shippable |
| 8 | **Does the depth/canny structure channel actually hold our layouts?** | It carries **no published adherence number anywhere** and is trained on only 60k images | Run the existing silhouette-masked structure/identity gate over 20 plates, prose-only vs depth-conditioned. Report gate pass rate and per-object centroid error |
| 9 | **Does MiniMax's API ToS permit shipping GT in a released dataset?** | It is the only closed model whose physics resolvably beats our incumbent (39.8 vs 27.7), and its terms are the only closed ones with no compete clause and no benchmark clause | 10-minute counsel read of `platform.minimax.io/protocol/terms-of-service` (the raw page is a JS SPA — read it in a browser, not a fetch). Also generate one test clip and check for an AIGC watermark |
| 10 | **Is the Physics-IQ "MiniMax H3 FL2VA" row an i2v score or a first-and-last-frame score?** | If a last frame was supplied, 39.8 is not a clean i2v number — but it is then a direct measurement of exactly the capability we want | Read the Physics-IQ Verified paper's protocol appendix, or email the authors |
| 11 | **Can we buy terminal-frame conditioning on a shippable open model?** | Endpoint conditioning turns a correctness gamble into an interpolation problem, and no green-lit family exposes it | Two cheap probes: (a) does Cosmos3's 5-frame video conditioning accept non-contiguous frames, i.e. can frame 5 be the answer state? (b) how expensive is a last-frame LoRA on Cosmos trained on our own analytic pairs? |
| 12 | **Do the occlusion families need to be dropped or restaged?** | WRBench (9,600 videos, 23 models, 4 control paradigms) found *every* system resumes a returning target in the state it was abandoned, and that this survives "control paradigms, model families, and increments of scale"; IntPhys 2 puts most models at chance on permanence | Score our occlusion items on GT from both families. If both fail identically, restage so the answer object is never fully occluded, or ship them as predicted-fail controls |
| 13 | **Do structured prompts buy anything for free?** | Physics-IQ Verified showed six-field SETUP/SCENE/ACTION/CAM/STYLE/SCOPE prompts (where SCOPE states that only the described setup and actions occur) raised scores across most models | Paired A/B on 20 items, prose vs six-field, same seeds. Zero cost |

---

### The three things to take away

1. **Model choice is the weak lever.** The feasible field is one statistical tie with a ~3 pp resolution floor, and the best swap available to us is ≤2 pp and sign-unstable. **Test-time search against our exact analytic verifier is worth 2–7× more, composes with any base, and is half-built.** Spend the effort on N and on the gate, not on the checkpoint.
2. **We move off Wan for validity, format and licence — and we should say so in those words.** Cosmos3-Nano is a genuinely independent pretrain with native 1:1 / 24 fps / 5–400 frames and the only licence in the field that affirmatively frees generated outputs. It does not generate better physics than Wan, and claiming it does would manufacture exactly the kind of false finding this project has already produced twice.
3. **Editto is generating pixels right now that we cannot legally release.** CC BY-NC-SA on the repo, the weights and the dataset. Keep it for method development; regenerate the shipped GT from a green-lit family. Decide today, not after the run.