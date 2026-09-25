# G-12 — Robot collection

Exact request history. Provider completion and visual correctness are separate. Failed attempts are retained. Prompts come from submitted metadata, with role tags; the JSON also retains settings, input hashes and source evidence.

[Machine-readable history](history.json)

## natural-omni-detailed

Two outputs per family, same abstract video in both arms

Steps:

1. Inspect each complete abstract source, including intermediate events and final state. Write family-specific object substitutions and event instructions.
2. Generate natural opening references with Google; archive all image edits and repairs.
3. Generate two edit arms using the same full abstract VIDEO_0: abstract opening IMAGE_REF_0 and natural opening IMAGE_REF_0.
4. Compare task events and final state, retaining exact prompts and failed attempts.

Evidence: [natural-omni-detailed-prompting.md](../../natural-omni-detailed-prompting.md) · [natural-omni-detailed-results.md](../../natural-omni-detailed-results.md) · [reference_review.json](../../../outputs/natural-omni-detailed/reference_review.json) · [video_review.json](../../../outputs/natural-omni-detailed/video_review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/G-12/attempt-01](../../../outputs/natural-omni-detailed/images/G-12/attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image | completed | [1](natural-omni-detailed/images/G-12/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-detailed/images/G-12/attempt-01/raw.jpg) |
| [videos/G-12/abstract_reference/attempt-01](../../../outputs/natural-omni-detailed/videos/G-12/abstract_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-detailed/videos/G-12/abstract_reference/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-detailed/videos/G-12/abstract_reference/attempt-01/raw.mp4) |
| [images/G-12/attempt-02](../../../outputs/natural-omni-detailed/images/G-12/attempt-02/request.json) | image / gemini-3-pro-image / unset / automatic | image | completed | [1](natural-omni-detailed/images/G-12/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-detailed/images/G-12/attempt-02/raw.jpg) |
| [videos/G-12/natural_reference/attempt-01](../../../outputs/natural-omni-detailed/videos/G-12/natural_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-detailed/videos/G-12/natural_reference/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-detailed/videos/G-12/natural_reference/attempt-01/raw.mp4) |

## natural-omni-groundtruth

See saved requests and method evidence.

Steps:

1. Extract geometry and task states from the complete abstract source.
2. Use Google image models to generate family-specific material plates and object assets; retain all candidates.
3. Render natural drafts locally using source-controlled geometry and selected photographic assets; this is the historical compositor approach.
4. Submit recorded drafts to Google video polishing/edit calls and inspect fidelity and appearance. User later rejected the insufficient naturalness; see the result evidence.

Evidence: [natural-omni-groundtruth-results.md](../../natural-omni-groundtruth-results.md) · [asset_review.json](../../../outputs/natural-omni-groundtruth/asset_review.json) · [material_visual_review.json](../../../outputs/natural-omni-groundtruth/material_visual_review.json) · [results.json](../../../outputs/natural-omni-groundtruth/results.json) · [video_review.json](../../../outputs/natural-omni-groundtruth/video_review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [assets/courtyard/attempt-01](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/courtyard/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-01/raw.jpg) |
| [assets/puck/attempt-01](../../../outputs/natural-omni-groundtruth/assets/puck/attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/puck/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/puck/attempt-01/raw.jpg) |
| [assets/courtyard/attempt-02](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-02/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/courtyard/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-02/raw.jpg) |
| [assets/courtyard/attempt-06](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-06/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | request_failed_or_unknown | [1](natural-omni-groundtruth/assets/courtyard/attempt-06/prompt-01.txt) | — |
| [assets/puck/attempt-06](../../../outputs/natural-omni-groundtruth/assets/puck/attempt-06/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/puck/attempt-06/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/puck/attempt-06/raw.jpg) |
| [assets/courtyard/attempt-07](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-07/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/courtyard/attempt-07/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-07/raw.jpg) |
| [assets/puck/attempt-07](../../../outputs/natural-omni-groundtruth/assets/puck/attempt-07/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/puck/attempt-07/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/puck/attempt-07/raw.jpg) |
| [assets/courtyard/attempt-08](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-08/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/courtyard/attempt-08/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-08/raw.jpg) |
| [assets/courtyard/attempt-09](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-09/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/courtyard/attempt-09/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-09/raw.jpg) |
| [assets/courtyard/attempt-10](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-10/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/courtyard/attempt-10/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/courtyard/attempt-10/raw.jpg) |
| [polished/G-12/attempt-01](../../../outputs/natural-omni-groundtruth/polished/G-12/attempt-01/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-groundtruth/polished/G-12/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/polished/G-12/attempt-01/raw.mp4) |

## natural-omni-robot-home

User-approved G-12 home opening plus complete abstract ground-truth video

Steps:

1. Google creates a home-tile opening from the abstract frame; selected image comes from attempt03 followed by size-repair attempt04. User approved that frame.
2. Fit the entire abstract six-second clip and the approved natural image to the same 1280x720 canvas, without cropping or retiming.
3. Run Google edit mode with full abstract VIDEO_0 and natural IMAGE_REF_0; prompt includes route, collection contacts, exact times and final state.
4. Repeat identical inputs/prompt at seeds101,202,303,404. User preferred202, although review found robot growth, paper pushing and timing errors.

Evidence: [natural-omni-robot-home-first-frame.md](../../natural-omni-robot-home-first-frame.md) · [natural-omni-robot-home-seed-results.md](../../natural-omni-robot-home-seed-results.md) · [natural-omni-robot-home-video-results.md](../../natural-omni-robot-home-video-results.md) · [first_frame_review.json](../../../outputs/natural-omni-robot-home/first_frame_review.json) · [review.json](../../../outputs/natural-omni-robot-home/images/G-12/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-robot-home/images/G-12/attempt-03/review.json) · [review.json](../../../outputs/natural-omni-robot-home/images/G-12/attempt-04/review.json) · [reference_review.json](../../../outputs/natural-omni-robot-home/reference_review.json) · [seed-review.json](../../../outputs/natural-omni-robot-home/seed-review.json) · [seed-sweep-results.json](../../../outputs/natural-omni-robot-home/seed-sweep-results.json) · [video_review.json](../../../outputs/natural-omni-robot-home/video_review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/G-12/attempt-01](../../../outputs/natural-omni-robot-home/images/G-12/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-robot-home/images/G-12/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home/images/G-12/attempt-01/raw.jpg) |
| [images/G-12/attempt-02](../../../outputs/natural-omni-robot-home/images/G-12/attempt-02/request.json) | image / gemini-3-pro-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-robot-home/images/G-12/attempt-02/prompt-01.txt) | — |
| [images/G-12/attempt-03](../../../outputs/natural-omni-robot-home/images/G-12/attempt-03/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-robot-home/images/G-12/attempt-03/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home/images/G-12/attempt-03/raw.jpg) |
| [images/G-12/attempt-04](../../../outputs/natural-omni-robot-home/images/G-12/attempt-04/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-robot-home/images/G-12/attempt-04/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home/images/G-12/attempt-04/raw.jpg) |
| [videos/G-12/natural_reference/attempt-01](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home/videos/G-12/natural_reference/attempt-01/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-02](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-02/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home/videos/G-12/natural_reference/attempt-02/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-03](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-03/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home/videos/G-12/natural_reference/attempt-03/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-04](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-04/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home/videos/G-12/natural_reference/attempt-04/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-04/raw.mp4) |
| [videos/G-12/natural_reference/attempt-05](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-05/request.json) | video / gemini-omni-1.1-flash / 101 / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home/videos/G-12/natural_reference/attempt-05/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-06](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-06/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home/videos/G-12/natural_reference/attempt-06/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-07](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-07/request.json) | video / gemini-omni-1.1-flash / 303 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home/videos/G-12/natural_reference/attempt-07/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-07/raw.mp4) |
| [videos/G-12/natural_reference/attempt-08](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-08/request.json) | video / gemini-omni-1.1-flash / 404 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home/videos/G-12/natural_reference/attempt-08/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-08/raw.mp4) |
| [videos/G-12/natural_reference/attempt-09](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-09/request.json) | video / gemini-omni-1.1-flash / 101 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home/videos/G-12/natural_reference/attempt-09/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-09/raw.mp4) |
| [videos/G-12/natural_reference/attempt-10](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-10/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home/videos/G-12/natural_reference/attempt-10/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home/videos/G-12/natural_reference/attempt-10/raw.mp4) |

