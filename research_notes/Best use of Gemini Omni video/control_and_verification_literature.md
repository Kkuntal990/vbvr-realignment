# Controllable synthetic ground-truth video from API-only frontier generators (Veo 3/3.1, Gemini Omni, Sora 2, Kling, Runway, Luma): control, data engines, verification, failure modes (2024–2026 literature)

Scope note: "API-applicable" = usable with images/videos/text only, no weights, latents or noise access. Anything that needs weights, latents, noise schedules or fine-tuning is labelled **[OPEN WEIGHTS]**; it cannot be applied to `gemini-omni-1.1-flash`, but it is included where its *design* can be copied at the pixel level. Items labelled *(practitioner source)* come from vendor-adjacent blogs or help centres, not peer-reviewed work; treat them as lower confidence.

## Q1. Trajectory and motion control with closed models: guide-video editing, first/last frame, visual prompting, reference-to-video, and "crude animation, then realify". Which works best, with numbers?

### Takeaway
There is no published, quantified trajectory-control benchmark for any closed API model. The strongest quantified closed-model evidence is **VIPE** (Google DeepMind, Jul 2026). It shows that making the *input image photorealistic* raises Omni Flash and Veo 3.1 accuracy on a physics-trajectory task by 11–18 pp. It also beats 20-sample self-consistency, and abstract inputs make objects "randomly appear, disappear, or change shape". That is the mechanism behind the team's 4/5 "photographic composite guide". The best-measured "crude animation, then realify" method, Time-to-Move, needs noise-level access [OPEN WEIGHTS]. On an API, a photographic cut-and-drag composite fed to a video editor is its closest analogue. That analogue is untested in the literature beyond the team's own run.

### Cited Findings

**Gemini Omni: what the API exposes**
- `gemini-omni-1.1-flash` modes include text-to-video, image-to-video, edit and extend. Limits: up to 3 reference images, uploaded video for editing ≤10 s, output 360p/720p/1080p/4K (upscaled), 16:9 or 9:16. System instructions, temperature and **negative prompts are unsupported**, and so is multi-video referencing. Google's editing guidance: "Simple, focused prompts work best—overly detailed instructions can trigger unintended modifications." The docs list no seed parameter. — [Gemini API docs: Omni](https://ai.google.dev/gemini-api/docs/omni)
- Omni 1.1 Flash added first- and last-frame specification, **video references of up to 3 s**, scene extension that reads 10 s of prior context (was 1 s) up to 40 s total, and a **360p draft mode "up to 60% faster and at a third of the cost"** of 720p. — [Google blog: Build with Gemini Omni 1.1 Flash](https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-omni-1-1-flash/)
- DeepMind's model page lists motion transfer ("Apply the pose and motion from input video to provided character"), style and material transfer, sketch inputs, and first/last frame control. Its claims are qualitative ("leading results" on editing preference and instruction following; tied on VBench I2V). It publishes no numbers on trajectory accuracy or object-count fidelity. — [Google DeepMind: Gemini Omni](https://deepmind.google/models/gemini-omni/)
- Launched at Google I/O on 19 May 2026 as an any-to-any model. Per Google, "A first frame becomes the literal opening of your video, while reference images guide style and feel without appearing verbatim." — [Google blog: Introducing Gemini Omni](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-omni/)

