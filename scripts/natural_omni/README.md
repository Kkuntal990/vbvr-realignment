# Google natural-video smoke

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
