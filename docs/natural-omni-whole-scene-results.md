# Whole-scene Google natural-video experiment

2026-09-07. Branch `natural-omni-v2v-codex`.

**9 of 10 requested videos delivered.**
[Local gallery](http://127.0.0.1:8771/) has separate players, downloads, supplied
first frames, exact video prompts, review notes and shared-time comparisons.
Artifacts: `outputs/natural-omni-whole-scene/`.

The complete-scene references improve photographic coherence over the previous
material-compositor pilot. The generated videos still contain task errors.
None is certified here as a correct natural benchmark twin. These are five fixed
smoke fixtures, not a transfer of the full abstract test set.

## What was changed

The [recovered VACE prompts](natural-omni-vace-prompt-audit.md) now guide both
stages. Image prompts describe complete photographed environments, explicit
object substitutions, shared lighting, scale and contact shadows. The video
prompts describe the photographic scene, controlled action and final state.
They no longer restrict the model to improving material detail on a locally
assembled draft.

Both arms receive the same complete original abstract video. Arm 1 receives its
abstract first frame; arm 2 receives a reviewed whole-scene Google image edit.
Requests use the documented source/reference roles in the
[Google Omni guide](https://ai.google.dev/gemini-api/docs/omni).
Only spatial letterboxing is applied before upload; original source timestamps
are preserved. Outputs are unmodified Google videos, with byte-identical MP4
delivery copies. Reference-image input is not a hard first-frame/motion lock.

The image generation and editing requests use Google's APIs, including complete
scene descriptions and explicit edits following the
[Google image guide](https://ai.google.dev/gemini-api/docs/image-generation).
The standard Interactions client preserves sanitized requests, input/output
hashes, model usage and failures. One separate generateContent image probe also
failed with a provider high-demand error; it produced no image.

## Reference selection and provenance

| Family | Selected first frame | Review |
|---|---|---|
| G-12 | Flash whole-scene attempt06, then Google robot-size repair attempt09 | Grid and three components retained; enlarged robot reduced without local compositing |
| O-15 | Pro whole-scene attempt09, with explicit source coordinates | One small ball returned near the source position; cushion thickness remains a contact-geometry concern |
| O-17 | Flash whole-scene attempt04 | Coherent stage lighting; initial source foreground IoU about 0.972 |
| O-18 | Earlier Google whole-scene attempt04, reused from the identical source fixture | Upper blue-trace fit 6.900 degrees versus source 6.892; new candidates changed geometry or leaked a future ray |
| O-39 | Flash whole-scene attempt02 | All 225 sampled wall/open cells match; coherent small leaves, hedge depth and gravel |

Four selected references were generated in this run; the optics reference was
reused after rejecting the new attempts. The G-12 repair is a Google image edit
of a complete scene, not a pasted robot sprite. Accepted-for-smoke references
are diagnostic inputs, not claims of pixel-exact geometry.

Google VLM candidate review is advisory. It initially accepted the visibly
misplaced billiards ball and the enlarged robot; manual review overrode those
judgments and prompted repairs. In the maze video audit it also incorrectly
called the incomplete ending correct. Do not use VLM scores alone as an
acceptance gate.

## Video review

| Family | Abstract-frame reference | Natural-frame reference |
|---|---|---|
| G-12 | fidelity failure | fidelity failure |
| O-15 | fidelity failure | fidelity failure |
| O-17 | fidelity failure | promising with timing errors |
| O-18 | geometry timing concerns | Not generated: Google API failures |
| O-39 | fidelity failure | fidelity failure |

Detailed observations are preserved in the gallery and
[results JSON](natural-omni-whole-scene-results.json).

The stage natural-reference video is the clearest improvement: the partial
intersection becomes teal and the ending contains one teal pool without the
baseline's persistent warm trails. Exploratory all-frame masks detect first
teal at 2.708s versus source 2.8125s, and warm-free completion at 4.542s versus
4.4375s. Soft optical edges affect these thresholds; this is not exact timing.

The natural maze looks substantially more coherent, but the final mask/cell
diagnostic finds 76 lit cells against 88 in the source, with 12 missing and
none extra. The source's cumulative reveal is not fully preserved. The natural
billiards output also duplicates the ball during the sequence despite a much
better photographic scene. A plausible ending does not repair those errors.

## Validation and provider outcomes

- 21 offline tests pass; Ruff passes. Tests cover unchanged abstract controls,
  rejected or changed reference guards, duplicate-request protections and
  immutable preparation, alongside the prior pipeline checks.
- The gallery verifies each submitted video/reference hash, fully decodes every
  delivered video, and checks byte-identical delivery copies.
- Manual review uses common source timestamps. Google VLM video reviews are
  supplementary and can miss or invent errors. O-17 and O-39 also have
  exploratory all-frame color/cell diagnostics; these are not calibrated
  benchmark gates. Other families are not claimed to have an all-frame
  semantic certification.
- 66 recorded request reservations total **$62.00**.
  This includes failed requests and is a conservative allowance, **not a Google
  invoice or measured billed spend**. Repeated high-demand HTTP 500/503 responses
  caused most retries. Per-attempt errors remain in the results JSON.

## Reproduction

Implementation: `scripts/natural_omni/whole_scene.py`.
[Exact prompt archive](natural-omni-whole-scene-prompts.json) includes the five
base image prompts, both video prompts and targeted corrections.
The [runner README](../scripts/natural_omni/README.md) documents fresh-run stages,
review records, subsets, attempts and the default reservation ceiling. This
run's bounded provider-error allowance adjustment is recorded separately in
`outputs/natural-omni-whole-scene/budget_adjustment.json`.

Do not run prepare over this existing experiment or reuse a failed attempt
number. The two targeted robot-size repair calls use the same saved correction
text and original whole-scene parent, with exact requests in attempts09/10.
