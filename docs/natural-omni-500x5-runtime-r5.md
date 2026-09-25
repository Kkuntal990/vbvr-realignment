# Five-key campaign resume

The existing `natural-omni-500x5-v1` campaign resumed on September 15, 2026
(September 16 UTC) using its original 500 sources and seeds 101, 202, 303,
404 and 505. The last r4 scan reported 648 videos and 111 selections; the
controller rescans the drained workers' outputs before scheduling more work.

Live verification at approximately 02:30 UTC confirmed **654/2,500 videos**,
112 selections and 14 active jobs. Two additional r4 videos were recovered
during the scan, then four new videos completed under r5. Twenty new requests
were distributed across all five keys (7, 5, 4, 2 and 2 requests by key in the
observation); no HTTP errors were recorded. The first new video's checksum and
saved media verification were checked, and the frozen manifest is unchanged.
These are launch-verification counts, not the final campaign totals. Evidence
is retained in `preflight/keypool-r5-live-verification.json`.

The controller is Kubernetes Job `natural-omni-500x5-v1-controller-r5` in
context `nautilus`, namespace `svcl-self-improve`. Its mounted key pool contains
the five tested credentials, `key-01` through `key-05`. The original credential
is retained for resuming legacy interactions. New requests use the existing
deterministic pool routing, while completed identical requests reuse their
saved artifacts. The five keys have unknown project IDs, so the routing does
not assume five independent quota allocations.

The previous controller exited successfully after draining. Its state and
history are retained under `preflight/keypool-r5-handoff/`. The deployed r4
modules were archived under `preflight/code-archives/r4-before-keypool-r5/`
before replacing only `client.py` and adding `credentials.py`. Runtime checks
confirmed that the pool Secret matches the tested local keys, all five labels
are available inside the new controller, and the legacy credential remains
configured. Focused client, credential, controller and finisher tests passed:
121 tests. The frozen catalog, inputs, prompts and operational retry limits
were retained.

The gallery publisher has resumed, and the gallery responds at
<http://127.0.0.1:8783/> while the existing port forward is connected.
Job `natural-omni-500x5-v1-finisher-r5` waits for complete coverage before
packaging. Neither job depends on the local terminal remaining open.

The r4 state also retained 51 blocked work items: 8 exhausted authentication
recoveries, 25 exhausted HTTP retries, 15 uncertain transport outcomes, 2
responses without image output, and 1 exhausted review-validation retry.
Those records are preserved; a restart does not erase retry history or
automatically repeat ambiguous requests. They can prevent full coverage even
as the remaining runnable work progresses. Generated-video counts are not a
fidelity certification.

Monitor the live run:

```sh
kubectl --context nautilus -n svcl-self-improve logs -f \
  job/natural-omni-500x5-v1-controller-r5
kubectl --context nautilus -n svcl-self-improve get jobs,pods \
  -l run=natural-omni-500x5-v1
```

Persistent state remains at
`/outputs/natural-omni/natural-omni-500x5-v1/workspace/outputs/natural-omni-500x5-v1`.
See `preflight/keypool-r5-deployment.json` for the launch record and
`preflight/keypool-r5-handoff/launched/progress.json` in the local worktree for
the most recent resume-verification observation; that observation is a
snapshot, not a continuously maintained monitor.
