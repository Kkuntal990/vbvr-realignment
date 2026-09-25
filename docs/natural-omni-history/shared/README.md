# shared — Shared

Exact request history. Provider completion and visual correctness are separate. Failed attempts are retained. Prompts come from submitted metadata, with role tags; the JSON also retains settings, input hashes and source evidence.

[Machine-readable history](history.json)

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
| [material-review/attempt-01](../../../outputs/natural-omni-groundtruth/material-review/attempt-01/request.json) | text / gemini-3.1-pro-preview / unset / automatic | image, image, image, image, image, image, image, image | completed | [1](natural-omni-groundtruth/material-review/attempt-01/prompt-01.txt) · [2](natural-omni-groundtruth/material-review/attempt-01/prompt-02.txt) · [3](natural-omni-groundtruth/material-review/attempt-01/prompt-03.txt) · [4](natural-omni-groundtruth/material-review/attempt-01/prompt-04.txt) · [5](natural-omni-groundtruth/material-review/attempt-01/prompt-05.txt) · [6](natural-omni-groundtruth/material-review/attempt-01/prompt-06.txt) · [7](natural-omni-groundtruth/material-review/attempt-01/prompt-07.txt) · [8](natural-omni-groundtruth/material-review/attempt-01/prompt-08.txt) · [9](natural-omni-groundtruth/material-review/attempt-01/prompt-09.txt) | [raw](../../../outputs/natural-omni-groundtruth/material-review/attempt-01/raw.txt) |
