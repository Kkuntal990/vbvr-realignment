# Community / third-party techniques for high-fidelity Omni video edits

*Compiled 2026-09-29. Scope: non-Google sources on `gemini-omni-1.1-flash` / Omni Flash edit
mode (Flow, AI Studio, Interactions API, and the fal / Runware / Scenario / ComfyUI wrappers).
Google's own docs and prompt guide are cited only where a community source repeats or tests
them. Every source is tagged **[first-hand]** (they ran the model and report what happened),
**[wrapper-doc]** (a provider's own documentation, reflects the API contract but rarely
measured behaviour) or **[hearsay]** (guide/listicle with no evidence of a run).*

**Coverage caveat.** Reddit (old.reddit is blocked from this environment), X posts (402
paywall) and YouTube transcripts could not be fetched directly; what is known about them
comes second-hand through blogs that quote them. See Gaps.

**Bottom line up front.** Nobody in the retrieved corpus has published a first-hand
render-to-photoreal *edit* of a CG/Blender clip with Omni. The closest things are (a) the
sketch-as-motion-guide *generation* recipe, (b) a one-line "turn this animation into live
action" V2V prompt with no result shown, and (c) a Sept-2026 six-model editing bake-off in
which Omni was the model most likely to *re-shoot* the scene instead of editing it. The
practical consensus that does exist is consistent across ~15 sources: one change per turn,
a preservation clause every time, explicit counts, references attached up front and cropped
clean, at most ~4 chained turns, 720p (1080p/4K are upscales of the same render), omit
`duration` in edit mode, and 720p/24fps/≤10 s source clips.

---

## 1. Sim2real / render-to-real with Omni edit

### What exists

| Source | Date | Type | What it says |
|---|---|---|---|
| jxp.com, "Gemini Omni Review: 22 Tests, 3 Failures, the 4-Turn Limit" — https://www.jxp.com/gemini-omni/blog/gemini-omni-review | 2026-05-21 | first-hand | Ran the sketch-to-video recipe: *"Turn this into realistic footage, using the drawing only as a guide for movement, do not show the drawing"* and reports the output *"borrowed motion path and silhouette from the sketch."* This is **generation from a drawing reference**, not edit mode on a video. |
| free-gemini-omni/awesome-gemini-omni-prompts (Case 10, credited to @arrakis_ai) — https://github.com/free-gemini-omni/awesome-gemini-omni-prompts | undated (repo active summer 2026) | hearsay (creator post relayed, no result shown) | V2V prompt verbatim: *"Turn this animation into live action."* No parameters, no failure notes. The only animation→real *edit* prompt found anywhere. |
| Atlabs prompting guide — https://www.atlabs.ai/blog/ultimate-gemini-omni-flash-prompting-guide-2026 | 2026-06-30 | hearsay | Extends the sketch recipe: *"Turn this into realistic footage, using the drawing only as a guide for movement. Do not show the drawing in the final video. Add natural ambient sound. Continuous smooth shot, cinematic lighting."* |
| Picsart guide — https://picsart.com/blog/how-to-use-gemini-omni/ | 2026-07-28 | hearsay | *"Use a drawing as a movement guide, then ask for realistic footage that follows it without showing the drawing itself."* |
| fal.ai learn, "How To Use Gemini Omni Flash 1.1" — https://fal.ai/learn/tools/how-to-use-gemini-omni-flash-1-1 | 2026-09-06 | wrapper-doc | The line *"Transform Blender renders and 3D previs into photorealistic video"* on this page describes **MiniMax H3 Max**, not Omni ("H3 Max uses the source clip to guide scene layout, camera movement, and timing, with optional image references for appearance"). Do not cite it as an Omni capability. Worth noting as an alternative model to try. |
| Runware 1.1 editing guide — https://runware.ai/docs/models/google-gemini-omni-flash-1-1/guides/editing-video | 2026-08-27 | wrapper-doc | Frames every edit as a re-render: *"edits are re-renders, not filters... The output is new footage that follows the source closely, and the tighter the prompt, the closer it follows."* Whole-frame restyle example (*"Restyle as a hand-drawn ink and watercolour illustration"*) is realism→stylised, i.e. the opposite direction from ours, with composition and camera pinned in the prompt. |

### What happens when Omni edits real (or real-looking) plates — the negative evidence

