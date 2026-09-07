# Ground-truth-driven natural drafts and Google Omni polishing

2026-09-05, branch `natural-omni-v2v-codex`, worktree
`/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex`.

**2026-09-07 appearance review:** this pilot does not meet the requested
naturalness standard. Passing draft geometry checks is not a realism pass.
The [historical VACE prompt audit](natural-omni-vace-prompt-audit.md) documents
the regression from complete photographed scenes to flat material composites,
recovers the original prompts, and records the correction needed for subsequent
Google experiments.

This implements the natural motion-guide construction proposed in the
[VIPE revision](natural-omni-vipe-revision.md). It produces two separate videos
for each of the five pinned smoke examples: a source-controlled photographic
composite and an unmodified Google Omni edit of that composite. It is a
five-example engineering pilot, not a transfer of the complete benchmark.

## Implemented pipeline

1. Decode every native abstract frame (1024 square, 16 fps). Recover disjoint
   object/color masks, static boundaries and task-state measurements. Check the
   ending against generator metadata and check that collected tokens do not
   reappear and maze marks accumulate monotonically. Preserve original timestamps.
2. Ask Google image models for clean photographic materials and reusable circular
   props, using the abstract first frame and the previous natural frame as inputs.
   Task geometry is assembled separately. Five candidates are planned per main
   material; two per prop/foliage material. Failed attempts stay recorded.
3. Send labeled candidate sheets to `gemini-3.1-pro-preview`. Request structured
   selections with an explicit reject-all option. The selected materials were
   also visually inspected. This adopts VIPE's candidate filtering idea; it is
   **not** VIPE's whole-frame editing pipeline or an exact reproduction.
4. Compose each frame from the Google materials and the original task masks.
   Save the assembled opening frame, native draft and padded 1280×720 edit input.
   Geometry is imposed here, including partial-overlap color, progressive trace
   length and accumulating maze marks. Google does not receive hidden numerical
   controls through an undocumented API.
5. After construction checks pass, submit the complete natural draft and its
   composed opening frame to `gemini-omni-1.1-flash`, using `VIDEO_0` and
   `IMAGE_REF_0`. Ask for material improvements while retaining all source states.
   This is an appearance reference, not a claimed hard first-frame lock.
6. Preserve raw Google output, perform all-frame diagnostics, and publish both
   separate players with their exact requests, hashes and shared-time frames.

