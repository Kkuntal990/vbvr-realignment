# Google first-frame editing + video transfer for VBVR

Research checked 2026-09-04. Branch: `natural-omni-v2v-codex`, created from `main`
at `97024d6`. The initial research below preceded generation. The owner then
requested implementation and videos for the five established smoke families.
That Google-only run is implemented in `scripts/natural_omni/`; execution details
and results are in [`natural-omni-smoke-results.md`](natural-omni-smoke-results.md).
The five-family run supersedes the original eight-pair pilot scope below.

**Execution constraint, clarified by the owner:** Google is the only available
model API provider. All new image and video generation in this pilot uses Google
APIs. Any model-assisted scene review also uses Google or an existing local model.
Non-Google methods in the literature table inform the design; testing an additional
open-weight model would require downloading weights and running inference on our
own hardware or cluster as a separate experiment. Existing WAN/VACE results remain
available as historical baselines.

**Recommendation: keep the two-stage approach.** Use Nano Banana Pro to make a
coherent natural first frame, then Gemini Omni 1.1 Flash to edit the complete
source video using that frame as a visual reference. Test the abstract source and
an item-matched Arm C source separately. Prefer Arm C where it preserves the same
problem and reduces the appearance change; retain abstract-to-natural as a primary
route, including for families without a natural renderer.

The unresolved question is whether Omni preserves the *whole answer-bearing
sequence*, including intermediate events. Good-looking video and correct endpoints
alone do not establish a valid natural-domain benchmark twin.

## 1. What the repository actually contains

The new worktree is `/Users/kuntalkokate/svcl-projects/vbvr-natural-omni-v2v-codex`.
The natural-transfer work is on other branches and in local artifacts, rather than
in the `main` commit from which this branch starts. These were inspected read-only:

| Evidence | Location and finding |
|---|---|
| Original two-stage VACE preparation | `scripts/themes/prepare_vace_a14b_50.py` on `natural-frontier-v2v`: ten benchmark families, one matched item each, five natural variants. It reuses the abstract GT control within each family. |
| Actual VACE invocation | `scripts/themes/run_vace_a14b_batch.py`: passes `vace_video`, `vace_reference_image`, prompt, negative prompt, and VACE strength to `Wan2.2-VACE-Fun-A14B`. The reference argument is not a demonstrated pixel-exact first-frame lock. |
| Later reference replacement | `scripts/natural_frontier/prepare_vace_control_smoke.py` in the frontier working tree: replaces O-18/O-32 photo anchors while retaining the full abstract controls. |
| Measured construction audit | Local `outputs/natural-vace-50/batch/quality_gate.json`: **2 ACCEPT / 13 REVIEW / 35 REJECT**; 17 first-frame-anchor failures and 35 unmeasurable semantic-state cases. Its thresholds explicitly remain provisional. These are diagnostic verdicts, not a validated 4% production yield. |
| Google integration | `scripts/natural_alt/google_client.py` on `natural-alt-ff`: image editing and Omni video editing already exist. Its video call sends a video and text, **without the separate edited image**. This is the main missing input for your proposed experiment. |
| Configuration | `~/.config/gemini.key` exists and successfully authenticated `GET /v1beta/models`: HTTP 200, 52 models, no further page. Both recommended models and `gemini-3.1-flash-image` were listed. Shared virtualenv has `google-genai==2.22.0`. |

The Google helper reads environment variables or an explicit key; it does not
automatically read that config file. The implementation should resolve the existing
config in memory, without copying the key into the new worktree or command arguments.
Model listing establishes authentication and discovery, not generation quota or
successful combined-input editing.

Source worktree commits, file hashes, and the local audit summary are recorded in
[`natural-omni-v2v-evidence.json`](natural-omni-v2v-evidence.json). Some frontier
files are uncommitted; their file hashes matter in addition to the branch SHA.