- **Everypixel Journal, "Which AI video editing model should you use? We ran six of them"** — https://journal.everypixel.com/6-video-editing-models — 2026-09-23 **[first-hand]**. One 8 s 720p café clip, five tasks (remove, add, background, relight, stylise), one generation per model, no re-rolls, no references or masks. Omni Flash *"regenerated motion and camera instead of editing"*; on background replacement *"the character moved differently and the camera drifted off its original path. It had re-shot the scene instead of relighting the set."* On relight it *"moved the light source and left the shadows pointing at the old one."* Stylisation produced *"a good-looking animated clip starring someone else entirely."* Unrequested regions changed *"by ten to sixty times the baseline noise"* (their metric). Verdict: good *"as a model that takes a clip and a description and makes something new... Just do not put it anywhere near a shot that has to match what was already filmed."* ~$1.35 per 10 s. Seedance 2.5, WAN 3.0, Kling 3.0 Pro and FLUX 3 held the performance while replacing backgrounds; WAN/Kling *"add unapproved elements (cars, hair)"*.
- **Higgsfield, "How to Edit Real Footage with Gemini Omni Flash"** — https://higgsfield.ai/blog/Higgsfield-Omni-VFX — published 2026-07-02, modified 2026-08-28 **[first-hand showcase]**. Their working recipe is an explicit *source lock* block: *"SOURCE LOCK: this is an added-creature event layered onto video, NOT a new generation. KEEP 1:1 the man's identity/face, his exact performance and hand movement, and the exact CAMERA."* and for integration realism *"Never pasted, never a flat fake overlay — real light in a real space."* Failures they still hit with that prompt: the added element appearing *before* the cue, *"screen reverting to original content"* mid-clip, and on a material swap *"Duplicated columns, flickering between one/two pillars"* despite *"Do NOT add a second pillar... there must be a total of ONE pillar visible in every frame."*
- **Higgsfield 2026 VFX guide** — https://higgsfield.ai/blog/gemini-omni-flash-vfx-video-editing — 2026-07-13 (mod. 08-28) **[first-hand showcase]**. Anti-CGI directive they use inside edit prompts: *"No robotic/CGI look, no floating, and no morphing shapes or extra limbs"*; forbidden list: *"Changing the original camera pan, altering the hand's position, modifying the office background."* Caveat: *"Multi-element interaction edits are a limitation worth testing."*
- **Rangy** — https://rangy.ai/blog/gemini-omni-video-model/ — 2026-08-14 **[first-hand]**: in 3D-ish scenes *"an object being handled visibly switched hands mid-clip."*
- **Designkit review** — https://www.designkit.com/blog/gemini-omni-ai-model-review — 2026-07-01 **[first-hand]**: style transfer rated the strongest feature (5/5, *"stable style across frames"*), product replacement keeps *"hand positioning, finger occlusion, and contact points"* in simple scenes, but *"logo and packaging precision"* needs QC and *"Signs, labels, billboards, or digital displays may distort or change across frames."*

### Realism vocabulary people use (all hearsay unless tagged)

- *"NOT a render/videogame/cartoon/plastic/over-saturated look"*, *"real textures, natural sheen (not glossy/plastic/CGI-clean)"* — anti-slop blocks quoted in the roo.beehiiv / soralum prompt collections (May–Aug 2026).
- *"No CGI smoothness, real iPhone camera texture"*, *"authentic phone footage grain, unpolished raw recording"* — dxbuilder UGC guide, 2026-09-23 **[hearsay; not Omni, generation not edit]**.
- *"match scene lighting, white balance, grain, 4K sharpness and handheld jitter on every frame"* — Higgsfield integration wording.
- Moe Lueker — https://moelueker.com/blog/gemini-omni-prompts — 2026-08-06 **[first-hand, 2 weeks, filmed footage of himself]**: *"Describe the light. 'Match the lighting on me to the new scene' is the difference between fake and real."* and *"Name the timing for motion shots. 'Keep the timing of every catch and throw identical' is what stops it from re-animating you."*

### Answer to Q1

No one has shown a working CG→real edit. The community's *inference* from adjacent results is: describe the target as photographic material properties and light, pin composition/camera/timing in a preservation clause, and expect Omni to re-shoot rather than re-skin (Everypixel). The one piece of direct-domain evidence in our own memory — `omni-g5-composite-guide.md` — is consistent with this: raw Omni on a rendered guide is a re-stage, and the phrase *"computer rendering… real footage of this real scene"* trips the input filter.

