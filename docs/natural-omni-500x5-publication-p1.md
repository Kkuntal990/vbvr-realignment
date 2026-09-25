# Publication revision p1: automatic final delivery

This revision changes only reporting and delivery. Generation, reviewer protocols, the catalog and launch snapshots remain unchanged. It does not deploy itself or change a running process.

The independent publisher continues rendering the live gallery during generation. Gallery v4 checks complete coverage and a released controller lock both before and after a successful publication tick. If the same complete manifest/state is present throughout that tick, the publisher exits and releases `publisher.lock`. Its HTTP server and local port-forward are separate processes and remain running. `--keep-watching-complete` disables this handoff and should not be used with the finisher.

A separate credential-free finisher waits for:

- All 500 original source IDs across 100 families and the same five seeds.
- Exactly 2,500 current videos, 2,500 inventories, 2,500 candidate reviews and 500 current selections, with all required per-source pointers present.
- Zero saved active jobs, a released controller lock, and the publisher's released lock.

These are readiness conditions. The existing strict packager then independently validates all current inputs, candidate/review hashes, full video decoding, segment assembly and retained revision history before making archives. Superseded outputs stay in the retained history and do not count toward the 2,500 current candidates. Quality rejection does not erase a best-available selection.

## Runtime

```sh
python -m scripts.natural_omni.campaign_finisher wait \
  --root outputs/natural-omni-500x5-v1 --workers 4 \
  --interval 120 --package-timeout 21600
```

The process makes no Google or Kubernetes API calls. Its exclusive `delivery/finisher.lock` prevents two finishers from acting on the same campaign. Incomplete coverage and live controller/publisher locks cause it to keep waiting, without stopping another process or altering campaign state. A completed current export is reusable only if its manifest/state pins, archive hashes and ZIP integrity still match.

Packaging runs in a separate process group with a six-hour deadline. A finisher stop or timeout terminates only that child group and its FFmpeg children. It never signals the generation controller, gallery server, port-forward, or an unrelated publisher. A verification or packaging failure exits nonzero and retains its diagnostic log. Automatic retries are disabled in the Job so a failed integrity check is not repeatedly hidden behind new attempts; after fixing the cause, the same command can reuse valid decode evidence and completed archives.

The process records progress in `delivery/finisher-status.json`, phase events in `delivery/finisher-events.jsonl`, and actual package output in `delivery/package-attempt-001.log` and subsequent attempt logs. These mutable publication files are excluded from the all-candidates archive. Logs persist on the campaign PVC.

After successful packaging, the finisher renders the gallery again. The index exposes the actual `delivery/selected-500.zip` and `delivery/all-2500.zip` files, their hash/CRC records and the acceptance manifest. Archive metadata is pinned to the current manifest and controller state. Missing, mismatched, or failed-delivery archives are not advertised as current downloads. Failures appear in the index with links to status and the retained log. The page states how many best-available videos passed automated acceptance; it never claims every generated video is correct or benchmark-certified.

## Reviewed Kubernetes artifacts

- `infra/natural-omni-500x5/finisher-bootstrap.sh`
- `infra/natural-omni-500x5/finisher-configmap.yaml`
- `infra/natural-omni-500x5/finisher-job.yaml`

The finisher uses the existing persistent output volume, a pod-local Python environment, four CPU workers and 8 GiB memory. Requests equal limits because the namespace restricts their ratio. It mounts no Google secret, disables service-account token mounting, and has no permission-dependent controller or Job-creation logic. The Job waits for at most seven days including delivery. It intentionally reserves those fixed resources while waiting; this avoids needing a credentialed poller to create a later compute Job.

The actual campaign root on the cluster is:

```text
/outputs/natural-omni/natural-omni-500x5-v1/workspace/outputs/natural-omni-500x5-v1
```

Root must synchronize these steps before deployment:

1. Stage and hash-check the new finisher, gallery v4 and delivery modules, plus their existing revision-module dependency. Record this publication revision separately from the frozen generation/reviewer snapshots.
2. Gracefully restart only the independent publisher with gallery v4's completion handoff enabled. Preserve its campaign-local usage registry and leave the HTTP server and port-forward running.
3. Review and apply the separate finisher ConfigMap and Job. Their names are `natural-omni-500x5-v1-finisher-p1`; they do not replace the original controller or staging Job.
4. Confirm the finisher reports waiting while generation is incomplete and the live gallery still serves media. Final archives are available through that same HTTP root and remain on the PVC; no automatic download to the user's machine is attempted.

The existing staging/gallery Job has its own roughly 48-hour lifetime. This publication revision does not extend that Job or its bootstrap sleep; its serving lifetime must be managed separately if the campaign outlasts it.
