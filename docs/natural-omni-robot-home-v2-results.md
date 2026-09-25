# Robot collection correction — seed 202

Status: incomplete. No corrected video was obtained.

The intended corrections are a complete robot at its fixed operating size from frame zero, and collection only after the robot physically passes over each paper center. Original ground-truth centers, turns, collection times (1.25, 2.375 and 3.5 seconds), and destination remain required.

Seven Google image requests were made. Attempts 01, 03 and 06 returned detailed vacuum images but changed robot centers, tile geometry or paper positions, and were rejected. Attempts 02 and 05 failed HTTP401; attempts 04 and 07 failed HTTP500 high demand. No revised first frame was accepted.

A prompt-only fallback used the exact previously approved natural image, original abstract video and requested seed202. Request metadata was verified equal to the prior preferred seed202 request after removing text inputs. This fallback did not implement a first-frame redesign. Video attempt01 failed HTTP401. Attempt02 was locally stopped with SIGTERM after more than39minutes without a returned operation ID or output. Its provider outcome is unknown; stopping the local process does not establish server-side cancellation. Do not automatically duplicate that unresolved request.

Prompts and attempts are saved under `outputs/natural-omni-robot-home-v2`; every previous accepted image and video remains unchanged. The original ambitious video prompt is `docs/natural-omni-robot-home-v2-video-prompt.txt`; the fallback submitted prompt is `docs/natural-omni-robot-home-v2-video-prompt-only.txt`. Image prompts document each narrower correction strategy.

No new video or image is presented as corrected. Remaining work is an accepted reference edit, a successful video response, and source-grounded visual verification. The HTTP client's timeout did not bound total request wall time in this run; future retries need an explicit process-level deadline and must preserve unknown outcomes.
