# Revised prompt, seed 505

Generated one new Google Omni 1.1 Flash video with seed 505. The approved first-frame image and original abstract source video are byte-identical to the seed 202 request. Revised prompt explicitly enumerates the fixed scene inventory, rigid one-tile robot, permanent pickups, source route and final hold. Both prompt and seed changed, so effects cannot be isolated.

The six-second 1280×720, 24 fps H.264 output passes full decoding; the delivered video is byte-identical to the API output. Visual correctness is rejected:

- The opening robot is approximately 1.8–2.0 tile sides in diameter and centered near column 2 row 3–4, rather than one tile wide on the green starting tile. It has a raised top feature absent from the approved flat-top reference. Size is visually estimated, not a segmentation measurement.
- Exactly three papers appear in the opening samples, but the peach paper is misplaced near column 2 row 6 rather than row 3.
- The peach paper is still visible at 1.25s and lavender at 2.375s, missing their source pickup times; both disappear later.
- The robot does not traverse the full rightward leg to column 7. Additional samples from 3.5–4.0s show coral sliding left across multiple tiles toward the vacuum, rather than the vacuum passing over its fixed source position.
- All papers are absent in the ending samples, with no observed reappearance or extra colored tile. This improves object count and floor stability over attempt 01 in the reviewed samples.
- The robot continues moving during 5–6s rather than holding at the exact destination from 5s. The oversized body obscures the destination tile.

Review: 16 timeline samples plus six samples around coral pickup; not exhaustive per-frame measurement. Exact prompt: `docs/natural-omni-robot-home-v4-video-prompt-seed-505.txt`. Output: `outputs/natural-omni-robot-home-v4/delivery/robot-home-seed-505-omni11-attempt-02.mp4`.
