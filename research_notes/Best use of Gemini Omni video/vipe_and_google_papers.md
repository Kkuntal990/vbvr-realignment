# How Google DeepMind's own papers get good reasoning videos out of Veo / Omni (VIPE, "Video models are zero-shot learners and reasoners", and related 2025–2026 work)

Scope note: primary sources were read in full-text HTML (arXiv), and the load-bearing sentences were grepped out of the downloaded text, not paraphrased from a summariser. Section numbers are those of the arXiv HTML. "Inferred" items are marked as such and kept out of the Cited Findings lists.

## Q1. VIPE (arXiv:2607.25537): how the realistic first frames were made, how videos were generated and judged, what worked and failed, and the prompting tips

### Takeaway
VIPE never renders anything and never edits a video. It uses an image editor to turn an abstract **first frame** into a photograph, then runs ordinary **image-to-video at 720p for 8 s**, with a text prompt that describes the *process* but deliberately **does not leak the solution**. It scores each item on about **10 videos**. The team's notes are correct: Veo 3.1 **41.3%→59.3%**, Omni Flash **56.3%→67.5%**, and the editor pipeline is the Gemini 3.1 Pro ideator → Nano Banana Pro/2 editor with best-of-**5** → Gemini 3.1 Pro filter. The paper's stated mechanism is that **realism buys scene consistency** (object permanence), not better "reasoning" as such.

### Cited Findings

