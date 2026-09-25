# Manual-veto rollout compatibility

The current gallery publisher parent can remain alive. Comparison against the actual deployed r3 source confirms unchanged function source/AST for `watch`, `_bounded_publish`, the status-writing helpers and CLI dispatch. The cached `campaign_finisher.completion` / `lock_free` and `campaign_delivery.validate_coverage` functions are also unchanged. Their role is structural readiness, not acceptance. Each publication tick launches a fresh Python process with `-m scripts.natural_omni.campaign_report publish`, so after a verified bundle transition that child imports gallery v6 and the current manual-veto policy. The old parent performs no candidate acceptance calculation.

The comparison record is `natural-omni-500x5-veto-rollout-compatibility.json`. Both versions were parsed with the same local Python for semantic comparison: `ast.dump` serialization differs across the local and Pod Python versions and must not be compared directly. The original deployed archive is retained separately at `preflight/code-archives/r3/deployed-code.tar.gz`, SHA256 `1acb2142b2d691644288a73bb977357afb4a59d43987b0b820329c09fcda2302`.

## Publisher transition

Keep gallery Pod `natural-omni-500x5-v1-gallery-p2-kpgsd`, UID `4654877d-41e8-4cfa-81d5-25f82499c580`, its supervisor PID1, HTTP server PID7394, publisher PID7811 and local port-forward PID9471. Those PIDs are observations and must be revalidated against exact command/start ticks immediately before any signal. Preserve the existing UID-bound activation; do not rewrite or replay it to restart a process.

Wait until the controller and its workers have drained so no worker imports a partly staged review bundle. Only at that coordinated boundary, verify the publisher's exact command and identity, record its process/status/log evidence and registry hash, then send SIGSTOP to the publisher parent alone. This prevents a new publish child from starting during staging. Let any already running publication child finish naturally and confirm there are no live child writers and that `gallery.lock` and the registry lock are free. The parent continues holding `publisher.lock`. Use a bounded observation window no longer than 60 seconds; if a child does not drain, SIGCONT the same verified parent and defer staging. Do not kill a child to accelerate the handoff.

Stage the complete approved review/publication bundle and policy/proof files with atomic file replacement, then verify its full hashes before sending SIGCONT to the same parent. Its next child loads v6 while the parent retains the unchanged lifecycle code. Verify a successful v6 tick, current manual rejection evidence, preserved registry events, the unchanged parent/server identities, and HTTP200/Range206 on the same viewing URL.

Do not send SIGTERM to this publisher for an ordinary code transition. A signalled watcher returns status `stopped` with process exit zero, and the supervisor intentionally treats a zero-exit publisher as terminal while keeping the HTTP server alive. Replaying the existing immutable activation does not clear that terminal state. A publisher replacement would therefore require a separate reviewed lifecycle action; it is unnecessary for this compatible revision.

The unchanged completion trigger still requires exact current state coverage, a stopped controller and a successful publication tick, then releases `publisher.lock` for delivery. Root must refresh affected derived decisions/selections and their state pointers during the reviewed rollout. The trigger is not a substitute for the new finisher's strict acceptance/provenance validation.

## Finisher transition

Replace the waiting r3 finisher because its in-memory `archive_record` lacks review-policy/manual-evidence freshness and its `final_report` function retains an imported v5 `report` reference. A fresh package subprocess alone does not fix those two cached paths.

The observed current Pod is `natural-omni-500x5-v1-finisher-r3-mvrt2`, UID `d7e9f0a1-725d-4fc8-84b8-b54fabd41227`. Before stopping it, preserve the Job/Pod JSON, current status, exact PID/command/start ticks, log bytes and finisher-lock observations under a new `preflight/finisher-r3-r4-handoff/` directory. Require status `waiting` and verify there is no packaging child. Send SIGTERM only to that verified finisher process, then confirm exit130, status `stopped` / `signal` and a released `delivery/finisher.lock`. Record this as expected controlled shutdown, not a packaging failure. Preserve both old p1 and r3 Jobs and all their logs.

The new `infra/natural-omni-500x5/finisher-r4-job.yaml` creates a distinct Job `natural-omni-500x5-v1-finisher-r4`. It reuses the unchanged p1 bootstrap ConfigMap, pinned image, shared PVC and no-credential runtime, with equal requests/limits of4CPU/8Gi and the existing seven-day deadline. Only the Job name and revision labels differ from r3. Apply it only after the approved r4 bundle has been staged and verified. It imports finisher v2, gallery v6 and delivery v3 in a new process; while coverage is incomplete it makes no API requests and creates no partial archive.

No staging, publisher pause, server/forward change or Job apply is performed by this compatibility audit. The separately authorized finisher handoff is recorded in its own preflight evidence, rather than retroactively changing finished r3 records.
