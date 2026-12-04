# Running the generated-video verifier

Implementation: `src/think_gen/verification/`, protocol `video-acceptance-v2.1`.
This implements a provisional run of [the acceptance proposal](generated-video-acceptance-criteria.md).

Install and run from the repository root:

```bash
uv sync --extra verification --extra dev
uv run python -m think_gen.verification \
  --manifest outputs/omni-week-gallery/manifest.json \
  --output outputs/analysis/video-acceptance-new \
  --judge gemini --workers 6
```

`--judge none` performs complete technical inspection (and supported local endpoint measurements)
and leaves semantic/quality decisions
unresolved. The default model is the project's existing `gemini-3.1-pro-preview`. It reads
the existing `GEMINI_API_KEY`/`GOOGLE_API_KEY` or `~/.config/gemini.key` in memory. It makes
three distinct text/JSON requests per supported candidate and generates no new candidate videos.
Requests go to Google's existing Interactions endpoint with `store: false`; video evidence
and references are sent to that service. Credentials are never logged or persisted.

The first call inventories objects in the candidate's first and actual last images. It
receives no expected counts, source answer, generation prompt, or video narrative. Count
predicates are then compared in Python; extra objects and an off-goal endpoint can veto
an otherwise positive reference judge. The second call receives the candidate video and
first/terminal frames, describes events, and rates clarity, appearance, temporal consistency,
and motion. The third call compares the reference and candidate against the frozen contract,
with the separate image inventory. Generation prompts, old gallery judgments, and the video
observer's narrative are excluded from the comparison. Permitted role substitutions are
specified by the protocol, without importing the prompt's intended event times or answer.

This separation was added after inspecting an initial false PASS: gallery clip 008 actually
starts with two robots and seven papers, and its final robot is above the goal. The first
judge had copied the intended three-reward story and declared the endpoint correct. The
original run is retained as a superseded diagnostic, not an acceptance result. Image-only
inventories are still model observations and can be wrong; the additional stage reduces a
specific failure mode without establishing calibrated accuracy.

