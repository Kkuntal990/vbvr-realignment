# Google natural-video smoke

## Complete-scene retry with VACE-style prompts

`whole_scene` restores complete first-frame image editing and sends the original
abstract video to Omni. It preserves the two-arm comparison (abstract reference
versus natural reference). No material plates or local scene composites enter
these requests. See the [historical prompt audit](../../docs/natural-omni-vace-prompt-audit.md).

```bash
python -m scripts.natural_omni.whole_scene prepare
python -m scripts.natural_omni.whole_scene images --count 1
python -m scripts.natural_omni.whole_scene images --attempt 2 --count 4 \
  --image-model gemini-3.1-flash-image
python -m scripts.natural_omni.whole_scene review
# Inspect the complete images; record accepted_for_smoke + path + sha256
# for each usable family in reference_review.json. Reject unusable images.
python -m scripts.natural_omni.whole_scene videos
python -m scripts.natural_omni.whole_scene audit
python -m scripts.natural_omni.detailed_report --root outputs/natural-omni-whole-scene
```

These commands describe a fresh run, not automatic retries of failed requests.
Use a new attempt number after reviewing an API error; completed identical
requests resume without another generation. `--families`, `--arms` and
`--workers` bound subsets and concurrency. `--correction <file>` adds explicit
image correction instructions in a new attempt. The shared reservation ceiling
is $50, using the existing per-request allowances; it is not a provider billing
limit or invoice. Natural-video submission requires a manually accepted reference
with an unchanged checksum. VLM candidate scores and video reviews are advisory:
the VLM can miss obvious geometric errors, so its selection does not automatically
authorize a reference. Realism and fidelity are separate review decisions.

The [VIPE revision](../../docs/natural-omni-vipe-revision.md) records the next
construction plan and a completed two-call O-17 input-role probe. The probe
changes only the reference declaration; the experimental combined first-frame
and video-source role is not treated as a supported motion lock. Reproduce with
`python -m scripts.natural_omni.role_probe prepare`, then `generate --role reference`
and `generate --role first_frame`. It reuses prior inputs and has a separate $4
reservation ceiling. `spotlight_audit` compares all decoded frames, using numpy
and opencv-python in addition to the runner dependencies. The proposed strict
candidate selection and natural motion-guide construction are not implemented yet.

The follow-up comparison uses **two references with the same abstract video**:
the original abstract first frame versus its naturalized image edit. Its prompts
specify initial state, intermediate events and final picture for each fixture.
See [prompt research](../../docs/natural-omni-detailed-prompting.md) and
[executed results](../../docs/natural-omni-detailed-results.md).

```bash
python -m scripts.natural_omni.detailed prepare
python -m scripts.natural_omni.detailed images
# Inspect stills and record the chosen reference for each family.
python -m scripts.natural_omni.detailed videos
python -m scripts.natural_omni.detailed_report
python -m http.server 8768 --bind 127.0.0.1 --directory outputs/natural-omni-detailed
```

These commands describe a fresh follow-up run after the original smoke inputs
have been prepared. The completed run uses spotlight video attempt 02; resuming
that pair requires `videos --families O-17 --attempt 2`. Changed prompts require
a new attempt number. Do not run `prepare` over an existing experiment because
it writes the prompt files. In this comparison, `reference_review.json` is keyed
directly by family, with `decision`, `path`, `sha256` and `note` for each chosen
image. `video_review.json` is keyed by family and reference arm, with `decision`
and `note`. This runner has a separate $30 reservation ceiling. Its gallery has
two separate players per family and validates identical abstract-video hashes,
one reference image per request, full decoding and byte-identical delivery copies.

## Original A/C/C0 smoke

Five existing diagnostic items: G-12/solar_farm, O-15/billiards_table,
O-17/watercolour_paper, O-18/aquarium_tank, O-39/corn_maze. These are smoke
fixtures, not a representative sample of the full VBVR test set.

The runner uses the Google Interactions REST API with `gemini-3-pro-image` for
first-frame edits and `gemini-omni-1.1-flash` for video edits. It loads
`GOOGLE_API_KEY`, `GEMINI_API_KEY`, or `~/.config/gemini.key` in memory.
Requirements: Python 3.10+, Pillow, and ffmpeg/ffprobe on PATH. The existing
project virtualenv can be used from this worktree; no new model weights are needed.

```bash
python -m scripts.natural_omni.smoke prepare --assets ../vbvr-realignment/outputs
python -m scripts.natural_omni.smoke images --attempt 2
# Inspect the stills and write reference_review.json before the next stage.
python -m scripts.natural_omni.smoke videos --attempt 3
python -m scripts.natural_omni.report
python -m http.server 8767 --bind 127.0.0.1 --directory outputs/natural-omni-smoke
```

