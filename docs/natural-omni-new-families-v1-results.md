# 25 natural variants in five new families

All 25 requested settings have Google-generated natural frames and full generated videos. The gallery shows the latest decoded completion for each setting, with earlier completions linked. Selection means a completed diagnostic example, not a correctness pass.

[View all videos](../outputs/natural-omni-new-families-v1/index.html) · [Download bundle](../outputs/natural-omni-new-families-v1/delivery/natural-25-variants.zip) · [Exact steps and prompts by family](natural-omni-history/index.html) · [Plan](natural-omni-new-families-v1-plan.md).

| Family | Variants | Review outcome |
|---|---:|---|
| G-21, occlusion | 5 | Mixed. Lab and revised warehouse reproduce hiding and revealing with remaining timing/geometry errors. Desk timing is late; theatre has incorrect depth order; shutter retracts instead of translating out. |
| O-24, interrupted domino chain | 5 | All retain substantial errors: duplicated or relocated pieces, propagation across the gap, or incorrect final counts. |
| O-45, sequence completion | 5 | All reproduce the sampled gradual orange reveal and correct final color order. Reference framing, disk sizes and green shades vary; pixel accuracy is not certified. |
| O-55, sculpture camera orbit | 5 | Cube topology, camera motion or scene consistency differs from source. Metal follows the projected source shape more closely but changes background after the opening. |
| O-62, gravity | 5 | Four lose the red body by 2.6 seconds in color tracking; the laboratory sphere falls too slowly and remains visible at the end. Scale, size, timing and occasional annotation errors remain. |

The families exclude the original robot, bouncing ball, color mixing, refraction and maze fixtures. Each family uses one original abstract example and five distinct natural settings; the video seed stays 202. These are setting variants, not five different abstract examples or five seeds.

Every video request supplies the complete spatially padded abstract clip as `VIDEO_0`, one reviewed Google natural reference as `IMAGE_REF_0`, and an explicit action/final-state prompt to `gemini-omni-1.1-flash` in edit mode. This restores the natural-frame-plus-full-abstract-video approach. It is conditioning through the API, not guaranteed pixel-level motion control. No video trimming, stitching, retiming, local model inference or non-Google generation was used.

The image pass began with `gemini-3-pro-image`; subsequent calls used `gemini-3.1-flash-image`. The five initial Pro requests produced one selected reference. Image corrections either reused a Google natural photograph or removed the historical style reference. Exact input hashes, model names and attempt-specific prompts are retained. Some references still have geometry errors despite explicit coordinates; diagnostic eligibility does not mean those errors were resolved.

The run recorded 47 image attempts: 36 completions and 11 failed/unknown outcomes. It recorded 30 video attempts: 27 completions and 3 failed/unknown outcomes. The bundle selects 25 natural MP4s and also includes five original abstract clips, selected references, exact prompts and all run request/response JSON records. High-demand responses and local timeouts remain in the log. A local timeout does not establish provider cancellation. The internal reservation total is $83.50 against a $125 planning allowance; this is not measured billing.

All selected MP4s passed full FFmpeg and OpenCV decoding. Their delivery and ZIP bytes match the raw provider output hashes. Each output received a nine-timestamp visual review plus inspection of its actual final decoded frame. All five gravity outputs also received every-frame red-component tracking against the source clock; thresholding can miss dim objects or include scenery and is not a semantic certificate.

Outputs are 1280×720 at 24fps. Durations are 4.0s for G-21, 2.5s for O-45, 3.5s for O-55 and 3.0s for O-62, matching their sources. O-24 outputs are 6.666667s versus 6.6s source clips; they are delivered uncut. The original 2.5s sequence inputs were accepted without adding a hold or changing input speed.

[Selected outputs and provenance](../outputs/natural-omni-new-families-v1/delivery/selection.json) · [Gravity measurements](../outputs/natural-omni-new-families-v1/diagnostics/gravity-output-summary.json).

The earlier robot baseline was also regenerated using its original natural opening, full abstract source, prompt and seed 202. It retains pickup and size errors: [robot comparison](../outputs/natural-omni-robot-home-v10/index.html), [robot results](natural-omni-robot-home-v10-results.md).
