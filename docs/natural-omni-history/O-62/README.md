# O-62 — Vertical motion under gravity

Exact request history. Provider completion and visual correctness are separate. Failed attempts are retained. Prompts come from submitted metadata, with role tags; the JSON also retains settings, input hashes and source evidence.

[Machine-readable history](history.json)

Historical VACE: [recovered image/video/negative prompts and inference settings](historical-vace.json). These historical variants are not asserted to use the same smoke fixture. No non-Google inference ran in this restoration.

## natural-omni-100-families-v1

100 benchmark families, two distinct source examples per family, one natural video per example.

Steps:

1. Pin two distinct original examples from every one of 100 benchmark families.
2. Inspect complete abstract videos, first and last frames, and original prompts to draft per-example mappings and events.
3. Edit each abstract first frame into a coherent furnished natural scene with Google image editing.
4. Review initial geometry and objects; preserve review findings independently of realism.
5. Send the full source as VIDEO_0 and natural image as IMAGE_REF_0 to Google Omni edit mode.
6. Decode full outputs, inspect intermediate events and actual final frames, and retain prompts and all attempts per family.

Evidence: [natural-omni-100-families-v1-plan.md](../../natural-omni-100-families-v1-plan.md) · [image-reviews-attempt-01-batch.json](../../../outputs/natural-omni-100-families-v1/image-reviews-attempt-01-batch.json) · [results.json](../../../outputs/natural-omni-100-families-v1/results.json) · [retry-review.json](../../../outputs/natural-omni-100-families-v1/video-reviews/O-62/00001/attempt-01/retry-review.json) · [video-reviews-attempt-02-batch.json](../../../outputs/natural-omni-100-families-v1/video-reviews-attempt-02-batch.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [plans/O-62/00000/attempt-01](../../../outputs/natural-omni-100-families-v1/plans/O-62/00000/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, image, image | completed | [1](natural-omni-100-families-v1/plans/O-62/00000/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/plans/O-62/00000/attempt-01/raw.txt) |
| [plans/O-62/00001/attempt-01](../../../outputs/natural-omni-100-families-v1/plans/O-62/00001/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, image, image | completed | [1](natural-omni-100-families-v1/plans/O-62/00001/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/plans/O-62/00001/attempt-01/raw.txt) |
| [images/O-62/00000/attempt-01](../../../outputs/natural-omni-100-families-v1/images/O-62/00000/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-100-families-v1/images/O-62/00000/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/images/O-62/00000/attempt-01/raw.jpg) |
| [images/O-62/00001/attempt-01](../../../outputs/natural-omni-100-families-v1/images/O-62/00001/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-100-families-v1/images/O-62/00001/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/images/O-62/00001/attempt-01/raw.jpg) |
| [image-reviews/O-62/00000/attempt-01](../../../outputs/natural-omni-100-families-v1/image-reviews/O-62/00000/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, image | completed | [1](natural-omni-100-families-v1/image-reviews/O-62/00000/attempt-01/prompt-01.txt) · [2](natural-omni-100-families-v1/image-reviews/O-62/00000/attempt-01/prompt-02.txt) · [3](natural-omni-100-families-v1/image-reviews/O-62/00000/attempt-01/prompt-03.txt) | [raw](../../../outputs/natural-omni-100-families-v1/image-reviews/O-62/00000/attempt-01/raw.txt) |
| [image-reviews/O-62/00001/attempt-01](../../../outputs/natural-omni-100-families-v1/image-reviews/O-62/00001/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, image | completed | [1](natural-omni-100-families-v1/image-reviews/O-62/00001/attempt-01/prompt-01.txt) · [2](natural-omni-100-families-v1/image-reviews/O-62/00001/attempt-01/prompt-02.txt) · [3](natural-omni-100-families-v1/image-reviews/O-62/00001/attempt-01/prompt-03.txt) | [raw](../../../outputs/natural-omni-100-families-v1/image-reviews/O-62/00001/attempt-01/raw.txt) |
| [videos/O-62/00000/attempt-01](../../../outputs/natural-omni-100-families-v1/videos/O-62/00000/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-100-families-v1/videos/O-62/00000/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/videos/O-62/00000/attempt-01/raw.mp4) |
| [videos/O-62/00001/attempt-01](../../../outputs/natural-omni-100-families-v1/videos/O-62/00001/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-100-families-v1/videos/O-62/00001/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/videos/O-62/00001/attempt-01/raw.mp4) |
| [video-reviews/O-62/00000/attempt-01](../../../outputs/natural-omni-100-families-v1/video-reviews/O-62/00000/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, video, image | completed | [1](natural-omni-100-families-v1/video-reviews/O-62/00000/attempt-01/prompt-01.txt) · [2](natural-omni-100-families-v1/video-reviews/O-62/00000/attempt-01/prompt-02.txt) · [3](natural-omni-100-families-v1/video-reviews/O-62/00000/attempt-01/prompt-03.txt) | [raw](../../../outputs/natural-omni-100-families-v1/video-reviews/O-62/00000/attempt-01/raw.txt) |
| [video-reviews/O-62/00001/attempt-01](../../../outputs/natural-omni-100-families-v1/video-reviews/O-62/00001/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, video, image | request_failed_or_unknown | [1](natural-omni-100-families-v1/video-reviews/O-62/00001/attempt-01/prompt-01.txt) · [2](natural-omni-100-families-v1/video-reviews/O-62/00001/attempt-01/prompt-02.txt) · [3](natural-omni-100-families-v1/video-reviews/O-62/00001/attempt-01/prompt-03.txt) | — |
| [video-reviews/O-62/00001/attempt-02](../../../outputs/natural-omni-100-families-v1/video-reviews/O-62/00001/attempt-02/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, video, image | completed | [1](natural-omni-100-families-v1/video-reviews/O-62/00001/attempt-02/prompt-01.txt) · [2](natural-omni-100-families-v1/video-reviews/O-62/00001/attempt-02/prompt-02.txt) · [3](natural-omni-100-families-v1/video-reviews/O-62/00001/attempt-02/prompt-03.txt) | [raw](../../../outputs/natural-omni-100-families-v1/video-reviews/O-62/00001/attempt-02/raw.txt) |

## natural-omni-creative-variants-20260909

See saved requests and method evidence.

Steps:

1. Prepare 15 proposed scene variants from the same five complete source clips
2. Generate and inspect one reference per variant with built-in image_gen
3. Send identical source, reference and prompt within each seed pair to Omni task edit at 720p
4. Preserve raw outputs and all attempt records
5. Decode outputs, review timeline contact sheets and show paired browser gallery

Evidence: [review.json](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/courtyard_toss/202/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/courtyard_toss/505/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/forest_tower/202/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/forest_tower/505/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/industrial_shaft/202/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/industrial_shaft/505/attempt-01/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [videos/O-62/courtyard_toss/202/attempt-01](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/courtyard_toss/202/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-creative-variants-20260909/videos/O-62/courtyard_toss/202/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/courtyard_toss/202/attempt-01/raw.mp4) |
| [videos/O-62/courtyard_toss/505/attempt-01](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/courtyard_toss/505/attempt-01/request.json) | video / gemini-omni-1.1-flash / 505 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-creative-variants-20260909/videos/O-62/courtyard_toss/505/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/courtyard_toss/505/attempt-01/raw.mp4) |
| [videos/O-62/forest_tower/202/attempt-01](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/forest_tower/202/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-creative-variants-20260909/videos/O-62/forest_tower/202/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/forest_tower/202/attempt-01/raw.mp4) |
| [videos/O-62/forest_tower/505/attempt-01](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/forest_tower/505/attempt-01/request.json) | video / gemini-omni-1.1-flash / 505 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-creative-variants-20260909/videos/O-62/forest_tower/505/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/forest_tower/505/attempt-01/raw.mp4) |
| [videos/O-62/industrial_shaft/202/attempt-01](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/industrial_shaft/202/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-creative-variants-20260909/videos/O-62/industrial_shaft/202/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/industrial_shaft/202/attempt-01/raw.mp4) |
| [videos/O-62/industrial_shaft/505/attempt-01](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/industrial_shaft/505/attempt-01/request.json) | video / gemini-omni-1.1-flash / 505 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-creative-variants-20260909/videos/O-62/industrial_shaft/505/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-creative-variants-20260909/videos/O-62/industrial_shaft/505/attempt-01/raw.mp4) |

## natural-omni-five-families-two-seeds

Five families, two newly generated seeds each

Steps:

1. Reuse inspected source and reference per family
2. Generate two seeds with identical input hashes and prompt
3. Decode and review outputs
4. Deliver paired browser gallery

Evidence: [review.json](../../../outputs/natural-omni-five-families-two-seeds/videos/O-62/202/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-five-families-two-seeds/videos/O-62/505/attempt-01/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [videos/O-62/202/attempt-01](../../../outputs/natural-omni-five-families-two-seeds/videos/O-62/202/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-five-families-two-seeds/videos/O-62/202/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-five-families-two-seeds/videos/O-62/202/attempt-01/raw.mp4) |
| [videos/O-62/505/attempt-01](../../../outputs/natural-omni-five-families-two-seeds/videos/O-62/505/attempt-01/request.json) | video / gemini-omni-1.1-flash / 505 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-five-families-two-seeds/videos/O-62/505/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-five-families-two-seeds/videos/O-62/505/attempt-01/raw.mp4) |

## natural-omni-new-families-v1

Five new families x five natural settings, Google-only API generation.

Steps:

1. Inspect the complete original abstract source and extract event/endpoint constraints.
2. Edit its first frame into five natural settings with Google; historical VACE stills supply material/style context only. Source image controls geometry.
3. Review each generated opening for object count, centers, sizes and initial state.
4. Send each reviewed natural IMAGE_REF_0 with the same full abstract VIDEO_0 to Google Omni edit mode, using explicit action and final-state instructions.
5. Decode and inspect each full output; archive all attempts, exact prompts and review notes.

Evidence: [natural-omni-new-families-v1-plan.md](../../natural-omni-new-families-v1-plan.md) · [natural-omni-new-families-v1-results.md](../../natural-omni-new-families-v1-results.md) · [review.json](../../../outputs/natural-omni-new-families-v1/images/O-62/construction_lift/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-new-families-v1/images/O-62/lab_drop_tower/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-new-families-v1/images/O-62/science_museum/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-new-families-v1/images/O-62/sports_facility/attempt-01/review.json) · [review.json](../../../outputs/natural-omni-new-families-v1/images/O-62/weather_balloon/attempt-01/review.json) · [results.json](../../../outputs/natural-omni-new-families-v1/results.json) · [review.json](../../../outputs/natural-omni-new-families-v1/videos/O-62/construction_lift/attempt-02/qa/review.json) · [review.json](../../../outputs/natural-omni-new-families-v1/videos/O-62/lab_drop_tower/attempt-02/qa/review.json) · [review.json](../../../outputs/natural-omni-new-families-v1/videos/O-62/science_museum/attempt-02/qa/review.json) · [review.json](../../../outputs/natural-omni-new-families-v1/videos/O-62/sports_facility/attempt-02/qa/review.json) · [review.json](../../../outputs/natural-omni-new-families-v1/videos/O-62/weather_balloon/attempt-02/qa/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/O-62/lab_drop_tower/attempt-01](../../../outputs/natural-omni-new-families-v1/images/O-62/lab_drop_tower/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-new-families-v1/images/O-62/lab_drop_tower/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/images/O-62/lab_drop_tower/attempt-01/raw.jpg) |
| [images/O-62/sports_facility/attempt-01](../../../outputs/natural-omni-new-families-v1/images/O-62/sports_facility/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-new-families-v1/images/O-62/sports_facility/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/images/O-62/sports_facility/attempt-01/raw.jpg) |
| [images/O-62/weather_balloon/attempt-01](../../../outputs/natural-omni-new-families-v1/images/O-62/weather_balloon/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-new-families-v1/images/O-62/weather_balloon/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/images/O-62/weather_balloon/attempt-01/raw.jpg) |
| [images/O-62/construction_lift/attempt-01](../../../outputs/natural-omni-new-families-v1/images/O-62/construction_lift/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-new-families-v1/images/O-62/construction_lift/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/images/O-62/construction_lift/attempt-01/raw.jpg) |
| [images/O-62/science_museum/attempt-01](../../../outputs/natural-omni-new-families-v1/images/O-62/science_museum/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-new-families-v1/images/O-62/science_museum/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/images/O-62/science_museum/attempt-01/raw.jpg) |
| [images/O-62/lab_drop_tower/attempt-02](../../../outputs/natural-omni-new-families-v1/images/O-62/lab_drop_tower/attempt-02/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-new-families-v1/images/O-62/lab_drop_tower/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/images/O-62/lab_drop_tower/attempt-02/raw.jpg) |
| [images/O-62/sports_facility/attempt-02](../../../outputs/natural-omni-new-families-v1/images/O-62/sports_facility/attempt-02/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-new-families-v1/images/O-62/sports_facility/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/images/O-62/sports_facility/attempt-02/raw.jpg) |
| [images/O-62/weather_balloon/attempt-02](../../../outputs/natural-omni-new-families-v1/images/O-62/weather_balloon/attempt-02/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-new-families-v1/images/O-62/weather_balloon/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/images/O-62/weather_balloon/attempt-02/raw.jpg) |
| [images/O-62/construction_lift/attempt-02](../../../outputs/natural-omni-new-families-v1/images/O-62/construction_lift/attempt-02/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-new-families-v1/images/O-62/construction_lift/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/images/O-62/construction_lift/attempt-02/raw.jpg) |
| [images/O-62/science_museum/attempt-02](../../../outputs/natural-omni-new-families-v1/images/O-62/science_museum/attempt-02/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-new-families-v1/images/O-62/science_museum/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/images/O-62/science_museum/attempt-02/raw.jpg) |
| [videos/O-62/lab_drop_tower/attempt-02](../../../outputs/natural-omni-new-families-v1/videos/O-62/lab_drop_tower/attempt-02/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-new-families-v1/videos/O-62/lab_drop_tower/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/videos/O-62/lab_drop_tower/attempt-02/raw.mp4) |
| [videos/O-62/sports_facility/attempt-02](../../../outputs/natural-omni-new-families-v1/videos/O-62/sports_facility/attempt-02/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-new-families-v1/videos/O-62/sports_facility/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/videos/O-62/sports_facility/attempt-02/raw.mp4) |
| [videos/O-62/weather_balloon/attempt-02](../../../outputs/natural-omni-new-families-v1/videos/O-62/weather_balloon/attempt-02/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-new-families-v1/videos/O-62/weather_balloon/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/videos/O-62/weather_balloon/attempt-02/raw.mp4) |
| [videos/O-62/construction_lift/attempt-02](../../../outputs/natural-omni-new-families-v1/videos/O-62/construction_lift/attempt-02/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-new-families-v1/videos/O-62/construction_lift/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/videos/O-62/construction_lift/attempt-02/raw.mp4) |
| [videos/O-62/science_museum/attempt-02](../../../outputs/natural-omni-new-families-v1/videos/O-62/science_museum/attempt-02/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-new-families-v1/videos/O-62/science_museum/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v1/videos/O-62/science_museum/attempt-02/raw.mp4) |

## natural-omni-new-families-v2

Revision of all25 settings: continuous sheets, conserved dominoes, one colorful LEGO variant and recognizable real background details in every setting.

Steps:

1. Review v1 errors against complete original abstract videos.
2. Specify one continuous foreground sheet with clearance past the table; permanent domino identities; colorful LEGO; furnished backgrounds in all settings.
3. Generate revised Google natural first frames. Sculpture edits also receive the opposite abstract view as geometry evidence, not a second output frame.
4. Inspect object count, sheet continuity/depth, LEGO construction and visible background details.
5. Reject shifted/extra-object references; reuse the best source-aligned natural geometry for corrected sheets and sculpture. Keep every rejected attempt and exact correction prompt.
6. Send each reviewed natural frame plus the unchanged complete abstract video to Google Omni edit mode, with revised event and identity constraints.
7. Decode complete outputs and inspect intermediate events and actual last frames; retain every prompt, request, failed attempt and quality finding.
8. Pilot long motion/count constraints, then test shorter source-to-object replacement prompts after duplicate bodies/sheets appeared. Numeric sheet measurements and planned prompts are retained for comparison.

Evidence: [natural-omni-new-families-v2-results.md](../../natural-omni-new-families-v2-results.md) · [results.json](../../../outputs/natural-omni-new-families-v2/results.json) · [review.json](../../../outputs/natural-omni-new-families-v2/videos/O-62/construction_lift/attempt-01/qa/review.json) · [review.json](../../../outputs/natural-omni-new-families-v2/videos/O-62/lab_drop_tower/attempt-01/qa/review.json) · [review.json](../../../outputs/natural-omni-new-families-v2/videos/O-62/science_museum/attempt-01/qa/review.json) · [review.json](../../../outputs/natural-omni-new-families-v2/videos/O-62/sports_facility/attempt-01/qa/review.json) · [review.json](../../../outputs/natural-omni-new-families-v2/videos/O-62/weather_balloon/attempt-01/qa/review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/O-62/lab_drop_tower/attempt-01](../../../outputs/natural-omni-new-families-v2/images/O-62/lab_drop_tower/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-new-families-v2/images/O-62/lab_drop_tower/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v2/images/O-62/lab_drop_tower/attempt-01/raw.jpg) |
| [images/O-62/sports_facility/attempt-01](../../../outputs/natural-omni-new-families-v2/images/O-62/sports_facility/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-new-families-v2/images/O-62/sports_facility/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v2/images/O-62/sports_facility/attempt-01/raw.jpg) |
| [images/O-62/weather_balloon/attempt-01](../../../outputs/natural-omni-new-families-v2/images/O-62/weather_balloon/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-new-families-v2/images/O-62/weather_balloon/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v2/images/O-62/weather_balloon/attempt-01/raw.jpg) |
| [images/O-62/construction_lift/attempt-01](../../../outputs/natural-omni-new-families-v2/images/O-62/construction_lift/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-new-families-v2/images/O-62/construction_lift/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v2/images/O-62/construction_lift/attempt-01/raw.jpg) |
| [images/O-62/science_museum/attempt-01](../../../outputs/natural-omni-new-families-v2/images/O-62/science_museum/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-new-families-v2/images/O-62/science_museum/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v2/images/O-62/science_museum/attempt-01/raw.jpg) |
| [videos/O-62/lab_drop_tower/attempt-01](../../../outputs/natural-omni-new-families-v2/videos/O-62/lab_drop_tower/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-new-families-v2/videos/O-62/lab_drop_tower/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v2/videos/O-62/lab_drop_tower/attempt-01/raw.mp4) |
| [videos/O-62/sports_facility/attempt-01](../../../outputs/natural-omni-new-families-v2/videos/O-62/sports_facility/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-new-families-v2/videos/O-62/sports_facility/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v2/videos/O-62/sports_facility/attempt-01/raw.mp4) |
| [videos/O-62/weather_balloon/attempt-01](../../../outputs/natural-omni-new-families-v2/videos/O-62/weather_balloon/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-new-families-v2/videos/O-62/weather_balloon/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v2/videos/O-62/weather_balloon/attempt-01/raw.mp4) |
| [videos/O-62/construction_lift/attempt-01](../../../outputs/natural-omni-new-families-v2/videos/O-62/construction_lift/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-new-families-v2/videos/O-62/construction_lift/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v2/videos/O-62/construction_lift/attempt-01/raw.mp4) |
| [videos/O-62/science_museum/attempt-01](../../../outputs/natural-omni-new-families-v2/videos/O-62/science_museum/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-new-families-v2/videos/O-62/science_museum/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-new-families-v2/videos/O-62/science_museum/attempt-01/raw.mp4) |