Open `http://127.0.0.1:8767/` or the generated `index.html`. The gallery keeps
full raw MP4s, input videos, edited references, prompts, timing measurements and
review notes together. Browser playback controls are a viewing aid; they do not
provide frame-exact synchronization. The report also fully decodes every output
and creates four-timestamp source/output contact sheets.

## Inputs and comparisons

Preparation requires both `param_hash` and the complete `parameters` dictionary
to match between source domains. The exact five source paths and hashes are
recorded in `manifest.json`. The O-39 historical Arm C reference was recovered
from the cluster into `outputs/natural-omni-smoke/cache/o39-armc`; its original
PVC path is `/outputs/theme-smoke/natural-realism-pilot/paired/reference/O-39/00/variants/corn_maze`.
Other inputs are under the existing local `theme-smoke/probe-v2` and
`natural-realism-gallery` output trees.

- **A:** abstract video plus its edited first frame. The existing natural frame
  supplies an additional material/style reference to the still editor.
- **C:** Arm C video plus a separately edited Arm C first frame.
- **C0:** the same Arm C video with no image reference.

A and C use different spatial framing, so their respective anchors must follow
their own source. A versus C compares the complete workflows. C versus C0 is
the reference-image ablation. One stochastic output per arm cannot establish a
reliable winner.

Source clips retain their complete native 16-fps presentation clock and are
letterboxed to 1280×720 without cropping. Reference images use the same transform.
The API accepts the source video and reference image together, assigned with
`[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1]`.
For `task=edit`, **omit duration and aspect_ratio from response_format**: the live
endpoint rejects both. Geometry and duration come from the source. Image output
must request JPEG; the live endpoint rejected PNG. The raw JPEG is preserved and
a PNG copy is made for subsequent requests.

## Review, retries, and billing

Review is a recorded local decision, not an interactive permission step. A
`reference_review.json` entry has this form:

```json
{
  "O-15": {
    "A": {
      "decision": "diagnostic_only",
      "path": "images/O-15/A/attempt-02/image.png",
      "sha256": "SHA256_OF_REVIEWED_PNG",
      "reviewer": "reviewer name",
      "note": "Observed changes and unresolved fidelity concerns"
    }
  }
}
```

`accepted_for_smoke` allows a reviewed candidate into the experiment but does
not certify task equivalence. `diagnostic_only` explicitly permits observing a
known imperfect reference. Any other decision stops that arm before billing.
Reference checksums must still match. Use `--families`, `--arms`, `--attempt`,
and `--correction` to run a bounded subset or document a still retry. Exact
requests are saved without media bytes or credentials.

Completed requests resume from disk with a checksum check. Interrupted requests
with an interaction ID resume by GET; an interrupted POST with no ID refuses to
submit again automatically. Inspect the saved error and select a new attempt
after resolving it. Distinct attempts may run concurrently; a ledger lock
serializes reservations and an attempt lock prevents duplicate submissions.

The default $60 reservation ceiling allocates $0.50 per image request and $2.00
per video request, including rejected attempts. This is a conservative request
budget, **not a Google billing limit or invoice**. Responses preserve the returned
token usage for accounting. No automatic generation retries are enabled.

Semantic notes belong in `video_review.json`, indexed by family and arm, with
`semantic_decision`, `note`, and optionally `review_method`. Missing notes display
as unreviewed. Duration/decode checks alone never establish benchmark validity.
Rejected first-frame candidates and API errors remain in their attempt directories.

```bash
python -m pytest tests/natural_omni -q
ruff check scripts/natural_omni tests/natural_omni
```

## Source-controlled natural draft pilot

The [implementation and results](../../docs/natural-omni-groundtruth-results.md)
cover the five pinned fixtures. `groundtruth_state` extracts native masks and
state clocks; `groundtruth_assets` generates Google material candidates;
`groundtruth_review` selects them through a Google VLM with explicit rejection;
`groundtruth_render` assembles the drafts and optionally calls Omni polishing;
`groundtruth_validate` checks every native draft/raw output frame; and
`groundtruth_report` creates two separate players per family.

This pilot needs OpenCV, NumPy, Pillow and ffmpeg/ffprobe in addition to the
existing Python environment. Its default output root is
`outputs/natural-omni-groundtruth`. Google image assets plus local compositing
are explicitly labeled in the gallery. The raw video edit is a diagnostic
candidate until its intermediate states and ending are checked. The default $35 ledger
ceiling includes failed requests (`polish --budget` allows an explicit override); text reviews reserve $0.25 and retain the same
resume, credential-handling and duplicate-request protections as media requests.
