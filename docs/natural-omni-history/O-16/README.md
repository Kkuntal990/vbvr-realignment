# O-16 — Recorded family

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

Evidence: [natural-omni-100-families-v1-plan.md](../../natural-omni-100-families-v1-plan.md) · [image-reviews-attempt-01-batch.json](../../../outputs/natural-omni-100-families-v1/image-reviews-attempt-01-batch.json) · [results.json](../../../outputs/natural-omni-100-families-v1/results.json) · [video-reviews-attempt-02-batch.json](../../../outputs/natural-omni-100-families-v1/video-reviews-attempt-02-batch.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [plans/O-16/00000/attempt-01](../../../outputs/natural-omni-100-families-v1/plans/O-16/00000/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, image, image | completed | [1](natural-omni-100-families-v1/plans/O-16/00000/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/plans/O-16/00000/attempt-01/raw.txt) |
| [plans/O-16/00001/attempt-01](../../../outputs/natural-omni-100-families-v1/plans/O-16/00001/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, image, image | completed | [1](natural-omni-100-families-v1/plans/O-16/00001/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/plans/O-16/00001/attempt-01/raw.txt) |
| [images/O-16/00000/attempt-01](../../../outputs/natural-omni-100-families-v1/images/O-16/00000/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-100-families-v1/images/O-16/00000/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/images/O-16/00000/attempt-01/raw.jpg) |
| [images/O-16/00001/attempt-01](../../../outputs/natural-omni-100-families-v1/images/O-16/00001/attempt-01/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-100-families-v1/images/O-16/00001/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/images/O-16/00001/attempt-01/raw.jpg) |
| [image-reviews/O-16/00000/attempt-01](../../../outputs/natural-omni-100-families-v1/image-reviews/O-16/00000/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, image | completed | [1](natural-omni-100-families-v1/image-reviews/O-16/00000/attempt-01/prompt-01.txt) · [2](natural-omni-100-families-v1/image-reviews/O-16/00000/attempt-01/prompt-02.txt) · [3](natural-omni-100-families-v1/image-reviews/O-16/00000/attempt-01/prompt-03.txt) | [raw](../../../outputs/natural-omni-100-families-v1/image-reviews/O-16/00000/attempt-01/raw.txt) |
| [image-reviews/O-16/00001/attempt-01](../../../outputs/natural-omni-100-families-v1/image-reviews/O-16/00001/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, image | completed | [1](natural-omni-100-families-v1/image-reviews/O-16/00001/attempt-01/prompt-01.txt) · [2](natural-omni-100-families-v1/image-reviews/O-16/00001/attempt-01/prompt-02.txt) · [3](natural-omni-100-families-v1/image-reviews/O-16/00001/attempt-01/prompt-03.txt) | [raw](../../../outputs/natural-omni-100-families-v1/image-reviews/O-16/00001/attempt-01/raw.txt) |
| [images/O-16/00000/attempt-02](../../../outputs/natural-omni-100-families-v1/images/O-16/00000/attempt-02/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-100-families-v1/images/O-16/00000/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/images/O-16/00000/attempt-02/raw.jpg) |
| [image-reviews/O-16/00000/attempt-02](../../../outputs/natural-omni-100-families-v1/image-reviews/O-16/00000/attempt-02/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, image | completed | [1](natural-omni-100-families-v1/image-reviews/O-16/00000/attempt-02/prompt-01.txt) · [2](natural-omni-100-families-v1/image-reviews/O-16/00000/attempt-02/prompt-02.txt) · [3](natural-omni-100-families-v1/image-reviews/O-16/00000/attempt-02/prompt-03.txt) | [raw](../../../outputs/natural-omni-100-families-v1/image-reviews/O-16/00000/attempt-02/raw.txt) |
| [videos/O-16/00000/attempt-01](../../../outputs/natural-omni-100-families-v1/videos/O-16/00000/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-100-families-v1/videos/O-16/00000/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/videos/O-16/00000/attempt-01/raw.mp4) |
| [videos/O-16/00001/attempt-01](../../../outputs/natural-omni-100-families-v1/videos/O-16/00001/attempt-01/request.json) | video / gemini-omni-1.1-flash / 202 / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-100-families-v1/videos/O-16/00001/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-100-families-v1/videos/O-16/00001/attempt-01/raw.mp4) |
| [video-reviews/O-16/00000/attempt-01](../../../outputs/natural-omni-100-families-v1/video-reviews/O-16/00000/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, video, image | completed | [1](natural-omni-100-families-v1/video-reviews/O-16/00000/attempt-01/prompt-01.txt) · [2](natural-omni-100-families-v1/video-reviews/O-16/00000/attempt-01/prompt-02.txt) · [3](natural-omni-100-families-v1/video-reviews/O-16/00000/attempt-01/prompt-03.txt) | [raw](../../../outputs/natural-omni-100-families-v1/video-reviews/O-16/00000/attempt-01/raw.txt) |
| [video-reviews/O-16/00001/attempt-01](../../../outputs/natural-omni-100-families-v1/video-reviews/O-16/00001/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, image, video, image | completed | [1](natural-omni-100-families-v1/video-reviews/O-16/00001/attempt-01/prompt-01.txt) · [2](natural-omni-100-families-v1/video-reviews/O-16/00001/attempt-01/prompt-02.txt) · [3](natural-omni-100-families-v1/video-reviews/O-16/00001/attempt-01/prompt-03.txt) | [raw](../../../outputs/natural-omni-100-families-v1/video-reviews/O-16/00001/attempt-01/raw.txt) |
