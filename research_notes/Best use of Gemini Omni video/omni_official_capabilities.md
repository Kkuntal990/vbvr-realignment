# Gemini Omni video (`gemini-omni-1.1-flash`): official capabilities, input modes and prompting guidance (as of 2026-09-28)

Source-quality legend: **[OFFICIAL-DOC]** ai.google.dev / cloud docs / API reference; **[OFFICIAL-CODE]** Google-owned GitHub (google-gemini/cookbook, google-gemini/gemini-skills); **[OFFICIAL-MKT]** deepmind.google / blog.google / Flow help (marketing or product-help pages); **[UNOFFICIAL]** third party. Google's pages were fetched raw (curl) on 2026-09-28 and quoted verbatim where marked with quotation marks.

Timeline: Gemini Omni Flash was announced at I/O in May 2026 (consumer apps first, API "in the coming weeks"). Omni 1.1 Flash shipped on 2026-08-27. The API model page's "Latest update" reads August 2026. Model ids on the Gemini API: stable `gemini-omni-1.1-flash`, preview `gemini-omni-flash-preview`. On Vertex/Agent Platform the id is `gemini-omni-1.1-flash-preview`. — [Launch blog](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-omni/); [1.1 blog](https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-omni-1-1-flash/); [model page](https://ai.google.dev/gemini-api/docs/models/gemini-omni-flash); [Vertex page](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/omni-1-1-flash)

---

## 1. Which generation modes does Omni officially support, what is each for, and what are the exact request fields and role tags?

### Takeaway
Omni 1.1 officially supports eight input modes, all through one endpoint (`POST /v1beta/interactions`): text-to-video, image-to-video (first frame), first+last-frame interpolation (and loops), subject/reference-to-video (images, plus up to 3 short video references), video edit (uploaded or previously generated), video extension (+10 s per turn up to 40 s), multi-turn conversational editing, and storyboard-image-to-video. It generates audio by default.

The mode is normally **inferred from the prompt and media**. `generation_config.video_config.task` (`text_to_video | image_to_video | reference_to_video | edit | extend`) is an optional override. Google says to use it only when prompting fails, because it "adds some constraints": it disables multimodal references on `extend`, and it breaks `previous_interaction_id` chaining. There is **no separate `interpolation` task value**: first+last frame is `image_to_video` with two images.

### Cited Findings

