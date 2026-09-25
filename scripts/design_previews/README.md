# O-32 / O-24 design previews

## Second edition: sixteen detailed scenes

The 2026-09-17 edition rebuilds dominoes (D1–D4), chocolate (C1–C4), phones
(P1–P4), and four curved-route subjects (R1–R4). The design brief is
`docs/design-preview-v2-ideas.md`. Scenes are defined in `v2_assets.py` and
`render_v2.py`; outputs are isolated under
`outputs/design-previews-v2-20260917`.

Full clips render only in the `svcl-self-improve` namespace using the indexed
job `k8s/job-design-previews-v2-20260917.yaml`: sixteen completions, six GPU
workers, Blender 4.3.2 / Cycles / 48 samples, 1280×800. O-24 clips contain
120 frames at 15 fps; O-32 clips contain 50 frames at 10 fps. `run_cluster_v2.sh`
stages inputs and renders on node-local storage, then publishes video, stills,
metadata and logs to `think-gen-outputs-pvc`, writing `complete.json` last.

This edition uses Bullet rigid-body simulation for the nine-piece chains,
with conservative box collision envelopes and a short initiating push.
Objects 1–5 must fall in order while 6–9 remain upright. The original task
structure is retained, but contact timing is simulated and is not a replay
of the abstract source's timing. Thick pralines use wider spacing. The four
route scenes follow measured source centers with a fit tolerance of 1.5 source
pixels. These remain procedural design studies, not certified benchmark twins
or mesh-level collision verification.

After source and texture staging, submit and collect with:

```sh
kubectl --context nautilus -n svcl-self-improve apply \
  -f k8s/job-design-previews-v2-20260917.yaml
.venv/bin/python scripts/design_previews/sync_v2.py \
  outputs/design-previews-v2-20260917
.venv/bin/python scripts/design_previews/build_review_v2.py \
  outputs/design-previews-v2-20260917
```

The run used an optional `ASSET_URL` to accelerate staging from a temporary
namespace HTTP server; the submitted manifest is archived under `source/`.
The checked-in full-job manifest uses persistent `source/design-assets.tar.gz`
and `source/assets-ready.json` on the PVC. An existing `complete.json` skips an
already rendered clip; use an isolated new run path when changing scenes.

`sync_v2.py --probes` collects four-still quality probes. The final review
builder fully decodes every video and reel, verifies dimensions/fps/frame
counts, checks motion records, and creates an offline gallery, four reels,
contact sheets and a ZIP. The gallery includes the previous three designs for
comparison. Source snapshots are retained alongside per-clip hashes.

## First edition: twenty scenes

Twenty procedural Blender studies requested for design review: A1–A10 use the
curved-route family; B1–B10 use the interrupted domino-chain family. Each design
changes the object geometry, materials, details and setting. The existing
benchmark renderer and production family cards are untouched.

Artifacts for this run: `outputs/design-previews-20260916/index.html`, twenty
`videos/<ID>/video.mp4` clips, two family reels, contact sheets and `validation.json`.
The final videos are 960 × 640, with the source durations and frame rates: O-32 is
50 frames / 10 fps; O-24 is 120 frames / 15 fps. Rendered with Blender 4.3.2,
Cycles, 32 samples and denoising.

## Reproduce

Extract the two original sample-00001 motion records using the existing O-24
recovery plugin from the sibling Blender worktree:

```sh
.venv/bin/python scripts/design_previews/prepare_inputs.py \
  --bench-root outputs/bench500/vbvr-bench \
  --recovery-plugin ../vbvr-bench500-blender/scripts/bench500/recovery_plugins.py \
  --out outputs/design-previews-new/motion.json
```

Render a design (`--probe` renders just three frames; omit it for the full clip):

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b -t 4 --python-exit-code 1 \
  --python scripts/design_previews/render_designs.py -- \
  --id A1 --motion outputs/design-previews-new/motion.json \
  --out outputs/design-previews-new/local/A1 \
  --assets outputs/bench500-blender/assets-local/theme-real-v3 \
  --size 960 --samples 32 --device metal

.venv/bin/python scripts/design_previews/pack_clip.py \
  outputs/design-previews-new/local/A1 outputs/design-previews-new/videos/A1
```

Use `--device gpu` for NVIDIA CUDA/OptiX or `--device cpu`. All twenty clips are
required before building the review gallery:

```sh
.venv/bin/python scripts/design_previews/build_review.py outputs/design-previews-new
```

`build_review.py` uses OpenCV, Pillow and FFmpeg. Its title rendering currently
uses the macOS Arial font path; set a corresponding font path when running it on
Linux. The cluster manifest and runner isolate output under the dated run path.

## Motion and validity

O-32 replays measured red-subject centers after a degree-six route fit (maximum
allowed residual: 1.5 source pixels). Position and speed come from the source;
heading and wheels/legs/rotors are derived animations. A fixed camera and uniform
world scale allow the richer silhouettes to remain legible.

O-24 preserves nine objects, source onset order/times, and the stopping gap after
object five. The abstract source holds fallen rectangles at 73 degrees without
physical support. These previews instead use contact-constrained tipping, with
piecewise silhouette proxies for bottles and rooks. Validation checks every
frame for adjacent proxy intersections and checks that precisely objects 1–5
fall while 6–9 remain upright. This is authored kinematic motion, not a rigid-body
physics solver. Silhouette proxies do not constitute mesh collision certification.

The gallery is for choosing visual designs. These are not pixel-exact benchmark
twins, evaluated model predictions, or benchmark-certified replacement data.
Each clip includes its source case, render settings, code hash and motion record.
The build script fully decodes every output and verifies frame counts, size,
frame rate, visible change and the recorded task constraints.
