# Blender natural-video rendering

This folder contains the current Blender scene builders and the review, rendering,
validation and publishing tools. It is a working source snapshot, not a statement
that every configured scene has passed visual review.

## Start here

| File | Purpose |
| --- | --- |
| `render_any.py` | Render a configured family; routes reviewed scenes to `review_closeups.py`. |
| `render_pilot.py` | The earlier hand-built pilot scenes. |
| `review_*.py` scene modules | Real objects, environments, motion, markers and cameras. |
| `../../configs/pilot_real/cards.json` | Per-family scene, object kit, camera and sample selection. |
| `../../configs/pilot_real/review_status.json` | Dated family-by-family upload and revision audit. |
| `review_batch.py` | Freeze source and inputs and submit finite Nautilus jobs. |
| `review_release.py` | Validate native timing, source/video hashes and family-specific geometry. |
| `review_gallery.py` | Prepare checked clips for owner review. |
| `review_pending_gallery.py` | Show earlier pending clips and diagnostic stills without marking revisions complete. |
| `review_hf_upload.py`, `review_hf_code.py` | Publish clips and their exact frozen source provenance. |
| `review_maintenance.py` | Archive terminal job logs, remove finished jobs and fetch outputs. |

Shared geometry and materials are in `../design_previews/render_designs.py` and
`../design_previews/v2_assets.py`. Recovered cable tracks are in
`../selected_renders/harness_tracks_a.py`. The adjacent `requirements.txt` records
the host Python packages used for the September 23 source/recovery checks.

## Reproduce an uploaded clip

Use the exact clip-specific bundle, rather than assuming the current working code
matches an older render:

1. Open the private dataset's
   [rendering manifest](https://huggingface.co/datasets/xvreason/vbvr-natural-2500/blob/main/rendering/manifest.json).
   Find the clip's `archive`, `bundle_sha256`, `entrypoint`, `input` and settings.
2. Download the named file from
   [rendering/bundles](https://huggingface.co/datasets/xvreason/vbvr-natural-2500/tree/main/rendering/bundles),
   verify its SHA-256 and extract it into a new folder. It contains the actual
   scene code, cards and recovered inputs used for that clip.
3. Obtain the matching HDRI/PBR asset archive from the project PVC:
   `/outputs/design-previews-v2-20260917/source/design-assets.tar.gz`.
   Its SHA-256 is
   `edc74f2d0173c960ac3b20e695e523cf0b0fab6d33e4829f1d5a60d64216ecfa`.
   Extract it into `assets/` within the bundle folder; retain any additional
   assets already supplied by the bundle. This shared archive is not in GitHub
   or the Hugging Face code snapshot.
4. Use Blender **4.3.2**, Cycles and FFmpeg. From the extracted bundle, for example:

```sh
blender -b -t 1 --python-exit-code 1 --python render_any.py -- \
  --design G-189-S1 --family G-189 --sample 00002 \
  --cards cards.json --inputs input --assets assets --out rendered \
  --size 1024 --samples 96 --device gpu
```

Use the manifest's settings for the chosen clip. `--device cpu` is supported;
`--probe` renders three diagnostic frames. For `render_pilot.py`, omit `--design`
and `--cards`. Encode the full numbered frame sequence with H.264, `yuv420p`,
`+faststart` and that clip's native frame rate. Do not impose a shared frame rate.
Driver and encoder differences can change output bytes.

To develop against this checkout, run `scripts/pilot_real/render_any.py` and pass
`--cards configs/pilot_real/cards.json`, the recovered input directory, and the
asset directory explicitly. Blender supplies `bpy` and `mathutils`; they are not
normal host Python dependencies. Recovery and gallery tools additionally require
the local abstract videos and gallery data, which are not part of this code sync.

## Review and operation status

As of September 23, 2026, 420 of 500 selected clips are uploaded: 305 from the
77-family feedback pass and 115 retained selected clips. Another 80 requested
clips remain missing. G-174's five new kitchen-bowl clips replace its earlier
selection. The other 45 clips uploaded in the other session remain preserved.
G-40 remains an additional review outside this 500-clip set.

The latest revisions include source silhouette recovery, whole-image object
dissolves, perspective bakery and climbing-gym scenes, a kitchen utensil matrix,
timed street signals, and detailed optics, craft and painting studios. Some are
still rendering or under review; consult the dated status and feedback JSON files.
Frozen bundles map every uploaded clip to its actual source and recovered input.
This verifies source provenance, not owner acceptance. Follow
the [owner review gates](../../docs/owner-review-acceptance.md) for realism,
source fidelity, object identity, collisions, framing and markings.

The cluster tools expect the existing local output tree, a `nautilus` kubeconfig
context, namespace `svcl-self-improve`, and the project PVC. They are not a turnkey
deployment for a fresh checkout. `review_batch.py` reads a historical job template
from `../../k8s/selected-renders/selected-correction-r1.json`; do not apply that
historical template directly. Full jobs use permitted GPUs of at most 48 GiB and
record utilization including worker setup; diagnostic probes use CPUs. Check live
utilization and current Nautilus policy when selecting parallelism. The legacy
`cluster.ensure_pod()` recreates the shared staging pod; coordinate ownership
before using it. Publishing tools require an authorized local Hugging Face token;
no credentials are committed.
