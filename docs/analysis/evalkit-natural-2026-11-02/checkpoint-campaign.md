# Natural-domain checkpoint campaign

Updated 2026-11-02. The owner authorized cluster evaluation of the 14 available
Wan2.2-A14B/LTX-2.3 configurations on the 20 supported natural items, followed by
adaptation and evaluation in batches of ten additional families. This supersedes
older stop-before-model-launch limits for this campaign. No push, dataset release
mutation or Hugging Face upload is included.

## Scope and sequencing

1. Finish CPU provenance/runtime checks, then one two-item GPU smoke per architecture.
2. Verify complete adapters, both Wan experts, decoded outputs and resource usage.
3. Run the 280-item matrix on multiple single-GPU workers. Retain failed attempts;
   inspect failures before retrying. Score using the frozen two-family evaluator.
4. Report per-model, family and domain scores alongside measurement coverage.
5. Adapt the next ten families, run reference/frozen/mismatch and targeted controls,
   and launch their model evaluation only after the adapter checks pass.

Each ten-family batch contains 100 natural items (five Blender and five photoreal
per family), hence 1,400 generations across 14 configurations. The total benchmark
remains 1,000 natural items over 100 families. The 500 abstract twins are parity
fixtures and do not increase the natural-item count.

Next batch: G-134, G-135, G-147, G-168, G-206, G-217, G-219, O-31, O-39 and O-58.
The seven selection families share the upstream SelectFigureEvaluator. O-31 and
O-39 dispatch to Pro BallEatingEvaluator and MazePathfindingEvaluator; O-58
instead dispatches to the v1 SymbolDeleteEvaluator. Existing semantic-pilot
predicates must not replace these upstream calculations. Native image regions
need current release hashes; old proposed answer labels are not imported.

## Frozen generation contract

Checkpoint repository: `xvreason/video-reasoning-generalization-diffsyn`, revision
`1899fc75d6a5c6649a156d1d7da8edfa9be3c890`. All 21 selected adapter file hashes
also match live revision `40e5713f565622fad9d968664d52f9e1e0ef5f43`. The two absent
vbvr-revised 50K configurations remain pending; they are not replaced with 100K.

DiffSynth: `a205acb1f907cf49e1065f90cde372260a06ed5a`, official source archive.
Wan base: `Wan-AI/Wan2.2-I2V-A14B@206a9ee1b7bfaaf8f7e4d81335650533490646a3`.
LTX base: `Lightricks/LTX-2.3@c1521179de480464f366a98a9d9b2acc4cc097b9`, development
checkpoint, not the cached distilled checkpoint. The project-cached Gemma files
are individually verified against their cached download receipts and identified
by actual content hashes. Their old reported remote revision is unavailable;
the current cluster identity cannot download the current gated Gemma revision.
Do not represent the cached Gemma as that current revision.

The training base revision, LoRA alpha and full training recipe have not been
supplied. This run tests a fully specified compatibility inference profile; it
does not reproduce an established training inference recipe.

- One output per item, seed 1, no best-of selection; exact released prompt text.
- 384-square canvas with full-frame letterboxing, retaining raw video and an
  unpadded scorer view. Photoreal content is 384×216, with no source-image crop.
- 24 FPS; round duration upward to 8n+1 frames, never truncate the reference duration.
  Current frame counts are 49, 121 and 145.
- Wan: 50 steps, CFG 5, sigma shift 5, expert boundary .875, both LoRAs applied.
- LTX: 40 steps, CFG 3, one-stage non-distilled inference; include audio/cross-modal
  adapter tensors even though scoring uses the visual output.
- BF16, empty negative prompt for both models, LoRA merge strength 1.0. Merge
  strength is not a claim about the unknown training alpha.
- No reference video, expected answer or evaluator annotation in generation inputs.

