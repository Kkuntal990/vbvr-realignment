# O-17 — Color mixing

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
| [images/O-17/attempt-01](../../../outputs/natural-omni-detailed/images/O-17/attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image | completed | [1](natural-omni-detailed/images/O-17/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-detailed/images/O-17/attempt-01/raw.jpg) |
| [videos/O-17/abstract_reference/attempt-01](../../../outputs/natural-omni-detailed/videos/O-17/abstract_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-detailed/videos/O-17/abstract_reference/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-detailed/videos/O-17/abstract_reference/attempt-01/raw.mp4) |
| [images/O-17/attempt-02](../../../outputs/natural-omni-detailed/images/O-17/attempt-02/request.json) | image / gemini-3-pro-image / unset / automatic | image | completed | [1](natural-omni-detailed/images/O-17/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-detailed/images/O-17/attempt-02/raw.jpg) |
| [videos/O-17/natural_reference/attempt-01](../../../outputs/natural-omni-detailed/videos/O-17/natural_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-detailed/videos/O-17/natural_reference/attempt-01/prompt-01.txt) | [raw](../../../outputs/natural-omni-detailed/videos/O-17/natural_reference/attempt-01/raw.mp4) |
| [videos/O-17/abstract_reference/attempt-02](../../../outputs/natural-omni-detailed/videos/O-17/abstract_reference/attempt-02/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-detailed/videos/O-17/abstract_reference/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-detailed/videos/O-17/abstract_reference/attempt-02/raw.mp4) |
| [videos/O-17/natural_reference/attempt-02](../../../outputs/natural-omni-detailed/videos/O-17/natural_reference/attempt-02/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-detailed/videos/O-17/natural_reference/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-detailed/videos/O-17/natural_reference/attempt-02/raw.mp4) |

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
| [assets/stage/attempt-01](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | request_failed_or_unknown | [1](natural-omni-groundtruth/assets/stage/attempt-01/prompt-01.txt) | — |
| [assets/stage/attempt-02](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-02/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | request_failed_or_unknown | [1](natural-omni-groundtruth/assets/stage/attempt-02/prompt-01.txt) | — |
| [assets/stage/attempt-06](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-06/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/stage/attempt-06/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-06/raw.jpg) |
| [assets/stage/attempt-07](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-07/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/stage/attempt-07/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-07/raw.jpg) |
| [assets/stage/attempt-08](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-08/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/stage/attempt-08/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-08/raw.jpg) |
| [assets/stage/attempt-09](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-09/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/stage/attempt-09/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-09/raw.jpg) |
| [assets/stage/attempt-10](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-10/request.json) | image / gemini-3.1-flash-image / unset / automatic | image, image | completed | [1](natural-omni-groundtruth/assets/stage/attempt-10/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/assets/stage/attempt-10/raw.jpg) |
| [polished/O-17/attempt-01](../../../outputs/natural-omni-groundtruth/polished/O-17/attempt-01/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-groundtruth/polished/O-17/attempt-01/prompt-01.txt) | — |
| [polished/O-17/attempt-02](../../../outputs/natural-omni-groundtruth/polished/O-17/attempt-02/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-groundtruth/polished/O-17/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-groundtruth/polished/O-17/attempt-02/raw.mp4) |

## natural-omni-role-probe

See saved requests and method evidence.

Steps:

1. Reuse the selected color-mixing fixture and frame.
2. Compare the saved first-frame and reference-image role declarations while keeping the remaining request controls as archived.
3. Treat this as an API role probe; consult the exact request metadata and result review.

Evidence: saved request and response records below.

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [first_frame](../../../outputs/natural-omni-role-probe/first_frame/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, FIRST_FRAME | completed | [1](natural-omni-role-probe/first_frame/prompt-01.txt) | [raw](../../../outputs/natural-omni-role-probe/first_frame/raw.mp4) |
| [reference](../../../outputs/natural-omni-role-probe/reference/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-role-probe/reference/prompt-01.txt) | [raw](../../../outputs/natural-omni-role-probe/reference/raw.mp4) |

## natural-omni-smoke

Five established diagnostic smoke families, not bench yield

Steps:

1. Pair the abstract and existing natural Arm C fixture for each family; verify source parameters and preserve the complete source clock.
2. Google edits the abstract opening for arm A and the Arm C opening separately for arm C, because their framing differs. Keep image candidates and corrections.
3. Run A: abstract VIDEO_0 plus naturalized abstract IMAGE_REF_0; C: Arm C VIDEO_0 plus its edited IMAGE_REF_0; C0: the same Arm C VIDEO_0 alone. All are video edits.
4. Decode outputs and compare source timestamps and endings. Read family-specific observations in the smoke results; none is certified here.

Evidence: [natural-omni-smoke-results.md](../../natural-omni-smoke-results.md) · [reference_review.json](../../../outputs/natural-omni-smoke/reference_review.json) · [video_review.json](../../../outputs/natural-omni-smoke/video_review.json) · [reference_review.json](../../../outputs/natural-omni-smoke/videos/O-17/A/attempt-03/reference_review.json) · [reference_review.json](../../../outputs/natural-omni-smoke/videos/O-17/C/attempt-03/reference_review.json)

| Attempt | Stage / model / seed / task | Actual media roles | Provider result | Exact prompts | Output |
|---|---|---|---|---|---|
| [images/O-17/A/attempt-02](../../../outputs/natural-omni-smoke/images/O-17/A/attempt-02/request.json) | image / gemini-3-pro-image / unset / automatic | image, image | completed | [1](natural-omni-smoke/images/O-17/A/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-smoke/images/O-17/A/attempt-02/raw.jpg) |
| [images/O-17/C/attempt-02](../../../outputs/natural-omni-smoke/images/O-17/C/attempt-02/request.json) | image / gemini-3-pro-image / unset / automatic | image | completed | [1](natural-omni-smoke/images/O-17/C/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-smoke/images/O-17/C/attempt-02/raw.jpg) |
| [videos/O-17/A/attempt-03](../../../outputs/natural-omni-smoke/videos/O-17/A/attempt-03/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-smoke/videos/O-17/A/attempt-03/prompt-01.txt) | [raw](../../../outputs/natural-omni-smoke/videos/O-17/A/attempt-03/raw.mp4) |
| [videos/O-17/C/attempt-03](../../../outputs/natural-omni-smoke/videos/O-17/C/attempt-03/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-smoke/videos/O-17/C/attempt-03/prompt-01.txt) | [raw](../../../outputs/natural-omni-smoke/videos/O-17/C/attempt-03/raw.mp4) |
| [videos/O-17/C0/attempt-03](../../../outputs/natural-omni-smoke/videos/O-17/C0/attempt-03/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0 | completed | [1](natural-omni-smoke/videos/O-17/C0/attempt-03/prompt-01.txt) | [raw](../../../outputs/natural-omni-smoke/videos/O-17/C0/attempt-03/raw.mp4) |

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
| [images/O-17/attempt-01](../../../outputs/natural-omni-whole-scene/images/O-17/attempt-01/request.json) | image / gemini-3-pro-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-whole-scene/images/O-17/attempt-01/prompt-01.txt) | — |
| [videos/O-17/abstract_reference/attempt-01](../../../outputs/natural-omni-whole-scene/videos/O-17/abstract_reference/attempt-01/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | request_failed_or_unknown | [1](natural-omni-whole-scene/videos/O-17/abstract_reference/attempt-01/prompt-01.txt) | — |
| [images/O-17/attempt-02](../../../outputs/natural-omni-whole-scene/images/O-17/attempt-02/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-whole-scene/images/O-17/attempt-02/prompt-01.txt) | — |
| [images/O-17/attempt-03](../../../outputs/natural-omni-whole-scene/images/O-17/attempt-03/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | request_failed_or_unknown | [1](natural-omni-whole-scene/images/O-17/attempt-03/prompt-01.txt) | — |
| [images/O-17/attempt-04](../../../outputs/natural-omni-whole-scene/images/O-17/attempt-04/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-whole-scene/images/O-17/attempt-04/prompt-01.txt) | [raw](../../../outputs/natural-omni-whole-scene/images/O-17/attempt-04/raw.jpg) |
| [images/O-17/attempt-05](../../../outputs/natural-omni-whole-scene/images/O-17/attempt-05/request.json) | image / gemini-3.1-flash-image / unset / automatic | image | completed | [1](natural-omni-whole-scene/images/O-17/attempt-05/prompt-01.txt) | [raw](../../../outputs/natural-omni-whole-scene/images/O-17/attempt-05/raw.jpg) |
| [reviews/O-17/attempt-01](../../../outputs/natural-omni-whole-scene/reviews/O-17/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | image, image, image | completed | [1](natural-omni-whole-scene/reviews/O-17/attempt-01/prompt-01.txt) · [2](natural-omni-whole-scene/reviews/O-17/attempt-01/prompt-02.txt) · [3](natural-omni-whole-scene/reviews/O-17/attempt-01/prompt-03.txt) · [4](natural-omni-whole-scene/reviews/O-17/attempt-01/prompt-04.txt) | [raw](../../../outputs/natural-omni-whole-scene/reviews/O-17/attempt-01/raw.txt) |
| [videos/O-17/abstract_reference/attempt-02](../../../outputs/natural-omni-whole-scene/videos/O-17/abstract_reference/attempt-02/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-whole-scene/videos/O-17/abstract_reference/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-whole-scene/videos/O-17/abstract_reference/attempt-02/raw.mp4) |
| [videos/O-17/natural_reference/attempt-02](../../../outputs/natural-omni-whole-scene/videos/O-17/natural_reference/attempt-02/request.json) | video / gemini-omni-1.1-flash / unset / edit | VIDEO_0, IMAGE_REF_0 | completed | [1](natural-omni-whole-scene/videos/O-17/natural_reference/attempt-02/prompt-01.txt) | [raw](../../../outputs/natural-omni-whole-scene/videos/O-17/natural_reference/attempt-02/raw.mp4) |
| [video-audit/O-17/attempt-01](../../../outputs/natural-omni-whole-scene/video-audit/O-17/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | video, video, video | completed | [1](natural-omni-whole-scene/video-audit/O-17/attempt-01/prompt-01.txt) · [2](natural-omni-whole-scene/video-audit/O-17/attempt-01/prompt-02.txt) · [3](natural-omni-whole-scene/video-audit/O-17/attempt-01/prompt-03.txt) · [4](natural-omni-whole-scene/video-audit/O-17/attempt-01/prompt-04.txt) | [raw](../../../outputs/natural-omni-whole-scene/video-audit/O-17/attempt-01/raw.txt) |
