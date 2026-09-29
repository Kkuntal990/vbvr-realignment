# Gemini Omni 1.1 Flash — official guidance on EDIT + REFERENCES + MULTI-TURN

Research note, 2026-09-29. Scope: what Google itself documents, beyond the basics we already use
(role tags, `task` enum, `thinking_level`, `previous_interaction_id`, "keep everything else the
same", short edit prompts, multi-shot default). Everything below is quoted verbatim from a fetched
raw page unless marked *[inference]*. Sources fetched raw with curl and diffed against a Wayback
snapshot where a "last updated" date fell inside the window of interest.

## Sources and their dates

| Source | URL | Date on page / last change |
|---|---|---|
| Gemini API Omni guide | https://ai.google.dev/gemini-api/docs/omni | "Last updated 2026-09-23 UTC." — **diff vs the 2026-09-17 Wayback snapshot (web.archive.org/web/20260920044200) shows the only change is added Go code samples; zero prose changes** |
| Gemini API model page | https://ai.google.dev/gemini-api/docs/models/gemini-omni-flash | "Last updated 2026-08-27 UTC." / "Latest update August 2026" |
| Interactions API reference | https://ai.google.dev/api/interactions-api | undated |
| Release notes | https://ai.google.dev/gemini-api/docs/changelog | last Omni entry Aug 27, 2026 (GA); "gemini-omni-flash-preview endpoint will be deprecated on September 30, 2026" |
| DeepMind Omni page | https://deepmind.google/models/gemini-omni/ | undated |
| DeepMind prompt guide | https://deepmind.google/models/gemini-omni/prompt-guide/ | undated |
| DeepMind model card | https://deepmind.google/models/model-cards/gemini-omni-flash/ | undated |
| Google blog, Omni 1.1 launch | https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-omni-1-1-flash/ | Aug 27, 2026 |
| gemini-skills `gemini-omni-flash-api` | https://github.com/google-gemini/gemini-skills/tree/main/skills/gemini-omni-flash-api (files: `SKILL.md`, `scripts/upload_file.py`, `scripts/video/{generate_video,inspect_video,prep_video}.py`; **no `references/` directory exists**) | content commits 2026-08-27 ("Gemini Omni 1.1 Flash skill updates", "address review feedback on ... reference video indices"); 2026-09-02 commit is doc-link housekeeping only |
| Cookbook `Get_started_Omni.ipynb` | https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb | 2026-08-27 (Omni 1.1 rewrite), 2026-09-07 (model-name fix only) |
| Google Flow help — edit | https://support.google.com/labs/answer/16935718 | undated |
| Google Flow help — create / ingredients | https://support.google.com/flow/answer/16353334 | undated |
| Google Flow help — models | https://support.google.com/flow/answer/16352836 | undated |
| Vertex / Agent Platform — edit videos | https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/edit-videos | overview + prompt guide pages "Last updated 2026-09-28 UTC." |
| Vertex — generate from references | https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/generate-videos-from-references | as above |
| Vertex — extend videos | https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/extend-videos | as above |
| Vertex — video prompt guide | https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/video-gen-prompt-guide | "Last updated 2026-09-28 UTC." (Veo-generic content; no Omni-specific editing guidance) |
| Gemini app overview | https://gemini.google/overview/video-generation/ | undated |

---

## 1. EDIT source video + IMAGE references in the same call

### 1a. The tag grammar (Gemini API guide, "Declaring sources and references")

> "For more complex cases with multiple media inputs and multiple roles, you can use explicit prefix tags paired with natural language instructions. You should declare these sources and references at the start of your prompt."
> - `[# Sources <VIDEO_0>@Video1]` will use the video as the primary source video to edit or modify.
> - `[# Sources <PREVIOUS_VIDEO>@Video1]` will use the video from the previous turn to extend.
> - `[# References <IMAGE_REF_0>@Image1 <IMAGE_REF_1>@Image2]` will use both images as references.
> - `[# References <IMAGE_REF_0>@Image1 <VIDEO_REF_0>@Video1]` will use both an image and a video as a reference.
>
> "Add guiding instructions at the end of your prompt:
> - For reference images: `"Use the given image(s) as references for video generation. The images should not be used as literal initial frames."`
> - For reference videos: `"Use the given video(s) as references. Do not use them as a source for video editing."`"

— https://ai.google.dev/gemini-api/docs/omni

The two worked examples on that page (both are *generation*, not edit):

> `[# Sources <FIRST_FRAME>@Image1] [# References <IMAGE_REF_0>@Image2] a woman <IMAGE_REF_0> is walking. Use Image1 as the starting frame. Use Image2 as a reference for the video generation.`
>
> `[# References <IMAGE_REF_0>@Image1 <VIDEO_REF_0>@Video1] The woman in <VIDEO_REF_0> is playing the violin shown in <IMAGE_REF_0>. Use Video1 as a character reference and Image1 as an object reference.`

**There is no official example that combines `[# Sources <VIDEO_0>@Video1]` with `[# References <IMAGE_REF_n>@ImageN]` in one prompt.** The grammar permits it (the list defines both halves and shows the FIRST_FRAME+reference pairing), but Google never shows the edit+reference case with explicit tags.

### 1b. Simple-tag style reference (official)

> "`<IMAGE_REF_N>`: use the image as a reference, for example: `in the style of <IMAGE_REF_0> a woman <IMAGE_REF_1> is walking` (combines style reference from the first image and subject reference from the second image). Image references start from 0."

— https://ai.google.dev/gemini-api/docs/omni  (same text in SKILL.md)

The skill's CLI example for a style reference: `"A cybernetic warrior in the style of <IMAGE_REF_0>" --image reference.png`.

### 1c. Edit + image reference: the only official code (it is the EXTEND case)

> "Extending with reference media — You can provide reference images in the `input` array along with your prompt to introduce new characters or elements into the extended video:"
> ```python
> input=[
>     {"type": "video", "uri": video_file.uri},
>     {"type": "image", "uri": character_img.uri},
>     {"type": "text", "text": "Extend this video: have the character shown in <IMAGE_REF_0> enter the scene and wave."}
> ],
> ```

— https://ai.google.dev/gemini-api/docs/omni. Part order: **video, then image(s), then text**; the image is addressed by simple tag only, no `[# Sources …]` block.

> "Omitting the `task` parameter allows passing in reference images (`--image`) and reference videos (`--video-reference`) during video extensions to introduce new characters, objects, or styles seamlessly into the extended scene. If `task="extend"` is explicitly set, multimodal references cannot be passed."

— SKILL.md. The API guide says the same for `task` generically: "using the task field adds some constraints" / "adds strict constraints to the model".

### 1d. How Google's own script composes the prompt (`generate_video.py`, skill repo)

Input-part order the script emits: first_frame → last_frame → reference images → source video (`--extend`) → source video(s) (`--video`) → reference videos → text. Tag block is auto-prepended **only in the extend path**:

```python
if "[# Sources" not in prompt and "[# References" not in prompt:
    if extend_video:
        sources_part = "[# Sources <VIDEO_0>@Video1]"
        ...
        img_start_num = (2 if last_frame and last_frame != first_frame else 1) if first_frame else 0
        for idx, _ in enumerate(ref_images):
            ref_parts.append(f"<IMAGE_REF_{idx}>@Image{img_start_num + idx + 1}")
        vid_start_num = 1
        if video_path: vid_start_num += len(video_path) or 1
        for idx, _ in enumerate(ref_videos):
            ref_parts.append(f"<VIDEO_REF_{idx}>@Video{vid_start_num + idx + 1}")
        if ref_parts:
            prompt_text = f"{sources_part} [# References {' '.join(ref_parts)}] {prompt_text}"
```

So the numbering convention in Google's own code is: `@ImageN` / `@VideoN` are **1-based counters per media type in input order** (a source video is `Video1`, reference videos start at `Video2`); `<IMAGE_REF_n>` / `<VIDEO_REF_n>` are **0-based reference indices**. For a plain `--video` edit the script sends the raw prompt with **no tag block at all** and relies on the model inferring the edit. The commit fixing this ("Dynamically calculate reference video starting index based on preceding video inputs", 2026-08-27) confirms the source video occupies `Video1`.

Also from the script: `generation_config.video_config.task` is set **only** when `task` is given **and** `previous_interaction_id` is absent; `aspect_ratio` is always sent (default `16:9`) except for `task="extend"`; `duration` and `resolution` go in `response_format`.

### 1e. Official example prompts that edit a video using an image

DeepMind, "Edit real videos based on images — Use reference images to edit your creations":

> "When the hand opens, make a vast 3d architectural structure based on this image start building upward, sitting in the palm of the hand, reflecting prismatic light onto the hand and table. It builds with a 3d wireframe holographic effect. No music, just realistic real world sound."
>
> "When the hand opens, reveal a physical photorealistic flying machine based on this sketch, floating above the hand, propeller spinning. No music, just realistic sound."

"Swap characters or objects with a reference image — Provide an image of a character with your video, and the new character will match your motion and dialogue seamlessly." Prompt (three examples, identical): **"turn me into this character"**.

"Edit over multiple turns, with consistency" (violinist): "Transport the violinist to the image environment" → "Make the violin invisible" → "Change the camera angle to be over the violinist's shoulder."

"Transfer motion and styles — Apply motion and style references from an image or video across to your output.":
> "Apply the pose and motion from input video to provided character from this image. Apply style from image reference to the new video"
> "Rose is made from this crystal-like material"
> "Apply the motion of the whale swimming from the provided video to the provided image of fluid reflective material. Do not show the whale or water; instead, have this reflective moving material form a shape that resembles the whale as it swims. Replace water with white smooth material shapes that move"

"Combine multiple inputs":
> "Imagine the world gradually changing into retro futuristic style (grainy and moody as <image>) as I walk. Use the audio for a retro-futuristic background music. 10s."

— https://deepmind.google/models/gemini-omni/

DeepMind prompt guide, "Apply new styles":
> "Want to reimagine how a scene looks, while maintaining the original motion and details? Ask Gemini Omni to apply a new style – like anime, claymation, or watercolour."

— https://deepmind.google/models/gemini-omni/prompt-guide/ (the example there is text-only, a four-part crayon → pencil → glass → risograph progression).

Gemini API guide, image-to-video (the official "make a drawing real" prompt):
> "turn this into realistic footage, using the drawing only as a guide for movement, do not show the drawing in the final video"

Vertex "Generate videos from references" request body — the official phrasing for a reference sentence appended to a prompt, and a **text-first** part order:
```json
"input": [
  {"type": "text", "text": "TEXT_PROMPT Use the image(s) as references to generate the video."},
  {"type": "image", "uri": "CLOUD_STORAGE_IMAGE_URI", "mime_type": "IMAGE_MIME"},
  {"type": "video", "uri": "CLOUD_STORAGE_VIDEO_URI", "mime_type": "VIDEO_MIME"}
],
"generation_config": {"video_config": {"task": "reference_to_video"}}
```
— https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/video/generate-videos-from-references. (Vertex edit-videos page likewise puts text before the video and sets `"task": "edit"`, with only text + video parts.)

**Takeaway on part order** *[inference]*: Google is inconsistent (AI-Studio docs: media then text; Vertex: text then media; skill script: frames, ref images, source video, ref videos, text). The explicit `[# Sources …] [# References …]` block exists precisely so order does not have to carry the roles.

### 1f. Style/appearance reference for restyling a CG clip to a real photo — what exists

Nothing official addresses "restyle a rendered/CG clip to match a real photograph". The closest documented primitives are: (i) `in the style of <IMAGE_REF_0>` (style ref from an image); (ii) "grainy and moody as <image>"; (iii) "Rose is made from this crystal-like material" (material transfer from an image onto a video object); (iv) "turn this into realistic footage, using the drawing only as a guide for movement, do not show the drawing in the final video" (realism from a non-photo input); (v) "Apply style from image reference to the new video".

---

## 2. Multi-turn conversational editing

### 2a. Mechanics

> "Generate a video and edit it iteratively using follow-up prompts. Each turn builds on the previous result. The model remembers the video context, applying your changes while preserving elements you did not mention. Use the `previous_interaction_id` to track the conversation history and the generated video state without re-uploading the previous video."
>
> "Each turn in the conversation produces a new video. The model understands context from prior turns, letting you make incremental changes like adjusting lighting, and swapping backgrounds, without re-describing the entire scene."

— https://ai.google.dev/gemini-api/docs/omni

`store`: "Input only. Whether to store the response and request for later retrieval." (https://ai.google.dev/api/interactions-api). And the Omni guide's Best practices:

> "Optimized performance: Set `background=false`, `store=false`, and `stream=false` for faster, synchronous unary generation. Note that setting `store=false` means the generated video won't be editable in subsequent turns using the `previous_interaction_id`."

Vertex: "To generate a video that you can download later, send an asynchronous request by setting the `background` parameter to true. Asynchronous requests are retained for up to 14 days."

`task` vs chaining (cookbook, "Advanced: Controlling Starting Frames vs. References"):
> "**Important Note:** Specifying an explicit `task` parameter forces a standalone generation workflow and prevents you from chaining edits using `previous_interaction_id`."

The skill script enforces this: `if task and not previous_interaction_id:` set `generation_config`.

### 2b. Adding a reference on a later turn (official)

Cookbook "Example 2: Multi-turn extension with reference media":
> "Prompt-based extension allows you to provide reference images or reference videos in the `input` array alongside `previous_interaction_id` to introduce new characters, objects, or styles seamlessly into the extended scene:"
> ```python
> extended_with_ref = client.interactions.create(
>     model=MODEL_ID,
>     previous_interaction_id=extended_turn2.id,
>     input=[
>         {"type": "image", "data": traveler_img.data, "mime_type": traveler_img.mime_type},
>         {"type": "text", "text": "[0-10s] The single continuous tracking shot continues unbroken from the exact same camera perspective behind the car. ... the traveler shown in <IMAGE_REF_0> with her yellow backpack comes into view ..."}
>     ],
> ```

So a follow-up turn may carry a new image part addressed as `<IMAGE_REF_0>` (indices restart per call).

### 2c. Phrasing corrections

Cookbook Tip 3:
> "When performing multi-turn edits, keep instructions simple and surgical. Overly lengthy descriptions can confuse the diffing engine.
> - **Do:** `"Change the car color to metallic blue. Keep everything else the same."`
> - **Don't:** `"In the video showing the silver car driving down the road, please replace the silver paint with a metallic blue shade while making sure..."`"

Cookbook Tip 5 ("Key moments understanding"): turn 1 "A person stands in front of a mirror. At 0:05, she touches the mirror then she does it again at 0:07, 0:08 and 0:09" → turn 2 "The style of the video changes every time the person touches the mirror".

DeepMind prompt guide: "Omni will preserve your video across multiple amends – keeping what works, and allowing to focus on what isn't." Example chain: "Change the butterfly to a bee." → "Change the bee into a small swarm of fireflies." (one of these *does* change object count: one bee → a swarm).

### 2d. Turn limits and drift

Google Flow help (the only place any turn count is stated):
> "Optional: To refine the output video, add ingredients or follow-up prompts. You can continue for up to 3 conversational turns without losing the context of your previous edits."

— https://support.google.com/labs/answer/16935718. No such cap is stated for the API.

Model card, Known Limitations:
> "While Gemini Omni Flash demonstrates strong progress, maintaining complete consistency throughout edits, generating scenes with complex motion, or rendering perfectly accurate text remains a challenge."

— https://deepmind.google/models/model-cards/gemini-omni-flash/

**No official page says later turns tend to return the same video, nor anything about which edit to do first, nor about changing object counts/positions.** The butterfly→bee→swarm chain is the only count-changing example, and it is shown as working.

Flow (UI) preserves history: "When you edit a video in Google Flow, you don't lose the original video. In the History panel, you can find all previous versions of the video and the prompts you used to generate them."

---

## 3. Per-object identity with several reference images; duplicates

### 3a. Counts

- Cookbook: "Omni Flash supports combining up to 5 reference images in a single call." — yet its own example immediately sends **6** images (`<IMAGE_REF_0>`…`<IMAGE_REF_5>`) and the API guide's 6-image fashion example is official too. Cookbook comparison table: "Up to 5 reference images & 5 audio tracks". Gemini app page: "Create videos from photo references (up to 5)". Third parties claim 7 (Runware) or 10 (rundiffusion) — not Google.
- Video refs: "Video references work best with likenesses; any audio in a video reference is ignored. Video references support a maximum of 3 clips, up to 3 seconds each." and "Referencing or reasoning across multiple videos is not supported. Attempting multi-video prompting may result in degraded model performance or unexpected outputs." (Limitations, API guide). Skill: "Ideal reference videos are ~3 seconds, though longer videos are fine … Up to 3 reference videos is ideal, though more can also be used."

### 3b. Binding pattern (official)

API guide, 6-reference example:
> ```
> [0-3s] A studio fashion sequence. Starting with woman <IMAGE_REF_0>, she is holding <IMAGE_REF_1>
> [3-6s] Then we see the man <IMAGE_REF_2> holding <IMAGE_REF_3>
> [6-10s] And finally another woman <IMAGE_REF_4> who is holding <IMAGE_REF_5> while walking.
> ```

Cookbook campfire example: "`<IMAGE_REF_0>` is wearing `<IMAGE_REF_5>`, `<IMAGE_REF_2>` is wearing `<IMAGE_REF_3>`, and `<IMAGE_REF_4>` is wearing `<IMAGE_REF_1>`." with `task: reference_to_video`; result described as "all interacting naturally in a shared campfire environment without blending identities." The cookbook's Nano-Banana reference prompts all end "on a plain white background."

Cookbook: "In Reference-to-Video workflows, the provided image is **not** used as the literal starting frame. Instead, the model extracts the subject, character identity, or artistic composition and embeds it into a completely different environment or camera perspective." and "Occasionally, ambiguous multi-modal prompts can cause the model to mistake a reference image for a literal starting frame. To guarantee precise execution in production pipelines, explicitly set the `task` parameter …"

### 3c. Reference-image hygiene (Flow help — the only "cropping" guidance Google gives)

> "Tip: For the best results, provide subject or product references on a plain or segmented background."
> "Prepare clean ingredients — When you add ingredients to your prompt, provide subject or product references on a plain or segmented background. Make sure location and style references don't contain extra subjects, unless that is your creative intent."
> "Avoid conflicting guidance — Your text prompt should complement, not contradict, your visual inputs. Make sure your prompt references the frames or ingredients you've provided. A consistent look and feel across all your ingredient images helps the model blend them more effectively."
> Ingredient example: "With ingredients of a woman, a lava lamp, and a foggy street, you can enter the prompt: The woman, whose torso is the lava lamp, walks down the foggy street."

— https://support.google.com/flow/answer/16353334

### 3d. Preventing extra / duplicated objects

No official guidance specific to duplicates. What exists:
- API guide "Removing unwanted elements": "include simple negative prompts to avoid them: No dialogue / No embellishments / No extra sound effects".
- Limitations: "negative prompts are not supported (you can put your negatives in the regular prompt: e.g., "Do not do X")."
- Cookbook Tip 2: "If unwanted elements appear, state clear prohibitions directly in natural language".
- DeepMind example negatives: "Don't add seahorses. No voice cuts at the end. Don't add text."; "no hands"; "(no wires)".
- Vertex prompt guide (Veo-generic) contradicts the above style: "Not recommended: using instructive language or words such as "no" or "don't" … Recommended: Describe what you don't want to see. For example, "wall, frame"". This page is shared Veo/Omni; the Omni-specific pages all use "No X / Don't X".

---

## 4. Parameters that affect fidelity

| Parameter | Official statement | Source |
|---|---|---|
| `resolution` | "360p — 360p output resolution / 720p — 720p output resolution (default) / **1080p — 1080p output (upscaled)** / **4k — 4K output (upscaled)**". DeepMind: "Upscale your videos to 1080p and 4k for sharper, production-ready outputs." Blog: "Generate lightweight previews in 360p resolution up to 60% faster* and at a third of the cost". Cookbook: "360p Draft mode: Generates lightweight preview clips roughly 2x faster". | API guide; DeepMind; blog; cookbook |
| `seed` | `generation_config.seed` — "Seed used in decoding for reproducibility." (generic Interactions field; never mentioned on any Omni page) | Interactions API ref |
| `thinking_level` | API enum "minimal / low / medium / high". Cookbook: "Set `thinking_level` to `'low'` or `'high'` depending on task complexity. Setting `thinking_level='low'` effectively disables deep active reasoning (though minimal internal trajectory planning still occurs), while `'high'` enables full multi-step reasoning." Cookbook also: "Gemini Omni Flash incorporates internal reasoning to plan physics, lighting, object interactions, and cinematic timing before synthesizing frames." `thinking_summaries="auto"` returns a `thought` step. Nothing ties thinking level to edit fidelity. | Interactions API ref; cookbook |
| `duration` | `response_format.duration` — "The duration for the video output." Vertex: "Allowed strings are integers between 3 and 10, followed by "s" for seconds. For example, "10s"." Skill: "`--duration` (any integer between `3` and `10` seconds)". Model page: "Output video 3s-10s (360p/720p/1080p/4K, 24 FPS)". **No page states whether an edit inherits the source duration.** | Interactions API ref; Vertex refs page; SKILL.md; model page |
| `aspect_ratio` | "16:9 / 9:16" only. Vertex: "If not provided, the aspect ratio is inferred from the prompt." Skill always sends `16:9` unless `task="extend"`. | API ref; Vertex; script |
| source-video specs | Model page: "Input: Text, Image, Video (up to 10s for editing and extension)". Skill upload warning: "Gemini Omni Flash is optimized for editing 10s videos at 720p/24fps"; `prep_video.py` scales "max 1280x720 for landscape, 720x1280 for portrait … without stretching". | model page; SKILL.md |
| edit strength / fidelity | **None exists.** Limitations: "System instructions, temperature, top_p, stop sequences, and negative prompts are not supported". | API guide |
| audio in edits | "Keep original audio: By default, Gemini Omni Flash preserves the existing audio layer (though it may modify or adapt it slightly during generation) … Regenerate all audio from scratch: … you **must** upload the video with its audio stream stripped out." | SKILL.md |
| camera wording | Prompt guide: "If you want a continuous shot, ask for "one continuous shot" or "oner". Try out specific angles – like "static", "locked off", or "fixed"." | DeepMind prompt guide |
| single scene | "By default Omni Flash will try to create a video with a few different shots … If you need the output video to contain a single scene, you must prompt for that: In a single unbroken scene / In a single continuous shot / No scene cuts" | API guide |
| meta-prompt for realism | "Include plenty of appropriate detail in the background elements to make the scene feel realistic and natural." / "Consider micro-detail, expression and timing to create a very rich, detailed but entirely natural scene." | API guide, "Meta prompting" |

Vertex edit-videos request body uses the key `"output": "OUTPUT_RESOLUTION"` inside `response_format` where every other page uses `"resolution"` — *[inference: doc typo]*. Vertex model IDs are `gemini-omni-1.1-flash-preview` / `gemini-omni-flash-preview` (still "preview" on Vertex).

---

## 5. What is new since ~2026-09-20

- **ai.google.dev/gemini-api/docs/omni**: "Last updated 2026-09-23" — verified by diff against the 2026-09-17 Wayback snapshot: only Go SDK samples were added; every prose line is identical. Nothing new to learn.
- **Release notes**: no Omni entry after Aug 27, 2026 (GA of `gemini-omni-1.1-flash`). **`gemini-omni-flash-preview` is deprecated on 2026-09-30** — tomorrow; confirm no job still names the preview model.
- **DeepMind prompt guide / model page / model card**: undated, no "new" markers, content matches the 08-27 launch.
- **google-gemini/cookbook `Get_started_Omni.ipynb`**: last substantive change 2026-08-27 (Omni 1.1 rewrite); 2026-09-07 only swapped the image model to `gemini-3.1-flash-image`. No other Omni notebooks exist in `quickstarts/` (`Get_started_interactions_api.ipynb` is generic).
- **google-gemini/gemini-skills `gemini-omni-flash-api`**: last content change 2026-08-27; the 2026-09-02 commit updated canonical doc links across skills. There is **no `references/` folder** — the prompting guide lives inside `SKILL.md` and mirrors the API guide text verbatim.
- **Google Flow help**: Omni Flash 1.1 supports "Video to Video editing — Both aspect ratios — Up to 10s video length"; "Ingredients/References to Video — 4s, 6s, 8s, 10s"; "Features coming soon: Extend videos" (Flow currently: "You can currently only extend Veo generated videos"). Edit flow: upload ≤60 s/1 GB, "select up to a 10-second segment", "up to 3 conversational turns". "Upscale Omni 360p videos: Pro and Ultra subscribers can upscale their Omni 360p video generations to 720p for 0 credits."
- **Vertex / Agent Platform**: overview and prompt-guide pages stamped 2026-09-28, but the prompt guide is the Veo-era "Anatomy of a prompt" document with no Omni editing/reference content; edit/extend/references pages carry only REST skeletons (quoted above).
- **AI Studio Omni templates**: none surfaced by search; no official page found.
- **Google blog** (Aug 27): the one multi-reference-video edit prompt Google publishes: "Use the three uploaded videos of dancers and replace them with the provided characters. Have them perform their individual dances from the reference videos, all together in the large, open space from the provided image. The dog character dog.png should do the classical dance from dance3.mp4. The octopus octo.png should do the hip hop dance from dance1.mp4, and the bear bear.png should do the breakdance from dance2.mp4. The final result should be one continuous shot with no scene cuts." — note it names files and binds each character to each motion source in plain language, plus the single-shot clause.

---

## Findings that could improve a rendered-to-photoreal restyle edit of a 4-second top-down desk scene with 2 moving objects

Each item cites the official basis; items marked *[inference]* are our reading, not Google's statement.

1. **Use the explicit declaration block, since edit+reference is the "complex" case the block exists for.** Parts: `[video(source), image(ref A), image(ref B), text]`. Prompt skeleton built from Google's grammar and its own script's numbering:
   `[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1 <IMAGE_REF_1>@Image2] <edit sentence>. Use the given image(s) as references for video generation. The images should not be used as literal initial frames.`
   (Grammar and closing sentence verbatim from the API guide; `Video1` = source, images 1-based, refs 0-based per `generate_video.py`.) Omit `task` — setting it "adds strict constraints" and, per the skill, blocks multimodal references and chaining.

2. **Borrow the two official realism idioms.** Google's canonical make-it-real prompt is "turn this into realistic footage, using the drawing only as a guide for movement, do not show the drawing in the final video"; its material-transfer prompt is "Rose is made from this crystal-like material"; its style-from-image prompt is `in the style of <IMAGE_REF_0>` / "(grainy and moody as <image>)". *[inference]* A faithful adaptation: "Turn this into real footage of the same desk, using the rendered video only as a guide for the layout and motion of the two objects. The <object A> looks exactly like <IMAGE_REF_0>; the <object B> looks exactly like <IMAGE_REF_1>. Keep everything else the same." Google's edit examples are one to two sentences; "Overly descriptive prompts can lead to unintended changes."

3. **Force the framing the scorer needs with Google's own words:** "one continuous shot", "static" / "locked off" / "fixed" (prompt guide), "No scene cuts" (API guide). Multi-shot is the default and the guide says you "must prompt for" a single scene. *[inference]* For a top-down scene add the Vertex guide's term "bird's-eye view or top-down shot".

4. **Negatives go in the prompt, in the "No X / Don't X" form Google uses on every Omni page** ("No embellishments", "Don't add text", "(no wires)", "no hands"). There is no official anti-duplication clause; *[inference]* "Exactly two objects on the desk; do not add any other objects" follows the documented pattern.

5. **Reference hygiene (Flow help):** references "on a plain or segmented background"; "location and style references don't contain extra subjects"; "A consistent look and feel across all your ingredient images"; the prompt must "reference the frames or ingredients you've provided" and not contradict them. *[inference]* Crop each object to its own plain-background image, and if a desk/surface reference is used make sure it shows no objects.

6. **Resolution: generate at 720p; 1080p/4k are documented as "(upscaled)"**, so they cannot add edit fidelity; 360p is "draft" (60% faster, a third of the cost) and Flow lets Omni 360p be upscaled to 720p — use 360p only to screen prompt variants, then re-run winners at 720p.

7. **Pre-condition the source to what the model is "optimized for": 10 s, 720p, 24 fps** (skill), scaled "without stretching"; the model page caps edit input at 10 s. Output is 24 FPS. Aspect ratio is only 16:9/9:16 and the skill forces 16:9 — *[inference]* letterbox/pad a square top-down render to 16:9 yourself before upload so the model does not crop or re-frame.

8. **`duration`**: settable as `"4s"` in `response_format` (3–10 s integers). Nothing says an edit inherits the source's 4 s — *[inference]* set it explicitly and check the output frame count.

9. **`seed`** is a documented `generation_config` field ("Seed used in decoding for reproducibility") that no Omni page mentions — *[inference]* worth a paired A/B to see whether it stabilises draws.

10. **`thinking_level`**: cookbook only contrasts `low` vs `high` ("full multi-step reasoning" incl. "physics … object interactions"); `medium` exists in the API enum but is undocumented for Omni. No fidelity claim either way.

11. **Multi-turn**: the documented follow-up is one surgical sentence plus "Keep everything else the same"; a later turn may add a new reference image as `<IMAGE_REF_0>` (cookbook Example 2); leave `store` at its default (store=false kills chaining); don't set `task` on any turn you want to chain. Flow caps at 3 turns; the model card concedes "maintaining complete consistency throughout edits … remains a challenge." *[inference]* This is consistent with our measured "regenerate >> correction turn".

12. **Audio**: the render is silent, so Omni will invent an audio track; add "No dialogue. No music." (API guide phrasing) so the model does not spend the prompt on sound design. Irrelevant to EvalKit but reduces unrequested edits.

13. **Model ID**: use `gemini-omni-1.1-flash`; the preview endpoint dies 2026-09-30.

---

## Gaps (not documented anywhere official as of 2026-09-29)

- No worked example of `[# Sources <VIDEO_0>@Video1]` together with `[# References <IMAGE_REF_n>@ImageN]` — the grammar allows it, the composition is unverified by Google.
- No guidance for restyling CG/rendered footage to photoreal, nor for a style/appearance reference during an *edit* (all style-ref examples are generation).
- No statement on whether edits preserve source duration, frame count, or framing; no statement on how a non-16:9 source is handled.
- No "edit strength", fidelity, or guidance-scale control; temperature/top_p/negative_prompt explicitly unsupported.
- No per-object identity guidance beyond "plain or segmented background" and one tag per image; no cropping/resolution advice for reference crops; no duplicate-object mitigation.
- Reference-image cap is stated inconsistently (5 in cookbook prose and table, 6 in cookbook and API-guide examples, "up to 5" in the Gemini app).
- No official note that later turns return an unchanged video; no turn-count limit for the API (only Flow's 3); no advice on edit ordering.
- `seed` and `thinking_level=medium` are API-level fields with no Omni-specific documentation.
- Docs page timestamp 2026-09-23 is a code-sample-only update; there has been no new Omni prompting guidance from Google since the 2026-08-27 launch set (docs, cookbook, skill, blog, DeepMind pages).
