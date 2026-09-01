# Natural-domain transfer quality gate

**Status:** first fail-closed implementation, calibrated on synthetic corruptions and
run over the 10-family × 5-variant VACE smoke. Thresholds are provisional until a
human-labelled corruption set is frozen.

**Next production design:** see
[`natural-production-improvement-research.md`](natural-production-improvement-research.md)
for the measured failure diagnosis, ranked alternatives, and 32-clip controlled-method
pilot.

## What this gate proves

The construction claim is: **the natural clip is the same VBVR item, with only its
visual domain changed**. The abstract ground-truth video is therefore the control, not
an image-quality reference.

This gate does **not** replace EvalKit and does not change its reasoning criteria,
including final-frame SSIM/PSNR. It runs before evaluation and decides whether a
naturalized video is a valid matched twin that may enter the benchmark. A visually
pleasing clip that changes an object, route, count, endpoint, camera, or timing is
invalid.

The implementation is
[`scripts/themes/gate_natural_transfer.py`](../scripts/themes/gate_natural_transfer.py).
It writes machine-readable JSON and an HTML page that places the abstract control,
natural first frame, VACE result, and every gate reading side by side.

## Decision rule

| Verdict | Meaning | Dataset action |
|---|---|---|
| `ACCEPT` | every implemented invariant passes | eligible, subject to the frozen calibration set |
| `REVIEW` | no measured failure, but a family-specific invariant is not implemented | do not admit automatically |
| `REJECT` | at least one measurable invariant fails | discard or regenerate |

Unknown is never converted into pass. This distinction matters for a 100-family
dataset: generic video metrics can catch corruption, but cannot prove a refraction
answer, maze route, object ordering, and 3D camera pose with one universal detector.

## Checks in v1

1. **Contract and provenance.** Require the matched control/reference hashes, H.264,
   512×512, 16 fps, expected frame count, and browser-safe pixel format.
2. **Natural-reference layout.** For supported rigid-object families, extract the
   task-critical object from the abstract frame and require the natural first frame to
   keep its initial position within 1/30 of the image diagonal. This catches bad input
   edits before blaming VACE. In the smoke, `O-32/wooden_marble_run` moved the red ball
   by 0.183 of the diagonal and is rejected here.
3. **First-frame anchor.** Compare VACE frame 0 with the accepted natural reference.
   Pass requires SSIM ≥ 0.70 or one-pixel-tolerant edge F1 ≥ 0.50.
4. **Unexpected temporal change.** Derive an allowed-motion tube from the matched
   abstract video. Outside it, remove only global exposure offset and require temporal
   MAD ≤ 3 plus no connected change larger than 1,000 pixels. Camera or geometry motion
   is intentionally not aligned away.
5. **Rigid-object state and identity.** For `O-15`, `O-32`, and `O-62`, re-detect the
   natural target at 16 sampled times and compare its presence, path, endpoint, and
   CIELAB appearance to the controlled trajectory. Coverage must be ≥ 90%; endpoint
   error ≤ 1/15 and maximum path error ≤ 2/15 of the diagonal; 95th-percentile colour
   drift must be ≤ 25 OpenCV-Lab units.

