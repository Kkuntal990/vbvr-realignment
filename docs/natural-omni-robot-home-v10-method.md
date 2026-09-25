# G-12: restore the original home-video edit method

The user rejected the endpoint-only v9 video and requested a return to the starting approach. This run reproduces the original home seed-202 request, which the user previously preferred. An optional choice between that version and the later one-tile reference was offered; no different selection was received before submission.

1. Recover the original approved home reference. Google image attempt03 created the scene and attempt04 repaired its scale. Reuse the exact selected image; archive both image prompts. No new image generation in this run.
2. Reuse the full abstract six-second video, including all three pickups, destination arrival and final hold. Reuse the padded reference image from the successful original seed-202 request. Verify both hashes. No source trimming, retiming or changed framing.
3. Send the abstract video as `VIDEO_0` and the natural image as `IMAGE_REF_0`, with `video_config.task=edit`, model `gemini-omni-1.1-flash`, seed 202 and the exact original prompt. This is the original appearance-reference video edit, not the later first/last-frame generation.
4. Verify the reconstructed sanitized request equals original `natural-omni-robot-home/videos/G-12/natural_reference/attempt-10/request.json` in every field. Request fingerprint: `f8a0e8255cba372056adf2c412ee8ffb9fa91f0dc341a0e8baa9756e32cd609e`. Model, prompt, input order, input bytes, task, seed, output settings, storage and synchronous mode are unchanged.
5. Submit fresh attempts under `outputs/natural-omni-robot-home-v10/`. Preserve responses and failures. Deliver only a completed output, byte-identical to the raw Google MP4, after decoding and visual review.
6. Rebuild the [family history](natural-omni-history/README.md), including exact prompts, steps, input roles and hashes, settings, outputs and linked reviews. All five smoke families are included; only G-12 receives new video calls in this run.

This recovers a historical baseline, not a proven solution. The reused natural robot was about 0.55 tile wide versus about 0.35 in the abstract source, and the earlier preferred video had robot growth, paper pushing and pickup-timing errors. The replay does not implement the later exact-dimension requirement. Same-seed output repeatability is evaluated by comparing the returned artifact; it is not assumed.

Artifacts and reproduction:

```bash
python -m scripts.natural_omni.bounded --timeout 420 \
  --response outputs/natural-omni-robot-home-v10/videos/G-12/natural_reference/attempt-02/response.json \
  -- python -m outputs.natural-omni-robot-home-v10.video_worker 2
python -m scripts.natural_omni.history
```

Completed matching requests resume from saved output. A failed or unresolved attempt must not be reused for a new POST; choose a new attempt after inspecting its outcome. Attempts 01 and 02 exactly reproduce the historical request, returning HTTP 500 high-demand and HTTP 401 authentication errors respectively. Read-only model lookup and listing then both succeeded using the configured key. Attempt 03 preserves every media, prompt and generation field but sets `store:false`, as in later successful edits. This does not prove the cause of the earlier errors. The internal reservation allowance was extended from $4 to $8 for up to two further calls; it is not measured billing.

Attempt 03 reached its 420-second local deadline without an interaction ID; the server outcome is unknown and no cancellation is claimed. Attempt 04 is a separately reviewed compatibility request within the four-call allowance: same content and generation controls, `store:false`, with the input wrapped exactly as the installed Google SDK normalizes it (`user_input.content`). No model, prompt, input media, seed or editing-task change.