**Endpoint, request shape, response shape**
- Minimal REST call. `curl -X POST "https://generativelanguage.googleapis.com/v1beta/interactions?key=$API_KEY" ... -d '{"model": "gemini-omni-1.1-flash", "input": "A marble rolling fast on a chain reaction style track, continuous smooth shot."}'`. The `x-goog-api-key: $GEMINI_API_KEY` header form is also shown. — [Omni docs [OFFICIAL-DOC]](https://ai.google.dev/gemini-api/docs/omni)
- Response. "The convenience field interaction.output_video is SDK-only. Get the video output from the steps array when using the REST API directly." The steps are `user_input`, then `thought`, then `model_output` with content `{"type": "video", "mime_type": "video/mp4", "data": "<base64>"}`, plus `"status": "completed"` and `"object": "interaction"`. — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- `input` accepts "Content or array (Content) or array (Step) or string". The media part forms that appear in official examples are:
  - `{"type":"image","data":<b64>,"mime_type":"image/jpeg"}`
  - `{"type":"image","uri":<files uri>}`
  - `{"type":"video","uri":<files uri>}`
  - `{"type":"video","mime_type":"video/mp4","data":<b64>}`, wrapped in a `{"type":"user_input","content":[...]}` step in the REST edit example.
  - The cookbook edit cell instead uses `{"type": "document", "uri": video_file.uri}` for the source video.

  — [Interactions API reference [OFFICIAL-DOC]](https://ai.google.dev/api/interactions-api); [Omni docs](https://ai.google.dev/gemini-api/docs/omni); [Cookbook Get_started_Omni.ipynb [OFFICIAL-CODE]](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
- `response_format` (VideoResponseFormat) has these fields:
  - `type` = "video"
  - `aspect_ratio` ∈ {`16:9`, `9:16`}
  - `delivery` ∈ {`inline`, `uri`}
  - `duration`: string, "The duration for the video output"
  - `gcs_uri`: "Required for Vertex if delivery mode is URI"
  - `resolution` ∈ {`360p`, `720p`, `1080p`, `4k`}, "Defaults to 720p"

  — [Interactions API reference](https://ai.google.dev/api/interactions-api)
- `generation_config` fields relevant to Omni: `video_config.task`, `thinking_level` (API enum: `minimal`/`low`/`medium`/`high`), `thinking_summaries` (`auto`/`none`), `seed` ("Seed used in decoding for reproducibility", a generic field; see Q5), `max_output_tokens` and `stop_sequences`. — [Interactions API reference](https://ai.google.dev/api/interactions-api)
- `task` enum descriptions, verbatim:
  - `text_to_video`: "Generates video solely from a text prompt."
  - `image_to_video`: "Generates video from one or two source images. The first image defines the starting frame, and the optional second image defines the ending frame."
  - `reference_to_video`: "Generates video using reference media (such as images, audio, or video)."
  - `edit`: "Modifies an existing input video."
  - `extend`: "Extends an existing input video."
  - Unset: "the model automatically determines the appropriate mode based on the provided text prompt and input media."

  — [Interactions API reference](https://ai.google.dev/api/interactions-api)
- The docs' guidance on `task`: "We recommend relying primarily on prompting and using the task parameter only when prompting doesn't work and you need to help the model understand which mode it should use, as using the task field adds some constraints." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- **The cookbook warns that `task` blocks chaining.** "Specifying an explicit `task` parameter forces a standalone generation workflow and prevents you from chaining edits using `previous_interaction_id`." Google's official skill script sets `generation_config.video_config.task` only `if task and not previous_interaction_id`. — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb); [gemini-skills generate_video.py [OFFICIAL-CODE]](https://github.com/google-gemini/gemini-skills/blob/main/skills/gemini-omni-flash-api/scripts/video/generate_video.py)
- On extension: "If `task="extend"` is explicitly set, multimodal references cannot be passed." — [gemini-skills SKILL.md [OFFICIAL-CODE]](https://github.com/google-gemini/gemini-skills/blob/main/skills/gemini-omni-flash-api/SKILL.md)

**Modes and what Google says each is for**
- **Text-to-video.** "Write prompts with details like scene description, camera movement, lighting and mood for best results." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- **Image-to-video.**
  - "Depending on your prompt, the model will decide how to use the image. This is useful for bringing product shots, illustrations, or photographs to life."
  - Tip: "use high-resolution images and provide specific motion descriptions. Vague prompts like 'make it move' produce less compelling results than detailed descriptions of the camera movement, subject motion, and environmental effects."

  — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- **First and last frame interpolation.**
  - "Provide two images in the input list and describe the desired transition in your prompt. The model will animate the scene from the first frame to the ending frame."
  - The cookbook example uses `task: "image_to_video"` with two images and says the task "is optional".
  - Google positions it as "ideal for camera orbits, zoom effects, timelapse progressions, and seamless looping clips".

  — [Omni docs](https://ai.google.dev/gemini-api/docs/omni); [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
- **Subject/reference-to-video.**
  - The docs show 2 images (cat + yarn) with the prompt "A cat playfully batting at a ball of yarn."
  - Cookbook: "In Reference-to-Video workflows, the provided image is **not** used as the literal starting frame. Instead, the model extracts the subject, character identity, or artistic composition and embeds it into a completely different environment or camera perspective."
  - Cookbook: "Occasionally, ambiguous multi-modal prompts can cause the model to mistake a reference image for a literal starting frame." It recommends an explicit `task` of `image_to_video` or `reference_to_video` "to guarantee precise execution in production pipelines".

  — [Omni docs](https://ai.google.dev/gemini-api/docs/omni); [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
- **Video references (new in 1.1).** "Reference up to three seconds of video when crafting your scene, allowing you to maintain visual context and character consistency." The docs limit reads: "Video references work best with likenesses; any audio in a video reference is ignored. Video references support a maximum of 3 clips, up to 3 seconds each." — [1.1 blog](https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-omni-1-1-flash/); [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- **Stateful (multi-turn) editing.**
  - "The model remembers the video context, applying your changes while preserving elements you did not mention. Use the previous_interaction_id to track the conversation history and the generated video state without re-uploading the previous video."
  - Example: turn 1 "A woman playing violin outdoors.", turn 2 `previous_interaction_id=res1.id`, `input="Make the violin invisible."`

  — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- **Edit your own videos.** "Upload your videos using the Files API". Inline base64 also works, "but since videos can be quite big we recommend using the File API". Example prompt: "When the person touches the mirror, make the mirror ripple beautifully like liquid, and the person's arm turns into reflective mirror material". — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- **Video extension.**
  - "generating a seamless continuation at the tail end of the clip ... 'Extend this video' or 'Continue the scene: the camera pans across the mountains'. The model analyzes the input video to generate a 3–10 second continuation."
  - "You can extend videos by 10s, up to a total length of 40s ... using the last 10s of your original video as context. Some of the final frames in your input video will be edited to make the transition seamless."
  - Timecodes: "0s refers to the beginning of the extended part of the video."
  - Reference images can be added when extending: "Extend this video: have the character shown in <IMAGE_REF_0> enter the scene and wave."

  — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- **Nano Banana to Omni chaining.** You can pass `previous_interaction_id=interaction_img.id` from a `gemini-3.1-flash-image` interaction straight into Omni "to smoothly animate the image created in your previous turn". — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
- **Storyboard input.** "Share a visual storyboard with Gemini Omni to generate a video based on your key beats." Prompt: "Show me in this story. Follow the story exactly in order starting top left. Entire story in 10 seconds. Cinematic". — [DeepMind prompt guide [OFFICIAL-MKT]](https://deepmind.google/models/gemini-omni/prompt-guide/)
- **Audio.**
  - Audio is generated by default ("The model generates a video with audio").
  - When editing a source that has audio, Omni "preserves the existing audio layer". To regenerate audio "you **must** upload the video with its audio stream stripped out".
  - "Uploading audio references is unsupported in the current version of the API." (Consumer apps and marketing examples do use audio inputs.)

  — [Omni docs](https://ai.google.dev/gemini-api/docs/omni); [gemini-skills SKILL.md](https://github.com/google-gemini/gemini-skills/blob/main/skills/gemini-omni-flash-api/SKILL.md)

**Role tags (verbatim from the Omni docs "Using tags in prompts to set image and video roles")**
- "Simple tags (recommended)":
  - `<FIRST_FRAME>`: "use the image as the starting frame of the video, for example: <FIRST_FRAME> a woman is walking"
  - `<LAST_FRAME>`: "use the image as the final frame of the video to transition to. Must be used with <FIRST_FRAME>"
  - `<IMAGE_REF_N>`: "use the image as a reference, for example: in the style of <IMAGE_REF_0> a woman <IMAGE_REF_1> is walking (combines style reference from the first image and subject reference from the second image). Image references start from 0."
  - `<VIDEO_REF_N>`: "use the video as a character or object reference ... Video references also start from 0."

  — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- "Declaring sources and references" ("for more complex cases ... You should declare these sources and references at the start of your prompt"). Declaration syntaxes:
  - `[# Sources <FIRST_FRAME>@Image1]`
  - `[# Sources <FIRST_FRAME>@Image1 <LAST_FRAME>@Image2]`
  - `[# Sources <FIRST_FRAME>@Image1 <LAST_FRAME>@Image1]` ("creating a video that loops")
  - `[# Sources <FIRST_FRAME>@Image1] [# References <IMAGE_REF_0>@Image2]`
  - `[# Sources <VIDEO_0>@Video1]` ("will use the video as the primary source video to edit or modify")
  - `[# Sources <PREVIOUS_VIDEO>@Video1]` ("will use the video from the previous turn to extend")
  - `[# References <IMAGE_REF_0>@Image1]`, `[# References <IMAGE_REF_1>@Image2]`, `[# References <IMAGE_REF_0>@Image1 <IMAGE_REF_1>@Image2]`
  - `[# References <VIDEO_REF_0>@Video1]`, `[# References <IMAGE_REF_0>@Image1 <VIDEO_REF_0>@Video1]`

  — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- The prescribed trailing sentences ("Add guiding instructions at the end of your prompt"):
  - "Use this image as the starting frame."
  - "Use this image as the first frame and the last frame."
  - "Use the given image(s) as references for video generation. The images should not be used as literal initial frames."
  - "Use the given video(s) as references. Do not use them as a source for video editing."

  Worked example: `[# Sources <FIRST_FRAME>@Image1] [# References <IMAGE_REF_0>@Image2] a woman <IMAGE_REF_0> is walking. Use Image1 as the starting frame. Use Image2 as a reference for the video generation.` — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- How Google's own tool orders inputs and adds tags:
  - Part order in the input array: first-frame image, last-frame image, reference images, source/extend video(s), reference videos, then text last.
  - When extending it prepends `[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_i>@Image{k}...]`, numbering `@ImageN` 1-based over all images (after the first/last frames) and `@VideoN` over all videos.
  - For first+last it prepends `<FIRST_FRAME> <LAST_FRAME>`, and for first-only `<FIRST_FRAME>`.
  - For a plain `--video` edit it adds **no** Sources tag, relying on inference.

  — [gemini-skills generate_video.py](https://github.com/google-gemini/gemini-skills/blob/main/skills/gemini-omni-flash-api/scripts/video/generate_video.py)

**Platform capability matrix**
- The Vertex (Agent Platform) page lists these as supported: "Generate videos from text / from an image / from references / Videos from first and last frames / Sound generation (speech, music, sound effects) / Video editing / Extend videos / Content Credentials (C2PA)". Technical limits there are "Maximum images per prompt: 10", "Maximum number of videos per prompt: 3", "Maximum video length ... 10 seconds", aspect ratios 16:9 and 9:16, and resolutions 360p/720p/1080p/4k. — [Vertex page [OFFICIAL-DOC]](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/omni-1-1-flash)
- In Google Flow, "Gemini Omni Flash 1.1" supports Text to Video, Frames to Video (First; First and last) and Ingredients/References to Video, each at "4s, 6s, 8s, 10s video lengths", plus "Video to Video editing ... Up to 10s video length". Extend videos is "coming soon" in Flow. — [Flow models help [OFFICIAL-MKT]](https://support.google.com/flow/answer/16352836)

### Inferences
- For a clip whose **ending is prescribed**, the only officially documented hard constraint on the end state is `<LAST_FRAME>`, i.e. `image_to_video` with two images. Edit mode offers no end-frame control in the docs. Google does document `[# Sources <FIRST_FRAME>@Image1 <LAST_FRAME>@Image2]` and `task: image_to_video`. Nothing documents combining a `<VIDEO_0>` edit source with `<LAST_FRAME>`, so that combination is unsupported or at best undocumented.
- The team's `task=edit` plus a `previous_interaction_id` correction turn conflicts with the cookbook: explicit `task` "prevents you from chaining edits". Google's own script drops `task` whenever `previous_interaction_id` is set. The correction turn should omit `generation_config.video_config.task`.
- The team's `[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_n>@Image{n+1}]` numbering matches Google's scheme (0-based tag index, 1-based positional `@ImageN`). Google recommends appending the matching guidance sentence ("...should not be used as literal initial frames").

### Gaps
- No official doc covers combining `<VIDEO_0>` (edit source) with `<FIRST_FRAME>`/`<LAST_FRAME>`, or `edit` with a last-frame constraint.
- The exact constraints `task=edit` imposes (beyond breaking chaining) are not enumerated anywhere.
- The `{"type":"document"}` vs `{"type":"video"}` part type for video (cookbook vs docs) is inconsistent. Both appear in official material, and no doc says whether both are accepted.

---

## 2. What are Google's official prompting guidelines for Omni (and for Veo 3.x where relevant)?

### Takeaway
Google's Omni guidance comes down to five rules:
1. Omni is **multi-shot by default**. You *must* ask for "a single continuous shot / no scene cuts".
2. Camera lock phrases are "static", "locked off", "fixed" and "one continuous shot"/"oner".
3. Timing works through natural language or `[0-3s]` timecodes.
4. Negatives go into the prompt as plain "No X" / "Do not do X" text.
5. **Edit prompts should be short**, because "overly descriptive prompts can lead to unintended changes". Always append "Keep everything else the same."

Generation prompts can be richer (framing, style, lighting, location, action). Google says Omni needs less prescriptive text than Veo because it reasons with world/physics knowledge.

### Cited Findings

**Single shot and cuts**
- "By default Omni Flash will try to create a video with a few different shots. It'll attempt to craft an interesting narrative based on the prompt. If you need the output video to contain a single scene, you must prompt for that: In a single unbroken scene / In a single continuous shot / No scene cuts".
- The docs' example: "Continuous, unbroken handheld shot of a fluffy tabby cat sitting on a sunny windowsill, looking out into a leafy garden. The cat's tail twitches slowly, and its ears rotate slightly toward ambient noises. Sunbeams illuminate dust motes in the air. Sound design: Gentle breeze, distant bird chirps. No dialogue."

— [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- The first/last-frame examples end with "One continuous shot, no jump cuts." and "Seamless video. One continuous shot, no jump cuts." — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/); [DeepMind model page [OFFICIAL-MKT]](https://deepmind.google/models/gemini-omni/)

**Camera language (static camera)**
- "Prompt Gemini Omni to follow specific videography directions. If you want a continuous shot, ask for 'one continuous shot' or 'oner'. Try out specific angles – like 'static', 'locked off', or 'fixed'. Explore different movements, like 'push in', 'punch in', or 'dolly zoom'. Want a particular type of camera? ... try 'natural smartphone zoom', 'film camera', or 'webcam style'." — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/)
- The camera can be changed by an edit, e.g. "Change the camera angle to be over the violinist's shoulder." and "Change the camera angle, a close-up on his shoes, quickly tilting up to medium shot, then widening." — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/)

**Prompt structure and length**
- Five elements to think about: "Shot framing and motion", "Style", "Lighting", "Location", "Action". The guide says "The more detail you add, the more control you'll have over the final output." For locations: "you don't need to describe every single little detail, as Omni will work with your overall intention." — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/)
- "With Veo, you need to share precise instructions to get the best results. But with Gemini Omni, you don't have to be as prescriptive with your prompt. Instead, tell Omni what you want to create – and watch the model's reasoning and world knowledge bring the details to life." — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/)
- On complex actions: "When you refer to a complex action Gemini Omni understands your intention, and how this action should be applied across your video. You don't need to describe it across every frame." — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/)
- First/last-frame prompts: "Clearly define what is in your initial frame, specify the exact camera movement or transition path that takes place in between, and state precisely what the final frame should reveal." — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/)
- Language: "English (EN) is fully supported, but other languages have not been evaluated". — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)

**Editing prompts (most relevant to the team's edit-mode failures)**
- "Simple prompts work best for video editing. Overly descriptive prompts can lead to unintended changes." Examples: "Make this video anime", "Put a fashionable hat on this person", "Change the lighting to be more dramatic". — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- "When editing a specific aspect of the video, include 'Keep everything else the same' to maintain visual consistency."
  - Avoid "...please add a small black cat that runs from the right side of the screen, jumps onto his lap, and then he starts to stroke its head while looking down."
  - Simplify to "Add a cat that jumps onto his lap, he begins to pet it. Keep everything else the same."
  - Avoid "Please remove the cell phone ... fill in the background ..."
  - Simplify to "Make the phone invisible. Keep everything else the same."

  — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- The cookbook adds: "keep instructions simple and surgical. Overly lengthy descriptions can confuse the diffing engine." Its uploaded-video restyle prompt is "Change the style of the video for a japanese animation. Keep main subject unchanged." — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
- The DeepMind demo phrasing includes "Edit this keeping everything the same. Add animated motion effects coming out of the skateboard." and "...keeping the room structure the same". — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/); [Launch blog [OFFICIAL-MKT]](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-omni/)
- In Flow: "You can continue for up to 3 conversational turns without losing the context of your previous edits." — [Flow edit help [OFFICIAL-MKT]](https://support.google.com/flow/answer/16935718)

**Negatives**
- Negative prompts are not an API parameter: "System instructions, temperature, top_p, stop sequences, and negative prompts are not supported (you can put your negatives in the regular prompt: e.g., 'Do not do X')." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- "If the generated video contains things you don't want, include simple negative prompts to avoid them: No dialogue / No embellishments / No extra sound effects". The cookbook adds "No dialogue or voiceover." and "No text overlay on screen." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni); [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
- A DeepMind example uses targeted negatives: "Don't add seahorses. No voice cuts at the end. Don't add text." — [DeepMind model page](https://deepmind.google/models/gemini-omni/)

**Timing and timecodes**
- "there is no precise syntax needed and you can use natural language", e.g. "After 3 seconds, a woman enters the scene." or "In a rapid fire sequence, every half a second (12 frames at 24fps) change the scene to a new location."
- Timecode syntax: `[0-3s] A person is walking` / `[3-6s] They stop and turn around` / `[6-10s] They start running`.

— [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- Key-moment anchoring: "A person stands in front of a mirror. At 0:05, she touches the mirror then she does it again at 0:07, 0:08 and 0:09". A follow-up edit reads "The style of the video changes every time the person touches the mirror". Edits can be triggered by events ("When the hand opens, ...", "When the person touches the mirror, ..."). — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb); [DeepMind model page](https://deepmind.google/models/gemini-omni/)

**Meta prompting, physics, identity**
- Meta prompts: "Consider micro-detail, expression and timing to create a very rich, detailed but entirely natural scene." / "Be extremely detailed in your descriptions of characters and environments ... Be very specific about the people, items and objects in the scene." / "Include plenty of appropriate detail in the background elements to make the scene feel realistic and natural." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- Physics: "Omni has an intuitive understanding of forces like gravity, kinetic energy, and fluid dynamics for more realistic movement." The showcase prompt is short: "A marble rolling fast on a chain reaction style track, continuous smooth shot". — [DeepMind model page](https://deepmind.google/models/gemini-omni/)
- Reasoning: "Gemini Omni Flash incorporates internal reasoning to plan physics, lighting, object interactions, and cinematic timing before synthesizing frames." Set `thinking_level` to `'low'` or `'high'`. "Setting `thinking_level='low'` effectively disables deep active reasoning (though minimal internal trajectory planning still occurs), while `'high'` enables full multi-step reasoning." `thinking_summaries="auto"` returns a `thought` step. — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
- Identity and binding: in the 6-reference campfire example, each `<IMAGE_REF_n>` was bound "to its respective character and accessory ... without blending identities". The prompt started "In a single unbroken scene ...". — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
- Consistency via references: "Want to keep a character, object, or environment consistent? Add a reference ... and Gemini Omni will use it across your scene." — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/)
- Text: "If there will be naturally occurring text in your video, even in background elements, it can help to define what it should say." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- Audio: "By default the model will try to generate an appropriate audio track ... You can use your prompt to describe the type of audio you want." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)

**Veo 3.1 guidance (VEO-ONLY; the Omni docs do not defer to it, and Google contrasts Omni as less prescriptive)**
- The Veo 3.1 formula is "[Cinematography] + [Subject] + [Action] + [Context] + [Style & Ambiance]".
- Veo negatives: "describe what you wish to exclude. For example, specify 'a desolate landscape with no buildings or roads' instead of 'no man-made structures'".
- Veo timestamp prompting uses `[00:00-00:02] ...` blocks.
- Veo clip lengths are 4/6/8 s.

— [Google Cloud blog, Veo 3.1 prompting guide, Oct 15 2025](https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-veo-3-1)

### Inferences
- The team sees extra small objects, enlarged/duplicated objects and reframing in edit mode. Google's own guidance points at **long edit prompts** as a cause of "unintended changes". Meta prompts such as "include plenty of appropriate detail in the background elements" actively invite added objects. For a scripted-motion restyle, the documented pattern is a short prompt such as "Make this look like real footage [of X]. Keep everything else the same. Static locked-off camera, single continuous shot, no scene cuts. Do not add objects." (a synthesis of the documented phrases, not a Google-tested prompt).
- To keep the viewpoint fixed, the documented tokens are "static", "locked off", "fixed" and "one continuous shot/oner". Since Omni is multi-shot by default, every generation mode (T2V, I2V, FLF) needs the single-shot phrase.
- `[0-4s]`-style timecodes and "At 0:02, X reaches Y" phrasing are Google's documented way to pin events to times. None of it is guaranteed frame-accurate.

### Gaps
- No official guidance addresses **object counts** (e.g. "exactly three balls") or preventing duplication. The only related material is the reference-binding example and "Be very specific about the people, items and objects".
- No official guidance addresses **trajectory specification** (paths or coordinates), beyond first/last frames and describing the "transition path".
- No official statement gives an optimal prompt length for Omni.

---

## 3. How does Google recommend motion transfer, "make this video look real", and restyling a rendered or animated video with Omni?

### Takeaway
Google documents four routes:
- **Restyle an input video** (edit mode): "Want to reimagine how a scene looks, while maintaining the original motion and details? Ask Gemini Omni to apply a new style."
- **Motion transfer from a reference video** onto an image-defined subject: "Apply the pose and motion from input video to provided character from this image".
- **A drawing or sketch as a motion guide** for realistic footage, via image-to-video.
- **Video references** of up to 3 s for motion or likeness.

No official example restyles a synthetic or CG render to photoreal, but the drawing-to-real prompt is the closest official analogue.

### Cited Findings
- Restyle: "Apply new styles — Want to reimagine how a scene looks, while maintaining the original motion and details? Ask Gemini Omni to apply a new style – like anime, claymation, or watercolour." — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/)
- Transfer section heading: "Transfer motion and styles — Apply motion and style references from an image or video across to your output." Example prompts:
  - "Apply the pose and motion from input video to provided character from this image. Apply style from image reference to the new video"
  - "Apply the motion of the whale swimming from the provided video to the provided image of fluid reflective material. Do not show the whale or water; instead, have this reflective moving material form a shape that resembles the whale as it swims. Replace water with white smooth material shapes that move"

  — [DeepMind model page](https://deepmind.google/models/gemini-omni/); [Launch blog](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-omni/)
- Character swap: "Provide an image of a character with your video, and the new character will match your motion and dialogue seamlessly." Prompt: "turn me into this character". — [DeepMind model page](https://deepmind.google/models/gemini-omni/)
- Drawing to realistic video: "Translate drawings into video — Turn sketches into realistic video – and use your doodles to guide how individual elements should move." Prompt: "turn this into realistic footage, using the drawing only as a guide for movement, do not show the drawing in the final video". The API docs use this exact prompt as the canonical image-to-video example, optionally with `task: image_to_video`. — [DeepMind model page](https://deepmind.google/models/gemini-omni/); [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- 1.1 multi-video-reference motion transfer: "Use the three uploaded videos of dancers and replace them with the provided characters. Have them perform their individual dances from the reference videos, all together in the large, open space from the provided image. ... The final result should be one continuous shot with no scene cuts." — [1.1 blog](https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-omni-1-1-flash/)
- Camera-motion transfer: "Referring to the extreme camera movement, perspective, and distortion in <video>, create a front-facing full-body walk cycle of the character from <image> ..." — [DeepMind model page](https://deepmind.google/models/gemini-omni/)
- Restyle with structure preserved: "the person instantly transform into a vintage monochrome transparent 3d line art hologram, inside of a monochrome 3d holodeck maintaining the structure and details of the room and environment". Another demo: "Change the leaf structure ... keeping the room structure the same". — [DeepMind model page](https://deepmind.google/models/gemini-omni/)
- Swap objects inside an existing video: "Change the ships to be made from white origami paper.", "Change the small ships to stingrays.", "Change spaceship to <object>". Omni "will preserve your video across multiple amends". — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/)
- Cookbook restyle of an uploaded clip: `input=[{"type": "document", "uri": video_file.uri}, {"type": "text", "text": "Change the style of the video for a japanese animation. Keep main subject unchanged."}]`. — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
- Constraints relevant to video-to-video:
  - "Referencing or reasoning across multiple videos is not supported. Attempting multi-video prompting may result in degraded model performance or unexpected outputs."
  - "Video references work best with likenesses".
  - "Input videos for editing and extension must be 10 seconds or less when uploading".

  — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- Google's tool notes that Omni "is optimized for editing 10s videos at 720p/24fps". Its prep script scales inputs to max 1280x720 / 720x1280. — [gemini-skills SKILL.md](https://github.com/google-gemini/gemini-skills/blob/main/skills/gemini-omni-flash-api/SKILL.md)
- Model-card caveat: "maintaining complete consistency throughout edits, generating scenes with complex motion ... remains a challenge." — [Model card [OFFICIAL-DOC]](https://deepmind.google/models/model-cards/gemini-omni-flash/)

### Inferences
- For rendered-to-photoreal with a fixed script, Google documents two candidate routes:
  - **(a) Edit.** `<VIDEO_0>` source, with a short "turn this into realistic footage ... keep everything else the same" prompt. This keeps motion, per Google's restyle claim.
  - **(b) Image-to-video from a render frame used as a motion guide.** "using the render only as a guide for movement, do not show the render in the final video". This gives more freedom and less motion fidelity.
- The multi-video warning argues against passing both the source render and a separate real-footage `<VIDEO_REF_0>` in one call.
- If references are needed, image references plus the "should not be used as literal initial frames" sentence is the documented pattern. The team observed that references showing the moving object at its start duplicate the object. That matches the cookbook's warning that the model can "mistake a reference image for a literal starting frame". Crop references to the object alone, or force `reference_to_video`.

### Gaps
- There is no official example or cookbook for restyling **CG/synthetic renders** to photoreal ("sim2real"), and nothing on keeping object positions pixel-aligned during a restyle.
- No documented control sets "strength" or motion fidelity in edit mode.

---

## 4. Does Omni accept visual instructions drawn on the first frame (arrows, annotations, sketches) as motion instructions?

### Takeaway
Partly. Google officially shows Omni turning **drawings/doodles into realistic video, with the drawing "only as a guide for movement"**, and it accepts **storyboard grids** followed "in order". There is **no official Google page** documenting arrows or annotations drawn *on a photographic first frame* as motion commands, for either Omni or Veo. The Veo 3 "draw on the frame" technique was community-discovered and is documented only on third-party sites.

### Cited Findings
- Official Omni: "Translate drawings into video — Turn sketches into realistic video – and use your doodles to guide how individual elements should move." The prompt is "turn this into realistic footage, using the drawing only as a guide for movement, do not show the drawing in the final video". — [DeepMind model page](https://deepmind.google/models/gemini-omni/)
- Official Omni API: the same prompt with "a reference image of a drawing of a fish jumping out of water ... To generate a realistic video of the drawing." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- Official Omni storyboard: "Share a visual storyboard ... Follow the story exactly in order starting top left. Entire story in 10 seconds." — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/)
- Official Omni sketch-to-object inside an edit: "reveal a physical photorealistic flying machine based on this sketch, floating above the hand, propeller spinning." — [DeepMind model page](https://deepmind.google/models/gemini-omni/)
- [UNOFFICIAL] The Veo 3 annotation capability was described as "discovered": "A new Veo 3 capability was discovered where you can visually annotate instructions on the start frame, and Veo 3 will generate the actions." The demo was credited to @bilawalsidhu. — [Kristof on X, 2025](https://x.com/kristofcreative/status/1949616173252833671)
- [UNOFFICIAL] Scenario's help centre describes "spatial prompting" for Veo 3/3.1: arrows for motion paths, circles for focal points, and lines for camera moves. — [Scenario help](https://help.scenario.com/en/articles/spatial-prompting-for-videos-generation/)
- [UNOFFICIAL] MindStudio describes annotating a map or photo with arrows and waypoints as a camera path for Omni. — [MindStudio](https://www.mindstudio.ai/blog/gemini-omni-generate-video-sketched-camera-path)
- The Flow help pages fetched (models, create, edit) contain no annotation, draw or sketch feature. — [Flow models help](https://support.google.com/flow/answer/16352836); [Flow edit help](https://support.google.com/flow/answer/16935718)

### Inferences
- An annotated frame used as `<FIRST_FRAME>` risks the annotations appearing in the output. Google's own drawing prompt explicitly adds "do not show the drawing in the final video". That suggests passing the annotated image as a guide (task unset or `reference_to_video`) rather than as a literal first frame, with the photoreal first frame supplied separately. This is untested by Google as far as the docs show.
- Because no official support exists, arrow/trajectory overlays should be treated as an experiment to validate. A guaranteed control they are not.

### Gaps
- No official Google statement exists on arrows or annotations on the first frame for Omni.
- For Veo 3, the only primary material found is community posts. No Google doc or feature page was found.

---

## 5. Documented limits and parameters: duration, resolution, candidates, seeds, safety, rate limits, latency, pricing, known failure modes

### Takeaway
- **Duration:** `response_format.duration` is a string such as `"4s"`, and Google's own tool validates integers from 3 to 10. Flow exposes 4/6/8/10 s. Edits follow the source length (unofficial source).
- **Resolution:** 360p/720p (default)/1080p/4k. 1080p and 4k are "upscaled".
- **Frame rate and aspect:** 24 fps, 16:9 or 9:16.
- **Candidates:** one per request (Vertex `candidateCount: 1`).
- **Missing knobs:** no negative-prompt, temperature or top_p knobs on the Gemini API. `seed` exists only as a generic Interactions field, and its effect on Omni is undocumented.
- **Price:** $0.03/$0.10/$0.15/$0.30 per second at 360p/720p/1080p/4k. Paid tier only.

### Cited Findings

**Output spec**
- "Output video 3s-10s (360p/720p/1080p/4K, 24 FPS)". Input is "Text, Image, Video (up to 10s for editing and extension)". Context window 1,048,576 tokens. — [Model page](https://ai.google.dev/gemini-api/docs/models/gemini-omni-flash)
- Resolution table: `360p`; `720p` "(default)"; `1080p` "output (upscaled)"; `4k` "4K output (upscaled)". — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- Native pixel sizes per Google's tool: 360p = 640x360; 720p = 1280x720; 1080p = 1920x1080; 4k = 3840x2160 (portrait transposed). — [gemini-skills SKILL.md](https://github.com/google-gemini/gemini-skills/blob/main/skills/gemini-omni-flash-api/SKILL.md)
- Aspect ratio: "Set the aspect_ratio to '9:16' to create portrait videos. Landscape (16:9) is the default." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)

**Duration control**
- API reference: `duration` is a "string (optional) The duration for the video output." — [Interactions API reference](https://ai.google.dev/api/interactions-api)
- Google's official script:
  - It normalises `--duration` to `f"{val_int}s"` and rejects values outside 3–10 ("Duration must be between 3 (inclusive) and 10 (inclusive) seconds").
  - It sends the value as `response_format["duration"]`.
  - The help text reads "Default: None (API/Model decides, typically 10s or matches source)".

  — [gemini-skills generate_video.py](https://github.com/google-gemini/gemini-skills/blob/main/skills/gemini-omni-flash-api/scripts/video/generate_video.py)
- Flow lengths are "4s, 6s, 8s, 10s" for T2V, first frame, first+last and ingredients. Edit is "Up to 10s video length". — [Flow models help](https://support.google.com/flow/answer/16352836)
- [UNOFFICIAL] One integration withholds duration and aspect ratio for `task=edit` "because the edit follows the source's length and framing". — [nolgiainc/litellm PR #83, 2026-09-19](https://github.com/nolgiainc/litellm/pull/83)
- Prompts can also state length, e.g. "Entire story in 10 seconds", "10s." — [DeepMind prompt guide](https://deepmind.google/models/gemini-omni/prompt-guide/); [Launch blog](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-omni/)

**Sampling knobs**
- "System instructions, temperature, top_p, stop sequences, and negative prompts are not supported". — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- The Vertex page contradicts this. It lists "Parameter defaults: Temperature: 0.0-2.0 (default 1.0); topP: 0.0-1.0 (default 0.95); candidateCount: 1". — [Vertex page](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/omni-1-1-flash)
- `seed` exists on the generic Interactions `generation_config` ("Seed used in decoding for reproducibility"). The Omni docs neither list it as supported nor as unsupported. — [Interactions API reference](https://ai.google.dev/api/interactions-api); [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- `thinking_level` is the one documented quality/reasoning knob (cookbook: `'low'`/`'high'`). Thinking tokens are billed as output. — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb); [Pricing](https://ai.google.dev/gemini-api/docs/pricing)
- Candidates: Flow's Omni settings include "Number of outputs you want", which is a UI option. — [Flow edit help](https://support.google.com/flow/answer/16935718)

**Delivery, latency, state**
- `delivery="uri"` is for videos ">4MB (>720p when available)". The `GET /v1beta/interactions/{id}` call "returns the video as inline base64 data ... even if the interaction was originally created with delivery: 'uri'". — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- "Optimized performance: Set background=false, store=false, and stream=false for faster, synchronous unary generation. Note that setting store=false means the generated video won't be editable in subsequent turns using the previous_interaction_id." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- Interaction retention: paid tier 55 days, free tier 1 day. "store=false is incompatible with background execution". — [Interactions overview [OFFICIAL-DOC]](https://ai.google.dev/gemini-api/docs/interactions-overview)
- Latency claims:
  - "Video generation times vary based on duration, resolution, and current API load." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
  - 360p is "up to 60% faster* and at a third of the cost" of 720p. — [1.1 blog](https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-omni-1-1-flash/)
  - The cookbook says "roughly 2x faster". — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
  - Google's tool defaults to a 600 s HTTP timeout and suggests 900–1200 s for 4K or long extensions. — [gemini-skills SKILL.md](https://github.com/google-gemini/gemini-skills/blob/main/skills/gemini-omni-flash-api/SKILL.md)

**Pricing**
- Per second: 360p $0.03, 720p $0.10, 1080p $0.15, 4k $0.30. For comparison, the original Omni Flash is $0.10 at 720p only; Veo 3.1 Lite is $0.05 (720p) / $0.08 (1080p); Veo 3.1 Fast is $0.10 / $0.12 / $0.30 (4k). — [1.1 blog pricing table image](https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-omni-1-1-flash/)
- Token pricing (paid tier only; "Free Tier: Not available"):
  - Input $1.50 per 1M tokens (text/image/video/audio).
  - Output $9.00 (text) and $17.50 (video) per 1M, "including thinking tokens".
  - "calculated at a rate of 5,792 tokens per second of 720p video ... approximately $0.10 per second".

  — [Pricing](https://ai.google.dev/gemini-api/docs/pricing)

**Rate limits**
- "Rate limits are applied per project, not per API key." "Rate limits are more restricted for experimental and preview models." Active limits are shown in AI Studio. No Omni-specific RPM/RPD numbers are published on the page. — [Rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

**Safety and regional restrictions**
- "Omni applies content safety filters to both input prompts and generated video (which vary by region). Prompts that violate usage policies are blocked." — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- Restrictions in the docs:
  - "Uploading and editing images containing certain recognizable people is not supported."
  - Minors are not supported in the EEA/CH/UK.
  - "Editing or extending uploaded videos is not currently available" in the EEA, Switzerland and the UK.

  — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- Google's tool adds "and some US states": "If a video-to-video edit completes quickly with empty outputs (`total_output_tokens: 0` or no video content), it is likely due to this restriction." — [gemini-skills SKILL.md](https://github.com/google-gemini/gemini-skills/blob/main/skills/gemini-omni-flash-api/SKILL.md)
- Provenance: SynthID on all outputs; C2PA Content Credentials on Vertex. — [Omni docs](https://ai.google.dev/gemini-api/docs/omni); [Vertex page](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/omni-1-1-flash)

**Other documented limits**
- Voice editing is not supported.
- Audio references are not supported in the API.
- YouTube URLs are not supported as a source.
- Provisioned throughput is not supported on the Gemini API. Vertex, by contrast, lists "Provisioned Throughput: Supported; Pay-as-you-go: Not supported".
- Extension can only append. An uploaded talking clip cannot be extended with new dialogue.

— [Omni docs](https://ai.google.dev/gemini-api/docs/omni); [Vertex page](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/omni-1-1-flash)

**Reference counts (conflicting)**
- The cookbook text says "Omni Flash supports combining up to 5 reference images in a single call", and its table says "Up to 5 reference images & 5 audio tracks". The same notebook's code and the API docs show 6 image references, and Vertex says "Maximum images per prompt: 10". — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb); [Omni docs](https://ai.google.dev/gemini-api/docs/omni); [Vertex page](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/omni-1-1-flash)

**Known failure modes Google itself lists**
- "maintaining complete consistency throughout edits, generating scenes with complex motion, or rendering perfectly accurate text remains a challenge". — [Model card](https://deepmind.google/models/model-cards/gemini-omni-flash/)
- Multi-shot by default. — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- A reference image can be mistaken for a literal start frame. — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
- Multi-video reasoning degrades output. — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- Overly descriptive edit prompts cause unintended changes. — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- Extension edits "Some of the final frames in your input video". — [Omni docs](https://ai.google.dev/gemini-api/docs/omni)

### Verification of the team's current assumptions

| Team belief | Status | Evidence |
|---|---|---|
| Inline source video declared `[# Sources <VIDEO_0>@Video1]`, refs `[# References <IMAGE_REF_n>@Image{n+1}]` | **Confirmed** syntax ([Omni docs](https://ai.google.dev/gemini-api/docs/omni)). Google also recommends the trailing sentence "The images should not be used as literal initial frames." | — |
| `<FIRST_FRAME>`/`<LAST_FRAME>` roles | **Confirmed**. `<LAST_FRAME>` "Must be used with <FIRST_FRAME>". | [Omni docs](https://ai.google.dev/gemini-api/docs/omni) |
| 720p inline delivery | Default is 720p. Google recommends `delivery:"uri"` for >4 MB outputs. | [Omni docs](https://ai.google.dev/gemini-api/docs/omni) |
| `aspect_ratio` rejected with `task=edit` | **Not documented.** Google's own script still sends `aspect_ratio` for edits and omits it only for `extend`. An unofficial integration withholds it for edits ("edit follows the source's ... framing"). Treat it as observed behaviour. | [generate_video.py](https://github.com/google-gemini/gemini-skills/blob/main/skills/gemini-omni-flash-api/scripts/video/generate_video.py); [litellm PR #83](https://github.com/nolgiainc/litellm/pull/83) |
| Output 16:9 / 9:16, 3–10 s, 24 fps | **Confirmed**. | [Model page](https://ai.google.dev/gemini-api/docs/models/gemini-omni-flash) |
| No duration knob (implicit) | **Correction:** `response_format.duration` exists (string, e.g. `"4s"`, 3–10). For edits the length follows the source (unofficial). | [API ref](https://ai.google.dev/api/interactions-api); [generate_video.py](https://github.com/google-gemini/gemini-skills/blob/main/skills/gemini-omni-flash-api/scripts/video/generate_video.py) |
| Multi-shot by default | **Confirmed**. | [Omni docs](https://ai.google.dev/gemini-api/docs/omni) |
| No seed | **Partly.** `generation_config.seed` exists generically, and its effect on Omni is undocumented. | [API ref](https://ai.google.dev/api/interactions-api) |
| No negative prompt | **Confirmed** as a parameter. Put "Do not do X" in the prompt. | [Omni docs](https://ai.google.dev/gemini-api/docs/omni) |
| No adherence knob | Confirmed there is no guidance/CFG knob. **Extension:** `thinking_level` (`low`/`high`) controls how much the model plans "physics, lighting, object interactions, and cinematic timing". | [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb) |
| `previous_interaction_id` correction turn | **Confirmed, with a caveat.** An explicit `task` "prevents you from chaining edits", and `store=false` disables it. | [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb); [Omni docs](https://ai.google.dev/gemini-api/docs/omni) |

### Inferences
- For the ~4 s target, set `response_format.duration: "4s"` on T2V/I2V/FLF calls. For edit calls, trim the source to 4 s instead: output follows source length per unofficial reports and the official prep tooling.
- Iterate at 360p ($0.03/s, "up to 60% faster"), then regenerate the chosen config at 720p. Note that the API documents no "upscale this earlier draft" call; each resolution is a fresh generation. Flow alone offers 360p→720p upscaling of an existing clip, for Pro/Ultra subscribers.
- A 4 s 720p clip costs about $0.40 plus thinking tokens. `thinking_level: high` raises output-token cost.

### Gaps
- There is no official statement on whether `seed` is honoured by Omni, or on determinism.
- No Omni-specific RPM/RPD values are published; they are only visible per project in AI Studio.
- No list of the exact error strings (e.g. "Input blocked") or `status` values specific to Omni safety blocks was found.
- The max input-token figures conflict: 1,048,576 on the Gemini API vs 131,072 on Vertex. The Vertex page also marks "Interactions API: Not supported" while the API reference mentions Vertex `gcs_uri`. These platform differences are unresolved.

---

## 6. Is there an official model card or tech report for Omni (capabilities, benchmarks) and how does it relate to Veo 3.x?

### Takeaway
There is an official **model card** covering both Omni Flash and Omni 1.1 Flash; it gives no numeric benchmarks. The DeepMind model page reports **human side-by-side preference evaluations**: editing, MovieGenBench T2V, a Fast Motion set, VBench I2V (a tie) and reference-to-video. No technical report, and no quantitative physics or instruction-following benchmark, was found.

Google positions Omni as the **default** video model (reasoning, editing, multi-input), architecturally a Gemini-family transformer. Veo 3.1 remains a separate `generateContent`/`generate_videos` model. Google's own Veo-vs-Omni guidance is partly stale after Omni 1.1.

### Cited Findings
- Model card: "This model card describes Gemini Omni Flash and Gemini Omni 1.1 Flash." "Initially Published: May 2026, Last Updated: August 2026". — [Model card](https://deepmind.google/models/model-cards/gemini-omni-flash/)
  - Architecture: "a transformer-based model (Vaswani et al., 2017) with native multimodal support for text, vision, video and audio inputs."
  - Training data: "trained on audio, video, image, and text data. Audio and video datasets were annotated with text captions at different levels of detail." Hardware and software: TPUs, JAX and ML Pathways.
  - Intended use: "faithfully follow simple and complex instructions, simulate real-world physics, and edit videos through conversation".
- Launch framing: Omni "combines Gemini's intelligence with our generative media models". "Think of Gemini Omni like Nano Banana, but for video." — [Model card](https://deepmind.google/models/model-cards/gemini-omni-flash/); [DeepMind model page](https://deepmind.google/models/gemini-omni/)
- Performance claims, all human-rater side-by-sides on the DeepMind page:
  - Video editing: "leading results for: Overall Preference and Instruction Following", 504 examples, internal benchmark.
  - Text to video: MovieGenBench, 1,003 prompts, "performs best on Overall Preference and Instruction Following".
  - "Fast Motion": 500 prompts of sports and athletic actions.
  - Image to video: VBench I2V, 355 pairs, "Gemini Omni Flash, Grok-Imagine-Video, and Kling tied, leading over other models".
  - Reference to video: 468 examples, leading on "Overall Preference and Speech Adherence".

  — [DeepMind model page](https://deepmind.google/models/gemini-omni/)
- Google's routing advice: "Use Gemini Omni Flash as your default model for video generation. It provides superior video coherence, multi-input reasoning ..., character consistency, factual accuracy, and multi-turn conversational editing." The same page still says "Use Veo 3.1 for specific capabilities like scene extension, last-frame control" — **stale**, since Omni 1.1 docs now document both. — [Video generation overview [OFFICIAL-DOC]](https://ai.google.dev/gemini-api/docs/video); contradicted by [Omni docs](https://ai.google.dev/gemini-api/docs/omni)
- The cookbook's Veo-vs-Omni table has similarly stale lines:
  - It tells users to prefer Veo for "Ultra-high definition 1080p and 4K output pipelines" and "Video extension and first-to-last frame interpolation workflows", which Omni 1.1 now supports.
  - It says Veo is better for "Pure clip synthesis: Automated pipelines requiring standalone B-roll clips without shot cuts".
  - It also characterises Omni "Motion & Dynamics" as "Dynamic, engaging motion and complex storyline pacing" vs Veo "High visual fidelity and cinematic realism".

  — [Cookbook](https://github.com/google-gemini/cookbook/blob/main/quickstarts/Get_started_Omni.ipynb)
- Omni 1.1 over 1.0:
  - Extension now analyses "up to 10 seconds of prior context — a leap from previous models that only referenced the final second".
  - It adds first/last frames, 360p drafts, 1080p/4K upscaling, and video references.

  — [1.1 blog](https://blog.google/innovation-and-ai/technology/developers-tools/build-with-gemini-omni-1-1-flash/)
- Google on physics: "Omni has an improved intuitive understanding of forces like gravity, kinetic energy and fluid dynamics". This is qualitative only. — [Launch blog](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-omni/)

### Inferences
- Google's own material leaves the Omni-vs-Veo choice ambiguous for "clean single-shot clips". The cookbook still steers standalone, no-cut B-roll and cinematic realism toward Veo, while the API overview makes Omni the default.
- A photorealistic single-shot clip with a prescribed ending is exactly the case where Google's older guidance favoured Veo 3.1 first+last frame. Head-to-head testing of Omni 1.1 FLF against Veo 3.1 FLF is justified by Google's own mixed messaging. Veo 3.1 lengths are 4/6/8 s.

### Gaps
- No Omni technical report or arXiv paper was found.
- No quantitative physics-plausibility or trajectory-adherence benchmark exists for Omni.
- The evaluation sets behind the editing, Fast Motion and R2V numbers are internal, and no numeric scores are published.
