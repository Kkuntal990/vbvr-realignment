# Natural Omni: 100-family generation results

Completed 2026-09-13 in branch `natural-omni-v2v-codex`.

**200 selected natural videos are complete: two distinct source examples in each
of all 100 VBVR benchmark families.** Every selected video has a complete decode,
verified output hash and matching advisory video review. The output set is a
first-pass collection of generated candidates; it is not a validated natural
benchmark.

[Browse the gallery](../outputs/natural-omni-100-families-v1/index.html), [download all 200 videos and logs](../outputs/natural-omni-100-families-v1/delivery/natural-200-samples.zip),
[read the family plans and prompt history](../outputs/natural-omni-100-families-v1/family-plan-and-log.md), or
[inspect the CSV](../outputs/natural-omni-100-families-v1/results.csv).

## Selection and method

The source is `Video-Reason/VBVR-Bench-Data`, pinned to revision
`006728f928df27191e98c285d3e825298fb1d7cf`: 50 in-domain and 50 out-of-domain families.
Select two different ground-truth video hashes per family before inspecting output
quality. Sample IDs are `00000` and `00001`, except O-52 uses `00000` and `00002`
because its first two benchmark videos are byte-identical. The excluded duplicate
and its earlier analysis remain documented in the selection-adjustment record.

Each example was analyzed from its full abstract video, opening, actual ending,
source prompt and timestamped frames using `gemini-3.1-pro-preview`. Its plan
specifies a natural setting, object correspondence, opening geometry, events and
required final state. Measured source corrections were recorded for selected
families; the remaining model-written analyses can themselves contain errors.

`gemini-3.1-flash-image` edited that example's abstract first frame. The reviewed
natural image and complete spatially padded abstract video were then submitted to
`gemini-omni-1.1-flash`, edit task, seed 202, 720p. This uses the natural image as
an appearance reference, not a guaranteed literal first-frame lock. The source
video requests motion guidance; it does not enforce pixel-exact motion.

Five sources exceed the API's 10-second edit-input limit: G-158/00001,
O-52/00000, O-52/00002 and O-22/00000–00001. Each was split into consecutive
native-frame segments covering the full source once. Later segments used the
preceding generated segment's actual last frame as their appearance reference.
All returned video frames were joined without output speed changes; continuity
and task correctness are not guaranteed. Segment inputs, prompts, outputs and
assembly records are retained.

## Results and limits

Advisory reviews marked **56/200 usable and 144/200 not usable**. Their mean
realism score was **3.29/5** and mean fidelity score
was **2.69/5**. These are model judgments, not measured
accuracy or independent correctness certificates.

There are **25 additional manual comparison records**: opening/ending comparisons
and three timestamped timeline comparisons. They do not constitute a full-frame
human audit. They found false positives among advisory acceptances, including an
extra ending object in G-158/00000 and delayed early motion in G-18/00000.
Other concrete failures include extra dominoes in O-24, altered sculpture geometry
and incomplete camera orbits in O-55, incorrect countdowns in O-52, and mutated
stationary target blocks in O-22. O-27/00000 preserves the broad two-ball movement
in its sampled timeline and is a promising candidate for stricter review.

All 200 selected videos are 1280×720 H.264. Their combined size is
**104,735,853 bytes**, excluding source media and logs.
The abstract sources total **882.333 seconds**;
selected outputs total **885.723 seconds**.
Output-minus-source duration differences range from
**-0.041667 to +0.146680 seconds**.
The original inputs retain their full frame clocks; returned timing differences
are reported without trimming, padding holds or retiming to conceal them.

Failed requests, the timed-out final advisory review and explicit retries remain
in their original attempt directories. A local timeout with no returned interaction
ID was recorded as an unknown provider outcome, not a confirmed cancellation.
Two G-13 videos were regenerated after correcting their source route prompts;
the selected outputs and prior attempts are distinguishable in the logs.

## Delivery and checks

The archive contains the 200 selected videos, source examples, selected natural
references, full-source controls, segment evidence, plans, exact submitted prompts,
request/response records, advisory and manual findings, and implementation code.
The gallery compares each source, natural reference and selected video. Per-family
history retains all attempts rather than presenting only successes.

Packaging verifies current input/output hashes, complete source coverage,
VIDEO_0/IMAGE_REF_0 pairing, model and seed, reference continuity between segments,
returned frame conservation and ZIP CRC integrity. Tests: **29 passed** across the
benchmark, client and bounded-worker suites; Ruff passed for the benchmark modules
and tests. See [archive verification](../outputs/natural-omni-100-families-v1/delivery/verification.json) and
[complete provenance](../outputs/natural-omni-100-families-v1/results.json) for the final records.

Archive size: 562,452,240 bytes. SHA-256: `8384a789f38fa9e7ab8f145e8c9039aa8136846cdeff8e25251b02ebbc6635fa`.

Final link audit passed: all 2,012 gallery links resolve locally; all media and
prompt links are included in the archive. The archive has exactly 200 selected
video paths across 100 family directories. Gallery and download returned HTTP 200.

## Gallery visibility update

The first family now opens automatically, video players show preview frames, and
Show all families / Collapse families controls are available. Search opens matches.
The local server uses HTTP byte ranges for media playback. Selected videos were
not regenerated or modified. Two server integration tests passed, and the
updated gallery rendered with visible previews in headless Chrome.

Updated archive: 562,458,870 bytes; SHA-256 `f0b8957028d5f18826be45566817463e6ae39db192745ce5b85831e3de503e84`.
The previous archive is preserved as `natural-200-samples-before-gallery-fix.zip`.