---

## 2. Multi-turn editing (`previous_interaction_id`)

### Does a second turn change the video?

Yes — no source reports an identical/unchanged output on a follow-up turn. What they report is the opposite problem: cumulative drift.

- **LobeHub PR #17572** — https://github.com/lobehub/lobehub/pull/17572 — summer 2026 **[first-hand developer test]**: *"Continued the same topic with previousGenerationId; after the request-contract fix, the edit completed in 75 seconds and changed a red paper boat to yellow while preserving the scene."* Also: *"The Omni API has no duration parameter, so none is exposed"* (edit mode).
- **jxp.com** (2026-05-21) **[first-hand]**: five-turn violinist chain. Turns 1–4 succeeded (turn 4 *"Add soft afternoon sunlight from the left"* → *"Lighting shifted, character consistency intact"*). Turn 5 (*"make her wear a red dress"*) → *"The bowing motion lost timing. Her left hand drifted slightly off the fingerboard."* Conclusion: *"The reliable ceiling is 4 turns. Turn 5 is where drift begins."* Re-anchoring at turn 3 *"extended stable output by roughly one additional turn."*
- **Morphic 1.1 guide** — https://morphic.com/resources/how-to/gemini-omni-flash-1-1-guide — Aug 2026 **[hearsay, repeats the above]**: *"Four edits per chain. Past that, drift creeps in. Re-anchor with: keep all character details exactly as they are, only change X"* and *"Attach everything up front. A reference added mid-conversation destabilizes a scene that was holding."*
- **AtlasCloud hands-on** — https://www.atlascloud.ai/blog/tips/google-gemini-omni-testing-results — 2026-05-25 **[first-hand]**: follow-up edits applied (colour/lighting) but the collision *"felt staged"* with *"cars adjusting their angles right before impact"*; a music-removal turn half-worked: *"in the second half, the background music inexplicably crept back in."* A camera-rotate turn produced *"a noticeably jarring and abrupt cut."* Character swap lost *"the lip bite, the shifty glance, the small smile."*
- **AtlasCloud 1.1 workflow** — https://www.atlascloud.ai/blog/tips/gemini-omni-1.1-flash-video-editing — 2026-09-02 **[first-hand case studies]**: *"Each edit can still introduce drift in a face, hand, reflection, sound, or background detail"*; *"If a run fails, make the next attempt smaller. Do not stack a new background, new outfit, and new action onto a weak first pass."*

### Recipes

- **One change per turn** — universal. eachlabs (2026-05-22): *"Make one change per turn when precision matters."* AI Unfiltered (2026-06-04, first-hand): *"Each change request should modify one thing. Two at most... Change [X]. Keep everything else identical."* ComfyUI blog (2026-08-28): *"keep everything else the same"* with short prompts.
- **Restyle first, then fix details** — implied by AtlasCloud's *"make the next attempt smaller"* and Morphic's re-anchor, never demonstrated as such.
- **Parallel instead of chained** — Runware 1.1 (2026-08-27): chain by feeding *"each output back as the next call's `inputs.video`"* (32 MB cap per step) but *"recommends using parallel edits for independent changes to avoid drift accumulation."* fal.ai (2026-09-06): *"For a catalog with six colorways in it, that's one video generation and five edits"* — all from the same base, not a chain.
- **Explicit `task` blocks chaining** — Google API behaviour reported in wrapper docs/summaries: setting `generation_config.video_config.task` forces a standalone workflow and prevents `previous_interaction_id` chaining. LiteLLM PR #83 (2026-09-19) sets `task = edit` for single-shot edits from a source clip and deliberately omits duration: *"Edit output follows the source clip, so a duration clause would fight the source."*
- **Provider limits** — Scenario help (updated ~2026-09-16): *"Multi-turn editing is not supported. Each Edit run is one-shot."* fal edit endpoint exposes only `prompt`, `video_url`, `resolution`.

---

## 3. Image references combined with edits

### Whether refs are even accepted in edit mode — conflicting

