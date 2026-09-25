# Five new families, five natural settings each

The user requested25 additional videos from families outside the original robot, bouncing-ball, color-mixing, refraction and maze smoke fixtures. This run uses Google APIs for all new image and video generation. Five different natural settings per family is the stated working interpretation; an optional clarification was offered and no alternative was received before image submission.

| Family | Task | Complete source duration | Natural settings |
|---|---|---:|---|
| G-21 | vertical occlusion | 4.0s | desk_screen, theatre_curtain, shop_shutter, lab_scanner, warehouse_door |
| O-24 | domino chain gap | 6.6s | wood_dominoes, ceramic_dominoes, patio_dominoes, metal_tiles, classroom_blocks |
| O-45 | sequence completion | 2.5s | puzzle_card, magnetic_board, wooden_tokens, museum_exhibit, ceramic_tiles |
| O-55 | camera orbit | 3.5s | stone_sculpture, wooden_blocks, ceramic_model, metal_sculpture, concrete_maquette |
| O-62 | vertical gravity trajectory | 3.0s | lab_drop_tower, sports_facility, weather_balloon, construction_lift, science_museum |

The sources are the original VBVR clips already stored with the historical VACE experiment. Their SHA-256 values match the archived VACE source records. The historical natural stills provide style context to fresh Google image edits; no historical image is substituted for the requested fresh Google reference. No non-Google inference or model downloads are involved.

Steps:

1. Inspect the complete original abstract source and extract event/endpoint constraints.
2. Edit its first frame into five natural settings with Google; historical VACE stills supply material/style context only. Source image controls geometry.
3. Review each generated opening for object count, centers, sizes and initial state.
4. Send each reviewed natural IMAGE_REF_0 with the same full abstract VIDEO_0 to Google Omni edit mode, using explicit action and final-state instructions.
5. Decode and inspect each full output; archive all attempts, exact prompts and review notes.

Source observations that constrain the prompts:

- G-21: three fixed objects; finite screen descends after the opening hold, occludes and reveals them, then fully exits.
- O-24: exactly eight pieces. Only1 and2 fall; the gap before3 stops the chain, leaving six standing.
- O-45: five stationary given colors; final question-mark slot gradually becomes orange.
- O-55: the eight-cube sculpture is rigid; the camera orbits180degrees at23degree elevation.
- O-62: the red object rises, falls and is entirely below the image by2.6s; no bounce or visible object at the end.

The first five image requests used `gemini-3-pro-image`; subsequent requests use `gemini-3.1-flash-image`, with square2K output for square sources,3:4 for the gravity portrait, and16:9 for the spatially padded domino scene. Video requests use `gemini-omni-1.1-flash`, `VIDEO_0` plus `IMAGE_REF_0`, explicit edit mode, seed202,720p, synchronous output and `store:false`, wrapped in the current SDK user_input envelope. This is the request structure that completed the restored robot trial. A single success does not prove why earlier requests failed.

Original frames, fps and duration are preserved during spatial fitting to1280x720. O-45 remains2.5s: the former pilot helper's3s lower bound is not applied as a claimed API limitation. The current [Google edit guide](https://ai.google.dev/gemini-api/docs/omni) documents a10s uploaded-video maximum. Actual output duration will be measured and any discrepancy reported. No source retiming or added final hold is planned.

For16:9 stills, Google's documented image resolutions can differ slightly from the exact requested ratio. The domino reference permits at most1% ratio quantization and normalizes the whole image to the original canvas without cropping; the operation is recorded. See the [Google image guide](https://ai.google.dev/gemini-api/docs/image-generation).

Two requests run concurrently per stage. Each image worker has a300s local deadline and each video worker420s. A timeout is recorded as an unknown server outcome, not cancellation. The internal $125 request-reservation allowance covers the requested25 image/video pairs and a bounded allowance for retries; it is not a provider invoice.

[Prepared exact prompts](natural-omni-new-families-v1-prompts.json) · [Actual family request histories](natural-omni-history/README.md).

Runner: `python -m scripts.natural_omni.new_families`. Outputs: `outputs/natural-omni-new-families-v1/`.

After the initial Pro calls returned high-demand and local-timeout failures, remaining image workers were switched to `gemini-3.1-flash-image`. Completed and active Pro calls remain preserved. Thus the image model can differ across variants; the exact submitted model is recorded per attempt, while all video generation controls stay fixed. The five-setting comparisons are not claimed to isolate appearance from image-model differences.

Reference correction pass: saved attempt-specific prompts can edit a previously reviewed Google natural photograph without a historical style image. This reduces layout copying from the style reference. Other retries use the abstract opening alone. The exact target hash and presence/absence of a style reference are saved per attempt. Diagnostic video eligibility means the reference was inspected, not that pixel accuracy was achieved; remaining scale and geometry deviations are retained in reference-review records. Up to two video requests may overlap with the two image workers; each stage remains limited to two.
