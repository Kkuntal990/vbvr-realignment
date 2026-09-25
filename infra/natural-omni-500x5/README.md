# Durable execution for the 500 × 5 campaign

The campaign runs Google API requests in a single CPU controller with a 32-worker
pool ceiling and lower per-stage dispatch limits (initially 8 video, 2 image and
6 text requests). No GPU inference is needed. All state, request logs, inputs, candidate
videos and reviews reside in this isolated directory on the existing RWX PVC:

```
/outputs/natural-omni/natural-omni-500x5-v1/workspace
```

The Kubernetes context is `nautilus`, namespace `svcl-self-improve`, PVC
`think-gen-outputs-pvc`. These manifests create only run-specific resources and
do not alter other jobs or earlier experiment directories. A staging job stays
available for credential-free file transfers; it cannot generate videos because
it has no API secret or campaign command. Both jobs have 48-hour deadlines.

## Prepare infrastructure and validate it

From the `natural-omni-v2v-codex` worktree:

```bash
kubectl create configmap natural-omni-500x5-v1-bootstrap \
  --from-file=infra/natural-omni-500x5/bootstrap.sh \
  --from-file=infra/natural-omni-500x5/diagnostic.py \
  --from-file=infra/natural-omni-500x5/ffmpeg-bounded.sh \
  --from-file=infra/natural-omni-500x5/requirements.txt \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f infra/natural-omni-500x5/stage-job.yaml
kubectl logs -f job/natural-omni-500x5-v1-stage
```

The diagnostic records disk free space, private-directory write/read/delete,
cross-process `flock`, Python imports, ffmpeg availability and unauthenticated
HTTPS reachability to Google and Hugging Face. It reads no API credential and
submits no generation request. A Google 4xx here proves network connectivity,
not authorization. The log and readiness marker are saved outside the workspace
under `../cluster-logs/`.

The staging job requests 1 CPU and 2 GiB RAM. The controller requests and is
capped at 8 CPUs and 16 GiB RAM, respecting the cluster's maximum 1.2 ratio
between limits and requests. BLAS thread pools are limited to one
thread per worker. Dependencies are pinned to the tested local versions and
installed on pod-local disk at `/opt/omni-runtime/venv`, including the package
cache. Installing the thousands of environment files directly on CephFS was
measured to stall on metadata operations and is avoided. Failed nodes cannot erase
completed requests or outputs. The controller must retain filesystem locks and
its rule against blindly resubmitting an ambiguous API attempt.

## Stage code and selected inputs

Upload only the new campaign and required code, excluding all older output
trees, `.git`, `.venv` and local credentials:

```bash
python infra/natural-omni-500x5/transfer.py push \
  --include scripts/natural_omni \
  --include infra/natural-omni-500x5 \
  --include outputs/natural-omni-500x5-v1
```

The helper discovers this run's staging pod and uploads a tar archive through
Kubernetes TLS to pod-local disk, then extracts it using eight bounded atomic
writers and progress heartbeats. Direct streaming extraction on CephFS timed out;
see `transfer-incidents.json` for the detected and repaired staging issue. The
helper rejects traversal, paths outside the campaign, and symlinks. Explicitly
named subdirectories or files can be pushed for later code or catalog updates.
Do not upload stale local ledger/status files after cluster generation starts.
Freeze and validate all 500 source records, five seeds, and the 100-family scene
catalog before submitting the controller.

The optional `prepare-job.yaml` performs only source conversion, frame extraction,
decoding checks and manifest preparation, using 8 CPUs/16 GiB and four workers.
It has no API credential. Submit it after staging the reviewed catalog and code:

```bash
kubectl apply -f infra/natural-omni-500x5/prepare-job.yaml
kubectl logs -f job/natural-omni-500x5-v1-prepare
```

Preparation logs are retained at `../cluster-logs/prepare.log`. The runtime wraps
single-output ffmpeg commands with two decoder/encoder threads and one filter
thread, preventing each worker from independently spawning node-sized pools.

## Credential and controller

```bash
python infra/natural-omni-500x5/credentials.py
kubectl apply -f infra/natural-omni-500x5/controller-job.yaml
kubectl logs -f job/natural-omni-500x5-v1-controller
```

The credential helper uses the existing Google credential loader, holds the key
only in process memory, and submits a run-specific Kubernetes Secret through
stdin. It prints only the resource name and refuses to silently replace an
existing secret. The controller receives `GOOGLE_API_KEY` from that Secret.
Neither the key nor a secret manifest is included in the workspace or logs.

The explicit controller command is:

```bash
python -u -m scripts.natural_omni.campaign run --workers 32 \
  --root outputs/natural-omni-500x5-v1
```

The Kubernetes Job has two retry opportunities for process/node failure. Resume
behavior belongs to the campaign controller: completed request hashes must be
reused, and uncertain provider outcomes must be reconciled or recorded before
any fresh attempt. A retry must never rely on Kubernetes alone for deduplication.
Termination allows 1,500 seconds for in-flight workers, including a long source's
two consecutive video edits, to drain after the controller stops launching jobs.

## Sync results for the local gallery

```bash
python infra/natural-omni-500x5/transfer.py pull
# Download only preparation records when a full mirror is unnecessary:
python infra/natural-omni-500x5/transfer.py pull \
  --include outputs/natural-omni-500x5-v1/manifest.json \
  --include outputs/natural-omni-500x5-v1/preflight
# Optional continuous mirror; interrupt it after completion.
python infra/natural-omni-500x5/transfer.py pull --watch 60
```

Pull compares file size and whole-second modification time and transfers changed
files only. It skips temporary files and locks, preserves old attempts, and never
deletes local files. Final delivery verification must hash the selected artifacts;
the incremental transfer comparison is not an integrity certification. Pull while
the controller runs can capture partially appended event logs, which a later pull
refreshes; generated media are selected only after their completion marker and
hash have been recorded. Stop generation before the final archive snapshot.

No automatic cleanup is included. After final delivery is verified, the run's
staging job and API secret can be removed explicitly while retaining the PVC
directory for reproducibility. Never remove the shared PVC.