| Surface | Refs with a source video? |
|---|---|
| Runware v1.0 edit guide (2026-06-30) | Yes, capped at **5** (*"Use a reference image to lock a style, character, or product into the edit"*). |
| Runware v1.1 edit guide (2026-08-27) | **No**: *"`inputs.referenceImages`, `inputs.referenceVideos`, and `inputs.frameImages` are all rejected here. An edit is the clip plus the prompt."* |
| Scenario Edit model (Sept 2026) | Yes, *"1 to 5 reference images to steer the new subject or look."* |
| google-gemini/gemini-skills `gemini-omni-flash-api` SKILL.md (Google-authored repo; read via `gh`) | Refs shown with `--extend` (*"Extend this video. The character in <IMAGE_REF_0> enters..."*) and with plain generation; the `--video` edit examples carry no refs. |
| Higgsfield (2026-07-13) | *"up to 7 reference images per prompt, plus text and video inputs simultaneously."* |

Treat ref-in-edit as provider-dependent and verify on the raw API before designing around it.

### Binding tricks

- **Position tags** — `<IMAGE_REF_0>` is the first image in upload order (fal, ComfyUI, Runware all agree). Atlabs example: *"Keep the character from image_0 exactly, only change the environment to a neon-lit rooftop at night."* Runware refs guide: *"Point at references by position. 'The trainer from the first reference image'"*, and *"Name the ingredients you can see rather than gesturing at the reference."*
- **Crop tight, plain background, no clutter** — Sagnik Bhattacharya — https://sagnikbhattacharya.com/blog/gemini-omni-image-to-video — 2026-05-20 **[first-hand workflow]**: *"Crop the reference so the main subject is obvious. Remove clutter, tiny text, and background elements that the model might treat as important."* Runware: *"mid-shot portraits for people. Waist-up, neutral background."*
- **Write the preserve list** — Sagnik: *"Name what must be preserved. Write a short list: product shape, logo position, chart direction, character outfit, colour palette, or room layout."* Runware: close the prompt with the details that *"must not change."*
- **Attach all refs on turn 1** — Morphic (above).
- **Busy refs get misread as content** — Sagnik: *"If the image contains five products, three people, and tiny text, the output will be harder to control."* Extra props risk being treated as central.

### Keeping counts exact / stopping duplicates

- Higgsfield's phrasing (*"take that exact existing object and change only its properties... do NOT add a duplicate, second instance"*, *"No pink vase anywhere after the swap"*) is the best available wording — and still produced duplicated / flickering pillars. Counts are not reliably honoured.
- AtlasCloud (2026-05-25, first-hand): *"out of nowhere, one marble inexplicably split into two."*
- PixVerse test (2026-07-02, first-hand generation): *"the prompt asked for no human hands, but a hand appears."*
- Tracked-subject ceiling: jxp *"1–2 tracked objects reliably, 3 mostly reliably, 4 or more unreliably"*; Morphic *"Hold it to three."*
- eachlabs: negative guidance helps at the margin (*"'don't add seahorses' and 'don't add text'"*), no measurement.

### Small marks (stickers, labels)

- Sagnik: *"Keep important labels readable, but do not depend on generated video to preserve small text."*
- Moe Lueker (first-hand): *"Small or fancy typography garbles. Large text renders clean."*
- jxp (first-hand): Japanese caption — *"11 out of 46 characters were actual readable hiragana"*; dense CJK glyphs *"consistently misformed."*
- Designkit (first-hand): labels *"may distort or change across frames."*
- Invideo review (30+ tests, undated ~June 2026): tracked text overlays *"held coherent and smooth, the overlay tracking its mark perfectly"* — for *generated* overlays, not preserved source marks.
- Nothing in the corpus tests preserving a *source* sticker/marker through a restyle; expect drift and gate it.

---

## 4. Fidelity knobs

