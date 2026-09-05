# Abstract-video transfer with explicit event and ending prompts

Follow-up to the five-family smoke, 2026-09-04. Both requested versions use the
**same abstract video**. Version 1 supplies the original abstract first frame;
version 2 supplies an image-model naturalization of that same first frame.
Neither version uses Arm C video. Both ask for a natural scene from frame zero.

## Guidance used

| Source | Relevant guidance | Applied here |
|---|---|---|
| [Google Omni guide](https://ai.google.dev/gemini-api/docs/omni) | Explicitly request a single shot, bind media to their roles, and describe timed events. The guide also warns that overly descriptive edit prompts can cause unintended changes. | One source video and one reference image; locked camera; task-specific event windows; minimal decorative motion. Detail is treated as an experiment, not a guarantee. |
| [Google Cloud video-prompt examples](https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-veo-3-1) | Organize scene direction around camera, subject, action, context and style; plan start/end states in advanced workflows. | Define the physical setting once, then initial state, actions and final picture. The examples concern Veo; applying their wording to Omni is an inference. No Veo endpoint is used. |
| [Google image-editing guidance](https://ai.google.dev/gemini-api/docs/image-generation) | Specific editing intent, positive scene descriptions and iterative refinement can improve images. | Naturalize the original initial state, inspect the result, then repair shifted objects or future-state leakage with focused edits. |
| [OmniEdit-Bench, Appendix B](https://arxiv.org/html/2608.05049v1) | Its evaluation-prompt examples separately assess action timing, attribute accuracy, preservation and temporal/spatial consistency. | Translate those criteria into explicit object-count, event-order, overlap and ending requirements. These are evaluation examples, not evidence that long prompts reliably control Gemini. |

The model accepts reference images through its editing interface; that is not an
exact first-frame or trajectory lock. In this run, some long numerical prompts
were rendered as labels/axes or caused added objects. That observed failure is
consistent with the need to keep editing instructions selective, though this
small stochastic run cannot isolate prompt length as the cause.

## Inspecting the source before writing the prompts

Twelve source frames per family were visually inspected. Per-frame pixel checks
on the simple abstract clips supplied additional timing information. Original
metadata supplied exact task parameters; approximate event times in prose were
checked against the rendered video, rather than inferred from metadata alone.

| Family | Intermediate events explicitly described | Required final picture |
|---|---|---|
| G-12 | Wait until about 0.94s; collect orange around 1.25s, purple around 2.375s, coral around 3.5s; follow the actual orthogonal route. | One robot at destination cell (4,3), all three parts removed, empty start tile; stationary from 5–6s. |
| O-15 | Six contacts in order: top, left, bottom, top, bottom, top. The first two occur very close together near 0.28/0.31s. | One ball stops at the sixth contact around 4.44s, center (376.336,90) in the conceptual 1024-pixel square; hold through 5s. |
| O-17 | Initial half-second hold; equal-speed convergence; teal appears in the partial intersection around 2.81s; outside crescents retain their original colors. | One uniform teal disk at the original midpoint, with the same radius as each original disk, stationary from about 4.44–5s. |
| O-18 | Only incident ray initially; transmitted ray grows from the interface around 0.94–3.375s at a fixed direction. | Complete refracted ray at 3.928071° from vertical, source endpoint (543.723,974), unchanged interface and incident segment. |
| O-39 | Interpret accumulated yellow dots as the visited route, not as multiple moving agents. One quad advances along it while leaving a persistent tire trail. | Quad at goal cell (10,12), the complete source route visible, all walls preserved; arrival near 5.6s followed by a hold. |

All coordinates are zero-based where applicable. Full source measurements and
inspection sheets are under `outputs/natural-omni-detailed/`. Prompts for the
video editor were written to disk before each request. Final abstract frames
were inspected to write ending descriptions, but **were not uploaded as extra
model inputs**; each video request contains exactly the two requested media.

## Spotlight interpretation

The original O-17 task is named `color_subtraction`. Its two reddish circles
produce teal. Ordinary additive red/coral lights would not produce that result;
colored-light mixing is additive ([Exploratorium](https://annex.exploratorium.edu/exhibits/mix_n_match/)).
An optional clarification was offered. With no reply received before generation,
the original RGB values were preserved and the scene was described as
**programmable stage projection mapping**, not ordinary additive spotlights.

The request explicitly says that the first visible overlap lens is already the
final teal hue. Its *area* grows gradually as the circles translate; the hue does
not wait until full overlap. Outside crescents remain red/coral until covered.
The final circle must have the original radius, not the union of two disks or a
new enlarged light. The revised spotlight prompt uses visual relationships in
place of numeric coordinates after the first natural-reference output printed
coordinates on the lights. Both reference variants were rerun with this same
revised action/ending text; only the reference-role paragraph differs.

## Reproduction and artifacts

```bash
python -m scripts.natural_omni.detailed prepare
python -m scripts.natural_omni.detailed images
# Inspect and record the chosen natural references in reference_review.json.
python -m scripts.natural_omni.detailed videos
python -m scripts.natural_omni.detailed_report
python -m http.server 8768 --bind 127.0.0.1 --directory outputs/natural-omni-detailed
```

The generic commands create new-run defaults. This executed run also contains
explicit still-repair attempts and spotlight video attempt 02; every exact
request, input hash, interaction ID and returned usage is preserved. Completed
attempts resume without another generation request, and changed requests require
a new attempt number. Preparation should be run only before generation because
it writes the prompt files.

The local gallery presents two separate video players per family and direct MP4
downloads, with the source video, inspected final frame, exact prompts and review
notes alongside. `diagnostics.json` verifies the identical abstract source hash
in both arms, correct reference hashes, full decoding and output timing. Delivery
copies are byte-identical to the raw Google outputs; no output motion, colors or
end states were repaired with postprocessing.

Models: `gemini-3-pro-image` and `gemini-omni-1.1-flash` through the configured
Google API only. The follow-up uses its own $30 conservative reservation ceiling,
distinct from the earlier smoke. Reservations are not measured Google billing.