An existing September plan on `natural-alt-ff` was also reviewed. Its recommendation
to replace abstract inputs outright is stronger than the evidence warrants. This
plan preserves that choice as a controlled comparison and confines the first study
to the available Google API.

## 2. What the literature supports

| Work | Relevant finding | Consequence for this experiment |
|---|---|---|
| [AnyV2V, March 2024](https://arxiv.org/abs/2403.14468) | Separates first-frame image editing from video generation, using temporal feature injection to retain source-video information. | Your decomposition is well motivated. An ordinary image-to-video call omits a central part of it. |
| [VACE, March 2025](https://arxiv.org/abs/2503.07598) | Combines video, reference, and mask conditioning in a unified editing framework. | Keep the existing run as a baseline; distinguish its explicit conditioning interface from a hosted conversational editor. |
| [FlowV2V, June 2025](https://arxiv.org/abs/2506.07713) | Couples first-frame editing with motion guidance that accounts for changes in object shape. | Replacing a dot with a larger or asymmetric object can break correspondence even when the scene looks coherent. |
| [Kiwi-Edit, March 2026; revised May](https://arxiv.org/abs/2603.02175) | Trains specifically for instruction-plus-reference editing, with RefVIE data and evaluation. | A visual anchor adds information that a long text description cannot reliably replace; measure whether Omni actually uses it. |
| [VIPE, July 2026](https://arxiv.org/abs/2607.25537) | Shows that editing abstract task images into realistic scenes can improve video-model reasoning. | Supports the natural-first-frame objective. It does not certify generated natural GT videos or item equivalence for our benchmark. |
| [OmniEdit-Bench, August 2026](https://arxiv.org/html/2608.05049v1) | Evaluates accuracy, preservation, realism, and consistency, penalizing plausible but incorrect edits. Its reference-track scores vary widely across editors. | Judge preservation and realism separately, then require both. Its results do not establish Omni 1.1 Flash's performance on VBVR. |

**My inference:** retain the appearance/motion separation, but treat motion
preservation as a measured property of each output. These papers support the
design; none supplies a guarantee that a Google edit preserves our latent state.

## 3. Current Google capabilities and model choice

| Stage | Model | Recommendation |
|---|---|---|
| First-frame edit | `gemini-3-pro-image` — Nano Banana Pro | Primary quality probe at 2K. |
| Image cost/latency comparison | `gemini-3.1-flash-image` — Nano Banana 2 | Test after establishing acceptable reference quality. |
| Video edit | `gemini-omni-1.1-flash` | Primary source-video-plus-reference experiment. |
| Optional I2V baseline | `veo-3.1-generate-preview` | Diagnostic only; cannot substitute for source-motion transfer. |

Google documents multi-image editing and 1K/2K/4K output for Pro, and positions
Flash Image for versatile multi-reference work. Omni's documented output modality
is video, so the still editor should be a Gemini image model, rather than assuming
Omni emits stills. [Image guide](https://ai.google.dev/gemini-api/docs/image-generation),
[Omni model card](https://ai.google.dev/gemini-api/docs/models/gemini-omni-flash).

Omni supports uploaded-video editing through Interactions, with image references.
Its guide provides explicit source/reference role tags. Uploaded edit sources are
limited to 10 seconds; multi-video reasoning is unsupported. Video *references*
have a separate three-second limit and primarily supply likeness, not full motion
control. Output is 16:9 or 9:16; 1080p/4K are upscaled. Negative-prompt parameters,
system instructions, and sampling controls such as temperature are unsupported.
No VACE-style strength or reliable seed control is documented. Uploaded-video
editing is region-limited. Use concise editing instructions and explicitly request
a continuous shot. [Omni guide](https://ai.google.dev/gemini-api/docs/omni).

The model card specifies **3–10-second output at 24 fps**. This is a real temporal
conversion for our sources, not a request for native frame-count replay.
[Model limits](https://ai.google.dev/gemini-api/docs/models/gemini-omni-flash).

Veo's Gemini API video input supports extension of previously Veo-generated video;
it is not arbitrary VBVR-video restyling. Its image/endpoint controls are useful for
an I2V ablation, but do not supply the missing intermediate motion.
[Veo extension documentation](https://ai.google.dev/gemini-api/docs/veo#extending_veo_videos).

## 4. Changes I recommend to the approach

1. **Choose a whole scene before editing.** Reuse the existing variant catalog,
   with an object-by-object mapping and explicit protected quantities. For example,
   a pocketless carom table is more coherent for repeated wall bounces than a table
   whose pockets should swallow the ball. Map background, boundaries, moving
   objects, supports, and lighting together. Extra props must not create obstacles,
   targets, or misleading motion cues.
2. **Validate the natural first frame before spending on video.** Preserve initial
   positions, relevant projected sizes, counts, topology, and necessary labels.
   A reference that already moves a ball cannot be repaired by asking the video
   editor to obey both that frame and the original path. Retain only initial-state
   information when authoring this image; do not reveal future events in it.
3. **Give Omni one authoritative source video per request.** The abstract video and
   Arm C are alternative sources. Pair each with the accepted reference image.
   Declare the video as the edit source, rather than using it as a likeness reference.
   Test joint source-video/first-frame locking separately before relying on it;
   first-frame tags alone do not establish that combination's behavior.
4. **Use short, accurate edit instructions.** Describe the intended appearance
   change, bind the objects to the reference, and specify the few critical
   invariants. Long scene-generation captions can encourage camera changes and
   invented action. Event timestamps are a later ablation if motion failures show
   that they are needed, not a replacement for the source video.
5. **Keep difficult semantics explicit.** For O-18, a visible laser needs a coherent
   optical staging, while the source's ray geometry remains authoritative. For
   O-17, do not silently replace the benchmark's color operation with a different
   physical pigment rule. These are stress cases, not automatically invalid items
   or guaranteed negative controls. Corrupted copies supply actual negative controls.
6. **Use a separate repair route only if necessary.** A deterministic task layer
   composited onto a generated scene can preserve labels, but may reduce naturalness.
   Report such outputs as hybrid construction, evaluate the final encoded video,
   and do not count them as successful unassisted Omni edits.

## 5. Proposed experiment

### Phase 0 — pin the inputs and validate the interface

Start with the existing O-15 five-second and O-18 3.5-second abstract items. These
exercise moving objects, thin answer-bearing geometry, and fractional duration.
For the broader pilot, freeze **eight item–variant pairs** across O-15, O-18,
O-24, and O-39, with two distinct benchmark items per family and variants drawn
from the current catalog. Select them before seeing generated quality.

Join abstract and Arm C sources by benchmark identity and latent-state/provenance
hashes, not by a shared family name or `00` directory. Existing galleries can use
different items. If a matching Arm C clip is absent, prepare the matched proxy or
report that arm unavailable. G-12 examples can help debug collection behavior, but
must not be counted as benchmark coverage without confirmed bench membership.

The input manifest records source hash, native dimensions, timestamps/FPS,
duration, variant, initial-state mapping, answer-bearing quantities, and reference
hash. Check any source first-frame PNG against decoded frame zero before editing.

Before the pilot, make a bounded capability probe with an accepted image and one
video. Establish: combined-input request acceptance, apparent reference use,
returned frame-zero alignment, actual duration/FPS, and whether the content rectangle
survives the aspect conversion. Test explicit source+first-frame roles only as an
additional probe if the ordinary visual-reference path is insufficient. Account
access and preservation remain unverified until these calls and checks run.

### Phase 1 — natural reference images

For each pair, make up to three Nano Banana Pro 2K edits of the **abstract first
frame**, using the selected natural variant. Supply an existing variant image as
appearance context where useful, while explicitly assigning geometry to the
abstract input. A variant from another item must never become the layout template.

First filter by initial-state validity, then rank passing candidates for coherent
objects, plausible supports/materials, consistent lighting, and photographic
appearance. A VLM can assist with scene coherence; human review and calibrated
geometry/semantic checks decide validity. If none pass, record reference failure
and do not silently choose the prettiest candidate.

Where Arm C and the accepted reference disagree in layout, test editing Arm C's
first frame as a **separately labeled follow-up**. It is a reasonable smaller edit,
but changing both image and video source at once cannot isolate which change helped.

An example instruction, instantiated with item-specific geometry:

> Convert this frame into a coherent overhead view of the selected carom-table
> setting. Map the moving circle to one billiard ball and the enclosing boundaries
> to cushions. Preserve the ball's projected center and diameter, the playable
> boundary, and all information needed to identify its initial state. Use consistent
> felt, wood, lighting, and contact shadows. Add no balls, pockets, obstructions, or
> future-motion marks. The second image supplies materials only.

This template needs a family adapter: do not remove a velocity cue or numeric
label unless its information is preserved elsewhere in the delivered task.

### Phase 2 — three matched video arms

| Arm | Source video | Edited reference | What it measures |
|---|---|---|---|
| A | Abstract GT | Accepted natural frame | Your original approach; strongest appearance change. |
| C | Matched Arm C | The same accepted frame | Whether a natural motion source improves preservation. |
| C0 | Matched Arm C | None | Whether the separate visual anchor materially helps. |

Use two independent requests per arm and pair: **48 clips maximum** for eight
fully matched pairs. Call them attempts, not matched seeds. Reuse the same
reference and preservation wording across A/C, and interleave requests across
arms to reduce time-dependent service confounds. Keep existing VACE outputs as
historical references; compare numeric quality only on identical items and
calibrated evaluation transforms. No fresh VACE run is required for this pilot.

Omni prompt roles can be expressed with the documented declarations:

```text
[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1]
```

Our proposed instruction after those declarations:

> Edit the source into the natural setting shown in the image. Use the image for
> object appearance and the opening composition. Preserve the source's object
> count, projected trajectories, boundary contacts, event order, timing, and final
> state. Keep its framing and camera behavior. Produce one continuous shot of the
> same duration, with no additional action or objects.

For a fixed-camera family, state that the camera is fixed. For a camera-orbit task,
preserve the source camera path. Add one short family-specific clause for rays,
collection states, or domino stopping behavior. Actual image-reference use and
opening-frame fidelity are measurements, not assumed from the prompt.

### Phase 3 — temporal and geometric conversion

Use a documented, aspect-preserving fit-and-pad transform for both video and
reference. Never stretch or crop away task content. Preserve the raw API output
and the transform. Verify the generated content rectangle before applying its
inverse; deterministic padding cannot force a generative model to retain it.

Start at 720p to establish feasibility. A square source occupies about 720×720
inside 1280×720 output. Requesting upscaled 1080p does not prove recovery of fine
geometry; test thin lines/small objects against the effective 720p baseline.
Any higher-resolution comparison should report measured gains and actual charges.

Evaluate trajectories/events in **source time**, using recorded timestamps and a
fixed resampling map. Calibrate a source → 24 fps → source-clock round trip before
judging generated video. Do not time-warp an incorrect action until it matches.
Require all critical events and the endpoint to remain observable after conversion.
If the output changes duration, misses an event, or cannot be aligned under this
fixed map, reject it. Inspect the final native-format encoded export too.

Sources outside the supported duration range need an explicitly separate policy;
do not silently trim, slow down, or extend them. Chunked editing can be explored
later with overlap and seam validation. It is not automatically equivalent to
editing the complete benchmark video.

### Phase 4 — acceptance and decision

Reuse the existing gates where valid, extending family adapters before claiming
coverage. The acceptance record must include:

- Valid initial layout and equivalence between accepted reference and output frame 0.
- Full trajectory and event timing, identity/count, collision or collection state,
  topology, and the final answer, as appropriate for the family.
- Required color/labels/angles and camera behavior.
- Scene coherence, realism, and temporal appearance consistency.
- Successful aspect/time conversion and final encoded-file checks.

Do not use raw RGB similarity between abstract and natural backgrounds as the
preservation test: appearance is deliberately changing. Compare semantic geometry
across domains, and test static-background stability *within* the natural video.
Calibrate against unchanged re-encoded sources and controlled errors: shifted
object, wrong event time, removed object, altered wall, wrong ray, recolored answer.
An unsupported detector or ambiguous track means **REVIEW**, never automatic pass.
Require human review as well, especially where automatic gates have known gaps.

Report all attempts, initial-reference rejection, per-gate failures, valid clips
per attempt, pair coverage with at least one valid attempt, realism among valid
clips, and total cost per accepted twin. A static copy of frame zero should fail
the motion/event gates. Freeze thresholds before comparing arms.

Advance a promising arm to a second held-out set only where valid outputs show a
clear realism gain. The eight-pair pilot diagnoses feasibility; it cannot establish
full-family yield. If failures persist in one family, route that family to a
controlled/hybrid method or leave it unconverted. Preserve a coverage manifest for
the complete 500-item test set, including every unconverted item and reason.

During later benchmark evaluation, the tested model receives only the accepted
initial frame and its task prompt. Source GT clips, construction instructions,
event schedules, and any final-frame anchors belong exclusively to construction
and validation. Keep evaluation criteria fixed while validating any natural-domain
detector adapter separately; do not select themes by the tested model's score.

## 6. Implementation and budget

The pilot has no dependency on another provider's API or a new generative-model
download. Image editing uses the configured Google API; all three video arms use
Omni through that API. Existing Arm C assets and VACE outputs are read from disk.
Preprocessing, deterministic composition, and numerical gates run locally; any
uncached tracking/segmentation weights needed by a gate must be inventoried and
run on our own hardware. They are evaluation dependencies, not alternative video
generation services. Additional self-hosted generation backbones are outside this
pilot's scope and budget.

Implement in this branch after pinning the needed source files from the existing
worktrees. Reuse the Google client, variant catalog, and gate interfaces; avoid
importing unrelated unfinished branch changes. Add the missing image input and
explicit media roles to the video request, configurable image models, config-file
key resolution, and recording of request IDs/usage/raw output. Separate SDK and
REST response parsing; inspect the installed Interactions API rather than assuming
generic video-generation types have the same fields.

The runner should expose `prepare`, `edit-images`, `edit-videos`, and `evaluate`
stages, with a manifest-driven resume key over inputs, model, prompt, and attempt.
Handle output bytes and URI delivery, persist completed requests before retrying,
and retain failed-attempt metadata. Record the model returned by the service and
SDK version; stable model names need not imply immutable weights.

Meaningful checks cover request media inclusion/roles, reversible geometry without
model processing, timestamp conversion, missing-reference rejection, safe resume,
and the gate corruption battery. They cannot replace the live capability probe.

Current standard pricing: Pro 1K/2K image output is approximately **$0.134/image**;
Flash Image 2K is **$0.101/image**. Omni bills **$17.50/million video-output tokens**,
with 5,792 tokens/second at 720p, or approximately **$0.10136/second**, plus input
and other output tokens. [Google pricing](https://ai.google.dev/gemini-api/docs/pricing).

At an illustrative five-second average, 24 Pro images plus 48 Omni videos total
about **$27.54 in image/video output charges**, before probes, inputs, thinking,
and retries. At ten seconds per video, that subtotal is **$51.87**. Propose a
**$60 pilot cap**, with actual usage accounting and early stop when exceeded;
this was the research-stage budget proposal. The owner subsequently authorized
implementation and generation for the five-family smoke. The implemented runner
uses conservative per-request reservations under a $60 ceiling; this is not a
provider-enforced billing limit. Returned usage and run artifacts are retained.
