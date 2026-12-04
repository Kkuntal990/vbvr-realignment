# VBVR-only five-family experiment: prepared, video generation blocked

**Superseded as the primary experiment:** the user selected photographic first-frame-only
generation with a WorldReasonBench-style planned prompt. The [new experiment](omni-vbvr-first-frame-planned-2026-09-29.md)
has 20 planned requests and no video input to its generator. The original 40-request manifest
and its unsubmitted ledger below are retained as history, not queued in addition to it.

The user selected the abstract source as motion authority and requested five families with
browser-visible details. Prepared O-15 billiard rebounds, O-24 domino gap, G-21 vertical
occlusion, O-85 two-object rotation, and O-34 ordered line drawing, sample 00000 in each.

Five new photographic initial frames were generated directly from abstract first frames
using the built-in image_gen tool. Seven image-tool calls returned five images and two
connection errors; the latter returned images on a subsequent attempt. Each photograph was
visually inspected for its correspondence and starting arrangement. These are input images,
not completed videos or proof of valid motion.

The video comparison has two input routes (photographic first frame plus abstract reference;
abstract edit source plus photographic appearance reference), two prompt variants (concise
events; expanded causal events), and two draws per cell: **40 planned requests**. Every
variant includes the same explicit object mapping and physical adaptations. No Blender video
is read by the new runner. Short references retain the complete sequence with recorded time
compression. Edit sources are uniformly retimed to the selected duration. The short O-85
source is slowed to four seconds; all sources remain below the ten-second edit limit.

**Execution status: 0 video requests submitted, 0 returned videos.** The runner's DNS check
failed before any API-key loading or request submission. Retrying still returned
`Could not resolve host: generativelanguage.googleapis.com`. Browser control also returned
`CUA_REPL_ENABLED_SURFACES is required`. These are environment failures, not model-quality
results. No new video work remains running in this experiment.

The complete local review page contains playable original videos, the five new photographs,
source-to-natural mappings, image prompts, both video prompt variants, physical adaptations,
acceptance checks, input hashes/time maps, and all 40 unsubmitted trial slots:

- [Open the local comparison page](../outputs/omni-photoreal/vbvr-five-family-20260929/index.html)
- [Experiment specification](../configs/omni-vbvr-five-family-20260929.json)
- [Trial ledger](../outputs/omni-photoreal/vbvr-five-family-20260929/campaign-summary.json)

The Sites workflow was consulted for the requested browser presentation, but no hosted Site
was registered or deployed: this session could not perform the required network operations.
The local static page is ready; it has not been opened or visually tested in a browser.

Resume from a network-enabled session with the existing configured Google keys:

```bash
python3 scripts/natural_prompts/run_vbvr_omni_experiment.py \
  --manifest configs/omni-vbvr-five-family-20260929.json --execute
```

Without `--execute`, the command only prepares inputs and refreshes the page. It reuses the
existing sibling worktree's API client read-only, never re-submits completed/failed/uncertain
trials, and makes at most one API attempt per draw. Returned clips remain unreviewed until
explicit task, physical-plausibility and photographic-quality judgments are recorded.

Validation: Ruff passed on the two new scripts. All 20 distinct request templates were
checked for complete correspondence, one abstract video plus one photograph, and correct
media roles. Prepared media satisfy duration limits, copied abstract hashes match the source,
all local page asset links resolve, and all 40 ledger entries remain unsubmitted. No video
quality or VIPE-parity result exists for this experiment yet.
