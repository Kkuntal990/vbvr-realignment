# Runtime revision r3

This revision continues the same 500 original sources and five seeds per source.
The family catalog, selected generation inputs and existing provider artifacts
remain fixed. It addresses operational failures and a demonstrated review error;
it is not a claim that the 2,500-video campaign has finished.

## Observed problems

The r2 controller saw successful requests interspersed with Google HTTP 500/504
capacity errors and HTTP 401 authentication rejections. The configured credential
was checked without exposing its value. It was already the newer authentication
key type, and later requests using the same key and requested model succeeded.
Those observations support carefully bounded recovery from individual rejections;
they do not establish Google's internal cause or justify retrying every 401.

The local image worker also terminated one synchronous request after 600 seconds,
before the client's 1,200-second socket deadline. The preserved result for
`images/G-134/00000/attempt-02` contains no interaction ID or output. Its provider
outcome remains unknown. The earlier produced reference failed both provider and
measured geometry reviews, so it cannot fill the missing reference slot.

Manual inspection of the first three current G-131/00003 videos found another
false acceptance. Seed 303's selection ring was approximately 29% too large and
2.8 times the source stroke thickness, despite a high provider rating. Seed 404
preserved the measured final ring dimensions; seed 505 displayed unwanted text and
was already rejected. These observations motivate a narrow measured veto, not a
general claim that image measurements can judge every family.

## Operational changes

- A run-local retry policy permits at most 12 known HTTP attempts per current
  input lineage, with persisted exponential cooldowns capped at 900 seconds.
  Produced-reference quality attempts and invalid-review allowances stay at three.
- An isolated 401 retry requires a one-use, hash-pinned grant. Automatic grants
  additionally require a successful request for the same requested model that
  started after the failed request finished and was observed by the current
  controller. At most three such recoveries are allowed per current input lineage,
  within the overall allowance. Persistent authentication failures remain blocked.
- One separately reviewed replacement is authorized for the exact unresolved
  G-134/00000 image attempt. Its evidence must establish that the previous worker
  stopped. The parent stays unknown, possible duplicate provider work is recorded,
  and the next attempt must reconstruct the same request. This is not a general
  automatic retry rule for unknown outcomes.
- Future ordinary workers have a 1,350-second local bound. Each sequential long
  video segment has 1,300 seconds, and the two-segment worker has 2,700 seconds.
  Kubernetes grants 2,850 seconds for shutdown. These bounds leave time for the
  client's existing socket deadline and local processing; they do not promise
  cancellation of server-side work.
- Failed responses retain nonsecret HTTP diagnostics and completion timestamps.
  Explicit replacement requests must match the approved fingerprint before
  credentials are loaded, reservations are recorded or a POST is attempted.

The initial r3 dispatch limits are four videos, three images and twelve text
requests in flight. Later concurrency changes are logged separately and do not
change any frozen model request.

## Derived review evidence

The annotation geometry gate is limited to vetted G-131/G-134 source measurements
and confidently measurable corresponding candidate rings. Unsupported and
ambiguous measurements abstain. Original provider reviews remain intact; separate
derived assessments pin the source, video, review and measurement policy. The
selection, gallery and final verifier must use the effective decision so that a
retained historical acceptance cannot override a measured veto.

This local assessment does not change the source-contract or candidate-inventory
protocol. Existing valid provider comparisons may be republished locally when only
the derived acceptance evidence changes.

## Reservations and delivery

The run-local internal request allowance is 15,000 reservation units. The original
manifest's 9,000-unit allowance and all historical ledger entries are preserved.
Flat reservations of 2 per video, 0.50 per image and 0.25 per text request include
failed requests. They are neither actual Google charges nor a financial spend cap.
The output-only video estimate remains $1,106.44; images, inputs, review, thinking
and retries are excluded. Actual provider usage stays in each response record.

The credential-free gallery and finisher run separately from the controller.
Final packaging requires 2,500 current videos, complete review coverage and 500
current selections, then verifies hashes, full decoding and archive integrity.
Rejected best-available videos remain clearly labelled. Superseded earlier output
is retained as history and does not count toward the 2,500 current videos.

Deployment is recorded in `preflight/amendment-002.json` and
`preflight/code-at-resume-r3.json` after tests, a complete r2 drain and remote
hash verification. Earlier launch and r2 snapshots remain unchanged.