| Knob | Evidence | Verdict |
|---|---|---|
| **1080p / 4K vs 720p** | Segmind 1.1 review — https://blog.segmind.com/gemini-omni-1-1-flash-features-examples-and-1-0-compared/ — 2026-08-31 **[first-hand pixel-correlation test]**: *"720p, 1080p and 4K correlate at 0.998 and above"* — same render, upscaled. Invideo: *"generates natively at 720p with a free upscale to 1080p."* | No fidelity gain above 720p; use 720p for everything, upscale separately if you must. |
| **360p drafts** | BuildFastWithAI (2026-08-29) and AtlasCloud (2026-09-02): screen at the lowest resolution, re-run the keeper. 360p is ~60% faster and one-third the cost (wrapper docs). | Use 360p to screen *prompt wording* only; do not judge realism at 360p. |
| **thinking_level** | Only wrapper-doc summaries mention `low`/`high`; **no community measurement for video edits** found. | Gap. |
| **seed** | AtlasCloud 1.1 API guide: *"use a fixed seed only after you find a branch worth iterating on."* Runware: results *"may still vary due to model stochasticity."* No determinism test published. | Fix seed for controlled A/B of *prompt wording* on the same base; do not assume bit-exact. |
| **duration** | Runware 1.1: *"Leaving `duration` out is what makes this an edit... a duration turns an edit into an extension silently. This is the single easiest mistake to make in this mode."* LiteLLM, LobeHub, fal, Scenario all omit it. Output *"inherits the source's dimensions and runtime"* (Runware v1.0), *"Edit inherits duration and aspect from the source. No override"* (Scenario). | Omit. Source must be 3–10 s (Runware); a 4 s clip is in range. |
| **Source resolution/fps/size** | gemini-skills `upload_file.py` warning: *"Gemini Omni Flash is optimized for editing 10s videos at 720p/24fps"*; `prep_video.py` scales to max 1280×720 / 720×1280 *"without stretching"*. Size caps: Runware <32 MB; LiteLLM inline base64 ≤14 MiB (20 MB request limit); Runway <100 MB. Output is 24 fps. | Deliver 1280×720 (or 720×1280), 24 fps, H.264, ≤10 s, small file. |
| **Aspect / letterboxing** | Only 16:9 and 9:16 exist; *"The edit endpoint has no aspect ratio field at all"* (fal). No source tests a square or 4:3 input. | Gap — a square top-down clip must be padded or cropped to 16:9 by us before upload; test pad vs crop. |
| **Source clip qualities** | Runware v1.0 (2026-06-30): *"Stable, well-lit source footage edits cleanest. Motion blur and low light add frame-to-frame drift."* AtlasCloud (09-02): single continuous shot, readable action, avoid cuts, dense subtitles, logo-heavy clothing, fast occlusion. | A static, well-lit render is the favourable case. |
| **Audio** | gemini-skills `--strip-audio` regenerates audio; AtlasCloud: never assume source audio survives. | Strip audio; irrelevant to us. |
| **Prompt length** | Runware: ~3 sentences, *"Describe only what changes, then pin the rest"*; *"every extra clause is another thing the model believes it has permission to change."* eachlabs: *"Over-describing can actually pull against its instincts."* Scenario (contrary): *"Long, specific edit prompts outperform vague ones."* Higgsfield uses very long lock blocks successfully. | Two schools; the Higgsfield long-lock block is the only one demonstrated on real plates. Length spent on *locks* is fine; length spent on *description* invites re-render. |

---

## 5. Failure modes and workarounds

