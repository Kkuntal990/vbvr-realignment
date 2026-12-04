# Detailed Blender campaign infrastructure

All resources are isolated in namespace `svcl-self-improve` on context `nautilus`.
This campaign writes only under `/outputs/blender-natural-2500-20260917`; the original
benchmark and recovered states remain read-only inputs.

`stage.yaml` creates the CPU-only PVC helper `bn2500-stage-20260917`. It has a two-day
deadline. Delete that helper after staging and collection are complete.

Use the CLI from the repository root:

```sh
.venv/bin/python scripts/blender_natural_2500/cluster.py create-stage --apply
.venv/bin/python scripts/blender_natural_2500/cluster.py stage
.venv/bin/python scripts/blender_natural_2500/cluster.py submit \
  --bundle-id <the staged SHA256> --phase probe --shards 32 --parallelism 16
```

`submit` writes a reviewable Job manifest and validates it without launching GPU pods.
Add `--apply` to launch that exact job. The full phase uses `--phase full` with a separate
Job name. Parallelism is configurable from 1 to 24. `--limit N` limits units **per worker**
for a small integration check; omit it for the complete phase. Jobs have retryable indices
and a two-day deadline. A submitted or successful Job does not establish that its assigned
videos are complete. Completion requires a current artifact marker for every expected key;
visual and semantic acceptance is a separate state.

Source bundles are immutable at `source/<sha256>/bundle.tar.gz`, with a per-file checksum
manifest. Staging the same contents twice verifies and reuses the existing archive. Additional
source files can be included with `stage --include LOCAL_PATH=ARCHIVE_PATH`. No preview videos,
large local output trees, credentials, `.venv`, or `.git` are bundled.

Each GPU pod prepares one node-local runtime and reuses it across all units in its shard:

- Official Blender 4.3.2 tarball from `/outputs/bench500-blender/tools/`, SHA256 verified.
- Isolated Python environment with pinned NumPy, OpenCV, Pillow, PyYAML and SciPy.
- Frozen campaign code, unpacked once from its verified content-addressed bundle.
- The previous detailed-preview texture archive, copied and SHA256 verified once, unpacked
  to `/tmp/bn2500/assets`. A broader package can be pinned with `--asset-archive` and
  `--asset-sha256`; archive contents must expose the expected texture layout at its root.
- Work frames and temporary renders under `/tmp/bn2500/work`; final publication is worker-owned.

Runtime environment: `BLENDER_BIN`, `BN2500_ASSETS_ROOT`, `BN2500_SCRATCH`,
`BN2500_BENCH_ROOT`, `BN2500_STATE_ROOT`, `BN2500_BUNDLE_ROOT`, `BN2500_BUNDLE_SHA256`,
`FFMPEG_BIN`, and `FFPROBE_BIN`. The worker receives `--campaign-root`, `--bundle-root`,
`--shard-index`, `--shards`, `--phase`, and optional `--limit`.

The base `cluster.py submit` manifest requests generic NVIDIA GPUs. The checked-in pool
manifests also target the dedicated A40, RTX A6000 and A100 resource pools. Current full
workers request one GPU, 4 CPUs, 12 GiB RAM and 10 GiB temporary storage, with a 32 GiB
temporary-storage limit. The wider probe manifest uses 2 CPUs and 8 GiB RAM. These are
per-pod resource requests; scheduling and namespace quotas determine how many run.

| Pool | Kubernetes extended resource | Manifest examples |
|---|---|---|
| General NVIDIA | `nvidia.com/gpu` | `full-gpu-r*.json`, `probe-gpu-r*.json`, `probe-wide-r3.json` |
| A40 | `nvidia.com/a40` | `full-a40-r1.json`, `probe-a40-r*.json` |
| RTX A6000 | `nvidia.com/rtxa6000` | `full-a6000-r1.json`, `probe-a6000-r*.json` |
| A100 80 GB | `nvidia.com/a100` | `full-a100-r*.json`, `probe-a100-r*.json` |

