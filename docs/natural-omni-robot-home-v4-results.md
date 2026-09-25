# One-tile cleaner: first frame approved, video rejected

The user approved the edited first frame with “okay this is much better” before seeing the video. Preserve that exact image for subsequent video work. The robot body including bumper targets one tile side; the reference visually measures approximately 0.98–1.00 tile.

Reference SHA-256: `d4caadde5c60a0870908be1688dd59a1430f6e87e588b373b391a3a16b29523c`.

Google `gemini-omni-1.1-flash`, seed 202, completed a 6-second 1280×720 H.264 video at 24 fps (144 frames), using the approved edited image and original abstract video. The delivery is byte-identical to the raw API output and passes full decoding. Its visual correctness is rejected:

- At 0–0.5s the robot is approximately one tile wide; by 0.875s it grows to approximately 1.5 tile sides and acquires a raised top feature. These are visual estimates, not segmentation measurements.
- An extra lavender paper ball near column 2, row 6 is visible from the opening, in addition to the three required papers.
- The robot pushes the peach paper ahead of its bumper; the paper remains visible at 1.75s, after the source pickup at 1.25s.
- Peach paper reappears near its original position by 3.3125s and remains visible at the end.
- Additional terracotta floor tiles appear along the bottom route from approximately 3.3125s; a second tile persists through the ending.
- The coral paper is still visible at 3.5s and is displaced before disappearing.
- The robot approaches the destination but continues moving during the required 5–6s stationary hold. The ending retains a paper ball and an extra terracotta tile.

Review uses 16 timestamped samples; no claim of exhaustive per-frame measurement. Outputs, exact prompts, request metadata, and visual review are under `outputs/natural-omni-robot-home-v4/`.