| Failure | Evidence | Workaround reported |
|---|---|---|
| **Re-staged / re-shot scene, camera path changes** | Everypixel 09-23 (first-hand); Invideo: *"Physics and camera-angle prompts land about 50/50, sometimes even altering the geography of the shot."* AtlasCloud 05-25: abrupt cut on camera change. | Lock block: *"Do NOT re-frame, re-time, re-angle, re-cut"*; camera vocabulary *"static," "locked off," "fixed"* (eachlabs); *"Keep the exact motion, timing, and camera path unchanged"* (Scenario). None of these are shown to eliminate it; gate with a tracker. |
| **Extra / duplicated objects, ignored negatives** | Marble split (AtlasCloud), hand appeared despite "no hands" (PixVerse), duplicated pillars (Higgsfield), object switched hands (Rangy). | Explicit count + "exactly ONE" + "no X anywhere in any frame" (Higgsfield); ≤3 tracked subjects; best-of-N and verify. |
| **Partial edit / reversion** | Higgsfield: *"screen reverting to original content"*; AtlasCloud: music *"crept back in"* in the second half. | Smaller edits; re-run. |
| **Lighting continuity** | Everypixel: light moved, shadows stayed. | Say *"Match the lighting on me to the new scene"* (Lueker); describe light direction explicitly. |
| **Identity drift under restyle** | Everypixel: stylised clip *"starring someone else entirely"*; Designkit 3/5 consistency. | Reference image of the subject; re-anchor clause. |
| **Drift after ~4 turns** | jxp, Morphic, AtlasCloud. | ≤4 turns; re-anchor at turn 3; parallel edits from the base. |
| **Frame-rate wobble** | Invideo: *"drops from fluid animation into a choppy 8 to 12 fps look."* | None reported. |
| **Text/labels** | jxp, Lueker, Designkit (above). | Large marks only; keep on-screen text in English (Morphic). |
| **"Keep everything else the same" not respected** | Everypixel's whole finding; Runware: over-description widens the permission set. | Shorten description, lengthen locks; one change; parallel not chained. |
| **Input blocked / silent empty output** | Google dev forum thread — https://discuss.ai.google.dev/t/omni-video-editing-instantly-rejects-harmless-prompts-in-flow-and-gemini-app/147152 — 2026-05-22 → 08-29 **[first-hand, multiple users]**: *"apply a green cinematic color grade to the uploaded video while preserving the same scene motion and content"* rejected; message *"I can't generate that video. Try describing another idea."*; charlie_antiporda: *"i changed some wordings on the prompt and placed in 'safe' words, but still unsuccessful."*; NW94: Flow *"completely disregards the image uploaded and does its own thing."* No staff fix. Agentpedia (Jul 2026) quoting Reddit user manubfr: *"All of my innocent clips were rejected by Omni. The only vids it will edit are the ones it created itself"* — cause was UK region. Silent-failure signature: HTTP 200 with `total_output_tokens: 0` (also stated in the gemini-skills SKILL.md: EEA, CH, UK and *"some US states"* cannot upload videos for edit). Segmind (2026-07-21, first-hand, 16 requests): most "blocks" were HTTP 406 validation errors, not 400 policy blocks; check `blocked_side` (`input` = prompt or media rejected up front); remove real names; use synthetic refs for humans; rejections are free. Our memory: *"computer rendering…real footage of this real scene"* trips the input filter. | Print full response body; check region; check `blocked_side`; avoid "shoot", brand/person names, and (ours) the "rendering→real footage" framing — describe the *target look* rather than the *source's fakeness*. |

---

## Ranked techniques to try — rendered → photoreal edit of a 4 s static top-down desk clip, two items sliding onto same-colour star stickers

Ranked by (evidence strength × relevance to a static, two-object, sticker-bound plate). Each is one variable; run as separate arms.

1. **Source prep to the model's sweet spot.** 1280×720, 24 fps, H.264, audio stripped, ≤14 MiB, omit `duration`, `resolution=720p`. If the render is square, make **pad-to-16:9** vs **crop-to-16:9** the first A/B — nothing in the corpus covers square input, and cropping a top-down plate would cut the stickers. (gemini-skills prep_video; Runware; LiteLLM.)
2. **Higgsfield-style lock block, description-light.** Structure: transformation verb + target material/light in one sentence, then a lock list. Draft: *"Re-render this clip as real photographed footage of the same desk: real wood grain and paper texture, soft natural window light with real contact shadows, subtle sensor grain, no plastic sheen. SOURCE LOCK: this is a re-texture of the existing shot, NOT a new generation. Keep 1:1 the locked-off top-down camera, the framing, the timing and exact paths of both sliding objects, and the number, colour and positions of every star sticker. Exactly two moving objects and exactly N stickers in every frame; do not add, remove or duplicate any object. Keep everything else the same."* Rationale: lock length is the only demonstrated success pattern on real plates; description length invites re-render (Runware, eachlabs). Avoid "computer rendering", "real footage of this real scene", "shoot".
3. **Explicit counts + "no X anywhere in any frame" + "exactly ONE" phrasing** for stickers and sliders (Higgsfield wording). Expect it to fail sometimes (duplicated pillars, split marble) — so pair with **best-of-N and a deterministic verifier** (our own model-family memory: exact verifiers +4–14 pp beat model swaps).
4. **Two-stage split rather than one prompt: (a) materials/lighting only, then (b) a separate turn for the sticker marks** — Morphic/AtlasCloud "make the next attempt smaller"; keep the chain ≤3 turns and re-anchor on turn 2 (*"keep all object positions, counts and the camera exactly as they are, only change X"*). If turn (b) drifts, run (b) as a **parallel edit from the base** instead of chaining (Runware).
5. **References attached on turn 1, tight-cropped, plain background, bound by position and named** — one photo per slider object, one of the sticker sheet. Verify first that your surface accepts refs with `inputs.video` (Runware 1.1 rejects; Scenario/Runware 1.0 accept ≤5). Our own finding (refs-transfer adds stickers/rescales) matches the community warning that busy or mid-chain refs destabilise the scene — so if refs are used, keep them to ≤3 and never introduce one after turn 1.
6. **360p to screen wording, 720p to judge realism; never buy 1080p/4K for fidelity** (Segmind 0.998 correlation).
7. **Fixed seed only for controlled prompt A/Bs on the same base**; do not rely on determinism.
8. **Lighting statement with direction** (*"soft window light from the upper left, shadows falling lower right"*) to avoid the moved-light/stale-shadow continuity error (Everypixel, Lueker).
9. **Static-camera vocabulary** in the lock (*"static, locked-off, fixed overhead camera"*) — cheap, unmeasured (eachlabs).
10. **Fallback model arm**: MiniMax H3 Max on fal explicitly advertises render→photoreal with a source clip guiding layout/camera/timing and optional appearance refs; Seedance 2.5 / Kling 3.0 Pro / WAN 3.0 held performance and layout in the Everypixel bake-off where Omni did not. A one-clip cross-model comparison would tell us whether Omni is the right tool for a *match-the-plate* edit at all.

