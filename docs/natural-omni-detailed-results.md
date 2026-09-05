# Two first-frame references with explicit event and ending prompts

Executed 2026-09-04, following the [initial smoke](natural-omni-smoke-results.md).
Ten selected videos cover the same five fixtures, with two separate outputs per
fixture. Every pair receives byte-identical abstract-video input and exactly one
reference image: either the abstract first frame or its naturalized image edit.
The final abstract frame informed the written prompt but was not uploaded.

Open the gallery at <http://127.0.0.1:8768/> while its local server is running, or
open `outputs/natural-omni-detailed/index.html`. Separate raw-video copies are in
`outputs/natural-omni-detailed/delivery/`. Each player includes the exact prompt,
reference image and review note. [Research and prompt construction](natural-omni-detailed-prompting.md)
describe the Google guidance, source inspection and explicit ending requirements.

## Observed results

| Family | Abstract first-frame reference | Naturalized first-frame reference |
|---|---|---|
| G-12 robot collection | Parts change position/color and an extra target tile appears. Robot broadly follows the route, but collection states are wrong. | Grid framing and destination change; markers duplicate; collection and final docking are wrong. |
| O-15 billiards | Multiple balls and added pockets; wrong final configuration. | One ball at inspected timestamps and a plausible final upper-cushion position. Cushion geometry changes; all six contacts and the full trajectory need verification. |
| O-17 stage lights | Teal partial overlap works, but final segmented disk area is 36.1% too large. | Teal partial overlap and same-size final disk are promising. Segmented final area is within 0.3% of source; transition timing is about 62.5 ms early. |
| O-18 refraction | Extra incident ray and graph axes violate the requested geometry. | Transmitted segment grows, but new numerical annotations appear and change. Exact optical geometry remains unmeasured. |
| O-39 maze | Changed walls, multiple quads and altered goal flags; wrong solution. | Extra quads, missing cumulative trail and incorrect final vehicle placement. |

The review records **eight observed rejections and two requiring further semantic
review**, with zero certified benchmark replacements. Visual inspection compared
four common timestamps per selected video. It can establish visible failures,
but cannot verify every intermediate state. One selected sample per condition,
with explicitly recorded retries, does not establish a general winning approach
or isolate the effect of prompt wording.

The naturalized reference helped the spotlight output retain its final footprint
in this pair. It did not reliably preserve object counts, routes or geometry in
the other families. Detailed coordinates sometimes appeared as visible text;
the revised spotlight prompt therefore used visual placement descriptions and
explicitly designated all instructions as off-screen directions. Both spotlight
conditions were regenerated with the same revised action and ending text.

## Spotlight check and interpretation

The source's red/coral circles produce teal under its `color_subtraction` rule.
To retain those exact task colors, the natural scene uses programmable stage
projection mapping. It should not be interpreted as ordinary additive mixing
of red spotlights. The prompt requires the *first partial intersection* to be
teal; only its area grows gradually. Full overlap must leave one stationary disk
of the original radius, with no remaining warm crescents.

An exploratory RGB-mask check over every decoded frame found:

| Measurement | Abstract source | Abstract reference | Naturalized reference |
|---|---:|---:|---:|
| First detected teal region | 2.8125 s | 2.7500 s | 2.7500 s |
| First teal-only state | 4.4375 s | 4.3750 s | 4.3750 s |
| Final teal area / source area | 1.0000 | 1.3606 | 1.0031 |
| Final center error on padded canvas | — | 0.77 px | 0.27 px |

All measurements use the same 1280×720 canvas. Thresholds, per-frame values and
limitations are recorded in `spotlight-color-audit.json`. This simple color
segmentation is not a calibrated semantic validator; edge glow, compression and
the 16-fps source versus 24-fps output frame grids affect measurements.

## Execution and validation

- Models: `gemini-3-pro-image` for still edits, `gemini-omni-1.1-flash` for video
  edits, using the configured Google API. No other inference service was used.
- Eleven successful still requests, including repairs; twelve successful video
  requests. The ten selected videos use attempt 01 except both spotlight videos,
  which use attempt 02. Earlier attempts remain archived with their exact requests.
- Reservations: **$29.50 of the separate $30 ceiling**. This is the local request
  reservation total, not measured Google billing. Returned usage is preserved.
- Ten selected videos fully decode at 1280×720 and 24 fps. O-18 videos are
  approximately 41.667 ms shorter than their 4.375-second source; other durations
  match. No generated video was cropped, retimed or repaired after generation.
- Source and reference hashes are checked against the recorded requests. The ten
  delivery files are byte-identical to their raw API outputs. All 48 local gallery
  links return HTTP 200; the page contains ten output and five source players.
  Browser automation was unavailable, so browser playback was not automated.
- Ten offline tests and Ruff pass. The new comparison test verifies that both
  requests retain the abstract source while changing their reference image.

Worktree: `vbvr-natural-omni-v2v-codex`; branch: `natural-omni-v2v-codex`;
parent implementation commit: `d0ab715`. Reproduction code is in
`scripts/natural_omni/detailed.py` and `detailed_report.py`.
[Machine-readable provenance](natural-omni-detailed-results.json) contains source
identities, exact selected requests, generation records, usage, hashes and reviews.
