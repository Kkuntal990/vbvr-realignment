# Runtime revision r4

This revision continues the same 500 original sources and seeds 101, 202, 303,
404 and 505. The target remains 2,500 current videos and 500 selections. The
100-family natural-domain catalog, generation prompts, shared reference for each
five-seed group, and original provider responses remain fixed.

## Review correction

Manual inspection found that G-131/00000 seed 303 changed the source geometry
despite receiving a passing Google review. The top row moved from approximately
y=180 to y=314–323 in the 720-pixel active scene, and the objects became much
larger. This also changed the relative sizes needed to solve the task.

A manual rejection now identifies the exact native source, natural reference and
generated video by SHA256. It records the reviewer, observation time, concrete
major or critical defects, and immutable supporting evidence. It can only reject.
It cannot certify quality or turn a failed model assessment into a pass.

The first nine manually inspected videos are all from G-131. Six have clear
defects; three have no clear hard defect in this inspection. Five exact manual
rejections cover the opening-geometry error and four unwanted text/UI outputs.
The sixth rejection is supported by the measured ring-geometry rule. This small,
single-family sample does not establish quality for the remaining families.

The original Google review remains intact. The derived assessment applies the
manual rejection alongside the existing conservative annotation-geometry checks.
Changed source or reference inputs make an old rejection inapplicable; changed or
missing supporting evidence blocks local assessment until that evidence is
repaired. Rerating the same video cannot remove a documented defect.

The controller checks this sparse evidence every 30 seconds and invalidates only
affected candidate and comparison caches. Existing source contracts, candidate
inventories, references and generated videos remain reusable. Local proof errors
do not schedule another paid Google review.

The gallery withholds stale acceptance when rejection evidence changes. Final
exports pin the active review implementation, policy and rejection evidence as
well as the candidate files. A previously built archive cannot be reused after
those dependencies change without another verification.

## Request recovery

Known HTTP failures keep the bounded r3 recovery policy. Dispatch remains limited
to four videos, three images and twelve text requests because the provider is
returning frequent capacity errors. Increasing Kubernetes CPU or GPU resources
would not address the observed remote-service delay.

The G-131/00003 seed 101 request ended with `IncompleteRead(0 bytes read)` after
606.74 seconds. Its preserved response contains no interaction ID or output.
The provider outcome remains unknown. A replacement requires a separate explicit
record, the stopped-worker evidence, and an exact request fingerprint checked
before another POST. Any possible duplicate provider work remains recorded. The
release evidence will identify whether that individual replacement was enabled;
there is no blanket replay of unknown outcomes.

## Deployment and retained history

The actual deployed r3 Python modules and operational policies are archived under
`preflight/code-archives/r3/`, with their original snapshot and content hashes.
The r3 controller drains existing requests before code is replaced. Its Job, Pod,
log, final state and signal evidence are retained.

The gallery HTTP server remains available. Its existing publisher parent can be
paused while its active child finishes, then resumed after verification: each
publish tick starts a fresh process that imports the updated code. The finisher
requires a fresh process because it retains review and delivery imports in
memory. Its previous waiting state and Job history are preserved.

Release-specific tests, code hashes, proof calibration, staging verification and
launch identities are recorded under `preflight/`. Completion still requires the
full 2,500-video coverage, independent reviews, 500 best-of-five selections, and
verified archives. A best-available selection may still be rejected for fidelity;
selection alone is not evidence that a candidate is correct.
