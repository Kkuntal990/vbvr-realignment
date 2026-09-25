Update September 8: Omni 1.1 retry attempt 07 completed, but failed motion/geometry review. See [retry results](natural-omni-robot-home-v3-retry-results.md).

# Robot collection — continuation with larger first-frame robot

Status: the larger reference is ready; no accepted corrected video was obtained.

The selected frame is the earlier complete Google image at `outputs/natural-omni-robot-home/images/G-12/attempt-03/image.png`, before the size reduction used for the previous seed 202 video. Its full flat-top vacuum is about 0.75tile wide instead of about 0.55tile, centered within the original green starting tile. Three papers and the terracotta destination remain in their source cells. Paper pieces remain about 0.4tile wide. These sizes are visual estimates. The frame is copied unchanged to `outputs/natural-omni-robot-home-v3/delivery/robot-home-first-frame.png`; the raw Google JPEG and hashes are retained. This is a newly selected earlier image, not a newly generated successful edit in this run.

Three new image requests were made. Pro failed HTTP500 high demand. Flash rejected background mode with HTTP400. A synchronous Flash edit of the abstract first frame returned a detailed robot but changed geometry and was rejected.

Six video generation requests were made, all requesting seed 202 with identical original abstract control bytes and the selected natural reference. Omni 1.1 attempts 01 and 03 failed HTTP500; attempt 02 returned a background operation ID, then polling failed HTTP500 and subsequent retrieval returned HTTP400; attempt 05 failed HTTP401. Preview attempt 04 completed. Preview attempt 06, using the explicit replacement prompt, failed HTTP500.

The completed Preview video is `delivery/robot-home-seed-202-preview-rejected.mp4`. It is 6 seconds, 1280×720, 24 fps, 144 frames, fully decoded and byte-identical to the API output. Manual review of 15 decoded frames found a retained yellow guide dot, an oversized and displaced robot, an extra paper, paper pushing, changed robot details, delayed motion and an incorrect final hold. It is rejected, not a replacement for the preferred earlier seed 202 result. Diagnostic frames and a timeline are in `diagnostics/`.

The local comparison page is served from this output root at http://127.0.0.1:8774/. It labels the Preview result as rejected and keeps the prior seed 202 and abstract ground truth alongside it.

The runner now has a process-level deadline wrapper and background-job polling. The wrapper terminates a stalled local process group, preserves any known interaction ID, and records an unknown provider outcome without automatic POST retries or a server-side cancellation claim. `whole_scene videos --background` exposes Omni background mode. The image endpoint does not support that flag. An accepted background job ID did not guarantee recoverability in this run. Tests: 26 natural-omni tests passed; after exposing the CLI flag, the 5 whole-scene tests passed again; Ruff passed.

Google recommends narrow semantic image edits and concise video edits. We tried a shorter prompt and then an explicit replacement instruction after inspecting the Preview result. Sources: https://ai.google.dev/gemini-api/docs/image-generation and https://ai.google.dev/gemini-api/docs/omni. Background behavior was checked against https://ai.google.dev/gemini-api/docs/background-execution and tested against the configured endpoints.

Prompt archives: `docs/natural-omni-robot-home-v3-video-prompt.txt` describes the completed Preview request; `docs/natural-omni-robot-home-v3-video-replacement-prompt.txt` is the subsequent replacement prompt used for attempts 05 and 06. Exact per-attempt settings and input hashes are in request.json. The comparison changes both reference and prompt relative to the preferred old seed 202; the completed new video also uses a different Google model. It is not a controlled same-model prompt comparison.

The next useful generation needs the reviewed frame plus the replacement prompt on Omni 1.1, then verification of constant body size, source centers, direct overlap at every paper and the final hold. The current provider errors prevent that verification. No API generation worker remains running.