Runtime imports passed with PyTorch 2.4.0, Transformers 4.56.2, PyAV 13.1.0 and
Torchaudio 2.4.0 in the pinned CUDA-12.4 container. Sixty-three local tests pass for
input isolation, exact prompt identity, checkpoint pairing, shard coverage, LoRA
coverage, full video decode, provenance drift and failure/null accounting.
Both architecture asset preparations completed successfully. The first western
Wan smoke expired in the scheduling queue without starting; LTX was also
unscheduled. Both were requeued with the same A100-SXM4-80GB requirement and a
central-region fallback, preferring western nodes. Smoke Jobs now have a four-hour
finite deadline to allow queue time. No generation or model scores exist at this
update. The local controller monitors and collects outputs; the batch launch
requires the agent's recorded smoke inspection.

## Cluster execution

Namespace `svcl-self-improve`; outputs under `/outputs/natural-model-campaign-20261102`.
Preparation uses CPU-only finite jobs. An existing bounded CPU staging pod handles
PVC reads and transfer. GPU jobs are finite, have equal resource requests/limits,
use single A100-SXM4-80GB GPUs at priority zero, and add no tolerations. Start with
one smoke worker per architecture, then two disjoint workers per architecture;
right-size from observed utilization before expansion. Generation jobs never wait
for weight downloads or package installation.

Nautilus policy was checked against its live documentation on November 2:
https://nrp.ai/documentation/userdocs/start/policies/ and
https://nrp.ai/documentation/userdocs/running/gpu-pods/ . GPU allocation is contingent
on successful CPU preparation, not on a shell that sleeps while holding GPUs.

## Scoring and interpretation

Frozen evaluator commit `18d0e31163f73a1e34fca21c576f337b5849d640` is checked out at
`outputs/natural-model-campaign-20261102/scorer-snapshot`. Its two bound source
manifests remain under `outputs/evalkit-natural-upstream-20261102/manifests/`.
The collector validates worker/source fingerprints, adapter audits, conditioning
hashes and both raw/scorer-view media before creating prediction manifests.

The evaluator retains all 500 inventory rows per domain; campaign means select
only the ten requested rows per domain. Missing generations and unmeasurable
scores remain explicit nulls with coverage. Do not report the unsupported 490
rows as model failures or claim a full-natural-benchmark score.

Known bounce tracking/counting and photoreal plane-geometry limitations remain as
recorded in [the adapter results](results.md). These are development-scoped
measurements, not validated broad semantic accuracy or evidence that annotation
bias has been eliminated. Record generation throughput from the GPU smokes before
estimating the next batch's compute cost.

Commands/manifests: `scripts/eval/natural_checkpoint_campaign.py`,
`scripts/eval/prepare_natural_campaign_assets.py`,
`scripts/eval/score_natural_checkpoint_campaign.py`, and
`k8s/natural-evalkit/campaign-20261102/`. Raw preparation logs, source archives,
input exports and fingerprints are in `outputs/natural-model-campaign-20261102/`.

## Next-batch development evidence

The seven selection-family dispatch extensions pass the evaluator suite
(197 passed, one skipped). Their candidate native regions are stored in
`configs/natural_evalkit/native-regions-batch01-20261102.json`. Reference controls
are measurable on 58 of 70 videos; all 58 measurable frozen controls score zero.
The twelve unresolved cases occur in G-135, G-147 and photoreal G-206. Several
physical markers surround object bases rather than their full image bounding
boxes. Preserve these failures and develop a defensible observation mapping;
do not force reference scores to one. O-31, O-39 and O-58 still need upstream
adapter integration. This ten-family batch is not ready for model launch.

A bounded parallel-read prefetch probe on comparable roughly 10-GB Wan shards
reduced loading from about 368 seconds to 49 seconds on the same CPU node.
The runner now verifies complete model hashes while warming the file cache,
then uses the pinned loader and inference settings. The additional source
archive is pinned in every GPU manifest. The Paper Lantern selection-region
query returned no closely matching research; no paper evidence was adopted.