## natural-omni-robot-home-v2

Robot-home v2 prompt-only test, seed202, original approved reference; image redesign attempts unsuccessful

Steps:

1. Attempt image revisions to show a complete larger robot initially; the image attempts did not provide the selected new reference.
2. Reuse the original approved natural image and full abstract clip for the prompt-only seed202 video test.
3. Record robot scale, pickup behavior and video errors.

Evidence: [natural-omni-robot-home-v2-results.md](../../natural-omni-robot-home-v2-results.md) · [image_revision_review.json](../../../outputs/natural-omni-robot-home-v2/image_revision_review.json) · [review.json](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-03/review.json) · [review.json](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-06/review.json) · [reference_review.json](../../../outputs/natural-omni-robot-home-v2/reference_review.json) · [review.json](../../../outputs/natural-omni-robot-home-v2/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/G-12/attempt-01](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-robot-home-v2/images/G-12/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-01/raw.jpg) |
| [images/G-12/attempt-02](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-02/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-robot-home-v2/images/G-12/attempt-02/prompt-01.txt) | — |
| [images/G-12/attempt-03](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-03/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-robot-home-v2/images/G-12/attempt-03/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-03/raw.jpg) |
| [images/G-12/attempt-04](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-04/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | request_failed_or_unknown | [1](natural-omni-robot-home-v2/images/G-12/attempt-04/prompt-01.txt) | — |
| [images/G-12/attempt-05](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-05/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | request_failed_or_unknown | [1](natural-omni-robot-home-v2/images/G-12/attempt-05/prompt-01.txt) | — |
| [images/G-12/attempt-06](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-06/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-robot-home-v2/images/G-12/attempt-06/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-06/raw.jpg) |
| [images/G-12/attempt-07](../../../outputs/natural-omni-robot-home-v2/images/G-12/attempt-07/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-robot-home-v2/images/G-12/attempt-07/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-01](../../../outputs/natural-omni-robot-home-v2/videos/G-12/natural_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v2/videos/G-12/natural_reference/attempt-01/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-02](../../../outputs/natural-omni-robot-home-v2/videos/G-12/natural_reference/attempt-02/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v2/videos/G-12/natural_reference/attempt-02/prompt-01.txt) | — |

## natural-omni-robot-home-v3

Seed202 with larger complete Google-generated first-frame robot and concise contact/constant-size prompt

Steps:

1. Produce a larger complete robot in the natural first frame using Google image editing and record reference selection.
2. Use full abstract VIDEO_0 plus natural IMAGE_REF_0, seed202, with more concise contact and constant-size instructions.
3. Retain both prompt revisions and every retry; review scale, duplication and collection behavior.

Evidence: [natural-omni-robot-home-v3-results.md](../../natural-omni-robot-home-v3-results.md) · [natural-omni-robot-home-v3-retry-results.md](../../natural-omni-robot-home-v3-retry-results.md) · [review.json](../../../outputs/natural-omni-robot-home-v3/images/G-12/attempt-03/review.json) · [reference_review.json](../../../outputs/natural-omni-robot-home-v3/reference_review.json) · [review.json](../../../outputs/natural-omni-robot-home-v3/review.json) · [review.json](../../../outputs/natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-04/review.json) · [review.json](../../../outputs/natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-07/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/G-12/attempt-01](../../../outputs/natural-omni-robot-home-v3/images/G-12/attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | request_failed_or_unknown | [1](natural-omni-robot-home-v3/images/G-12/attempt-01/prompt-01.txt) | — |
| [images/G-12/attempt-02](../../../outputs/natural-omni-robot-home-v3/images/G-12/attempt-02/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-robot-home-v3/images/G-12/attempt-02/prompt-01.txt) | — |
| [images/G-12/attempt-03](../../../outputs/natural-omni-robot-home-v3/images/G-12/attempt-03/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-robot-home-v3/images/G-12/attempt-03/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v3/images/G-12/attempt-03/raw.jpg) |
| [videos/G-12/natural_reference/attempt-01](../../../outputs/natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-01/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-02](../../../outputs/natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-02/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | received | [1](natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-02/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-03](../../../outputs/natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-03/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-03/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-04](../../../outputs/natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-04/request.json) | video / gemini-omni-flash-preview / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-04/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-04/raw.mp4) |
| [videos/G-12/natural_reference/attempt-05](../../../outputs/natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-05/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-05/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-06](../../../outputs/natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-06/request.json) | video / gemini-omni-flash-preview / 202 / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-06/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-07](../../../outputs/natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-07/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-07/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v3/videos/G-12/natural_reference/attempt-07/raw.mp4) |

## natural-omni-robot-home-v4

User correction: circular cleaner diameter equals exactly one tile side

Steps:

1. Google edits the natural reference so the complete robot diameter equals one tile side. User approves this exact image.
2. Run full abstract VIDEO_0 plus that natural IMAGE_REF_0 in edit mode at seed202.
3. Run seed505 with a revised prompt; archive both exact requests. Reviews reject growth, displaced papers and timing errors.

Evidence: [natural-omni-robot-home-v4-results.md](../../natural-omni-robot-home-v4-results.md) · [natural-omni-robot-home-v4-seed-505-results.md](../../natural-omni-robot-home-v4-seed-505-results.md) · [natural-omni-robot-home-v4-size-spec.md](../../natural-omni-robot-home-v4-size-spec.md) · [review.json](../../../outputs/natural-omni-robot-home-v4/images/G-12/attempt-01/review.json) · [reference_review.json](../../../outputs/natural-omni-robot-home-v4/reference_review.json) · [review.json](../../../outputs/natural-omni-robot-home-v4/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/G-12/attempt-01](../../../outputs/natural-omni-robot-home-v4/images/G-12/attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image | completed | [1](natural-omni-robot-home-v4/images/G-12/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v4/images/G-12/attempt-01/raw.jpg) |
| [videos/G-12/natural_reference/attempt-01](../../../outputs/natural-omni-robot-home-v4/videos/G-12/natural_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home-v4/videos/G-12/natural_reference/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v4/videos/G-12/natural_reference/attempt-01/raw.mp4) |
| [videos/G-12/natural_reference/attempt-02](../../../outputs/natural-omni-robot-home-v4/videos/G-12/natural_reference/attempt-02/request.json) | video / gemini-omni-1.1-flash / 505 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home-v4/videos/G-12/natural_reference/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v4/videos/G-12/natural_reference/attempt-02/raw.mp4) |

## natural-omni-robot-home-v5

Follow VBVR object dimensions, starting positions, motion and pickup timing; appearance changes only

Steps:

1. Return the requested robot footprint to the abstract circle diameter, about 0.35 tile. Attempt several natural image edits with geometry constraints.
2. The actual video arm uses the abstract image reference with the full abstract VIDEO_0; it does not use a newly approved natural frame.
3. Archive the explicit object-by-object conversion prompt and review errors.

Evidence: [natural-omni-robot-home-v5-method.md](../../natural-omni-robot-home-v5-method.md) · [natural-omni-robot-home-v5-results.md](../../natural-omni-robot-home-v5-results.md) · [image-reviews.json](../../../outputs/natural-omni-robot-home-v5/image-reviews.json) · [review.json](../../../outputs/natural-omni-robot-home-v5/images/G-12/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-robot-home-v5/images/G-12/attempt-02/review.json) · [review.json](../../../outputs/natural-omni-robot-home-v5/images/G-12/attempt-04/review.json) · [review.json](../../../outputs/natural-omni-robot-home-v5/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/G-12/attempt-01](../../../outputs/natural-omni-robot-home-v5/images/G-12/attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | completed | [1](natural-omni-robot-home-v5/images/G-12/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v5/images/G-12/attempt-01/raw.jpg) |
| [images/G-12/attempt-02](../../../outputs/natural-omni-robot-home-v5/images/G-12/attempt-02/request.json) | image / gemini-3-pro-image / unset / automatic | image | completed | [1](natural-omni-robot-home-v5/images/G-12/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v5/images/G-12/attempt-02/raw.jpg) |
| [images/G-12/attempt-03](../../../outputs/natural-omni-robot-home-v5/images/G-12/attempt-03/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | request_failed_or_unknown | [1](natural-omni-robot-home-v5/images/G-12/attempt-03/prompt-01.txt) | — |
| [images/G-12/attempt-04](../../../outputs/natural-omni-robot-home-v5/images/G-12/attempt-04/request.json) | image / gemini-3-pro-image / unset / automatic | image | completed | [1](natural-omni-robot-home-v5/images/G-12/attempt-04/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v5/images/G-12/attempt-04/raw.jpg) |
| [videos/G-12/abstract_reference/attempt-01](../../../outputs/natural-omni-robot-home-v5/videos/G-12/abstract_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home-v5/videos/G-12/abstract_reference/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v5/videos/G-12/abstract_reference/attempt-01/raw.mp4) |

## natural-omni-robot-home-v6

Paired Google Omni comparison: natural appearance frame plus abstract video versus abstract video alone with object-by-object naturalization instructions

Steps:

1. Prepare a paired edit comparison, preserving source dimensions, path and collection times in the instructions.
2. Natural-reference arm: complete abstract VIDEO_0 plus natural IMAGE_REF_0. Video-only arm: complete abstract VIDEO_0 and object-by-object naturalization text.
3. Keep distinct per-arm prompts and every attempt; user rejected both outputs.

Evidence: [natural-omni-robot-home-v6-method.md](../../natural-omni-robot-home-v6-method.md) · [natural-omni-robot-home-v6-results.md](../../natural-omni-robot-home-v6-results.md) · [review-natural_reference.json](../../../outputs/natural-omni-robot-home-v6/review-natural_reference.json) · [review-video_only.json](../../../outputs/natural-omni-robot-home-v6/review-video_only.json) · [review.json](../../../outputs/natural-omni-robot-home-v6/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [videos/G-12/natural_reference/attempt-01](../../../outputs/natural-omni-robot-home-v6/videos/G-12/natural_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home-v6/videos/G-12/natural_reference/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v6/videos/G-12/natural_reference/attempt-01/raw.mp4) |
| [videos/G-12/video_only/attempt-01](../../../outputs/natural-omni-robot-home-v6/videos/G-12/video_only/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v6/videos/G-12/video_only/attempt-01/prompt-01.txt) | — |
| [videos/G-12/video_only/attempt-02](../../../outputs/natural-omni-robot-home-v6/videos/G-12/video_only/attempt-02/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0 | completed | [1](natural-omni-robot-home-v6/videos/G-12/video_only/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v6/videos/G-12/video_only/attempt-02/raw.mp4) |

## natural-omni-robot-home-v7

Generation from a natural first frame, with versus without short abstract motion reference

Steps:

1. Google edits the natural opening to approximate the abstract robot diameter and centers; accept it only as a diagnostic reference.
2. G0: natural FIRST_FRAME plus route text, without a video. G1: natural FIRST_FRAME plus the first three seconds of abstract VIDEO_REF_0.
3. Retain automatic-task, explicit image_to_video, uploaded-file and SDK-envelope attempts and errors. Final G1 reference_to_video call completes with major fidelity errors.
4. The successful G1 uses different task settings from G0, so this is not a controlled two-arm quality comparison. Neither covers the complete six-second task.

Evidence: [natural-omni-robot-home-v7-method.md](../../natural-omni-robot-home-v7-method.md) · [natural-omni-robot-home-v7-results.md](../../natural-omni-robot-home-v7-results.md) · [natural-omni-robot-home-v7-retry-checks.md](../../natural-omni-robot-home-v7-retry-checks.md) · [review.json](../../../outputs/natural-omni-robot-home-v7/images/attempt-01/review.json) · [reference_review.json](../../../outputs/natural-omni-robot-home-v7/reference_review.json) · [review-first_frame_motion_reference.json](../../../outputs/natural-omni-robot-home-v7/review-first_frame_motion_reference.json) · [review-first_frame_only.json](../../../outputs/natural-omni-robot-home-v7/review-first_frame_only.json) · [review.json](../../../outputs/natural-omni-robot-home-v7/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/attempt-01](../../../outputs/natural-omni-robot-home-v7/images/attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | completed | [1](natural-omni-robot-home-v7/images/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v7/images/attempt-01/raw.jpg) |
| [videos/first_frame_motion_reference/attempt-01](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / automatic | FIRST_FRAME, VIDEO_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-01/prompt-01.txt) | — |
| [videos/first_frame_only/attempt-01](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_only/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / automatic | FIRST_FRAME | completed | [1](natural-omni-robot-home-v7/videos/first_frame_only/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_only/attempt-01/raw.mp4) |
| [videos/first_frame_motion_reference/attempt-02](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-02/request.json) | video / gemini-omni-1.1-flash / 202 / automatic | FIRST_FRAME, VIDEO_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-02/prompt-01.txt) | — |
| [videos/first_frame_motion_reference/attempt-03](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-03/request.json) | video / gemini-omni-1.1-flash / 202 / automatic | FIRST_FRAME, VIDEO_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-03/prompt-01.txt) | — |
| [videos/first_frame_motion_reference/attempt-04](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-04/request.json) | video / gemini-omni-1.1-flash / 202 / image_to_video | FIRST_FRAME, VIDEO_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-04/prompt-01.txt) | — |
| [videos/first_frame_motion_reference/attempt-05](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-05/request.json) | video / gemini-omni-1.1-flash / 202 / automatic | FIRST_FRAME, VIDEO_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-05/prompt-01.txt) | — |
| [videos/first_frame_motion_reference/attempt-06](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-06/request.json) | video / gemini-omni-1.1-flash / 202 / automatic | FIRST_FRAME, VIDEO_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-06/prompt-01.txt) | — |
| [videos/first_frame_motion_reference/attempt-07](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-07/request.json) | video / gemini-omni-1.1-flash / 202 / automatic | FIRST_FRAME, VIDEO_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-07/prompt-01.txt) | — |
| [videos/first_frame_motion_reference/attempt-08](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-08/request.json) | video / gemini-omni-1.1-flash / 202 / automatic | FIRST_FRAME, VIDEO_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-08/prompt-01.txt) | — |
| [videos/first_frame_motion_reference/attempt-09](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-09/request.json) | video / gemini-omni-1.1-flash / 202 / reference_to_video | FIRST_FRAME, VIDEO_REF_0 | completed | [1](natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-09/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v7/videos/first_frame_motion_reference/attempt-09/raw.mp4) |

## natural-omni-robot-home-v8

Natural first/last frames for the first rightward leg

Steps:

1. Reuse v7 natural start. Google edits a natural end image at source frame17 for the first rightward movement, keeping all three papers.
2. Send only the two natural images tagged FIRST_FRAME and LAST_FRAME, with timing text for a three-second one-leg diagnostic. Abstract video is not an input to these video calls.
3. Test explicit image_to_video and automatic task inference with the same endpoints, prompt and seed202.
4. Both outputs complete but move too far and grow the robot; this is a partial diagnostic, not a full-task video.

Evidence: [natural-omni-robot-home-v8-method.md](../../natural-omni-robot-home-v8-method.md) · [natural-omni-robot-home-v8-results.md](../../natural-omni-robot-home-v8-results.md) · [endpoint-review.json](../../../outputs/natural-omni-robot-home-v8/endpoint-review.json) · [review-attempt-01.json](../../../outputs/natural-omni-robot-home-v8/review-attempt-01.json) · [review-attempt-02.json](../../../outputs/natural-omni-robot-home-v8/review-attempt-02.json) · [review.json](../../../outputs/natural-omni-robot-home-v8/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/end-attempt-01](../../../outputs/natural-omni-robot-home-v8/images/end-attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | completed | [1](natural-omni-robot-home-v8/images/end-attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v8/images/end-attempt-01/raw.jpg) |
| [videos/first_last/attempt-01](../../../outputs/natural-omni-robot-home-v8/videos/first_last/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / image_to_video | FIRST_FRAME, LAST_FRAME | completed | [1](natural-omni-robot-home-v8/videos/first_last/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v8/videos/first_last/attempt-01/raw.mp4) |
| [videos/first_last/attempt-02](../../../outputs/natural-omni-robot-home-v8/videos/first_last/attempt-02/request.json) | video / gemini-omni-1.1-flash / 202 / automatic | FIRST_FRAME, LAST_FRAME | completed | [1](natural-omni-robot-home-v8/videos/first_last/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v8/videos/first_last/attempt-02/raw.mp4) |

## natural-omni-robot-home-v9

Complete six-second source task with all three pickups and final hold

Steps:

1. Reuse v7 natural start. Google edits a final natural image using source frame95 as geometry guidance: robot on destination and zero papers.
2. Send natural FIRST_FRAME and LAST_FRAME only, plus the full six-second route/timing text. Abstract video is not an input to this video call.
3. Generate seed202 with automatic task inference; decode the entire six-second output and inspect event samples.
4. Reject for an additional oversized robot, wrong route, incorrect collections and final geometry. User rejected this result.

Evidence: [natural-omni-robot-home-v9-method.md](../../natural-omni-robot-home-v9-method.md) · [natural-omni-robot-home-v9-results.md](../../natural-omni-robot-home-v9-results.md) · [endpoint-review.json](../../../outputs/natural-omni-robot-home-v9/endpoint-review.json) · [review.json](../../../outputs/natural-omni-robot-home-v9/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/end-attempt-01](../../../outputs/natural-omni-robot-home-v9/images/end-attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | completed | [1](natural-omni-robot-home-v9/images/end-attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v9/images/end-attempt-01/raw.jpg) |
| [videos/first_last/attempt-01](../../../outputs/natural-omni-robot-home-v9/videos/first_last/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / automatic | FIRST_FRAME, LAST_FRAME | completed | [1](natural-omni-robot-home-v9/videos/first_last/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v9/videos/first_last/attempt-01/raw.mp4) |

## natural-omni-robot-home-v10

Restore the original natural-frame plus full-abstract-video edit method and preferred seed202 content, with explicitly recorded API compatibility retries.

Steps:

1. Recover approved natural image produced by Google image steps03 and04; archive both exact image prompts.
2. Reuse original full abstract clip and matching padded natural image; verify both SHA-256 values against the old video request.
3. Reconstruct and verify the complete archived request, including prompt, seed, model, input order and edit roles.
4. Submit fresh attempts and preserve every response: attempts01/02 exact replay, attempt03 storage disabled, attempt04 storage disabled plus current SDK input envelope. The media, prompt and generation controls remain identical.
5. Decode the full video, compare source-clock samples and the earlier seed202, and record the result.

Evidence: [natural-omni-robot-home-v10-method.md](../../natural-omni-robot-home-v10-method.md) · [natural-omni-robot-home-v10-results.md](../../natural-omni-robot-home-v10-results.md) · [review.json](../../../outputs/natural-omni-robot-home-v10/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [videos/G-12/natural_reference/attempt-01](../../../outputs/natural-omni-robot-home-v10/videos/G-12/natural_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v10/videos/G-12/natural_reference/attempt-01/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-02](../../../outputs/natural-omni-robot-home-v10/videos/G-12/natural_reference/attempt-02/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v10/videos/G-12/natural_reference/attempt-02/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-03](../../../outputs/natural-omni-robot-home-v10/videos/G-12/natural_reference/attempt-03/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-robot-home-v10/videos/G-12/natural_reference/attempt-03/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-04](../../../outputs/natural-omni-robot-home-v10/videos/G-12/natural_reference/attempt-04/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-robot-home-v10/videos/G-12/natural_reference/attempt-04/prompt-01.txt) | [raw](../../../outputs/natural-omni-robot-home-v10/videos/G-12/natural_reference/attempt-04/raw.mp4) |

## natural-omni-smoke

Five established diagnostic smoke families, not bench yield

Steps:

1. Pair the abstract and existing natural Arm C fixture for each family; verify source parameters and preserve the complete source clock.
2. Google edits the abstract opening for arm A and the Arm C opening separately for arm C, because their framing differs. Keep image candidates and corrections.
3. Run A: abstract VIDEO_0 plus naturalized abstract IMAGE_REF_0; C: Arm C VIDEO_0 plus its edited IMAGE_REF_0; C0: the same Arm C VIDEO_0 alone. All are video edits.
4. Decode outputs and compare source timestamps and endings. Read family-specific observations in the smoke results; none is certified here.

Evidence: [natural-omni-smoke-results.md](../../natural-omni-smoke-results.md) · [reference_review.json](../../../outputs/natural-omni-smoke/reference_review.json) · [video_review.json](../../../outputs/natural-omni-smoke/video_review.json) · [reference_review.json](../../../outputs/natural-omni-smoke/videos/G-12/A/attempt-03/reference_review.json) · [reference_review.json](../../../outputs/natural-omni-smoke/videos/G-12/C/attempt-03/reference_review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/G-12/A/attempt-02](../../../outputs/natural-omni-smoke/images/G-12/A/attempt-02/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | completed | [1](natural-omni-smoke/images/G-12/A/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-smoke/images/G-12/A/attempt-02/raw.jpg) |
| [images/G-12/C/attempt-02](../../../outputs/natural-omni-smoke/images/G-12/C/attempt-02/request.json) | image / gemini-3-pro-image / unset / automatic | image | completed | [1](natural-omni-smoke/images/G-12/C/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-smoke/images/G-12/C/attempt-02/raw.jpg) |
| [images/G-12/A/attempt-03](../../../outputs/natural-omni-smoke/images/G-12/A/attempt-03/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | completed | [1](natural-omni-smoke/images/G-12/A/attempt-03/prompt-01.txt) | [raw](../../../outputs/natural-omni-smoke/images/G-12/A/attempt-03/raw.jpg) |
| [videos/G-12/C/attempt-03](../../../outputs/natural-omni-smoke/videos/G-12/C/attempt-03/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-smoke/videos/G-12/C/attempt-03/prompt-01.txt) | [raw](../../../outputs/natural-omni-smoke/videos/G-12/C/attempt-03/raw.mp4) |
| [videos/G-12/A/attempt-03](../../../outputs/natural-omni-smoke/videos/G-12/A/attempt-03/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-smoke/videos/G-12/A/attempt-03/prompt-01.txt) | [raw](../../../outputs/natural-omni-smoke/videos/G-12/A/attempt-03/raw.mp4) |
| [videos/G-12/C0/attempt-03](../../../outputs/natural-omni-smoke/videos/G-12/C0/attempt-03/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0 | completed | [1](natural-omni-smoke/videos/G-12/C0/attempt-03/prompt-01.txt) | [raw](../../../outputs/natural-omni-smoke/videos/G-12/C0/attempt-03/raw.mp4) |

## natural-omni-whole-scene

Whole-scene Google edits; two references, identical abstract video

Steps:

1. Recover the historical VACE scene and object-substitution prompts.
2. Use Google to edit complete abstract opening scenes into coherent photographic scenes; repair references and record which candidate was selected.
3. Feed the full abstract VIDEO_0 to Google edit mode, paired either with its abstract opening or the selected natural IMAGE_REF_0.
4. Compare intermediate task events and endpoints; archive provider failures and visual errors for each family.

Evidence: [natural-omni-whole-scene-results.md](../../natural-omni-whole-scene-results.md) · [reference_review.json](../../../outputs/natural-omni-whole-scene/reference_review.json) · [review-failures-01.json](../../../outputs/natural-omni-whole-scene/review-failures-01.json) · [review-failures-02.json](../../../outputs/natural-omni-whole-scene/review-failures-02.json) · [video_review.json](../../../outputs/natural-omni-whole-scene/video_review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/G-12/attempt-01](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-whole-scene/images/G-12/attempt-01/prompt-01.txt) | — |
| [videos/G-12/abstract_reference/attempt-01](../../../outputs/natural-omni-whole-scene/videos/G-12/abstract_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-whole-scene/videos/G-12/abstract_reference/attempt-01/prompt-01.txt) | — |
| [images/G-12/attempt-02](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-02/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-whole-scene/images/G-12/attempt-02/prompt-01.txt) | — |
| [images/G-12/attempt-03](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-03/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-whole-scene/images/G-12/attempt-03/prompt-01.txt) | — |
| [images/G-12/attempt-04](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-04/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-whole-scene/images/G-12/attempt-04/prompt-01.txt) | — |
| [images/G-12/attempt-05](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-05/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-whole-scene/images/G-12/attempt-05/prompt-01.txt) | — |
| [images/G-12/attempt-06](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-06/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-whole-scene/images/G-12/attempt-06/prompt-01.txt) | [raw](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-06/raw.jpg) |
| [videos/G-12/abstract_reference/attempt-03](../../../outputs/natural-omni-whole-scene/videos/G-12/abstract_reference/attempt-03/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-whole-scene/videos/G-12/abstract_reference/attempt-03/prompt-01.txt) | [raw](../../../outputs/natural-omni-whole-scene/videos/G-12/abstract_reference/attempt-03/raw.mp4) |
| [reviews/G-12/attempt-02](../../../outputs/natural-omni-whole-scene/reviews/G-12/attempt-02/request.json) | text / gemini-3.1-pro-preview / unset / automatic | image, image | completed | [1](natural-omni-whole-scene/reviews/G-12/attempt-02/prompt-01.txt) · [2](natural-omni-whole-scene/reviews/G-12/attempt-02/prompt-02.txt) · [3](natural-omni-whole-scene/reviews/G-12/attempt-02/prompt-03.txt) | [raw](../../../outputs/natural-omni-whole-scene/reviews/G-12/attempt-02/raw.txt) |
| [images/G-12/attempt-07](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-07/request.json) | image / gemini-3-pro-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-whole-scene/images/G-12/attempt-07/prompt-01.txt) | — |
| [images/G-12/attempt-08](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-08/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-whole-scene/images/G-12/attempt-08/prompt-01.txt) | — |
| [images/G-12/attempt-09](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-09/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-whole-scene/images/G-12/attempt-09/prompt-01.txt) | [raw](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-09/raw.jpg) |
| [images/G-12/attempt-10](../../../outputs/natural-omni-whole-scene/images/G-12/attempt-10/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-whole-scene/images/G-12/attempt-10/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-03](../../../outputs/natural-omni-whole-scene/videos/G-12/natural_reference/attempt-03/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-whole-scene/videos/G-12/natural_reference/attempt-03/prompt-01.txt) | — |
| [videos/G-12/natural_reference/attempt-04](../../../outputs/natural-omni-whole-scene/videos/G-12/natural_reference/attempt-04/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-whole-scene/videos/G-12/natural_reference/attempt-04/prompt-01.txt) | [raw](../../../outputs/natural-omni-whole-scene/videos/G-12/natural_reference/attempt-04/raw.mp4) |
| [video-audit/G-12/attempt-01](../../../outputs/natural-omni-whole-scene/video-audit/G-12/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, video, video | completed | [1](natural-omni-whole-scene/video-audit/G-12/attempt-01/prompt-01.txt) · [2](natural-omni-whole-scene/video-audit/G-12/attempt-01/prompt-02.txt) · [3](natural-omni-whole-scene/video-audit/G-12/attempt-01/prompt-03.txt) · [4](natural-omni-whole-scene/video-audit/G-12/attempt-01/prompt-04.txt) | [raw](../../../outputs/natural-omni-whole-scene/video-audit/G-12/attempt-01/raw.txt) |
