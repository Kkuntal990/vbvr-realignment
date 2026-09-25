# Explicit source geometry prompt: unsuccessful video

The prompt now follows the user’s revised size instruction: robot diameter matches the source circle (about 0.35 tile), not the previous one-tile target. It explicitly specifies the green-tile start, every horizontal/vertical route segment, turns, collection times, direct body-over-paper contact and final hold.

Four Google image edit attempts produced three geometry failures and one local timeout with provider outcome unknown. No revised natural frame was accepted. To avoid conditioning on an incorrect frame, the video used the original abstract first frame and unchanged full abstract video, with natural scene materials described in text. Google Omni 1.1 Flash seed 202 returned a 6-second 1280×720 H.264 video at 24 fps (144 frames). It decodes fully; delivery is byte-identical to API output.

Visual review rejected the output:

- Opening robot is off the green starting tile, approximately near column 2 row 3. Body is visually about 2 tile sides wide rather than the source 0.35 tile. This is a visual estimate, not a segmentation measurement.
- Opening papers are misplaced: peach near column 2 row 7, lavender near column 8 row 7, coral near column 8 row 9, rather than the source locations (2,3), (2,9), (7,10). Paper footprints are also enlarged.
- A pale diamond-like artifact appears near column 4 row 9 in the early samples.
- Peach remains visible at 1.25s and is pushed later; lavender remains in its incorrect position through 3.5s, rather than being collected at 2.375s.
- The generated rightward leg and coral pickup do not match the source center trajectory; lavender and coral disappear by 4.0625s despite the incorrect route.
- All paper is absent in the ending samples, but the robot is oversized and continues moving during the required 5–6s hold. The output does not preserve ground-truth geometry or contact events.

Review used 16 output samples, 8 source samples and the submitted first-frame reference. It is not an exhaustive per-frame measurement. The result shows that this explicit prompt did not enforce source geometry; it does not prove that all prompting options will fail.

Viewer: http://127.0.0.1:8776/

Exact submitted prompt: `docs/natural-omni-robot-home-v5-video-abstract-reference-prompt.txt`.