---

## Gaps

- **No first-hand CG/Blender/game → photoreal Omni edit exists in the retrieved corpus.** The animation→live-action prompt is one line with no result; the Blender→photoreal claim on fal is about H3 Max.
- **Reddit (r/aivideo, r/GeminiAI, r/StableDiffusion) not directly readable** from this environment; only relayed quotes (manubfr via Agentpedia, @Zacatac_391 via a May leak article). Worth a manual pass.
- **X threads unreadable** (Jerrod Lew "Edit any video with Gemini Omni Flash" post returned 402). Creator threads are where sim2real experiments would most likely be posted.
- **YouTube transcripts not fetched**; "8 Insane Ways to Use Gemini Omni Flash" (youtube.com/watch?v=6G5-tz6yiYs) returned no description.
- **No arXiv paper (2026) uses Omni or Veo 3.x *editing* as a tool for sim2real.** The nearest are "Evaluating Gemini Robotics Policies in a Veo World Simulator" (arXiv:2512.10675, Veo as a simulator, not an editor), OmniVBench (arXiv:2609.22069, reference-to-video benchmark, models unnamed in the abstract) and VideoArgus (arXiv:2608.05485, editing evaluation, models unnamed in the abstract). Neither abstract mentions Omni; full texts not checked.
- **`thinking_level` and `seed` effects on edit fidelity: unmeasured anywhere.**
- **Square / 4:3 input handling (pad vs crop) untested anywhere.**
- **Preserving *source* small marks (stickers) through a restyle: untested anywhere**; all text evidence concerns generated text.
- **Refs-in-edit availability conflicts across providers** (Runware 1.0 yes/1.1 no; Scenario yes); needs a direct API check on `gemini-omni-1.1-flash`.
- **Everypixel is n=1 per task with no re-rolls** — strong on direction, weak on rate.

## Source index (dated, tagged)

