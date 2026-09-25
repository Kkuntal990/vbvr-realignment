# Complete six-second robot collection result

[Watch the full video](http://127.0.0.1:8780/delivery/robot-full-six-seconds-seed-202-attempt-01.mp4) · [Compare with full VBVR source](http://127.0.0.1:8780/)

Google gemini-omni-1.1-flash returned a six-second video at 1280 x 720, 24 fps, 144 frames, using seed 202 and automatic task selection. The delivered file is identical to the raw output. Both output and original six-second source fully decode. No generated frames were trimmed, retimed, stitched or locally corrected.

Inputs were the pinned natural starting image and a new Google-generated natural final image, declared FIRST_FRAME and LAST_FRAME. The final image puts the same small robot on the terracotta tile and removes all papers; it passed approximate endpoint review. The full source state record supplied six straight route segments, pickup times 1.25/2.375/3.5 seconds, arrival at five seconds, and final hold through six seconds. The abstract MP4 itself was not submitted to the video model in this first/last-frame method. All six prompted displacements were checked against source coordinates.

The generated task is rejected. It adds a large cleaner near row 5 while the original small robot travels across the top row. The large cleaner follows the wrong path and pushes added/duplicated paper. Original paper remains visible beyond required pickup times and later disappears without the prescribed contacts. At the end the oversized cleaner is above the intended center of the terracotta tile. Eighteen timestamped samples were reviewed across the complete output; these are sufficient to identify the failures, not exhaustive semantic certification.

One image edit and one video generation were used. Exact prompts, requests, endpoint images, source route checks, response records and review are under outputs/natural-omni-robot-home-v9. See review.json and manifest.json. Conservative reservations are planning amounts, not measured billing.