**Visual prompt engineering: realism of the input image (closed models, quantified)**
- **VIPE** (Geirhos, Wiedemer, Kim, Jaini et al., arXiv 2607.25537) tested Veo 3.1, Wan 2.2 and **Omni Flash**. On VPCT, a ball-and-ramp task ("where does the ball land?"), turning the abstract sketch into a photorealistic image raised **Veo 3.1 from 41.3% to 59.3%** (+18 pp), **Omni Flash from 56.3% to 67.5%**, and Wan 2.2 TI2V from about 33% to about 42%. — [VIPE, arXiv 2607.25537 (HTML)](https://arxiv.org/html/2607.25537)
- In VIPE, one realistic visual variant (59.3%) beat **self-consistency over 20 runs** (41.3% to 50.0%), and the two combined reached 68.0%. Automated VIPE cut errors by about 20% to over 75% across six reasoning tasks (Maze, RushHour, Connect-the-Dots and others). — [VIPE](https://arxiv.org/html/2607.25537)
- VIPE mechanism: an ablation with 3D but unnatural textures showed "3D alone is insufficient and it is indeed visual realism that drives the performance improvement". Abstract inputs cause poor scene consistency: "objects tend to randomly appear, disappear, or change shape in abstract settings". Human-rated scene consistency rose **0% (synthetic) → 11% (basic geometry) → 24% (added objects) → 59% (realistic background)**. — [VIPE](https://arxiv.org/html/2607.25537)
- VIPE's realistic images came from **Nano Banana Pro, best of m=5, filtered by Gemini 3.1 Pro**. Humans confirmed the task logic survived the edit. The gain did *not* carry over to native image-generation models used as the reasoner. — [VIPE](https://arxiv.org/html/2607.25537)
- Veo 3, zero-shot (Wiedemer et al., arXiv 2509.20328): the prompt was a first frame plus text, producing 8 s, 720p, 24 fps video. Findings:
  - Pass@1 between the best and worst prompt wording differed by **40 pp (shapes) and 64 pp (random patterns)** on visual symmetry.
  - A green background beat a white one for segmentation (0.74 vs 0.66 mIoU, pass@10).
  - The paper used the phrases "Static camera perspective, no zoom or pan" / "Static camera, no pan, no zoom, no dolly" to suppress camera motion, yet documents camera movement and background animation despite them.
  - — [Video models are zero-shot learners and reasoners (HTML)](https://arxiv.org/html/2509.20328v2); [project page](https://video-zero-shot.github.io/)
- Same paper: on 5×5 mazes Veo 3 reached **78% pass@10 vs Veo 2's 14%**. Pass@k rose from k=1 to k=10 "with no plateau observed". — [arXiv 2509.20328](https://arxiv.org/html/2509.20328v2); [Simon Willison summary](https://simonwillison.net/2025/Sep/27/video-models-are-zero-shot-learners-and-reasoners/). *Extraction caveat: one tool summary also gave "14% pass@1" for Veo 3. That figure could not be separated from Veo 2's 14% and should not be quoted.*
- Drawn annotations (arrows, circles, labels) on the first frame: practitioner guides say Veo 3/3.1 reads arrows as motion paths and "typically removes annotation elements during the first few frames". — *(practitioner source)* [Scenario: Spatial prompting with Veo 3](https://help.scenario.com/en/articles/spatial-prompting-for-videos-generation/). No peer-reviewed accuracy numbers were found.

**First/last frame and reference-to-video (closed)**
- Veo 3.1's official prompting guide covers:
  - First and Last Frame, which it presents mainly for camera transitions.
  - "Ingredients to Video" reference images (character, setting, style or object; up to 3 in its example).
  - Add/remove object, which "currently utilizes Veo 2" and generates no audio.
  - Timestamp prompting (`[00:00-00:02] …`).
  - Positive phrasing instead of negation ("a desolate landscape with no buildings" rather than "no man-made structures").
  - Clips of 4, 6 or 8 s. There is no guidance on object counts or static cameras.
  - — [Google Cloud: Ultimate prompting guide for Veo 3.1](https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-veo-3-1); [Google Developers blog: Veo 3.1 in the Gemini API](https://developers.googleblog.com/introducing-veo-3-1-and-new-creative-capabilities-in-the-gemini-api/)
- Practitioner report: Veo 3.1 "respects the first frame strongly but treats the last frame as a guide rather than a hard constraint", and endpoint adherence is tighter on 4 s clips than on 8 s. — *(practitioner source, unverified)* [DEV Community Veo 3.1 developer guide](https://dev.to/akaranjkar08/veo-31-developer-guide-timestamp-prompting-multi-shot-video-and-full-api-june-2026-3l5i)

**Explicit trajectory control on closed APIs**
- **Kling Motion Brush**:
  - Up to **six independently animated elements**, each with its own path.
  - A "static brush" locks the background.
  - "If the starting point of the trajectory curve is within the selected area, the endpoint is expected to be the element's position at the end of the video."
  - — [Kling: Motion Brush quickstart](https://kling.ai/quickstart/how-to-animate-image-parts)
- Kling motion-control APIs (v2.6/3.0) take trajectory lists and reference videos. They are aimed mainly at character motion transfer from 3–30 s clips. — [Kling API docs: Motion Control](https://kling.ai/document-api/api/video/motion-control); [fal: Kling v2.6 motion control](https://fal.ai/models/fal-ai/kling-video/v2.6/pro/motion-control/api); [Kling motion control guide](https://kling.ai/quickstart/motion-control-user-guide). **No published accuracy numbers.**
- **Luma Modify Video** (Ray2/Ray3.x) has three strength modes: **Adhere** ("closely follows the original video's look and structure, mainly prioritizing retexturing"), **Flex** and **Reimagine**. Clips are ≤10 s. — [Luma: Introducing Modify Video](https://lumalabs.ai/news/introducing-modify-video); [Luma docs](https://docs.lumalabs.ai/docs/modify-video)
- **Runway Aleph** as a sim-to-real editor was a baseline in RealMaster:
  - It "shifts object colors, doesn't preserve character identity".
  - GPT realism score with reference: 5.33, vs 7.33 for RealMaster.
  - Users preferred RealMaster over Runway 64% of the time for overall quality.
  - RealMaster frames the core tension: editors "either fail to recognize the synthetic nature or change too much and fail to preserve important details."
  - — [RealMaster, arXiv 2603.23462](https://arxiv.org/html/2603.23462)

**"Crude animation, then realify" and trajectory conditioning [OPEN WEIGHTS]**
- **Time-to-Move (TTM)** (arXiv 2511.08633):
  - Builds a crude reference animation by **cut-and-drag**: forward-warp the masked object along a path, fill disocclusions by nearest-neighbour inpainting.
  - Denoises it with "dual-clock" region-dependent noise levels. This needs the noise schedule and denoiser, so it is **[OPEN WEIGHTS]**; implementations exist for Wan 2.2, CogVideoX and SVD.
  - MC-Bench CoTracker distance (↓):
    - SVD backbone: TTM 7.967, MotionPro 8.685, DragAnything 10.645; training-free SG-I2V is lower at 5.796.
    - CogVideoX backbone: TTM 13.665 vs Go-with-the-Flow 32.548.
  - Camera control on DL3DV: TTM MSE 0.022 vs 0.033 for Go-with-the-Flow.
  - A single SDEdit-style noise level fails in both directions (qualitative, their Fig. 3): low noise freezes the background, high noise loses the motion. No SDEdit numbers are given.
  - Limitations: full object masks are required, and "identity preservation is restricted to content visible in the first frame".
  - — [TTM (HTML)](https://arxiv.org/html/2511.08633); [code](https://github.com/time-to-move/TTM)
- **SketchVerify** (arXiv 2511.17450) renders candidate motion plans cheaply as **sprite composites**: each object is cropped from the first frame and pasted over the static background. That is the same construction as the team's composite guide.
  - Gemini 2.5 Flash scores the composites for semantic alignment and physics (Newtonian consistency, penetration, gravity, deformation); K=5 candidates per sub-instruction.
  - It then generates with ATI-14B [OPEN WEIGHTS].
  - WorldModelBench overall: 8.71 vs PhyT2V 8.19, with planning taking 4.71 min vs 61.86 min (about 93% faster).
  - "Scaling up the number of trajectory candidates consistently enhances overall performance."
  - — [SketchVerify (HTML)](https://arxiv.org/html/2511.17450)
- **Motion Prompting** (Geng et al., CVPR 2025) trains a ControlNet on point tracks and introduces "motion prompt expansion" (high-level request → semi-dense tracks). **[OPEN WEIGHTS / internal model]**. — [Motion Prompting (CVPR 2025)](https://openaccess.thecvf.com/content/CVPR2025/html/Geng_Motion_Prompting_Controlling_Video_Generation_with_Motion_Trajectories_CVPR_2025_paper.html)
- **Go-with-the-Flow** (CVPR 2025) fine-tunes on flow-warped noise. **[OPEN WEIGHTS + fine-tuning]**. — [arXiv 2501.08331](https://arxiv.org/abs/2501.08331)
- **Φ-Noise** (arXiv 2605.24509) injects low-frequency phase from a reference video into the diffusion noise latents. Training-free but **[OPEN WEIGHTS / latent access]**. — [arXiv 2605.24509](https://arxiv.org/abs/2605.24509)
- **Simulate-then-render**: PhysGen (ECCV 2024) runs rigid-body simulation and then refines with video diffusion; PhysCtrl uses 3D point trajectories from a learned physics network. Both **[OPEN WEIGHTS]**. — [PhysGen](https://arxiv.org/abs/2409.18964); [PhysCtrl](https://www.emergentmind.com/papers/2509.20358)
- **RealMaster** (render → photoreal) uses open models: Qwen-Image-Edit enhances the first and last keyframes, then VACE propagates them along **edge maps** of the render, with an IC-LoRA on Wan2.2. It is conservative on "small, distant objects", and fast motion causes temporal artifacts. — [RealMaster](https://arxiv.org/html/2603.23462)

### Inferences
- The team's composite-guide result (4/5) fits two published results:
  1. VIPE: realistic pixels in the conditioning input cut spontaneous appearance, disappearance and shape change of objects. Omni Flash is one of the models VIPE measured.
  2. SketchVerify: a sprite composite from the first frame is a faithful, cheap proxy of the planned motion.
  - The Blender-render-plus-reference-images route puts *abstract* pixels into the conditioning. VIPE predicts exactly the failures the team saw with it: extra objects, splitting and duplication.
- The API counterpart of TTM's dual-clock idea is "high-fidelity pixels where motion is prescribed, freedom elsewhere". Omni has no strength knob and no mask input, so the only lever is making the guide itself photographic. Luma Modify "Adhere" is an explicit API strength control and a plausible comparison arm, but no source quantifies its trajectory fidelity.
- Omni's "overly detailed instructions can trigger unintended modifications" argues for short edit prompts ("make this real footage; keep every object, count, position and path unchanged"). It argues against enumerating every object attribute.
- Omni accepts no negative prompts, and Veo guidance favours positive phrasing, so "no extra objects" style instructions are likely weak. Stating the exact count positively ("exactly three tokens on the table") is the recommended form. This is not measured for counts.
- Kling Motion Brush is the only closed API found with **explicit per-object trajectories and end positions** plus a background lock. For "N objects slide to known endpoints" it is the most direct API-level control, but its fidelity is unmeasured in the literature and Kling-v1 scored poorly on VR-Bench (Q2).
- First/last frame is the natural API route to a *known end state*. Practitioner evidence suggests the last frame is only a soft constraint, weaker at longer durations, so a 4 s target is the favourable case. Unverified.
- Drawn-arrow prompting would put annotation pixels into the first frames and, per practitioners, the model removes them early. For ground-truth generation that makes the first frame non-literal. It is better suited to planning than to producing the final clip.

#### Ranked technique catalogue for ~4 s, static-camera, known-path, known-endpoint natural clips via API (inference, synthesising Q1–Q4)
1. **Photographic composite guide + Omni edit ("realify") + deterministic verifier + best-of-N.** Evidence: team 4/5; VIPE +11 pp on Omni Flash from realism alone; SketchVerify validates composites as motion plans; GEOPHYS/VR-Bench show best-of-N gains when the verifier is good.
2. **Photoreal first frame (image-editor realified, VIPE-style, best of m=5 with a VLM filter) + image-to-video or first/last-frame with the true end frame.** Gives a known end state without a guide video. Last-frame adherence is soft, and there is no path control between the endpoints.
3. **Explicit trajectory API (Kling Motion Brush with static brush) from a photoreal first frame.** The only per-object path and endpoint interface; unmeasured.
4. **Guide-video edit of the abstract Blender render with reference images.** Motion follows, but abstract pixels bring duplication and extra objects (team 1–3/7; VIPE mechanism).
5. **Agent-caused motion (hands pushing items).** Looks most real, but contact-rich small-object interaction is a documented failure point (Veo world simulator; Q4). Avoid for count-critical ground truth.
- Across all routes, add **iterative prompt refinement** (PhyT2V/VISTA/VideoTPO, Q3) only if a reliable automatic verifier exists to close the loop.

### Gaps
- No peer-reviewed quantitative evaluation was found of trajectory or endpoint accuracy for Omni edit mode, Veo 3.1 first/last frame, Veo drawn arrows, Kling Motion Brush, Luma Modify Adhere or Runway Aleph on prescribed-path tasks.
- No paper was found that runs TTM-style cut-and-drag composites through a *closed* video editor. The team's own run appears to be the only data point.
- Whether Omni honours a *last frame* in edit mode (guide video plus end frame together) is undocumented.
- The official Omni prompting guide/cookbook for edit mode was referenced but not retrieved in full (the docs page timed out once). The limits above come from the second, successful fetch.
- Kling O1 and Sora 2 specific control features (cameo, image-to-video adherence) were not researched in depth.

## Q2. Data-engine papers and benchmark builders that generate videos with commercial or large models: how did they control content, and how did they filter?

### Takeaway
Engines that need *prescribed* motion (robotics sim-to-real, DreamGen, RoboRender, RealMaster, the Veo world simulator) all used **fine-tuned or open-weight models with structural conditioning**: robot poses, depth, edges or masks. None relied on a closed API for trajectory fidelity. Reasoning-benchmark builders (VR-Bench, V-ReasonBench, Gen-ViRe, VideoThinkBench, MME-CoF) use closed APIs only as *models under test*. They control content with **procedurally generated first frames plus minimal prompts**, and score with **programmatic or tracker metrics where possible**, sampling about 5 videos per item. For filtering generated content, the recurring pattern is: generate the conditioning image with an image editor, best-of-m, VLM filter, human spot-check.

### Cited Findings

**Robotics and sim-to-real data engines**
- **DreamGen** (NVIDIA, arXiv 2505.12705):
  - LoRA-fine-tunes video world models (WAN 2.1 primary; also Cosmos, CogVideoX, Hunyuan) on teleoperation data. Generation is conditioned on an initial frame plus a language instruction, and pseudo-actions come from an IDM or latent-action model.
  - DreamGen Bench scores instruction following (Qwen-VL-2.5, binary) and physics alignment (VideoCon-Physics + Qwen-VL-2.5). Model-vs-human Pearson correlation was >0.90 (RoboCasa 0.94, GR1-Object 0.93, GR1-Behavior 0.96, GR1-Environment 1.00).
  - — [DreamGen v1 (HTML)](https://arxiv.org/html/2505.12705v1)
  - **Conflict:** the v1 paper text as extracted says pseudo-actions are extracted from all videos with no explicit rejection step. NVIDIA's GR00T-Dreams blueprint materials describe filtering out "bad dreams". — [NVIDIA GR00T-Dreams](https://github.com/nvidia/gr00t-dreams); [NVIDIA research page](https://research.nvidia.com/labs/lpr/publication/jang2025neural/)
- **Veo world simulator for Gemini Robotics** (arXiv 2512.10675):
  - Veo2 was **fine-tuned** to condition on the current image plus a sequence of future robot poses, with 4-view tiling for multi-view consistency.
  - Out-of-distribution scenes were made by **editing the first frame with Gemini 2.5 Flash Image (Nano Banana)** from a language description.
  - Scoring was **human** ("the results in this report utilized human scoring of generated videos"). Validated against 1600+ real evaluations of 8 policy checkpoints across 5 tasks.
  - Documented failures: "an object appears spontaneously during interaction", and "simulating contact-rich interactions, particularly with small objects, remains a challenge."
  - — [arXiv 2512.10675 (HTML)](https://arxiv.org/html/2512.10675v1)
- **Cosmos-Transfer** is a multi-ControlNet world model (depth, segmentation, edge) used to translate simulated clips into realistic robot-view video and to vary material and lighting from a fixed rollout. **[OPEN WEIGHTS]** — [NVIDIA Isaac sim-to-real guide: Cosmos augmentation](https://docs.nvidia.com/learning/physical-ai/sim-to-real-so-101/latest/14-strategy3-cosmos.html); [Cosmos Cookbook: robotics](https://nvidia-cosmos.github.io/cosmos-cookbook/gallery/robotics_inference.html)
- **RoboRender** fine-tunes Wan2.1-T2V-1.3B on about 130k real samples, conditioned on **simulated depth + robot mask videos + text**. FVD 93.9 vs 164.5 for Cosmos-Transfer2.5 and 267.8 for Wan-Fun-Control. Policy success averaged **71% vs 10% trained on raw sim and 20% with domain randomisation**. **[OPEN WEIGHTS + fine-tuning]** — [RoboRender project page](https://robo-render.github.io/)
- **RealMaster** (render → photoreal video):
  - Anchor keyframes are edited by an image editor, then propagated via render edge maps (Wan2.2/VACE, IC-LoRA). **[OPEN WEIGHTS]**
  - Results vs Runway Aleph, LucyEdit and Editto: 73% user preference over Editto, 93% over LucyEdit, 64% over Runway.
  - — [RealMaster](https://arxiv.org/html/2603.23462)

**Reasoning-benchmark builders using closed models as subjects**
- **VR-Bench** (maze video reasoning, arXiv 2511.15065):
  - 7,920 procedurally generated maze videos with BFS-solved paths, standardised to 192 frames / 8 s.
  - Success rates on Regular / Irregular / Trapfield / 3D / Sokoban:

    | Model | Regular | Irregular | Trapfield | 3D | Sokoban |
    |---|---|---|---|---|---|
    | Sora-2 | 75.0 | 72.2 | 83.0 | 37.5 | 43.1 |
    | Veo-3.1-pro | 47.2 | 36.1 | 59.7 | 50.0 | 37.5 |
    | Seedance-1.0-pro | 75.0 | 45.8 | 59.7 | 77.8 | 13.9 |
    | Hailuo-2.3 | 68.1 | 40.3 | 70.8 | 55.6 | 45.8 |
    | Kling-v1 | 2.8 | 0.0 | 1.4 | 27.8 | 12.5 |

  - The agent path was tracked with **CSRT** (KCF/MOSSE fallback). Metrics: exact match, success rate, precision rate (consecutive correct steps) and step deviation.
  - **Pass@K from K=1 to 16 gave consistent 10–20% improvements.**
  - — [VR-Bench (HTML)](https://arxiv.org/html/2511.15065); [code](https://github.com/FoundationAgents/VR-Bench)
- **V-ReasonBench** (arXiv 2511.16668): about 90% of instances are **programmatically synthesised in simulation** as image pairs (start state + ground-truth final state). "Every pair passes automated validation followed by targeted manual inspection". 326 instances × 5 videos per model gave 9,780 videos. — [V-ReasonBench PDF](https://arxiv.org/pdf/2511.16668); [project page](https://oahzxl.github.io/VReasonBench/)
- **Gen-ViRe** (arXiv 2511.13853) mixes sources: web and papers, ARC-AGI, KiVA, and T2I-generated tasks. It follows "minimal prompting principles" (high-level goals only) and generates 5 instances per prompt: 72 prompts × 7 models, over 2,500 videos. — [Gen-ViRe PDF](https://arxiv.org/pdf/2511.13853)
- **VideoThinkBench / "Thinking with Video"** (arXiv 2511.04570): self-consistency and major-frame voting lifted Sora-2 on Arc Connect **from 68% to 90% with 5-retry aggregation**. — [Thinking with Video (HTML)](https://arxiv.org/html/2511.04570v1); [GitHub](https://github.com/tongjingqi/Thinking-with-Video)
- **MME-CoF** (arXiv 2510.26802): across 12 reasoning dimensions, Veo-3 is good at "short-horizon spatial coherence, fine-grained grounding, and locally consistent dynamics". It is limited in "long-horizon causal reasoning, strict geometric constraints, and abstract logic". — [MME-CoF (HTML)](https://arxiv.org/html/2510.26802)
- **TiViBench** (CVPR 2026) found commercial models (Sora 2, Veo 3.1) "demonstrate stronger reasoning potential". Its **VideoTPO** method generates 2 candidates, has an LLM self-analyse them, and rewrites the prompt, with no training or reward model. — [TiViBench, arXiv 2511.13704](https://arxiv.org/abs/2511.13704); [project page](https://haroldchen19.github.io/TiViBench-Page/)

### Inferences
- The consistent pattern among successful *prescribed-motion* engines is **structure-conditioned retexturing**: pose, depth, edge or mask in, appearance out. On a closed API the only equivalent input is a guide video whose pixels already carry the structure. That makes the realism of the guide the main control variable, which matches the Q1 inference.
- "Edit the first frame with an image model, then generate" is the standard way to make natural or OOD conditioning. Examples: Nano Banana in the Veo world simulator, and VIPE's best-of-5 Nano Banana Pro with a Gemini filter. It is API-applicable and has its own cheap best-of-m stage before any video call.
- Benchmark builders that need unambiguous answers (VR-Bench, V-ReasonBench) rely on **procedural ground truth plus tracker or programmatic scoring**, not VLM judgement. That is the model for the team's gate.
- About 5 samples per item is the de facto standard across Gen-ViRe, V-ReasonBench and VideoThinkBench. VR-Bench shows gains continuing to K=16.

### Gaps
- No data-engine paper was found that uses a **closed API** (Veo/Omni/Sora/Kling) to produce *training ground truth with prescribed trajectories* and reports acceptance rates. Closed models appear only as subjects under evaluation.
- DreamGen's actual rejection rate, and whether filtering happens in the paper or only in the blueprint, is unresolved.
- Per-model numbers for V-ReasonBench and TiViBench/VideoTPO effect sizes were not retrievable from their abstracts.

## Q3. Verification and selection: best-of-N sizing, automatic verifiers (trackers, detectors, physics metrics), iterative prompt refinement loops, and what actually improves physical plausibility

### Takeaway
Best-of-N works only as well as its verifier. On Physics-IQ, a black-box geometric verifier (GEOPHYS) turned N=16 into +14.5 points (50.0 → 64.5, oracle 72.9), while a **Qwen3-VL verifier "plateaued near baseline"**. VLMs detect physics violations near chance (about 54–56%) and agree exactly with human 5-point ratings only 32–34% of the time. **Deterministic, task-specific verifiers** (tracker or mask metrics against known ground truth, as in VR-Bench and Physics-IQ) should gate. VLMs are usable at most as *pairwise rankers*. Prompt-refinement loops give measurable but modest gains (PhyT2V 2.3×; Physics-IQ +6.1 points), and realism of the input image beat 20-sample self-consistency in VIPE.

### Cited Findings

**Best-of-N and test-time scaling**
- **GEOPHYS** (arXiv 2606.20707) is a black-box verifier built on per-frame embeddings from frozen image encoders, with no generator internals.
  - As a best-of-N verifier at **N=16** it lifts MAGI-1 24B (V2V) from **50.01% to 64.50%** on Physics-IQ. V-JEPA 2 (WMReward) reaches about 62.29% at N=12, **Qwen3-VL plateaus near baseline**, and the oracle ceiling is 72.9%. Across I2V generators GEOPHYS scores 34.0–38.6, beating the next-best by ≥3.8.
  - Speed and memory: 0.25 s and 1.2 GB per video vs 1.5 s and 9.3 GB for V-JEPA 2, so about 5× more candidates fit in the same budget.
  - Physics-violation detection: LikePhys **98.3%** and IntPhys2 **93.3%**, vs Gemini about 55.6% and GPT-4o about 53.8%; humans score 96.4% on IntPhys2.
  - — [GEOPHYS (HTML)](https://arxiv.org/html/2606.20707v1)
- VR-Bench: pass@K from 1 to 16 gives consistent 10–20% gains, rising "almost monotonically" on easy mazes. — [VR-Bench](https://arxiv.org/html/2511.15065)
- Veo 3 zero-shot: pass@k keeps improving from k=1 to k=10 with no plateau. — [arXiv 2509.20328](https://arxiv.org/html/2509.20328v2)
- Sora-2 5-retry self-consistency: 68% → 90% on Arc Connect. — [Thinking with Video](https://arxiv.org/html/2511.04570v1)
- VIPE: 20-run self-consistency 41.3% → 50.0% was **beaten by one realistic visual variant (59.3%)**, and the two combine to 68.0%. — [VIPE](https://arxiv.org/html/2607.25537)
- SketchVerify: ranking K=5 cheap sprite-composite plans with Gemini 2.5 Flash before generation matched or beat PhyT2V at about 7% of the planning time (4.71 vs 61.86 min). — [SketchVerify](https://arxiv.org/html/2511.17450)

**Automatic verifiers: trackers, masks, detectors**
- VR-Bench verifies generated trajectories with a single-object tracker (CSRT, KCF/MOSSE fallback) and path metrics (exact match, success rate, precision rate, step deviation) against the BFS ground truth. — [VR-Bench](https://arxiv.org/html/2511.15065)
- **Physics-IQ** scores against real ground-truth video using **motion masks**: Spatial IoU, Spatiotemporal IoU, Weighted Spatial IoU and MSE, normalised so the physical variance between two real takes = 100.
  - Best model: VideoPoet multiframe at 29.5. Sora i2v scored **10.0**; Runway Gen 3 i2v 22.8.
  - Visual realism, measured by MLLM 2AFC (Sora hardest to tell from real, 55.6%), was **uncorrelated with physics** (r = −0.46, p = .249).
  - — [Physics-IQ (HTML)](https://arxiv.org/html/2501.09038); [code](https://github.com/google-deepmind/physics-iq-benchmark)
- Physics-IQ Verified (arXiv 2606.18943) audited the benchmark: it refined 57.6% of samples and 34.8% of prompts, and moved model rankings moderately (Kendall τ = 0.46 vs the original). — [Physics-IQ Verified](https://arxiv.org/abs/2606.18943)
- TTM and MC-Bench use **CoTracker distance** (tracked vs target trajectory) as the primary motion-adherence metric. — [TTM](https://arxiv.org/html/2511.08633)
- VBench-2.0 "Instance Preservation" flags "merging, duplication, or disappearance" per clip; a video scores 1 only if every clip is normal. — [VBench-2.0 v2 (HTML)](https://arxiv.org/html/2503.21755v2). **Conflict/version note:** the v2 text as extracted uses a Qwen2.5-VL-3B multiple-choice anomaly detector, while a search snippet (probably from v1) describes frame-by-frame YOLO-World counting. — [VBench-2.0 v1](https://arxiv.org/html/2503.21755v1)

**VLM judges: measured reliability**
- State-of-the-art VLM judges of physical video quality reach **32–34% exact agreement** with human 5-point ratings, and **24–30% of predictions are off by ≥2 points**. Blind spots differ by VLM family. The proposed JudgeFit calibrates each VLM with a discovered error taxonomy plus ridge regression to human ratings. — [Each Judge Its Own Yardstick, arXiv 2606.22918](https://arxiv.org/html/2606.22918)
- VLM judges reach moderate *ranking* correlation (ρ = 0.30–0.46) but have wide, uninformative *score* intervals (about 70% of the scale on reasoning and chart tasks). Recommendation: use them pairwise when intervals exceed 50% of the scale. — [VLM Judges Can Rank but Cannot Score, arXiv 2604.25235](https://arxiv.org/html/2604.25235v1)
- Counterpoint: DreamGen Bench reports >0.90 Pearson between Qwen-VL-2.5 binary instruction-following judgements and humans, on robot videos with coarse task success. — [DreamGen](https://arxiv.org/html/2505.12705v1)

**Iterative prompt refinement (API-applicable)**
- **PhyT2V** (CVPR 2025): an LLM (e.g. GPT-4o) runs chain-of-thought and step-back reasoning to rewrite the prompt iteratively from mismatches. It improves physical-rule adherence **2.3×**, and is 35% better than T2V prompt enhancers. — [PhyT2V](https://arxiv.org/abs/2412.00596); [CVPR paper](https://openaccess.thecvf.com/content/CVPR2025/papers/Xue_PhyT2V_LLM-Guided_Iterative_Self-Refinement_for_Physics-Grounded_Text-to-Video_Generation_CVPR_2025_paper.pdf)
- VLM-guided multimodal chain-of-thought prompt refinement raised the **Physics-IQ score from 56.31 to 62.38**, third place in the ICCV 2025 Physics-IQ Challenge. The generator and VLM are not named in the abstract. — [arXiv 2511.20280](https://arxiv.org/abs/2511.20280)
- **VISTA** (Google, CVPR 2026) runs a black-box loop on **Veo 3**:
  1. Decompose the prompt into a temporal plan.
  2. Run a pairwise tournament to pick the best video.
  3. Have three critic agents review it (visual, audio, context).
  4. Rewrite the prompt with a "Deep Thinking Prompting Agent" (six-step failure attribution).
  - Up to 60% pairwise win rate vs state-of-the-art baselines; humans preferred VISTA in 66.4% of comparisons.
  - — [VISTA project page](https://g-vista.github.io/); [CVPR 2026 paper](https://openaccess.thecvf.com/content/CVPR2026/papers/Long_VISTA_A_Test-Time_Self-Improving_Video_Generation_Agent_CVPR_2026_paper.pdf)
- **VideoTPO** (TiViBench): 2 candidates → LLM self-analysis → prompt rewrite; "significantly" improves reasoning. Numbers were not retrieved. — [TiViBench](https://arxiv.org/abs/2511.13704)

**What improves physical plausibility (summary of measured levers)**
- Realistic input imagery: VIPE +11 to +18 pp on a physics-trajectory task, covering both Omni Flash and Veo 3.1. — [VIPE](https://arxiv.org/html/2607.25537)
- Best-of-N with a physics-aware black-box verifier: +14.5 Physics-IQ at N=16. — [GEOPHYS](https://arxiv.org/html/2606.20707v1)
- Prompt refinement: 2.3× (PhyT2V) and +6.1 Physics-IQ (arXiv 2511.20280).
- Photorealism of the *output* alone does **not** imply physical correctness (Physics-IQ, r = −0.46, n.s.). — [Physics-IQ](https://arxiv.org/html/2501.09038)

### Inferences
- **Best-of-N sizing** (inference; assumes independent draws and a perfect verifier). N = ⌈ln(1−target)/ln(1−p)⌉.
  - Team composite route at 4/5: the Wilson 95% interval is about [0.38, 0.96]. At the lower bound, N ≈ 7 gives ≥95% chance that at least one draw passes; at the point estimate p = 0.8, N = 2 suffices.
  - Render-edit route at 1–3/7 (p ≈ 0.14–0.43): N ≈ 6–20.
  - Omni's 360p draft mode (about 1/3 the cost, up to 60% faster) could make N≈7 drafts cheaper than 2–3 full-resolution draws. Whether a 360p draft that passes still passes at 720p is **unknown**, so drafts should be used to select *guides and prompts*, not final clips, until that is measured.
- For this task (known objects, known paths, known endpoints, static camera) the verifier can be fully deterministic, and should be. Suggested checks:
  - Per-frame object count (detector or segmenter) = known N, for every frame.
  - Tracked centroid path within tolerance of the prescribed path; final position inside the target marker region.
  - Background motion near zero (static camera).
  - No frame-difference spike (scene cut).
  - This mirrors the VR-Bench and Physics-IQ designs. Given the measured judge unreliability, VLM judges should at most break ties pairwise among candidates that pass the gate.
- A black-box physics verifier (GEOPHYS-style embedding geometry) is the one published tool that improves physics selection without weights. It is worth evaluating as a secondary ranker. Its training domain (Physics-IQ, IntPhys2, LikePhys) differs from tabletop sliding, so its transfer is unverified.
- Prompt-refinement loops need a reliable failure signal. Without the deterministic gate, a VISTA/PhyT2V-style loop would be steered by the same unreliable VLM judgements the team already observed.

### Gaps
- No published best-of-N study was found *on a closed API* with a deterministic trajectory/count verifier and N-scaling curves. The team would be generating that evidence.
- No quantified reliability numbers were found for CoTracker3 or SAM2 *on generated video*: tracker drift on generative artifacts such as texture sticking or morphing. The CoTracker3 and SAM2 papers themselves were not retrieved in this pass.
- The VISTA page gives no per-iteration counts or cost; VideoTPO effect sizes were not retrieved.
- Whether GEOPHYS generalises to short tabletop sliding clips at 4 s is untested.

## Q4. Known failure modes of these models (object duplication, count drift, camera drift, scene cuts, texture sticking) and documented mitigations

### Takeaway
The documented failures match the team's observations closely:
- objects merging, duplicating or disappearing, worst under large motion and interaction;
- spontaneous objects appearing during contact-rich small-object interaction;
- camera motion despite static-camera prompts;
- teleporting or wall-crossing agents and inconsistent layouts;
- colour and identity shifts in video editors;
- "fake" motions without consequences, and conservation-law violations.
Documented mitigations: realistic conditioning pixels (the largest measured effect), simple edit prompts, explicit static-camera phrasing, positive rather than negated instructions, shorter clips for endpoint adherence (practitioner claim), avoiding agent contact, and best-of-N behind deterministic gates.

### Cited Findings
- **Duplication, merging, disappearance.** VBench-2.0 defines Instance Preservation around "merging, duplication, or disappearance… particularly during large-motion sequences". Scores: Sora 94.15%, Kling 1.6 92.40%, HunyuanVideo 92.40%, CogVideoX-1.5 82.46%. Motion Rationality was only 33.9–38.5% for all four, and dynamic spatial-relationship and attribute changes fail about 80% of the time. — [VBench-2.0](https://arxiv.org/html/2503.21755v2)
- **Abstract inputs make objects unstable.** "Objects tend to randomly appear, disappear, or change shape in abstract settings". Scene consistency rises from 0% to 59% as inputs become realistic. — [VIPE](https://arxiv.org/html/2607.25537)
- **Hallucinated objects in interaction.** "An object appears spontaneously during interaction"; "simulating contact-rich interactions, particularly with small objects, remains a challenge". — [Veo world simulator, arXiv 2512.10675](https://arxiv.org/html/2512.10675v1)
- **Trajectory failures.** Agents "breaking through maze walls", "disappearing and reappearing", "inconsistent maze layouts across frames", teleportation, "spurious moving objects", incorrect appearance changes and misidentified goals. — [VR-Bench](https://arxiv.org/html/2511.15065)
- **Camera drift and background animation.** Documented despite "static camera, no pan, no zoom" instructions. — [Veo 3 zero-shot paper](https://arxiv.org/html/2509.20328v2)
- **Editor over- or under-change.** Editors "either fail to recognize the synthetic nature or change too much". Runway Aleph "shifts object colors, doesn't preserve character identity". — [RealMaster](https://arxiv.org/html/2603.23462)
- **Over-specified edits.** "Overly detailed instructions can trigger unintended modifications" (official Omni docs). — [Gemini API: Omni](https://ai.google.dev/gemini-api/docs/omni)
- **Soft end-state constraint.** The last frame acts as a guide, not a hard constraint, and is looser at 8 s than at 4 s. — *(practitioner source)* [DEV Community](https://dev.to/akaranjkar08/veo-31-developer-guide-timestamp-prompting-multi-shot-video-and-full-api-june-2026-3l5i)
- **Physics.** The best model reaches only **22%** joint semantic + physical adherence on the VideoPhy-2 hard subset, with particular trouble on conservation of mass and momentum. — [VideoPhy-2](https://arxiv.org/abs/2503.06800). Physics-IQ best is 29.5/100 and Sora i2v 10.0, and realism is uncorrelated with physics. — [Physics-IQ](https://arxiv.org/html/2501.09038)
- **Reasoning limits.** Veo-3 is weak on "strict geometric constraints" and long-horizon causality. — [MME-CoF](https://arxiv.org/html/2510.26802)
- **Prompt-wording sensitivity.** 40–64 pp pass@1 spread between the best and worst prompt on one task; background colour changed segmentation mIoU 0.66 → 0.74. — [arXiv 2509.20328](https://arxiv.org/html/2509.20328v2)
- **Mitigation, conditioning realism.** Realistic background and first frame (VIPE); first-frame editing with an image model then best-of-m plus VLM filtering (VIPE, Veo world simulator). — [VIPE](https://arxiv.org/html/2607.25537); [arXiv 2512.10675](https://arxiv.org/html/2512.10675v1)
- **Mitigation, positive phrasing.** Describe what should be present rather than negate (Veo 3.1 guide); Omni has no negative-prompt field. — [Veo 3.1 guide](https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-veo-3-1); [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- **Mitigation, background lock.** Kling's static brush locks background regions while animating up to 6 elements. — [Kling Motion Brush](https://kling.ai/quickstart/how-to-animate-image-parts)
- **Mitigation, structure-preserving strength.** Luma "Adhere" mode prioritises retexturing over restructuring. — [Luma Modify Video](https://lumalabs.ai/news/introducing-modify-video)

### Inferences
- The team's hands-push failure (duplicated items, dropped markers in every draw) is the documented contact-rich small-object weakness, not a prompt problem. Physical causation is better conveyed by initial conditions that need no visible agent: an item already in motion, a tilt or a flick off-frame. If an agent is used, the count gate must be strict.
- "Enlarges, splits or duplicates items" and "adds small objects" under render-plus-reference editing match VBench-2.0's large-motion instance failures and VIPE's abstract-input instability together. Both shrink when the conditioning pixels are photographic and the motion is small.
- Reframing and camera drift: every source that looked found static-camera text insufficient. A deterministic background-motion gate is the reliable mitigation; prompt phrasing only lowers the rate.
- Scene cuts are not directly measured in the retrieved literature for 4 s clips. Omni's multi-shot behaviour (per the team's own memory notes) makes a cut detector a cheap necessary gate.
- Texture sticking was not found as a named, measured failure in these sources. VBench-2.0's "fake motion" (actions without consequence) and RealMaster's temporal artifacts under fast motion are the closest documented analogues.

### Gaps
- No quantitative per-model rates were found for count drift, scene cuts or camera drift specifically in Omni, Veo 3.1 or Sora 2 on short tabletop clips.
- "Texture sticking" (appearance fixed to screen rather than object) has no measured prevalence in the retrieved literature.
- Sora 2's system card and Kling O1 editing failure modes were not examined.
- Whether a guide video plus a realistic first frame plus an end frame together (if Omni accepts that combination in edit mode) reduces duplication beyond the composite guide alone is undocumented.
