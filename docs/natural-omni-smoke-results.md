# Five-family Google Omni smoke — 2026-09-04

Implemented and executed on `natural-omni-v2v-codex` in the separate worktree
`/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex`.

**15 videos completed: three approaches for each of five families.** The
combination of uploaded source video and edited first-frame image works through
the configured Google API. Fidelity remains the limiting factor: initial visual
review found concrete errors in 13 videos, and two require further semantic
review. **None is certified as a valid benchmark replacement.** This is an
item-level diagnostic, not a benchmark yield estimate or a statistically reliable
ranking of approaches.

The gallery is [outputs/natural-omni-smoke/index.html](../outputs/natural-omni-smoke/index.html).
It contains every successful video, source comparisons, edited references, exact
video prompts, checks and review notes. Five labeled three-way MP4s are under
`outputs/natural-omni-smoke/comparisons/`. All raw outputs and rejected still
attempts are preserved under the same run directory, which is gitignored.

## Experiment

| Family | Existing natural variant | Source duration | Matching parameter hash |
|---|---|---:|---|
| G-12 | solar_farm | 6 s | fb5fdacefedcf6f9 |
| O-15 | billiards_table | 5 s | 0d87a5a9b47ec6c1 |
| O-17 | watercolour_paper | 5 s | dd705346cda5c34c |
| O-18 | aquarium_tank | 4.375 s | d08d83e5cb168638 |
| O-39 | corn_maze | 6 s | 259d59cc7c1f71fb |

Preparation checks the complete parameter dictionaries as well as their hashes.
These are the established smoke fixtures, not a new draw from the 500-item bench.
O-39's historical paired Arm C reference was copied from the cluster; all other
media were reused from existing local outputs. No fresh non-Google inference ran.

- **A:** abstract video plus an edited abstract first frame. The natural variant
  also supplies the still editor with material/style context.
- **C:** existing Arm C video plus an edited Arm C first frame.
- **C0:** the identical Arm C video without an image reference.

The two source domains have different projected framing. A and C therefore use
separate source-aligned reference edits; their comparison covers two complete
workflows. C versus C0 isolates adding the C reference. One stochastic video was
generated per family/arm after validating the API request shape.

Stills used `gemini-3-pro-image`, requesting square 2K JPEG output. Videos used
`gemini-omni-1.1-flash`, with explicit source/reference role declarations and
`video_config.task=edit`, requesting 720p inline output. Full square input clips
were padded to 1280×720 without cropping or retiming; references use the same
content rectangle. There is no pixel-exact anchor or motion lock.

## Observations

| Family | A: abstract + reference | C: Arm C + reference | C0: Arm C only |
|---|---|---|---|
| G-12 | Start robot persists while a separate marker moves; collection sequence changes. | Start object and collected markers persist incorrectly. | Collection-state changes and marker identity are not preserved. |
| O-15 | Extra ball near the endpoint. | Closest of these three at inspected times; cue persists and all six bounces still need verification. | Extra balls appear. |
| O-17 | Final pool has red/gray and a teal patch. | Final pool stays pink. | Final teal region retains pink rings and an incorrect footprint. |
| O-18 | Refracted-ray angle changes. | Ray bends diagonally instead of staying nearly vertical. | Interface, initial ray extent and annotation change. |
| O-39 | Quad does not reach the goal on time; source trace is absent. | Two quads appear around 4 seconds. | Broad route, trace and endpoint resemble Arm C; full route/topology audit remains necessary. |

Review compared the two sources and generated outputs at four common absolute
timestamps, including the endpoint. This can identify visible failures but
cannot establish success throughout a clip. The two remaining review candidates
are O-15/C and O-39/C0. The latter offers only modest photographic improvement.

For O-18/A, an exploratory line fit on the final frame estimated a refracted angle
of **7.98°** from vertical, compared with **3.85°** measured in the abstract video
and a latent target of **3.93°**. Thresholds were adapted on this item; this is
supporting diagnostic evidence, not an independently calibrated evaluator.
Details are in `ray-angle-diagnostic.json` in the run directory.

First-frame quality also needed intervention. Four additional stills were
generated: a coordinate-constrained G-12/A retry, an O-39/C retry removing the
second vehicle, and two O-18/C retries. The final O-18/C prompt was simplified to
retouching the initial scene; it removed the invented angle and long future ray.
Remaining geometry changes are recorded, and imperfect references are explicitly
marked `diagnostic_only` rather than silently accepted as equivalent task states.

## API findings and validation

The live endpoint established constraints not implied by the generic SDK types:

1. Image output requires `image/jpeg`; requesting `image/png` returned HTTP 400.
2. An explicit video edit rejects `response_format.duration`.
3. It also rejects `response_format.aspect_ratio`; source geometry determines it.
4. Source video plus an image with separate reference-role tagging succeeds.

The corrected implementation retains raw JPEGs and generates lossless PNG copies
for reference input. API errors are retained in their original attempt directories.
No failed POST is automatically repeated. A new attempt is explicit, completed
outputs are checked by hash, ledger reservations are serialized, and concurrent
submissions of one attempt are blocked by a file lock.

All 15 raw MP4s fully decode and have H.264/YUV420p, 1280×720, 24-fps streams.
The 12 G-12/O-15/O-17/O-39 videos match their source duration. All three O-18
videos contain 104 frames and last 4.333333 seconds, **41.667 ms shorter** than
their 4.375-second sources. This lies within one native source-frame interval
but is still explicitly reported; no output was stretched to conceal it.

Offline tests cover media-role separation, input/hidden-thought rejection during
output parsing, resumption without rebilling, checksum changes, unknown POSTs,
request budgeting, credential stripping on cross-host redirects, and image
padding. Ruff passes. The browser plugin could not connect in this session
(`privileged native pipe bridge is not available`); browser playback automation
was not performed. File decoding and local HTTP link checks are recorded separately.

## Accounting and next decision

There were **14 successful still generations and 15 successful video generations**,
plus three rejected request-shape probes. The ledger reserves **$41.50 of the $60
ceiling**. This is conservative request accounting, not measured Google billing.
Every successful response includes the usage returned by Google; actual invoice
cost was not queried. Total generated video duration is approximately 79 seconds.

The two-stage route is implemented and technically supported. This run does not
justify replacing the abstract test set wholesale or selecting one arm globally.
The next useful experiment is to audit O-15/C and O-39/C0 at every frame, then
repeat those promising cases. For rejected families, improve initial-state
constraints or preserve task geometry with a deterministic layer before spending
on broader generation. Existing WAN/VACE outputs remain historical baselines;
their published local gate counts are not a matched quality comparison here.

Runner and reproduction details: [scripts/natural_omni/README.md](../scripts/natural_omni/README.md).
The earlier literature/capability rationale is in
[natural-omni-v2v-plan.md](natural-omni-v2v-plan.md).
