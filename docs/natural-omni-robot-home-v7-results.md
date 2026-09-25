# Generation conditioning results

Both output videos are now available. Both are rejected for geometry and motion errors. Google gemini-omni-1.1-flash used seed 202, the same corrected natural frame and the same three-second action description. G1 also received the first three seconds of the abstract video as VIDEO_REF_0, but successful generation required an additional request variant.

| Variant | Result |
| --- | --- |
| G0: FIRST_FRAME + prompt, automatic task | Completed, but enlarged/shifted robot, extra paper and incorrect motion. |
| G1 attempt 09: FIRST_FRAME + abstract VIDEO_REF_0 + prompt, explicit reference_to_video | Completed, but duplicates/enlarges robot, changes layout, pushes paper and fails the intended pickups. |

Both files last exactly three seconds at 1280 x 720, 24 fps. All 72 frames in each decode; delivered files are identical to their raw outputs. Thirteen timestamped frames of each were visually reviewed. This is not exhaustive semantic certification.

In G1 the small robot stays on the starting area while an added much larger cleaner moves from near the left edge around row 5. Four paper balls appear instead of three. The moving cleaner pushes an extra peach ball toward the bottom; the intended upper peach and lavender remain uncollected. Column numbers, a two-tile green area, and displaced scene elements appear. The supplied image therefore was not preserved as the required opening state.

G1 attempts 01–08 returned seven HTTP 404 responses and one HTTP 500 high-demand response. Preflight verified model visibility, accepted credentials, intact media, a three-second reference, and an ACTIVE uploaded clip. An offline capture showed that the current Google SDK groups media/text in a user_input block; the custom REST client had used a flat content list. Attempt 08 matched the SDK JSON body but still returned 404. Attempt 09 added only explicit reference_to_video mode and completed. This single success does not establish the root cause of the earlier failures. G0 uses a different envelope and automatic task selection, so this is not a controlled motion-reference-only comparison.

[Watch new G1 video](http://127.0.0.1:8778/delivery/robot-first_frame_motion_reference-seed-202-attempt-09.mp4) · [Compare videos and ground truth](http://127.0.0.1:8778/)

Exact prompts, per-attempt request/response records, media, reviews, preflight evidence and output diagnostics are archived under outputs/natural-omni-robot-home-v7. See review.json for complete outcomes and natural-omni-robot-home-v7-retry-checks.md for checks. The nested-media metadata fix passed all 27 natural-omni tests and Ruff checks. Conservative request reservations include failed requests and are not actual Google billing amounts.
