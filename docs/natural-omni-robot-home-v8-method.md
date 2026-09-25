# First/last-frame diagnostic: one straight robot movement

Google API only. Reuse the pinned v7 natural starting image and obtain an ending image through a targeted Google image edit. The ending state comes from VBVR frame 17: robot at column 2,row 2; all three papers remain present. The image edit receives the natural opening and the abstract ending geometry. No local photographic compositing is used.

After the ending image passes the declared approximate geometry and scene checks, submit two natural images as FIRST_FRAME and LAST_FRAME, explicit image_to_video mode, SDK-compatible user_input envelope, seed 202, 720p inline output. The abstract MP4 is not a model input in this experiment. Its states supply both endpoints and the requested motion timing.

Timing: retain the source hold through 0.875 seconds and one-tile rightward move reaching the adjacent tile at 1.0625 seconds. Hold that endpoint through three seconds. The comparison fixture repeats source frame 17 after the first 18 frames. This is an isolated first-leg diagnostic, not the six-second task and not a test of collection. Raw output duration/timing will be reported without trimming or respeeding.

Endpoint and output gates were declared in manifest.json before generating the ending image. Approximate robot diameter tolerance is 10%, center tolerance 5 pixels at the 720-square scene scale, with one robot, three fixed papers, unchanged layout, and no residual robot at the old position. For a successful output, compare all frames against the diagnostic clock and inspect object identity/count independently of any tracking metric.
