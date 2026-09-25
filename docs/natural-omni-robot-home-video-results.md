# Robot home video: completed retry with fidelity errors

The user approved the selected first frame and requested a video guided by the
full abstract ground truth. The first three Google Omni requests failed. After
the user requested another retry, attempt 04 returned a six-second video using
the same inputs and instructions.

| Attempt | Result |
| --- | --- |
| 01 | HTTP 401: missing required authentication credential, after a prolonged wait |
| 02 | HTTP 500: `gemini-omni-1.1-flash` experiencing high demand |
| 03 | HTTP 500: `gemini-omni-1.1-flash` experiencing high demand |
| 04 | Completed: 1280 × 720, 24 fps, 144 frames, six seconds |

Watch the [raw generated video](http://127.0.0.1:8772/delivery/robot-home-video.mp4)
or use the [source comparison player](http://127.0.0.1:8772/). The delivery file
is byte-identical to Google's raw MP4. Its full stream decodes successfully.

Manual comparison at 15 common timestamps, with additional full-frame inspection,
found these errors:

- The robot is enlarged and redesigned relative to the approved opening image.
- At 1.5 seconds, peach paper is still visible and has been pushed ahead of the
  robot. The source collected it at 1.25 seconds.
- Coral paper remains visible at 3.5 seconds. The robot's position during the
  rightward leg and coral approach differs from the source.
- The final robot center is below the terracotta tile's center.
- The sofa extends into the right black side bar, changing the approved framing.

All paper is absent at the end, and the home remains photographic. This video
is a diagnostic result with known fidelity errors, not a successful reproduction
of the ground truth. Sampled visual review does not certify every frame.

Read-only checks using the configured key succeeded for both model lookup and
retrieving the completed image interaction. These checks establish access to
those operations. Video generation subsequently succeeded on attempt 04.

Each request used the same approved home frame, full six-second abstract video,
and [explicit video instructions](natural-omni-robot-home-video-prompt.txt). The
source retains its complete 96-frame, 16-fps clock. Its central square is fitted
inside 1280 × 720 with black side bars, without cropping or retiming. The approved
image receives the same spatial transform. The user-approved image controls
appearance and object size; the abstract circle controls the robot center path.

Source inspection pinned the peach, lavender and coral pickups to 1.25, 2.375
and 3.5 seconds, and arrival at the terracotta destination to 5.0 seconds. The
prompt describes every turn, stationary paper until pickup, permanent removal
after pickup, and a final one-second hold with one robot and no remaining paper.

All source hashes, request fingerprints, error responses, approval and credential
diagnostic outcomes are retained in `outputs/natural-omni-robot-home/`. The
[result record](natural-omni-robot-home-video-results.json) archives all four
attempts, the selected output checksum and the review findings.

To resume the completed request without another generation, use attempt 04.
The runner verifies its saved request and output checksums before reusing it:

```bash
python -m scripts.natural_omni.whole_scene videos \
  --root outputs/natural-omni-robot-home --families G-12 \
  --arms natural_reference --attempt 4 --workers 1 --budget 10
```

The budget is the runner's conservative reservation ceiling across this image
and video experiment, not an invoice or provider billing limit. The four image
requests reserved $2 and the four video requests reserved $8 in total.