The 1,000-pixel sentinel follows the task-validity parser in
[Visual Prompt Engineering](https://visual-prompt-engineering.github.io/), which also
uses best-of-five image edits and filters them for task faithfulness. Re-extracting the
controlled state from generated pixels and comparing it back to the input follows the
cycle-consistency principle in
[ControlNet++](https://arxiv.org/abs/2404.07987). The local synthetic battery verifies
that the implementation rejects target displacement, target recolouring, and a large
new background artifact.

## First result on the 50-clip batch

| Result | Clips |
|---|---:|
| `ACCEPT` | 2 |
| `REVIEW` | 13 |
| `REJECT` | 35 |

The two provisional accepts are `O-32/steel_ball_track` and
`O-32/tabletop_raceway`. Measured failure counts overlap because one clip can fail
multiple checks:

| Gate | Fail | Unmeasurable |
|---|---:|---:|
| unexpected background/temporal change | 23 | 10 |
| first-frame anchor | 17 | 0 |
| family semantic state | 12 | 35 |
| technical contract/provenance | 0 | 0 |

These numbers are a pipeline diagnostic, **not a model benchmark score**. In particular,
the 35 semantic `UNMEASURABLE` readings mean that seven families still need an adapter;
they do not mean those clips are correct. The report also identifies input-generation
failures separately from VACE failures: three of five `O-32` references already moved
the target too far before video generation.

Run it with:

```bash
.venv/bin/python scripts/themes/gate_natural_transfer.py \
  --root outputs/natural-vace-50/batch
```

Outputs:

- `outputs/natural-vace-50/batch/quality_gate.json`
- `outputs/natural-vace-50/batch/quality_gate.html`

The CLI exits non-zero when any clip is rejected, so it can be placed directly between
rendering and dataset packaging.

## What should change in rendering

The smoke asked VACE to infer three things at once: correspondence from an abstract RGB
video to a natural scene, natural appearance through time, and exact task dynamics. A
single natural reference frame cannot fully constrain all three. Increasing sampling
steps may improve polish but cannot make task identity true by construction.

The next pipeline should be:

1. Generate multiple natural first-frame candidates, then run the reference-layout and
   count/identity gate before video generation. This is the useful part of the VIPE
   pattern.
2. Split the accepted frame into a static natural plate and task-critical objects using
   simulator metadata/masks—not an estimated VLM answer.
3. Animate those objects from the abstract latent state to create a **natural proxy
   control video with exact trajectory, timing, identity, and count**.
4. Use VACE only for nuisance realism or masked background refinement. Do not let it
   regenerate task-critical pixels where deterministic compositing is possible.
5. Composite controlled foreground assets back after refinement, then run this gate.
6. Evaluate the accepted full natural video with unchanged EvalKit criteria.

This construction is compatible with the official
[Wan2.2 VACE-Fun inference stack](https://github.com/aigc-apps/VideoX-Fun/tree/main/scripts/wan2.2_vace_fun),
but changes what VACE is responsible for. The present batch used
`Wan2.2-VACE-Fun-A14B`, 512×512, CFG 5, VACE scale 1, and 16 inference steps. The
official example uses 50 steps, so a 16-vs-50 step A/B is worth running only after the
controlled proxy exists; otherwise it tests polish while the structural confound
remains.

## Scaling beyond the three rigid-object adapters

Use a small set of **state contracts**, not 100 unrelated perceptual metrics:

| Contract | Example families | Required extraction |
|---|---|---|
| rigid single object | O-15, O-32, O-62 | target mask, centroid path, colour/identity |
| multi-object/count/order | O-24, O-45 | instance masks, count, ordered states and event times |
| topology/ray/region | O-18, O-39, O-16 | endpoints, intersections, connectivity, region colours |
| visibility/occlusion | G-21 | object track plus visible/occluded intervals |
| camera/3D pose | O-55 | keypoint geometry or pose and camera trajectory |

The recommended four-family calibration pilot is `O-15` (rigid dynamics), `O-24`
(multi-object cascade), `O-39` (topology), and `O-55` (camera/3D pose). That spans four
distinct contracts; adding five visual variants of one contract would not validate the
generic method.

For difficult natural targets, the planned detector layer can use
[CoTracker3](https://arxiv.org/abs/2410.11831) for point trajectories and
[SAM 2](https://arxiv.org/abs/2408.00714) for video masks, seeded from known simulator
state. Their outputs still feed the same fail-closed state contracts; they do not decide
whether the answer is correct by themselves.

## Calibration still required

Before calling the thresholds frozen:

1. Make 20–30 known corruptions from accepted clips at graded severity: one-frame and
   persistent recolours, duplicate/delete object, 2/5/10% path shifts, wrong endpoint,
   timing shift, and artifacts both inside and outside the allowed-motion tube.
2. Have two reviewers label whether each corruption changes the task or only natural
   appearance, blind to the metric output.
3. Set each threshold on this labelled set, then lock it and report false-accept and
   false-reject rates.
4. Add one null transformation (decode/re-encode only); it must pass. This prevents the
   gate from merely detecting codec noise.

Until this is done, the current two accepts are useful engineering candidates, not
release-quality certification.

## Masked natural-proxy VACE smoke (2026-08-27)

The first implementation of the controlled-proxy recommendation is
`scripts/themes/gate_masked_vace_smoke.py`. It applies four fail-closed checks to the native
encoded output:

1. exact codec, dimensions, FPS, and frame count;
2. static/outside-halo preservation plus robust task-core preservation;
3. an in-halo appearance limit, because an editable mask must not legalize a conspicuous
   generated blob; and
4. framewise family state (mask IoU/coverage/extras, full-mask centroid, and component
   count).

The multi-object centroid is computed over the complete task mask. Selecting the largest
connected component is invalid for equal-sized objects because its identity can jump across
frames even when the candidate is correct. Core fidelity uses p95 plus the fraction above a
large-error floor; a p99-only test falsely rejected a visually intact domino clip because a
small number of H.264 4:2:0 boundary pixels inherit chroma from the edited halo.

At matched 16-step settings, O-24 dominoes passed these four *automated* checks, while O-15
billiards failed core fidelity, in-halo appearance, and semantic state due to a visible grey
halo and extra green ghost pixels. Human review then rejected O-24 as well: its outline was
visibly generated and the fall was not mechanically plausible. The release result is thus
**0/2 accepted**. Mask/state checks are necessary but cannot certify photometric boundaries
or natural rigid-body motion; a visual gate remains mandatory. See
`outputs/masked-vace-smoke/quality_gate.json` and the synchronized negative-reference page at
`outputs/masked-vace-smoke/index.html`.

## No-halo physical corrective gate (2026-08-28)

The replacement smoke removes the editable halo entirely. Its gate adds family motion
checks to the exact video contract:

- O-15: exact stored endpoint and bounce count, final ball visibility, coloured-annulus
  fraction, and frozen-plate p99. The CRF12/yuv420p plate-only null reads p99 8, so the bar is
  10 rather than the uncalibrated 8.
- O-24: exact fallen/static ownership, causal fall order, final angles, per-frame angular and
  translational step limits, last-ten-frame settling, and a frozen region over photographic
  dominoes 3-8.

Both clips pass automatically, but the emitted status is
`PROVISIONAL_PASS_REQUIRES_HUMAN_REVIEW`. This directly corrects the false O-24 masked-VACE
accept: masks and kinematics still cannot decide whether a contact edge looks natural to a
person. Reports are under `outputs/physical-transfer-smoke/output/*/quality_gate.json`.