**Paper identity**
- Title "Visual prompt engineering for video models". Authors: Geirhos, Li, Wiedemer, Kalibhat, Wang, Malek, Tafjord, Swersky, Kim, Jaini, all Google DeepMind. arXiv v1 is dated 28 Jul 2026. — [VIPE arXiv HTML](https://arxiv.org/html/2607.25537)

**Verification of the team's notes**
- VERIFIED: "For Veo 3.1 … taking it from 41.3% to 59.3%. Finally, Omni Flash [36] improves from 56.3% to 67.5% via VIPE" (Sec. 3, Fig. 2, on the VPCT ball-and-ramp task). Each bar is "the average across 10 runs of the entire dataset (a total of 1,000 samples)", with 95% CIs. — [VIPE §3](https://arxiv.org/html/2607.25537)
- VERIFIED, with a hedge: the unnatural-texture control ("completely unrealistic textures (=no realism), while still having depth and therefore 'looking 3D'") led the authors to write that "**most** models do not show a significant difference between the baseline and unnatural texture condition, suggesting that 3D alone is insufficient and it is indeed visual realism that drives the performance improvement". The claim is "most models", not "no gain for any model". The per-model bar values appear only in the figure. — [VIPE §3 "Ablation: unnatural textures"](https://arxiv.org/html/2607.25537)
- VERIFIED: the pipeline is ideator → editor → optional filter (Sec. 2, Eqs. 1–3).
  - For **VPCT**: editor = **Nano Banana Pro**, the edit instruction was written by the authors, filter = **Gemini 3.1 Pro** "selecting the best out of m=5 proposal variants". The resulting dataset "was verified by the authors to ensure that visual prompt engineering did not accidentally make the problem easier".
  - For the **automated** runs (Sec. 4.1): ideator = Gemini 3.1 Pro, editor = "Nano Banana 2 (Gemini 3.1 Flash Image)", filter = Gemini 3.1 Pro "selecting the best out of 5 attempts".
  - [VIPE §2, §3, §4.1](https://arxiv.org/html/2607.25537)
- Internal inconsistency in the paper: §4.1 and App. B call Nano Banana 2 "Gemini 3.1 Flash Image", but §7 lists "Nano Banana 2 (Gemini 2.5 Flash Image)". Treat the editor's exact version as ambiguous. — [VIPE §4.1 vs §7](https://arxiv.org/html/2607.25537)

**Exact first-frame edit prompt (VPCT, human-written)**
- "Transform this into a realistic photograph, without changing the camera perspective that is facing the wall dead on. Replace the white circle with a small red billiard ball. Replace each black line by a wooden shelf board of exactly the same length, orientation, and placement. Do not add anything else." — [VIPE §3](https://arxiv.org/html/2607.25537)
- The answer was hidden from the first frame on purpose. "In order to make sure that a VLM rewriter doesn't simply spell out the solution bucket … we preprocessed VIPE VPCT images such that the buckets are removed / replaced with the background color". The ball is then scored against the target regions. — [VIPE App. C](https://arxiv.org/html/2607.25537)

**Automated ideation prompts (App. E.1, verbatim excerpts)**
- Image-ideator system prompt: "You are an expert AI researcher designing image variants for a visual reasoning benchmark. The video event is fixed—your goal is to explore diverse alternative visual scenes where a video generation model might perform better, while preserving the core reasoning challenge. Each proposal should be distinct from previous ones."
- Image-ideator user prompt: "Preserve spatial structure, element count, and element correspondence • Present the task in a visual style where a video generation model might have better priors • Be compatible with the fixed text instruction".
- The ideator outputs JSON with `image_edit_prompt` ("Be specific about what each visual element should become") and an `autorater_rubric`, which covers both desired and undesired behaviour ("visual artifacts, glitches, unrealistic motion").
- [VIPE App. E.1](https://arxiv.org/html/2607.25537)
- Filter prompt: "evaluate which attempt best follows the edit instruction while preserving the ESSENTIAL STRUCTURE of the original image". The essential structure is spelled out as "Spatial layout … Element count … Element correspondence: each element in the original maps to exactly one element in the edit". The filter must end with "For this reason, the {first/second/…} attempt is the most faithful edit." — [VIPE App. E.1](https://arxiv.org/html/2607.25537)
- Diversity mechanism: the ideator runs **n=20 times in sequence**, and each iteration's edit instruction is appended to the next ideation prompt. It is **open-loop**: "The ideator does not receive feedback from downstream evaluation". — [VIPE §4.1, App. E.1](https://arxiv.org/html/2607.25537)
- The text-ideator variant is told to "Describe what should happen in the video without leaking the solution". — [VIPE App. E.1](https://arxiv.org/html/2607.25537)

**Video generation settings**
- "We run inference with Gemini, Veo and Omni models via the Vertex AI API. Images and videos are generated at 720p. Videos are generated with a duration of 8s."
- Veo 3.1 costs USD 0.40/s, or USD 3.20 per video. A full VIPE loop (5 edits plus filtering) costs about USD 0.40, i.e. "a VIPE variant currently costs only 1/8 of a video".
- The Omni reference is the "Omni Flash Model Card" (deepmind.google/models/model-cards/gemini-omni-flash/, accessed 1 Jul 2026). No Omni model ID, seed, aspect ratio, negative prompt or audio setting is given.
- [VIPE App. B, refs 36/39](https://arxiv.org/html/2607.25537)
- **The mode is image-to-video**: the task image "becomes the first frame of the generated video". — [VIPE §1](https://arxiv.org/html/2607.25537)
- VPCT video prompt, original: "The ball moves down in a physically plausible way, sliding down the obstacles, and ends up in one of the three containers at the bottom. Static shot, no zoom no pan no dolly." — [VIPE App. C](https://arxiv.org/html/2607.25537)
- VPCT video prompt, VIPE and unnatural-texture version: "The single red ball moves down in a physically plausible way, sliding down the obstacles (always down, never up), and after passing the obstacles, it finally drops to the ground. Apart from the red ball, the scene and wooden boards remain static and unchanged. Static shot, no zoom no pan no dolly. NO CAMERA MOVEMENT AT ALL." — [VIPE App. C](https://arxiv.org/html/2607.25537)
- In the automated experiments the prompt is fixed and "Static shot, no zoom or pan." is appended to every prompt. — [VIPE App. E.1](https://arxiv.org/html/2607.25537)
- Maze prompt: structured Maze / Scene / Camera bullets, e.g. "No change in scene composition. No change in the layout of the maze. The red circle travels along the white path without speeding up or slowing down. … Static camera. No zoom. No pan. No glitches, noise, or artifacts."
- RushHour prompt: an enumerated rules list including "Vehicle shapes, colors, exit, and outlines must not change", "Do not add or remove anything: no new objects, labels, lights, shadows, reflections, textures, markings, or UI elements" and "The background, grid, exit, and all pieces remain perfectly static, except for the piece currently sliding".
- [VIPE App. E.1](https://arxiv.org/html/2607.25537)
- Wan's own prompt rewriter (Qwen2.5-Plus) **hurt**: TI2V on VIPE-VPCT scored 37.7% with the rewriter against 42.3% (English) and 43.3% (Chinese) without it, so the reported numbers are rewriter-off. — [VIPE App. D.1](https://arxiv.org/html/2607.25537)

**Sample counts**
- Table 3: in the freeform runs each task has 10 samples × 20 variants × 10 videos per sample = 2,000 videos (Conjunctive Search, Sort and Connect the Dots use 5–6 samples). ACE uses 3 videos per sample. The total is 18,160 videos. — [VIPE App. E, Tab. 3](https://arxiv.org/html/2607.25537)
- Test-time scaling on VPCT with Veo 3.1:
  - Majority vote over 20 videos: 41.3%→50.0%.
  - One VIPE sample: 59.3%.
  - VIPE plus a majority vote over 20: **68.0%**.
  - At a fixed budget, "it is more cost-effective to explore more VIPE variants than to generate more videos per variant".
  - [VIPE §5, Figs. 4–5](https://arxiv.org/html/2607.25537)

**Judging and verifiers (App. H)**
- **VPCT, original sketches**: an MSE change detector over three bottom regions.
- **VPCT, VIPE variants**: a colour tracker. Frames are converted to HSV, the ball's red is thresholded, contours are filtered by area and circularity, and the centroid is mapped to a region. The first frame in which the ball is inside a region wins.
- [VIPE App. C](https://arxiv.org/html/2607.25537)
- **Rubric autorater** (Gemini 3.1 Pro) for Sort, Connect and Conjunctive Search:
  - It captions frames at 1 FPS relative to the start frame, then scores the input image, the captions and the video as 0 / 0.5 / 1, and a video passes only if the score is above 0.5.
  - The prompt tells it to "Be lenient about visual or motion artifacts".
  - Agreement with humans on 216 videos: 85.6% in the text (188/216 = 87.0% in Tab. 9, an internal mismatch), and 93.8–94.9% on clear-cut cases.
  - It "does not produce false positives".
  - [VIPE App. H.1](https://arxiv.org/html/2607.25537)
- **Maze VLM rater**: overlaying a static grid on the video raised Cohen's κ against humans from **0.252 to 0.583**, measured on 100 videos. — [VIPE App. H.3](https://arxiv.org/html/2607.25537)
- **RushHour**: both Gemini raters reached only "fair" κ.
  - The strict algorithmic parser "fails entirely, since in the vast majority of generated videos, the first-moved car strays off its valid motion axis before the second car is moved".
  - A lenient parser reached κ 0.570.
  - The parser uses NCC template tracking along each car's axis, and a background-difference check with an HSV shadow filter flags scene changes.
  - [VIPE App. H.4](https://arxiv.org/html/2607.25537)
- **Scene consistency, human-rated** (Veo 3.1, 100 videos per condition), with the pass criterion "objects/lines/tracks don't randomly appear or disappear, change shape, morph":
  - synthetic 0%
  - +railway tracks 11%
  - +rail wagons 24%
  - +background **59%**
  - [VIPE §8, Fig. 7](https://arxiv.org/html/2607.25537)

**Which tasks worked and failed**
- There are six tasks: VPCT (100 items), Maze (5×5 / 7×7 / 9×9 with 50 each, 40 irregular), RushHour (MentisOculi Levels 2–3; Level 1 is easy, and Levels 4–5 fail "largely because the model fails to maintain consistency in complex scenes"), and Conjunctive Search, Sort 3 Numbers and Connect the Dots (5–6 Keynote-drawn items each). — [VIPE App. A](https://arxiv.org/html/2607.25537)
- The best variants cut Veo 3.1's error rate by more than 75%. Winners ranged "from complex 3D renders (e.g., RushHour is re-contextualized as an anodized metal puzzle box) to small appearance changes (e.g., the Maze is interpreted as an arcade game screen recording with subtle pixel texture)". — [VIPE §4.1, Fig. 3](https://arxiv.org/html/2607.25537)
- Other variant names from the gallery:
  - VPCT: "Billiard trick shot", "Industrial factory chutes", "Claymation stop motion"
  - Maze: "Classic 2d arcade game", "Neon motion graphics", "Robot vacuum app map"
  - RushHour: "Automated mechanical parking garage", "Sci fi maglev depot"
  - [VIPE project page](https://visual-prompt-engineering.github.io/)
- Text versus image prompt engineering, best variant against a 4% / 3% / 57% baseline:
  - Sort 3 Numbers: text 86%, image 76%
  - Conjunctive Search: text 12%, **image 62%**
  - Connect the Dots: text 35%, image 8% — it "remains a challenging task for Veo even with prompt engineering"
  - VPCT subset: 62% versus 73% (baseline 57%)
  - [VIPE §6, Fig. 6](https://arxiv.org/html/2607.25537)
- Changing the image and the text together "were less effective … compared to changing the images alone". Average pass@1 over 20 joint variants was Sort 24.5±22.4%, Conjunctive 2.5±3.7% and Connect 1.4±2.2%. — [VIPE §6, App. E.3 Tab. 8](https://arxiv.org/html/2607.25537)
- Freeform ideation "struggles to find a single variant that is effective across task splits (e.g., Maze sizes or RushHour levels)". A "very detailed base task description that specifies the appearance of many parts of the scene … can constrain the editor's ability to realize proposed visual edits". — [VIPE App. E.1](https://arxiv.org/html/2607.25537)
- VIPE does *not* help image models. Nano Banana Pro in image mode went 45%→50% pass@1. NB Flash in image mode *fell* from 37%→21%. The authors hypothesise that VIPE works only when "it bridges a representation gap between the input format and the model's internal representation". — [VIPE §7, App. G](https://arxiv.org/html/2607.25537)

**Stated fidelity tips**
- These are learned by ACE, the atomic-concept editing loop that is closed-loop on the autorater.
- **Edits that help:**
  - "increasing realism of material properties to improve temporal object permanence … 'matte clay' or 'textured chalkboard'"
  - "high-contrast target isolation … solid dark backgrounds or applying thick borders"
  - enlarging focal elements while keeping their centres fixed
  - a "Thematic Surface Contextualization", e.g. chalkboard
  - "Rendering as Physical Objects"
  - [VIPE §4.2, App. E.2](https://arxiv.org/html/2607.25537)
- **Edits that hurt:**
  - "Highly Reflective Textures … introduce unpredictable light variations and specular highlights … degrades temporal consistency and object permanence"
  - background grids or graph paper (0/18 videos)
  - glow halos without structure (2/18)
  - global relighting or spotlighting
  - heavy stylisation
  - any rearrangement, addition or removal of elements
  - dark backgrounds, which helped Connect the Dots but were "highly unreliable" for Conjunctive Search
  - [VIPE App. E.2](https://arxiv.org/html/2607.25537)
- **Text tips learned by ACE:** "Process-Oriented Transition Verbs" and "Chronological Sequence Adverbs" help. "Stative Result Descriptors (describing a final state …) fail to capture the actual process". — [VIPE App. E.2](https://arxiv.org/html/2607.25537)
- Headline recommendation: "Whenever feasible, don't evaluate video models on abstract/impoverished tasks. Video models have a realism bias". — [VIPE §9, Takeaway 6](https://arxiv.org/html/2607.25537)
- Stated limitation: "If the image editor changes the nature of the task or introduces artifacts, then it can become impossible for the downstream video model to solve the original task", which they mitigated with a VLM review step. — [VIPE §9](https://arxiv.org/html/2607.25537)

### Inferences
- VIPE's objective is the opposite of the team's: it hides the answer so that the model has to solve the task. Its 59–68% rates therefore measure *unassisted* solving, not how often a prescribed outcome is followed. When the outcome is dictated, the relevant parts of VIPE are the consistency mechanism (a realistic scene gives 0%→59% object permanence) and the prompt scaffolding. (Inferred.)
- The team can invert the bucket-removal trick. To force a prescribed ending, make the destination physically present and unambiguous in the first frame (the star sticker, the slot, the pocket) and name it in the prompt. VIPE removed exactly this cue to *prevent* a rewriter from stating the answer. (Inferred.)
- For the team's items the reusable recipe is:
  - one human-written, element-by-element edit instruction ("Replace X with Y of exactly the same length, orientation, and placement. Do not add anything else.");
  - camera perspective held explicitly;
  - best-of-5 edits;
  - a VLM filter scoring layout, count and correspondence;
  - a human spot-check;
  - I2V at 8 s;
  - a prompt that names the moving element as "single red …", constrains its direction ("always down, never up") and freezes everything else ("remain static and unchanged");
  - a doubled camera lock ("Static shot, no zoom no pan no dolly. NO CAMERA MOVEMENT AT ALL.").

  (Synthesis of cited items.)
- Avoid glossy or metal hero objects, grid-paper tablecloths and spotlight lighting in the staged scenes. Prefer matte, tangible materials with high target/background contrast. (Inferred from the ACE constitutions, which were learned on Veo 3.1, not Omni.)

### Gaps
- Per-model bar values for the unnatural-texture condition and Wan baselines exist only in Fig. 2; the text gives just "close to chance" and the App. D numbers (42.3/43.3/37.7%).
- The exact Omni Flash model ID and version (1.0 vs 1.1), its duration and resolution, and whether a Vertex prompt rewriter was active for Veo 3.1 or Omni are not stated. App. B's 720p/8 s appears to apply to all models but is not explicit for Omni.
- Filter rejection rates, and how often the editor broke geometry, are not reported.
- Every video experiment after Sec. 3 used Veo 3.1 only ("we consistently perform all of the following experiments with Veo 3.1"), so none of the ACE tips were validated on Omni.

## Q2. "Video models are zero-shot learners and reasoners" (Wiedemer et al., arXiv:2509.20328): prompting, first frames, pass@k, success rates, failure modes, chain-of-frames

### Takeaway
Everything in this paper is image-to-video with Veo 3 (`veo-3.0-generate-preview`, 720p, 16:9, 24 FPS, 8 s, Vertex AI, with an LLM prompt rewriter in the loop). The first frame poses the task. Many photoreal first frames were **generated with Gemini**, and almost every prompt ends in a camera-lock clause. Performance is heavily seed- and prompt-dependent: pass@10 is far above pass@1, and the best and worst prompts differ by 40–64 pp. The stated practices ("specify what shouldn't change", "motion outlet", "let the model decide when it's done", realism) apply directly to Omni.

### Cited Findings

**Paper identity and settings**
- Authors: Wiedemer, Li, Vicol, Gu, Matarese, Swersky, Kim, Jaini, Geirhos (Google DeepMind). arXiv v2 is dated 29 Sep 2025. — [CoF arXiv HTML](https://arxiv.org/html/2509.20328v2)
- Setup: "We prompt the model with an initial input image (which the model uses as the first frame) and a text instruction. The models then generate a 16:9 video at 720p resolution, 24 FPS, for a duration of 8s. Veo 3 has model ID veo-3.0-generate-preview".
- On the rewriter: "the API uses an LLM-based prompt rewriter. This means that for some tasks, the solution is likely to come from the LLM instead of the video (e.g., … Sudoku)". They checked that Gemini 2.5 Pro alone could not solve maze, symmetry or robot navigation.
- [CoF §2](https://arxiv.org/html/2509.20328v2)
- Scale: "18,384 generated videos across 62 qualitative and 7 quantitative tasks". — [CoF §1](https://arxiv.org/html/2509.20328v2)
- Chain-of-frames definition: "Since these changes are applied frame-by-frame in a generated video, this parallels chain-of-thought in LLMs and could therefore be called chain-of-frames, or CoF for short." — [CoF §3](https://arxiv.org/html/2509.20328v2)

**First frames**
- The inputs for the physics and manipulation tasks (material properties, gravity, buoyancy, optics, colour mixing, collisions, bottleneck, laundry, tool use, shape fitting, etc.) were "generated with Gemini". The robot hands "were extracted from a frame in this video and were subsequently adapted with Nano Banana". Mazes came from `maze-dataset`, "replacing the square start and end with circles and swapping their colors", and there were 10 hand-drawn irregular mazes, flipped and rotated into 40. — [CoF App. F, B.5](https://arxiv.org/html/2509.20328v2)

**Evaluation**
- Qualitative tasks were each run 12 times, and success was "determined by the authors". Quantitative tasks used up to 10 attempts, reported as pass@k.
- The maze verifier extracts the red-circle path frame by frame and fails "jumping over walls, clipping through boundaries, or any alteration of the goal's position".
- [CoF §3, App. B.5](https://arxiv.org/html/2509.20328v2)

**Numbers**
- Maze 5×5: Veo 3 reaches **78% pass@10** against Veo 2's 14%. Nano Banana "fails to solve irregular mazes entirely", and Gemini 2.5 Pro given ASCII "falls behind on 9×9". — [CoF §4.5](https://arxiv.org/html/2509.20328v2)
- Edge detection: OIS 0.77 pass@10 against a SOTA of 0.90. Segmentation: 0.74 mIoU against Nano Banana's 0.73. Object extraction: up to 93% pass@10. Visual analogies: reflect and rotate come out *below chance*, with systematic bias. — [CoF §4.1–4.7](https://arxiv.org/html/2509.20328v2)
- Physics and manipulation success rates out of 12, with verbatim prompts:
  - "The objects fall due to gravity. Static camera, no pan, no zoom, no dolly." — 0.5
  - "The hand lets go of the object…" — bottle cap 0.58 / rock 0.83
  - glass sphere refraction — 0.92
  - subtractive colour mixing with a paintbrush — 0.75
  - "A person puts all the kids toys in the bucket" — 0.33
  - bubbles popping "in numeric order" — 0.08
  - shape fitting ("A hand grabs each colored piece and puts it into an empty hole that has the exact same shape") — 0.25
  - robot navigation — 0.58
  - Sudoku — 0.67
  - [CoF Figs. 21–58](https://arxiv.org/html/2509.20328v2)

**Prompt sensitivity (App. C, Tab. 2, symmetry task)**
- Best and worst prompts differ by 40 pp (shape) and 64 pp (random) in pass@1.
- The best prompt was short and specific: "Instantly reflect this pattern along the central, vertical axis while keeping the existing colored pattern without modification." (48/68%).
- Adding "Static camera perspective, no zoom or pan." slightly lowered pass@1 on this task (42/65%).
- Persona and "timelapse of a professional pixel artist" framings scored lowest (8–24%).
- [CoF App. C](https://arxiv.org/html/2509.20328v2)

**Stated best practices (App. C, verbatim headers)**
- "Remove ambiguity", e.g. "symmetrical along the central, vertical axis" rather than "symmetrical".
- "Specify what shouldn't change" — "Veo has a tendency to change any part of the input to create interesting, dynamic scenes".
- "Providing an outlet" — "a 'motion outlet' in the form of, e.g., a spinning ball can help keep the rest of the scene static".
- "Let the model decide when its done" — "Veo often keeps modifying the scene, even after solving the task. Providing a visual indicator, e.g., 'add a glowing red dot once the goal is reached'".
- "Scene and camera controls" — "static camera, no zoom, no pan, no dolly".
- "Speed control" — step-by-step for mazes, "instant changes" for image-to-image tasks.
- "Realism" — "Translating an abstract task into a realistic setting … can improve generation results".
- [CoF App. C](https://arxiv.org/html/2509.20328v2)

**Failure modes (App. D)**
- **Force and motion prompting fails**. "The balls move in the direction indicated by the arrows…" and trajectory-drawn cars: "Veo 3 seems unable to follow force/motion annotations with any consistency. Providing annotations for the first frame and letting the model remove them before generating the scene in motion does not work, either."
- Collisions: "the objects pause at the moment of impact and then are pushed together by an invisible force".
- Glass falling: "glass does not break, and orients itself to be vertical".
- Golf ball through a vase neck: the ball passes through although it is too large.
- Sofa through doorways: "violating rigid-body integrity".
- Knot tying.
- Laundry folding.
- [CoF App. D, Figs. 64–77](https://arxiv.org/html/2509.20328v2)
- From the discussion: "pass@10 to be consistently higher than pass@1 with no signs of a plateau", and reported performance "should be considered a lower bound". — [CoF §5](https://arxiv.org/html/2509.20328v2)

### Inferences
- For prescribed-outcome ground-truth videos, the "let the model decide when it's done" and "motion outlet" tricks turn around. The prompt should end with an explicit rest state ("…comes to rest on the star and everything stays still for the final second"), because the model's motion prior otherwise keeps changing the scene after the solution. (Inferred.)
- Arrow or trajectory overlays on the first frame were a measured failure on Veo 3. A drawn guide path is therefore unlikely to be a reliable control channel for Omni unless re-tested. (Inferred; untested on Omni.)
- The collision and glass failures map onto the team's bouncing-ball and domino families. Expect contact events, meaning impact timing and momentum transfer, to be the weakest part, and gate on them. (Inferred.)

### Gaps
- The 7×7, 9×9 and irregular maze numbers exist only in Fig. 7 plots and are not in the text.
- Whether the Vertex rewriter can be disabled for Veo 3 was not tested in the paper; they treated it as part of a black box.
- There is no Omni result; the paper predates Omni.

## Q3. Other Google/DeepMind (and closely related) 2025–2026 work on controlled or synthetic video with Veo/Omni: what they learned about control and fidelity

### Takeaway
DeepMind's robotics group gets controllable, faithful Veo video only by **fine-tuning** Veo on action conditioning, which is not available through the public API. For scene variation it uses the same trick as VIPE: edit the *first frame* with Nano Banana, then complete views with a fine-tuned Veo. Independent (non-Google) evidence on **Gemini Omni Flash** shows that it treats input keyframes as *semantic references* and re-stages them rather than reproducing them pixel-faithfully.

### Cited Findings

**Veo World Simulator for Gemini Robotics** (arXiv:2512.10675, Gemini Robotics Team, Google DeepMind, Dec 2025)
- They "finetune the pretrained Veo2 model on a large-scale robotics dataset" to condition on the current image and "a sequence of future robot poses", plus a multi-view tiled variant. — [Veo world sim](https://arxiv.org/html/2512.10675v1)
- Out-of-distribution scenes: "We use Gemini 2.5 Flash Image (a.k.a. NanoBanana) to generate this edited scene using a language description of the desired change". The edited single view is then expanded to all cameras by "a version of Veo2 that is fine-tuned to predict multi-view images from a single-view image". — [Veo world sim](https://arxiv.org/html/2512.10675v1)
- Validation used more than 1,600 real-world evaluations over 8 policy checkpoints and 5 tasks. Episodes were 8 s rollouts scored as binary success by human evaluators. The out-of-distribution ranking reached MMRV 0.06 and Pearson 0.86. — [Veo world sim](https://arxiv.org/html/2512.10675v1)
- Failure modes and limits:
  - "A novel object appears spontaneously while the gripper is interacting with a different object".
  - "simulating contact-rich interactions, particularly with small objects, remains a challenge".
  - Long-horizon (1+ minute) consistency is unsolved.
  - Predicted absolute success rates are lower than the real ones.
  - [Veo world sim](https://arxiv.org/html/2512.10675v1)

**KeyFrame-Compass** (arXiv:2607.14202)
- It is **not** a Google paper. The authors are from HKUST(GZ), the Kling Team, PKU, RUC and others, and the paper is dated 15 Jul 2026. — [KeyFrame-Compass](https://arxiv.org/html/2607.14202)
- It evaluates 9 systems, including "Gemini-Omni-Flash", on 386 samples with 3/6/9/12 keyframes, supplied either as a multi-image list or a storyboard grid, with minimal or segment-specific prompts. — [KeyFrame-Compass](https://arxiv.org/html/2607.14202)
- Omni Flash scores with segment-specific prompts (Tab. 4a, as extracted):

  | Metric | Omni Flash |
  |---|---|
  | Keyframe Similarity (KFS) | 0.371 |
  | Hit Rate | 0.623 |
  | Keyframe Order Consistency | 0.901 |
  | Physical Rationality | 0.869 |
  | Attribute Consistency | 0.940 |
  | Video Modality Adherence | 0.907 |
  | Overall | 0.744 (2nd) |

  Seedance 2.0 is 1st at 0.807. — [KeyFrame-Compass Tab. 4](https://arxiv.org/html/2607.14202)
- On re-staging: "Gemini-Omni-Flash appears to use keyframes mainly as semantic references for shot content rather than strict visual anchors … often re-stages each shot instead of directly continuing the visual content of the input frames … scene layout, character appearance, and individual objects may be reconstructed from scratch". — [KeyFrame-Compass](https://arxiv.org/html/2607.14202)

**Gemini Omni Flash model card**
- The card covers "Gemini Omni 1.1 Flash".
- Inputs are text, images, audio and video; the output is video with audio. Conversational editing is supported.
- Limitations: "Maintaining complete consistency throughout edits, generating scenes with complex motion, or rendering perfectly accurate text remains a challenge". No duration or resolution specifications are given on the card.
- [Omni model card](https://deepmind.google/models/model-cards/gemini-omni-flash/)
- A secondary blog reports consumer launch at I/O on 19 May 2026, developer API on 30 Jun 2026, and a 10 s clip cap at USD 0.10/s. This is not confirmed from a Google primary source here. — [buildfastwithai (secondary)](https://www.buildfastwithai.com/blogs/gemini-omni-flash-review-google-ai-video-model-2026)

**Physics-IQ and Physics-IQ Verified** (DeepMind co-authors Jaini and Geirhos)
- Original Physics-IQ has 396 real, controlled-condition videos. Its finding: physical understanding "is severely limited, and unrelated to visual realism". — [Physics-IQ arXiv:2501.09038](https://arxiv.org/abs/2501.09038)
- Physics-IQ Verified (Jun 2026) refined 57.6% of samples and improved 34.8% of prompts. It introduces a six-field prompt template: SETUP, SCENE, ACTION, CAM, STYLE ("a realistic scientific demonstration") and SCOPE ("only contains the described setup and actions").
- It adds the camera clause "Static locked-off single-shot with fixed frame throughout, filmed at constant framerate."
- Model rankings shifted by Kendall τ = 0.46. The models tested were Wan 2.2, HunyuanVideo-1.5, Cosmos3-Nano, Sora 2, P-Video and Grok; there was no Veo or Omni.
- [Physics-IQ Verified](https://arxiv.org/html/2606.18943v1)

**MentisOculi** (Zeller, Wiedemer et al.; Tübingen/ETH, not Google; source of VIPE's RushHour)
- "video models fail rapidly as complexity increases". — [MentisOculi arXiv:2602.02465](https://arxiv.org/abs/2602.02465)

### Inferences
- The KeyFrame-Compass finding predicts that Omni reference or video conditioning will tend to re-stage a rendered guide, reproducing its semantics (what happens) but not its exact geometry or layout. This matches the team's owner rule that Omni output need only follow "similar motion + plausible physics". It also warns that pixel-exact end states, such as the exact sticker position or exact colour, cannot be assumed. (Inferred; the benchmark measured keyframes, not V2V guides.)
- DeepMind's own route to *controlled* dynamics (robot poses) is fine-tuning, not prompting. No DeepMind paper found here gets prescribed trajectories out of an off-the-shelf Veo or Omni API by prompting alone. (Inferred from absence plus the world-sim design.)
- The Physics-IQ Verified template (setup / scene / action / camera / style / scope) is a ready-made structure for Omni ground-truth prompts. Its SCOPE line mirrors VIPE's "Do not add anything else" and RushHour's "Do not add or remove anything". (Synthesis.)

### Gaps
- I found no DeepMind paper (2025–2026) that uses Gemini Omni specifically to *generate controlled synthetic training or ground-truth data* with a prescribed outcome. VIPE is the only DeepMind paper found that reports Omni numbers, and only on VPCT.
- The Veo world-sim paper does not publish its Nano Banana edit prompts or any filtering and rejection of edited frames.
- No primary Google documentation was consulted here for Omni resolution, duration or rewriter behaviour. This is likely covered by the sibling notes on the Gemini API docs.
- There is no Veo 3.1 or Omni technical report with fidelity ablations; none was found.

## Q4. Cross-cutting: image-to-video with a realistic first frame versus video-to-video editing of a rendered guide; sample counts and verifiers

### Takeaway
All the Google results rest on **image-to-video from one carefully edited photoreal first frame, plus a short, process-describing, constraint-heavy prompt**. None of the Google papers tests video-to-video editing of a rendered guide. The only evidence bearing on that route is indirect: Veo 3 ignores drawn motion annotations, and Omni re-stages keyframes. Best-of-N matters a lot: 10–20 videos per item, 5 image candidates per edit, and pass@10 well above pass@1. The verifiers that worked were **task-specific deterministic trackers** (colour or HSV tracking, template tracking along a permitted axis, background-difference checks), backed by a lenient VLM rubric rater validated against humans.

### Cited Findings
- Veo 3.1 on VPCT: VIPE (image edit) +18 pp; majority vote over 20 videos +8.7 pp; both together +27.7 pp. At a fixed budget, more first-frame variants beat more videos per variant. — [VIPE §5, Fig. 5](https://arxiv.org/html/2607.25537)
- Each VIPE item used 10 videos (App. E, Tab. 3). The freeform search used 20 variants per task, with the best-of-5 edits filtered by Gemini 3.1 Pro. — [VIPE App. E](https://arxiv.org/html/2607.25537)
- Veo 3 on 5×5 mazes: pass@10 78%. "Performance tends to improve substantially from k=1 to k=10 attempts". — [CoF §4](https://arxiv.org/html/2509.20328v2)
- First-frame annotation as control, meaning arrows or drawn trajectories, "does not work" on Veo 3. — [CoF App. D, Fig. 64](https://arxiv.org/html/2509.20328v2)
- Omni treats keyframes "as semantic references … rather than strict visual anchors" (KFS 0.371). — [KeyFrame-Compass](https://arxiv.org/html/2607.14202)
- Verifiers that were validated:
  - an HSV colour-centroid tracker for VPCT
  - a Gemini 3.1 Pro rubric rater: 85.6–87% agreement and 94–95% on clear cases, with no false positives
  - a VLM maze rater given a grid overlay: κ 0.252→0.583
  - a lenient algorithmic RushHour parser (κ 0.570), with NCC tracking along the permitted axis and background-difference checks behind an HSV shadow filter
  - [VIPE App. C, H](https://arxiv.org/html/2607.25537)
- RushHour's strict parser failed because "the first-moved car strays off its valid motion axis before the second car is moved". Multi-step, multi-object prescribed sequences are where the models break. — [VIPE App. H.4](https://arxiv.org/html/2607.25537)
- In the robotics world model, the human-scored binary success from 8 s rollouts is reliable enough to *rank* policies (MMRV 0.06, Pearson 0.86 out-of-distribution). It still under-predicts absolute success, and hallucinated objects remain a failure mode. — [Veo world sim](https://arxiv.org/html/2512.10675v1)

### Inferences
- **When I2V from a realistic first frame should win (inferred).**
  - Use it when the outcome is a *single, physically natural motion to a visible target*: slide to the matching sticker, ball rolls into the pocket, domino chain falls. Here the model's physics and realism priors do the work, and the prompt only needs to name the mover, the target and the freeze constraints. This is the regime where VIPE (VPCT) and the CoF physics demos succeed.
  - The recipe is:
    1. Stage the first frame photoreal: edit the render or diagram with Nano Banana, using element-by-element replacement and "Do not add anything else", with best-of-5 and a VLM check of layout, count and correspondence.
    2. Keep the target visible.
    3. State the outcome as a process with an explicit end state and a hold.
    4. Lock the camera twice.
    5. Freeze all non-movers.
    6. Generate N≈8–10 and keep the ones that pass a deterministic tracker.
- **When a rendered guide may still be needed (inferred).**
  - Multi-step, multi-object, ordered sequences (RushHour-like), exact trajectories, and colour-exact endings. Here the Google results show that prompting alone gives low yield. RushHour cars leave their axes, and Connect the Dots stays at 3–35%.
  - Omni's re-staging behaviour means a guide will steer semantics but not guarantee geometry, so the verifier has to be the hard gate either way.
  - No Google paper measures this trade-off directly.
- **Budget arithmetic.** In VIPE's own numbers, an edit variant is about 1/8 of a video. Spending more on first-frame candidates and filtering is cheap relative to video draws, and the paper finds it more effective per dollar. (VIPE §5 plus inference.)
- **Verifier design.** Colour or HSV tracking of the single moving hero object, a background-difference check for anything appearing or vanishing, and axis-constrained template tracking cover the team's families. Use a VLM rubric rater (lenient on artifacts, strict on the outcome) as a second gate. Give the VLM a grid overlay when positions matter. (Synthesis of App. H.)

### Gaps
- There is no head-to-head in any Google source between I2V with a solution-describing prompt and V2V restyle of a rendered guide. There are also no success rates for *prescribed-outcome* generation, as opposed to model-solved generation.
- There is no reported yield (the fraction of videos that are both physically plausible and outcome-correct) for Omni on physics families like bouncing balls or dominoes; VIPE's Omni number is VPCT only.
- Whether the Omni API applies a hidden prompt rewriter that could alter a solution-describing prompt was not established in these sources.
