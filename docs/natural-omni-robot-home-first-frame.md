# Robot cleaning a home: first-frame preview

The G-12 abstract opening was edited through the configured Google API into a
photographic tiled home with one robot vacuum, three crumpled paper balls and a
cropped linen sofa. Work is limited to the first frame for this step.

The selected preview is
`outputs/natural-omni-robot-home/delivery/robot-home-first-frame.png` (2048 × 2048).
The sibling JPEG preserves Google's output bytes. No local scene compositing
was used.

The final generation chain uses `gemini-3.1-flash-image` for both calls:

1. Abstract frame → complete home photograph, using the
   [revised scene prompt](natural-omni-robot-home-first-frame-prompt-v2.txt).
2. Complete photograph → smaller robot, using the
   [size correction prompt](natural-omni-robot-home-first-frame-size-correction.txt).

Visual review confirms one robot and three papers in the source's occupied cells,
with single green and terracotta insets in their original cells. The sofa remains
clear of the collection route. Exact size fidelity is unresolved: the final robot
is about 0.55 of a tile in diameter versus about 0.35 in the abstract frame, and
the paper balls remain about 0.4 of a tile across rather than the requested
0.15–0.20. These are visual estimates, not segmentation measurements. The preview
is not automatically accepted as the motion-transfer reference.

Four requests were submitted: the initial Flash result was rejected for moving
objects and expanding colored tiles; Pro returned HTTP 500 due to high demand;
the revised Flash edit restored the occupied cells; the final Flash edit partially
reduced the robot. All requests, raw outputs, input hashes and review notes are
saved under `outputs/natural-omni-robot-home/`. The initial prompt is also retained
in [the first prompt archive](natural-omni-robot-home-first-frame-prompt.txt).