General GPU manifests retain the product allow-list and known-bad-node exclusions.
Dedicated manifests include their relevant product constraints. The CPU staging pod does
not request a GPU; the shared validation pod uses one L4 through the general GPU resource.
No current campaign manifest uses privileged containers, priority classes or tolerations.
This utility never deletes or updates older campaign Jobs.

Pool workers using `BN2500_SHARED_QUEUE=1` claim units under
`claims/<phase>/<bundle SHA>/<family>/<sample>/<variant>/owner.json`. Claims identify the
owning pod and publication ID. A claim is an in-flight lease, not completion evidence.
New workers record downward-API `POD_NAME` and `POD_UID`. Older IndexedJob workers recorded
`HOSTNAME`, which is a `job-index` alias rather than the pod's actual name. The audit
protects matching `spec.hostname` aliases and will not reclaim an absent legacy alias
without proof of the actual owner identity.
Different bundle revisions can claim the same logical unit independently; avoid running
old and new revisions against the same publication paths because the later writer can
replace the newer result. Always check both bundle and source fingerprints.

`complete.json` is published after artifact files. A full-render marker must identify the
requested bundle and current state/mask/geometry-contract hashes, list existing output
files, and report a verified `video.mp4`. Probe markers only establish probe output.
`visual_review: pending` or `semantic_review: pending` does not mean accepted. An
`accepted.json` must separately accept the same bundle and source fingerprints after
review. Alternatively, a manual `review.json` with `accepted: true` must pin the same
bundle and `video.mp4` SHA256; the audit independently hashes that video before counting
the review. A review for replaced video bytes does not transfer to the replacement.
Failure and blocked markers from older workers may identify only the bundle;
the audit labels their source freshness unverified rather than assuming it.

Inspect current resources and completion markers with:

```sh
.venv/bin/python scripts/blender_natural_2500/cluster.py status
```

Audit all 2,500 expected full-render keys, including missing work and stalled claims:

```sh
.venv/bin/python scripts/blender_natural_2500/campaign_audit.py \
  --bundle-id <the staged SHA256> --phase full
```

This is read-only in Kubernetes and on the campaign PVC. It writes a local JSON report
with completed, accepted, failed, blocked, in-flight and unrendered keys, grouped completion
markers by bundle, and current source fingerprints. Artifact files are checked against
the recorded sizes; add `--verify-artifact-hashes` for a complete artifact SHA256 check.
`--phase probe` still audits all 2,500 sample/variant keys, so intentionally unprobed samples
remain listed as unrendered. The usual one-sample-per-family probe campaign has only 500
planned probe units and is not a substitute for the full campaign audit.

For stale claims, the default report lists candidates only. After review, the same command
with `--apply` can remove selected-bundle claims whose exact owner pod is freshly confirmed
`Succeeded`, `Failed`, or absent in `svcl-self-improve`. The helper rechecks owner contents
and pod UID before removal. Pending, running, unknown or terminating owners remain
protected, as do claims without a verifiable owner. It never deletes render outputs, removes an active
lease, or treats a pod submission as a finished video. Rerun the dry-run audit after
reconciliation before launching retries.

Legacy completed renders can receive the new natural descriptions without re-rendering:

```sh
.venv/bin/python scripts/blender_natural_2500/prompt_backfill.py \
  --bundle-id <the legacy bundle SHA256>
```

The default reports eligible units. Add `--apply` to publish `source_prompt.txt`,
`natural_prompt.txt`, `prompt-audit.json` and a separate `prompt-complete.json` manifest.
The original instruction comes from the frozen family/sample inventory. Scene descriptions
use the actual renderer's prop and environment reports; unsupported context details are
omitted. The saved plan, video, review and render completion marker remain unchanged.
The prompt manifest pins those original artifacts and the new prompt files independently.
Active claimed units are skipped, and the operation is idempotent for completed units.
