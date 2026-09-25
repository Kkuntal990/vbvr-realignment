# Revised natural settings: generation and review log

This revision responds to the user's continuous-sheet, domino-count, colorful-LEGO,
and furnished-background corrections. It retains the starting method: a Google-edited
natural opening plus the complete unchanged abstract video, submitted to Google Omni
in edit mode. All 25 revised settings now have full videos, richer real surroundings,
and recorded reviews. Appearance improved, but the requested motion/count corrections
remain unresolved. The v1 outputs remain available for comparison.

- [Live revised gallery](http://127.0.0.1:8781/outputs/natural-omni-new-families-v2/)
- [Download all 25 natural videos, sources, references and prompts](../outputs/natural-omni-new-families-v2/delivery/natural-25-variants.zip)
- [Colorful LEGO video](../outputs/natural-omni-new-families-v2/delivery/O-55/colorful_lego-attempt-01.mp4)
- [Run manifest and steps](../outputs/natural-omni-new-families-v2/manifest.json)
- [Exact prompts](../outputs/natural-omni-new-families-v2/prompts/)
- [Family histories](natural-omni-history/README.md)
- [Previous results](natural-omni-new-families-v1-results.md)

## Changes tested

| Family | Revision | Required behavior |
| --- | --- | --- |
| G-21 occlusion | All five settings use a continuous opaque sheet in a plane in front of the table. | The whole finite sheet moves down, hides and reveals the three objects, then exits below the frame without entering the table. |
| O-24 domino interruption | Furnished backgrounds and permanent numbered blue bodies. Abstract red is interpreted as a fallen-state highlight, rather than a physical material change. | Exactly eight bodies: pieces 1 and 2 fall, six remain upright, and no third fallen piece appears. |
| O-45 sequence completion | Add recognizable furniture and props around each existing puzzle arrangement. | Keep the first five tokens fixed; reveal orange in the sixth position with the source timing. |
| O-55 camera orbit | Replace the ceramic variant with colorful LEGO; add real gallery/workshop/playroom/office details. Additional geometry evidence is supplied to the image editor. | Preserve the connected eight-cube sculpture while the camera orbits; the support and sculpture remain stationary. |
| O-62 gravity | Generate fresh detailed environments around the abstract trajectory and measurement lane. | One red body rises briefly, falls and exits by the source ending; no landing or rebound. |

Image generation uses `gemini-3.1-flash-image`. Video generation uses
`gemini-omni-1.1-flash`, seed 202, one `VIDEO_0` source and one `IMAGE_REF_0`
natural reference. Requests are saved with input hashes, complete prompts and
provider status. Additional sculpture stills are geometry evidence for the image
edit; the video still receives the complete abstract motion source.

## Review results

The gallery and bundle select the latest decoded completion for each setting, not
a correctness pass. Earlier completed attempts remain linked. All 25 selected
outputs were inspected at event times and at their actual last decoded frame.

| Family | Appearance result | Remaining task errors |
| --- | --- | --- |
| G-21, five sheets | All five selected references and videos use continuous material instead of slats, in furnished study/theatre/shop/lab/warehouse settings. | Sheet depth, folding and timing remain wrong. The theatre sheet passes behind objects; other sheets buckle or fold near the table. Selected clips still show sheet material at the final bottom edge. |
| O-24, five domino settings | Real dining room, kitchen, patio, workshop and classroom backgrounds. Each selected natural reference has eight numbered pieces. | All five videos add, remove, merge or duplicate bodies. Three prompt formulations failed to preserve the two-fallen/six-standing sequence. A plausible final count in the metal variant conceals earlier extra bodies. |
| O-45, five sequence settings | Real desk, classroom, craft table, museum and pottery bench details persist. | All five sampled clips give the gradual orange reveal and correct final color order. Camera/framing drift, token size and green shades remain imperfect. |
| O-55, five sculptures | Furnished gallery/workshops/office plus a colorful LEGO build in a playroom; corrected references reduce loose foreground blocks. | Sculpture/support rotation replaces the required camera orbit in four variants. Concrete barely changes viewpoint. Metal also changes the opening geometry. LEGO appearance is achieved, but camera motion is incorrect. |
| O-62, five gravity settings | Detailed lab, gym, weather station, construction shaft and museum; task bodies are absent at the actual endings. | Labels duplicate or move, framing drifts, and trajectories vary. Construction's red body remains flat-looking. Lab/construction/museum fall late; weather follows the measured center more closely. |

The first LEGO edit introduced an extra purple foreground cube. A localized Google correction
request rearranged the sculpture and retained a foreground cube. Both references
were rejected for video. The third request used the closest prior opaque sculpture
rendering as geometry evidence and explicitly kept occluded cubes hidden. Its
connected colorful build was selected. The other four sculpture corrections use
the same geometry-evidence approach; the initial opposite-view attempts are retained.

All selected videos passed full FFmpeg and OpenCV decoding. Delivery and ZIP bytes
match the raw provider output hashes. Every video request was checked for one full
abstract source and the selected natural image, with matching checksums. No output
trimming, stitching, retiming or local model inference was used.

The outputs are 1280×720 at 24fps. G-21 is 4s, O-45 is 2.5s, O-55 is 3.5s and
O-62 is 3s, matching their sources. Domino outputs are 6.666667s versus 6.6s source
clips and are delivered uncut. [Selected outputs and verification](../outputs/natural-omni-new-families-v2/delivery/selection.json).

Every-frame red-component tracking supplements gravity review. It detects the
weather body's last pixels at 2.583s versus source 2.533s; the lab, construction
and museum candidates persist to 2.833s. Gym rack balls confuse late candidate
identity, so that tracker does not establish the task ball's final presence.
[Measurements and limitations](../outputs/natural-omni-new-families-v2/diagnostics/gravity-output-summary.json).

The run contains 35 completed image attempts and 31 video attempts: 30 completed,
one Google HTTP 503 failed/unknown response. The failed puzzle-card request succeeded
in a fresh attempt. The bundle selects 25 videos and includes five original abstract
sources, natural references, exact prompts, reviews and all request/response records.
The internal request reservation is $79.50 against a $125 allowance; it is not
measured provider billing. Client, bounded-worker and source-geometry checks passed
20 tests; Ruff passed for the changed generation/reporting scripts.

## Prompt follow-up

The September 8 Google documentation recommends simple editing instructions and
explicitly preserving the rest of the scene; it cautions that elaborate edit prompts
can introduce unintended changes. The documented roles distinguish a reference
image from a literal starting frame. This run uses the natural still as an appearance
reference alongside the primary abstract edit source; that is not a hard first-frame
or motion lock. [Google Omni prompting guide](https://ai.google.dev/gemini-api/docs/omni#prompts-for-editing).

The first pilots with long identity constraints and measured coordinates still
duplicated dominoes or the overhead sheet. Shorter replacement prompts were then
tested using the same inputs and seed. No source timestamps or output frames were
altered to disguise these failures. Attempt-specific prompts and reviews preserve
the differences.