- Everypixel Journal six-model edit bake-off — 2026-09-23 — first-hand — https://journal.everypixel.com/6-video-editing-models
- Segmind, Omni 1.1 vs 1.0 — 2026-08-31 — first-hand — https://blog.segmind.com/gemini-omni-1-1-flash-features-examples-and-1-0-compared/
- Segmind, 9 fixes for rejections — 2026-07-21 — first-hand — https://blog.segmind.com/gemini-omni-flash-keeps-rejecting-your-prompts-9-fixes-that-actually-work/
- Higgsfield, Edit Real Footage — 2026-07-02 / 08-28 — first-hand showcase — https://higgsfield.ai/blog/Higgsfield-Omni-VFX
- Higgsfield, VFX guide — 2026-07-13 / 08-28 — first-hand showcase — https://higgsfield.ai/blog/gemini-omni-flash-vfx-video-editing
- jxp.com 22-test review — 2026-05-21 — first-hand — https://www.jxp.com/gemini-omni/blog/gemini-omni-review
- AtlasCloud hands-on — 2026-05-25 — first-hand — https://www.atlascloud.ai/blog/tips/google-gemini-omni-testing-results
- AtlasCloud 1.1 editing workflow — 2026-09-02 — first-hand — https://www.atlascloud.ai/blog/tips/gemini-omni-1.1-flash-video-editing
- Moe Lueker, 20 prompts — 2026-08-06 — first-hand — https://moelueker.com/blog/gemini-omni-prompts
- Designkit review — 2026-07-01 — first-hand — https://www.designkit.com/blog/gemini-omni-ai-model-review
- Rangy — 2026-08-14 — first-hand — https://rangy.ai/blog/gemini-omni-video-model/
- Invideo 30+ tests — ~June 2026 — first-hand — https://invideo.io/blog/gemini-omni-flash-review/
- PixVerse review — 2026-07-02 — first-hand — https://pixverse.ai/en/blog/gemini-omni-video-model-review
- Karo Zieminski Substack — 2026-05-21 — first-hand — https://karozieminski.substack.com/p/gemini-omni-flash-ai-video-editable-reality
- AI Unfiltered guide — 2026-06-04 — first-hand — https://aiunfiltered.beehiiv.com/p/gemini-omni-prompting-guide-what-every-other-guide-gets-wrong
- Sagnik Bhattacharya, image-to-video — 2026-05-20 — first-hand workflow — https://sagnikbhattacharya.com/blog/gemini-omni-image-to-video
- Google dev forum, rejections thread — 2026-05-22 → 08-29 — first-hand users — https://discuss.ai.google.dev/t/omni-video-editing-instantly-rejects-harmless-prompts-in-flow-and-gemini-app/147152
- Agentpedia, why Omni refuses clips — Jul 2026 — relays Reddit — https://agentpedia.codes/blog/why-gemini-omni-flash-refuses-your-clips
- LobeHub PR #17572 — 2026 — first-hand dev test — https://github.com/lobehub/lobehub/pull/17572
- LiteLLM (nolgiainc fork) PR #83 — 2026-09-19 — implementation — https://github.com/nolgiainc/litellm/pull/83
- google-gemini/gemini-skills `gemini-omni-flash-api` SKILL.md — Google-authored repo — via `gh api`
- Runware 1.1 editing guide — 2026-08-27 — wrapper-doc — https://runware.ai/docs/models/google-gemini-omni-flash-1-1/guides/editing-video
- Runware 1.1 references guide — 2026-08-27 — wrapper-doc — https://runware.ai/docs/models/google-gemini-omni-flash-1-1/guides/reference-driven-video
- Runware 1.0 editing guide — 2026-06-30 — wrapper-doc — https://runware.ai/docs/models/google-gemini-omni-flash/guides/editing-video
- fal.ai learn — 2026-09-06 — wrapper-doc — https://fal.ai/learn/tools/how-to-use-gemini-omni-flash-1-1
- Scenario help — ~2026-09-16 — wrapper-doc — https://help.scenario.com/articles/5851558176-the-gemini-omni-family-the-essentials
- ComfyUI blog — 2026-08-28 — wrapper-doc — https://blog.comfy.org/p/gemini-omni-11-flash-in-comfyui-faster
- Morphic 1.1 guide — Aug 2026 — hearsay — https://morphic.com/resources/how-to/gemini-omni-flash-1-1-guide
- Atlabs prompting guide — 2026-06-30 — hearsay — https://www.atlabs.ai/blog/ultimate-gemini-omni-flash-prompting-guide-2026
- eachlabs prompt guide — 2026-05-22 — platform guide — https://www.eachlabs.ai/blog/how-to-write-better-gemini-omni-prompts
- Picsart guide — 2026-07-28 — hearsay — https://picsart.com/blog/how-to-use-gemini-omni/
- free-gemini-omni/awesome-gemini-omni-prompts — undated — relayed creator prompts — https://github.com/free-gemini-omni/awesome-gemini-omni-prompts
- Anil-matcha/Awesome-Gemini-Omni-API-Prompts — undated — hearsay — https://github.com/Anil-matcha/Awesome-Gemini-Omni-API-Prompts
- dxbuilder phone-footage guide — 2026-09-23 — hearsay, not Omni — https://dxbuilder.io/blog/how-to-create-realistic-phone-footage-ai-ugc-230926
