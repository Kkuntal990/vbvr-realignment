# Eight-day gallery service, publication p2

This publication revision moves viewing and periodic reporting into a separate credential-free Job. It preserves the staging Job, the generation controller, prior logs, registry history, and the campaign files on the existing PVC. The distinct `role=gallery` label leaves the staging Pod selector used by `transfer.py` unchanged. These files are prepared for root review; they have not been applied by the author.

The Job `natural-omni-500x5-v1-gallery-p2` has an eight-day deadline (691200 seconds), no restart on failure, no service-account token, no Google secret, and equal requests/limits of 1 CPU, 2 GiB memory and 3 GiB ephemeral storage. Namespace admission requires requests and limits to remain within a ratio of 1.2. The bootstrap creates a Pod-local runtime, then runs `campaign_gallery serve`. Kubernetes readiness performs a loopback HTTP request because the existing campaign server binds to `127.0.0.1`; a probe against the Pod IP would fail.

The HTTP root is exactly `/outputs/natural-omni/natural-omni-500x5-v1/workspace/outputs/natural-omni-500x5-v1`. It exposes the campaign gallery, media and provenance without exposing the workspace or configuration. The unchanged server supports HTTP byte ranges. The supervisor initially starts only that server. Publishing requires an explicit activation pinned to this Pod's UID and name, plus hashed evidence that the prior publisher and its child writers drained and released `publisher.lock`. An activation for another Pod cannot start its publisher.

After activation, the supervisor launches the independent `campaign_report watch` process with the campaign-local registry, a 120-second interval and a 300-second publication deadline. Watcher completion releases the publisher lock for the separate finisher; the HTTP server stays alive to serve the completed archives. A publisher failure is recorded and has at most two retries. HTTP server failure has at most three retries. A SIGTERM or lifetime expiration stops only the supervisor's own child processes, with bounded waits; it never signals the generation controller, staging processes, other gallery Pods, or local port-forwards.

Logs are separated by Pod UID under `/outputs/natural-omni/natural-omni-500x5-v1/cluster-logs/gallery-p2/POD_UID/`. Current status lives at `delivery/gallery-supervisor/POD_UID.json`; these mutable supervision files are excluded from final archives by the existing delivery filter. The supervisor does not mutate the catalog or seed the registry again.

## Reviewed migration sequence

Coordinate this handoff with the r3 staging window. Do not replace publication modules while r2 is running. Replace the waiting finisher with a fresh credential-free process during r3 as well, so its eventual final-report imports match the reviewed geometry decision code.

1. Verify hashes of the new gallery module, bootstrap, ConfigMap and Job against the authored p2 audit. Stage those files with the reviewed r3 publication modules. Preserve the p1 audit and deployment evidence.
2. Apply the new ConfigMap and Job. Do not create an activation yet. Keep the current staging server, publisher and local `8783` forward running. The new Pod must report `awaiting_explicit_activation` and must not hold `publisher.lock`.
3. Verify HTTP 200 for the index and a family page inside the new Pod, then HTTP 206 and the expected byte count for a current MP4. If browser verification is needed, create a separate temporary `127.0.0.1:8784` forward to the new Pod. Confirm only this campaign's files are served.
4. Identify the old publisher by its actual Pod, PID, start ticks, exact command and workspace. The p1 handoff created PID 8361 on staging Pod `natural-omni-500x5-v1-stage-7hfn5`; this is historical evidence, not authorization to signal an unverified PID. Archive its logs/PID evidence under campaign preflight. Stop only that verified publisher while preventing a new-child race, let any active publication child finish, and confirm the parent is no longer executing, no child writer remains, and `publisher.lock` is free. Leave the HTTP server, generation controller and forward untouched.
5. Save a factual `preflight/gallery-p2-publisher-drain.json`. Required fields are the current `run_id`, `previous_publisher_pod`, positive `previous_publisher_pid`, and Boolean `previous_publisher_stopped`, `child_writers_drained`, `publisher_lock_released`, all true. Include exact argv/start ticks, process observations and related log evidence. Never set these flags merely because a signal was sent.
6. From the shared workspace, run the offline activation command with the *new* gallery Pod's exact UID/name:

   ```sh
   /opt/omni-gallery-runtime/venv/bin/python -m scripts.natural_omni.campaign_gallery activate \
     --root outputs/natural-omni-500x5-v1 \
     --pod-uid ACTUAL_NEW_POD_UID --pod-name ACTUAL_NEW_POD_NAME \
     --drain-evidence preflight/gallery-p2-publisher-drain.json
   ```

   This writes `preflight/gallery-p2-activation.json` once, preserving its evidence hash. Repeating the same operation is idempotent; conflicting activation is rejected. The supervisor checks the activation and lock before it starts publishing.
7. Verify the new publisher's exact command and status, a successful tick with no errors, unchanged catalog SHA and reserved domains, and preservation of all prior domain usage event IDs. Confirm the generation controller is unchanged. Verify HTTP and Range responses again.
8. Only after these checks, move the local `127.0.0.1:8783` forward to the verified new Pod. Stop only the temporary forward that was created for this migration. Preserve the original staging Job, server and logs for transfer work and rollback evidence. Record the new Pod UID, publisher PID, hashes, registry audit and HTTP tests in a separate preflight deployment record.

Before step 4, a failed new server causes no viewing or publishing change. After activation, rollback requires draining the new publisher before restarting any old watcher; the shared lock must be free and all writers accounted for. Keep a functioning HTTP server and forward available throughout. An immutable activation is not rewritten to authorize a different Pod. A future replacement needs a separately reviewed publication revision or handoff record. Do not label an interrupted request or unknown provider outcome as cancelled.

The eight-day deadline is a viewing service lifetime, not a guarantee that generation finishes within it. Media and archives remain on the PVC after the Job exits. The finisher still requires exactly 2500 current candidates and 500 current selections, separately from retained superseded history, and does not certify every selected video as correct.

## Validation

Local tests cover idempotent and evidence-pinned activation, refusal when a publisher lock is busy or drain evidence is incomplete, path/Pod identity validation, duplicate supervisor isolation, real HTTP Range 206 after successful and failed publisher exits, server-only behavior alongside an active old publisher, cleanup preserving an unrelated process, archive exclusion of mutable supervisor status, and the Job's resources, lifetime, bootstrap and lack of credentials. No production deployment or port-forward migration is performed by these tests.