The [VIPE appendix](https://arxiv.org/pdf/2607.25537#page=20) motivates candidate
selection and selective instructions. The concrete structured review request
follows Google's [structured-output interface](https://ai.google.dev/gemini-api/docs/structured-output).
The [Omni guide](https://ai.google.dev/gemini-api/docs/omni#using-tags-in-prompts-to-set-image-and-video-roles)
describes the source/reference roles. Source-controlled compositing is our
adaptation, and API acceptance does not imply preservation of every constraint.

## What the natural correspondence means

| Family | Appearance | Preserved task operation |
|---|---|---|
| G-12 | Yellow inspection robot, tiled courtyard, faceted colored tokens | One trajectory, three disappearances, final docking tile |
| O-15 | Green billiard ball and square pocketless felt surface | Source ball positions, boundary contacts and final stop |
| O-17 | Programmed colored projections on a stage floor | Original warm footprints; teal in the partial intersection; one teal disk at full overlap |
| O-18 | Glass teaching apparatus with projected colored traces | Fixed incident trace/interface; transmitted trace grows along the original angle |
| O-39 | Garden hedges with illuminated ground markers | Original wall topology and progressive accumulation of the complete solution route |

The stage effect is programmed projection, not a claim that these source colors
obey additive spotlight physics. The optical traces are teaching overlays, not
a physical laser changing wavelength. The maze marks accumulate; no new vehicle
trajectory is invented. Drafts are 2D photographic composites with approximate
contact shadows, not complete 3D simulations. Ball rotation and full physical
lighting are not simulated.

Material generation does not guarantee geometric compliance. The selected glass
plate still had narrow side edges despite the VLM saying they were absent; the
compositor crops the material's horizontal margins before registering its top
interface to source y=512. This does not transform any task trace. The table's
felt and inner cushion boundary are assembled at the source coordinates.

## Validation scope

The native drafts have 96, 80, 80, 70 and 96 frames, respectively: **422 frames**
covering every source timestamp. All 422 pass the implemented native-draft checks.
The maximum recovered center error is 0.29 px for the robot and 1.07 px for the
ball on the 1024-pixel canvas. These are detector measurements after encoding;
source-mask placement in the renderer itself is direct.

Checks include output/control hashes, complete decode, stream dimensions and
clock, opening-image encoding error, robot position and token visibility,
ball-template position, warm/teal mask overlap, incident/transmitted masks and
trace endpoints, and all 225 maze wall cells plus the evolving visited-cell set.
The ball-template check does not independently measure radius. Hedge detection
uses the material annulus around each cell center so that a colored task marker
does not count as a wall.

These checks are calibrated to the chosen five materials. They are narrow
color/geometry diagnostics, not independent semantic or photorealism scores.
A failed template/color detection can be unmeasurable instead of a demonstrated
reasoning error. Manual shared-time frame inspection supplies separate evidence.
The source index for a 24-fps output is `floor(t * 16)`; no alignment or retiming
is performed. Interpolated motion may therefore incur differences between source
sample times. Event/count/topology violations cannot be excused by endpoint match.

## Measured Google outputs

Measured Google-output observations are recorded separately from the
native-draft construction checks:

| Family | Native draft checks | Raw Google result |
|---|---:|---|
| G-12 | 96/96 | 0/144 fixed-time checks; enlarged robot and duplicate intermediate objects |
| O-15 | 80/80 | 15/120 fixed-time checks; final position passes; six inspected motion states match source states 20.8–62.5 ms in the future within 0.4–2.2 px |
| O-17 | 80/80 | 78/120; ending passes; teal starts at 3.750 s instead of 2.8125 s, violating the partial-intersection rule |
| O-18 | 70/70 | 45/104; final ray tips pass; new glass edges and growth timing changes |
| O-39 | 96/96 | 15/144; all wall cells and final route match; route completes 62.5 ms early |

The fraction of frames passing is diagnostic coverage at fixed source times,
not a fraction of reasoning answers that are correct. In particular, the ball's
phase advance can cause many failed frames while following the same spatial
path. Conversely, a passing final ray mask does not detect newly added glass
boundaries. No raw output is promoted to a benchmark-valid replacement merely
because the end state or a subset of measurements passes.

## Artifacts and reproduction

`outputs/natural-omni-groundtruth/` contains `index.html`, ten delivery MP4s under
`videos/`, native drafts, controls, selected images, all attempt records, exact
sanitized requests, returned token usage, frame diagnostics and contact sheets.
Media stay in the ignored local output tree. The committed results JSON records
selected hashes and outcomes for auditability.

```bash
python -m scripts.natural_omni.groundtruth_state
python -m scripts.natural_omni.groundtruth_assets prepare
python -m scripts.natural_omni.groundtruth_assets generate --workers 4
python -m scripts.natural_omni.groundtruth_review
python -m scripts.natural_omni.groundtruth_render render
python -m scripts.natural_omni.groundtruth_validate
python -m scripts.natural_omni.groundtruth_render polish
python -m scripts.natural_omni.groundtruth_validate --kind polished
python -m scripts.natural_omni.groundtruth_report
python -m http.server 8770 --bind 127.0.0.1 --directory outputs/natural-omni-groundtruth
```

Use a **fresh `--root` consistently** for a new stochastic experiment. The existing
asset plan includes preserved Pro attempts and Flash attempts 06–10 after Pro
high-demand failures; do not overwrite it with a fresh default plan. The runner
never automatically repeats a POST without an interaction ID. Reviewed retries
must use a new `--attempt` (video) or `--first-attempt` (asset plan), with completed
outputs and their hashes retained. A failure in one family does not prevent
attempting the other requested families.

The request ledger uses planning reservations of $0.50/image, $0.25/text review
and $2/video, including failures and interrupted requests. The run ceiling started at $35 and was raised to $38 for one recorded retry
each for O-18 and O-39 after HTTP 401 responses; an authenticated model-list check with the
same credential succeeded. These values are not provider-enforced billing limits or invoice amounts.
All model calls in this implementation use the existing Google API credential.
No model weights were downloaded and no non-Google model service was called.

Final accounting: 43 image attempts (34 completed, nine failed or interrupted),
one completed VLM review and eight video attempts (five completed, three provider
errors). All failures remain reserved: **52 requests, $37.75 reserved**, under the
revised $38 planning ceiling. Actual billing is not measured. Seventeen offline
tests and Ruff pass. All ten delivered MP4s fully decode and all gallery media
and record links return HTTP 200. Browser playback automation was unavailable;
validation used full decoding, metadata, HTTP checks and visual frame inspection.
