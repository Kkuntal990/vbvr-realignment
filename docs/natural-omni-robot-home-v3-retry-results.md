# Omni 1.1 retry — September 8

Attempt 07 completed using the exact request from failed attempt 05: seed 202, reviewed larger-robot natural frame, original full abstract video, explicit replacement-and-pickup prompt, synchronous generation and store=false. Request metadata equality was checked before completion.

The raw six-second video is delivered unchanged at `outputs/natural-omni-robot-home-v3/delivery/robot-home-seed-202-omni11-attempt-07.mp4`. Full decoding passed: 1280×720, 24 fps, 144 frames. The local comparison is at http://127.0.0.1:8774/.

The robot is fully formed from frame zero and no yellow guide dot is visible in the reviewed samples. However, the body is about 1.9 tiles wide versus reference about 0.75 tile; its opening center shifts right/up, and it has an added turret. Four papers appear, including an extra peach paper around column 2 row 6. Peach is pushed ahead and remains visible at 1.25s. The initial hold, route timing, coral collection and final destination hold do not match the source. It is rejected as a corrected video.

Review used 16 decoded time samples plus full-resolution opening and first-pickup frames. Diagnostics and verification are saved under `diagnostics/attempt-07`; the raw attempt includes its request, response, stream metadata and manual review. No code changed and no further generation was submitted for this retry.