Video sampling is explicitly requested at the lower of the native FPS and `--fps` (default
30). All decoded frames are checked locally, and the actual last decoded image is separately
supplied to the video observation and comparison stages. A sampled VLM remains an imperfect motion observer; native
FPS input does not establish exact perception or human agreement. The API's explicit FPS
field follows the [Google video-understanding documentation](https://ai.google.dev/gemini-api/docs/video-understanding).

The frozen pilot contracts cover G-12, O-15, O-17, O-18, O-39, and G-21. They are scoped
to the current source fixtures, not arbitrary new samples. The source files, metadata,
original task prompts, code, manifest, and model configuration are hashed. The G-21 clip
in the gallery has an old `O-17` display filename; the correct manifest family drives
evaluation. Missing sources or unsupported families cannot silently receive PASS.

The actual source prompts resolve two important details: O-15 requires **six bounces and
a stop**, not a fixed number of seconds; G-12 requires a **shortest** collection path. The
O-39 contract accepts a continuously demonstrated legal agent route as an alternative to
accumulating abstract path dots. The same rule applies to every candidate in that family.

Three families have additional deterministic numeric tests:

| Family | Measurement | Pilot decision |
|---|---|---|
| O-15 | Unique green-ball centroid in a square overhead viewport; known black side bars removed | Within one source ball radius of the reference endpoint, with a 0.005-scene-width guard band; ambiguity or unstable endpoint → REVIEW |
| O-17 | Median sRGB/D65 CIEDE2000 in the central ellipse of a candidate-only observed result box, on three terminal images | All values ≤5 → PASS; all >7 → FAIL; near threshold, heterogeneous region, or changing measurement → REVIEW |
| O-18 | Fit an isolated chromatic refracted line inside an independently observed box in a horizontal-interface overhead view | Angle error ≤2.5° → PASS; >3.5° → FAIL; intermediate values, weak line fit or unsupported projection → REVIEW |

The position/color/angle methods record their assumptions and raw measurements. Available
local measurements are computed even if a model request fails; missing object/ray localization
causes REVIEW instead of an invented measurement. A box
proposal or apparent overhead view can be wrong, so these are still provisional detector
outputs. The red-ray mask excludes orange/brown wood tones; a synthetic wood-background regression
check guards that separation. Orange rays and white caustics remain unsupported and require
review. The color method does not search for whichever pixels happen to match the target.
It uses no target-dependent white balance. Gray targets use the full color difference,
not hue. Dense trajectory equality, fixed timing, and whole-frame SSIM are not acceptance
requirements. Grid cell/position and event checks remain qualitative VLM judgments;
the proposed 0.2-cell numeric measurement is **not yet implemented** for G-12/O-39. A separate
mandatory `path_certificate` gate therefore returns REVIEW for those generated clips until
a calibrated cell tracker and logical route validation are available. The exception is a
control byte-identical to its pinned source. A model's unsupported assertion that it saw
22 steps or a legal maze path cannot produce a PASS.

Every mandatory gate must pass, and every quality score must be ≥4. Any mandatory FAIL or
quality score ≤2 yields FAIL. Missing evidence, malformed judge output, measurement
ambiguity, or quality score 3 yields REVIEW unless another check clearly fails. API failure
is distinct from semantic failure. `release_certified` remains false: these results have
not undergone independent human precision/recall calibration.

Outputs include `run.json`, an exact implementation snapshot, the frozen input manifest and contracts, `results.json`,
`results.csv`, `summary.json`, and a linked `report.md`. Each item retains complete decode
facts, a contact sheet, the first frame, three actual terminal frames, candidate-only
image inventories and video observations, semantic decisions, numeric evidence, sanitized API requests, provider
responses, usage, and model identifiers. Treat the 72-video selected gallery as a cohort,
not as every raw generation attempt; do not interpret its pass fraction as a generator's
unfiltered success rate.

Successful exact API requests resume from a content-addressed cache. A run with changed
code, inputs, contracts, or settings requires a new output directory. Transient HTTP 429/5xx and network failures default to at most three attempts per exact request,
with brief backoff; attempt counts survive resumes and each failure is retained. Read
timeouts may have completed at the provider and are explicitly recorded as uncertain.
A crash leaving a request in-flight is not silently resubmitted. Other errors and exhausted
retries remain visible. Reusing the same
successful evidence in a new report requires explicitly copying its per-item `api/` cache;
the request fingerprint still verifies that the model, media, and prompt match.

Reproduce the control suite:

```bash
uv run python scripts/eval/make_video_acceptance_controls.py \
  --output outputs/analysis/video-acceptance-controls/input
uv run python -m think_gen.verification \
  --manifest outputs/analysis/video-acceptance-controls/input/manifest.json \
  --output outputs/analysis/video-acceptance-controls/run --judge gemini --workers 4
uv run pytest tests/test_video_verification.py -q
```

The original O-15/O-17 sequences and a 25% slower valid O-17 sequence should pass their
semantic and numeric checks. The wrong-color O-17 control should fail the numeric color
check. These controls are deliberately abstract and should fail the natural-appearance
floor; their overall FAIL is expected. They validate a narrow set of instrument behaviors,
not natural-domain accepted-set precision. Independent human labeling and a broader set
of natural positive/negative controls remain necessary before automatic release filtering.

The quality rubric and color/angle/position cutoffs are proposed operating rules, not
thresholds certified by the cited literature. VBench, DOVER, and learned perceptual metrics
are discussed in the research proposal but are not silently substituted for this rubric;
this implementation does not run those pretrained benchmark models.

Reproduction from a saved run uses its exact code snapshot (including the original report
format) rather than whichever implementation is currently in the working tree:

```bash
PYTHONPATH=outputs/analysis/RUN/implementation .venv/bin/python -m think_gen.verification \
  --manifest outputs/omni-week-gallery/manifest.json \
  --output outputs/analysis/RUN --judge gemini --workers 8
```

Use the original run's model, FPS, selected IDs, and `--api-attempts` value. A changed selection has a distinct
run hash. Successful cached requests are reused; retry budgets do not reset on resume.

After a recorded outage, `--api-attempts 6` explicitly permits up to six lifetime attempts
for a request in its retained cache. Use a fresh output directory and carry forward the
full cache so earlier attempts still count. This is the recovery configuration used by
`outputs/analysis/video-acceptance-20260910-final`; it does not reset earlier attempts.
On macOS, wrapping a long run with `caffeinate -i` prevents idle sleep while it executes.
