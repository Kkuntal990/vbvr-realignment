# Revising frozen inputs without erasing history

`scripts.natural_omni.campaign_revision` supersedes one source's existing frozen inputs after a concrete, documented input defect. It makes no API calls and does not revise prompts, provider responses, generated media, image reviews, or source chunks. Stop and drain the controller first. The operation acquires `controller.lock` without waiting and also requires the saved state to report zero active jobs.

```sh
python -m scripts.natural_omni.campaign_revision supersede \
  --root outputs/natural-omni-500x5-v1 \
  --family G-131 --sample 00003 --revision 1 \
  --reason 'The natural reference shifts and enlarges the triangle diagram, and the source event timing is incorrect.' \
  --input-change 'Apply the measured reference geometry gate and replace event times with source-frame measurements.' \
  --evidence outputs/natural-omni-500x5-v1/preflight/geometry-audit.json
```

The evidence file must already exist, contain data, and be inside the campaign root. A concrete defect reason and an intended input correction are required; this operation is not an automatic retry mechanism. Revision numbers are explicit and consecutive.

## A stale active-job count after a completed drain

The controller can exit successfully after draining workers while its last periodic state snapshot still reports active jobs. Do not manually change the count or infer completion from an old log alone. The separate, API-free helper below requires the saved Kubernetes Job to be Complete with succeeded pods and no active/terminating pods; a matching owner-UID Pod must be Succeeded with controller exit code zero, and the actual controller log must contain `Controller drained and stopped.`. Job labels must identify this campaign's controller. It also acquires `controller.lock` without waiting and rejects a state timestamp newer than the recorded Pod exit.

First retain the actual Job JSON, matching Pod JSON and controller log inside the campaign root. Then run:

```sh
python -m scripts.natural_omni.campaign_drain \
  --root outputs/natural-omni-500x5-v1 \
  --job-status outputs/natural-omni-500x5-v1/preflight/drain/job.json \
  --pod-status outputs/natural-omni-500x5-v1/preflight/drain/pod.json \
  --controller-log outputs/natural-omni-500x5-v1/preflight/drain/controller.log
```

This creates `drain-attestations/<job-uid>/` with exact original state, Job, Pod and log bytes, their hashes, and the proposed state replacement before applying it. Only `active_jobs` and a `paused_after_controller_drain` note change. Counts, source records and the old snapshot timestamp remain unchanged. Repeated invocation is idempotent; newer activity or conflicting evidence is rejected. This attests that local controller work drained; unknown provider outcomes stay unknown. The normal input-revision command can then proceed. The helper consumes saved evidence and makes no Kubernetes or Google API calls itself.

## Archived evidence and transaction

Before marking or clearing anything, the operation creates `revisions/<family>/<sample>/revision-001/` containing:

- Exact byte copies of the current `generation-specs` and image `selections` pointers, the optional `best-of-five` pointer, and the original `campaign-state.json`.
- Exact copies of the plan and natural reference referenced by the old specification, with their original paths and hashes. A later change to the locally reviewed plan cannot erase this snapshot. The original raw Google plan stays at its original path.
- A copy and SHA256 of the defect evidence.
- An immutable `revision.json` describing the old inputs, every retained video and segment attempt, actual recorded outcomes, request/response/output hashes, and all artifact hashes.
- The exact proposed conservative replacement of `campaign-state.json`.

Snapshot files and directories are synchronized before the archive directory is atomically published. The separate `revision-001-state.json` transaction journal records applying, committed, rolled_back, or rollback_failed; the immutable archive itself is never rewritten by a retry.

The operation then creates `superseded.json` in every existing unmarked `videos/<family>/<sample>/seed-*/attempt-*` directory and every generated `segments/<family>/<sample>/seed-*/chunk-*/attempt-*` directory. Existing older supersession markers remain unchanged. The markers distinguish completed, known HTTP failure, retained unknown, and missing-request evidence; supersession never claims a provider request was cancelled. Original request and response files remain unchanged.

The Google client leaves a persistent `request.lock` in each request directory. Its presence alone does not indicate active execution. While holding the controller lock, revision preparation acquires that exact request lock without waiting, retains its bytes and hash, and records the successful inactivity check. A held request lock blocks the revision. Other unexpected temporary or lock files still require inspection and are never deleted automatically.

Only the current generation specification, selected-reference pointer, and optional best-of-five pointer are removed. The state replacement clears this source's reference, video, inventory, review and selection pointers and decrements their already recorded counts. Other source entries and the previous controller snapshot timestamp remain unchanged. `paused_for_input_revision` explicitly explains this limited update. Completed source analysis and original image/review attempts remain available.

A local failure rolls back created markers, removed pointers and the state replacement. The archive and failed transaction journal are retained. Repeating the same command resumes a partial transaction or reports an already committed revision without clearing newly created inputs. A conflicting operation using the same revision number is rejected. A rollback_failed journal needs investigation before resuming the controller.

## Applying the correction and publishing results

After supersession, apply the documented local plan correction and reference assessment policy, then resume the controller. Its readers must ignore explicitly superseded attempts; newly frozen inputs must use one reference and one plan shared by the same five seeds. The revision operation leaves existing image attempts and their raw reviews intact so the reference geometry assessment can reject unsuitable references using evidence.

Gallery v3 imports `campaign_revision.py`; deploy both modules together. It reads the small `revisions/index.json`, displays earlier videos in a collapsed **Superseded attempts — retained history** section, and excludes them from the current five candidates. The exact old plan, reference, defect evidence, prompts and provider responses remain linked. Unknown outcomes remain unknown.

Final delivery still requires exactly 2,500 current videos and their current reviews, plus 500 current selections. It rejects a superseded candidate in any current slot and verifies archived snapshots and retained attempt hashes. `retained_revision_history` lists superseded outputs separately in the final audit. The all-candidates archive includes this history and can therefore contain more than 2,500 physical MP4 files; the requested 500 source IDs and five current seeds per source are never dropped.
