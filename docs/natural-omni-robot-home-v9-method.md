# Complete six-second first/last-frame generation

User requested the full video after the one-leg diagnostic. This experiment covers the original six-second G-12 source at its original speed, all three pickup events, final arrival at five seconds and the one-second final hold. No source trimming, task truncation, extra diagnostic hold, or retiming is applied.

Use the pinned natural starting image from v7. Google gemini-3-pro-image edits a copy to the final state: the same source-sized robot on the terracotta destination tile, green tile empty, and all three papers removed. The abstract source final frame provides geometry to the image editor. Check the complete ending image before accepting it as a generation input.

Google gemini-omni-1.1-flash receives two natural images assigned FIRST_FRAME and LAST_FRAME, the complete source-derived route and clock, seed 202, automatic task selection, and 720p inline output through the SDK-compatible user_input envelope. This continues the two-natural-frame generation approach. The abstract video is not separately submitted to the video model; its full frame-state record determines the geometry, route and event instructions. This distinction is archived in manifest.json and shown in the viewer.

Route: wait through 0.875s, right one tile by 1.0625s, down seven tiles by 2.375s (peach pickup at 1.25s; lavender at 2.375s), right five tiles by 3.3125s, down one tile to coral by 3.5s, left three tiles by 4.0625s, up five tiles to the terracotta destination by 5s, hold through 6s. Paper must remain stationary until direct overlap and never reappear after pickup. These are requested behaviors, not claims that the API enforces the trajectory.

Declare approximate geometry and event gates before generation. Decode the whole returned video, preserve raw output bytes in delivery, compare timestamps with the full source, and report duration, starting/ending states, intermediate errors and limitations candidly. First/last-frame successes or failures from previous three-second diagnostics do not establish the outcome here.
