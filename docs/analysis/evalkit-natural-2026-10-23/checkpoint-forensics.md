# Checkpoint provenance investigation — 2026-10-23

**All 21 adapter artifacts for the 14 available configurations have factor
dimension 32. Exact training provenance remains unresolved.** The investigation
started after the first complete evaluator/control smokes. It read metadata and
safetensors headers, searched relevant local training records, and launched no
model or cluster resource. Both revised-50K configurations remain pending.

## Recovered facts

The pinned source is
[`xvreason/video-reasoning-generalization-diffsyn@1899fc75d6a5c6649a156d1d7da8edfa9be3c890`](https://huggingface.co/xvreason/video-reasoning-generalization-diffsyn/tree/1899fc75d6a5c6649a156d1d7da8edfa9be3c890).
The [per-artifact audit](checkpoint-header-audit.json) covers every file selected
by the [campaign manifest](../../../configs/natural_evalkit/checkpoint-campaign-20261023.json).

| Architecture | Artifacts | A/B factor pairs per file | Factor dimension | Stored dtype |
|---|---:|---:|---:|---|
| Wan2.2-I2V-A14B, both noise experts | 14 | 400 | 32 | BF16 |
| LTX2.3-I2V | 7 | 1,152 | 32 | BF16 |

Each A factor has shape `[32, input_dimension]` and each paired B factor has shape
`[output_dimension, 32]`. This establishes the saved LoRA factor dimension,
conventionally called rank; numerical matrix rank was not measured. Headers have
only `{"format":"pt"}` metadata and no alpha tensors. Rank 32 does not establish
alpha 32 or inference merge strength 1.

Wan factors span 40 blocks of self/cross-attention `q/k/v/o` and FFN `0/2`.
LTX factors span 48 blocks and include `attn1`, `attn2`, `audio_attn1`,
`audio_attn2`, `audio_to_video_attn` and `video_to_audio_attn`. Therefore a
video-attention-only LTX loading filter would omit saved factors. This is an
inference from the inspected tensor names, not a verified compatible loader.
A later compatibility check must account for every saved key and reject
unexplained omissions.

The audit used the documented
[header-only HTTP Range procedure](https://huggingface.co/docs/safetensors/en/metadata_parsing),
required matching HTTP 206 ranges before reading bodies, and read **3,496,136
bytes** across 42 requests. These bytes contain only length prefixes and JSON
headers; zero tensor payload was downloaded. Shapes, offsets, dtypes and total
file lengths agree with the pinned inventory. LFS SHA-256 values were checked
against repository metadata, not recomputed from full weight files.

## Why the remaining fields cannot be filled from these records

The pinned tree has 834 files: 831 safetensors files, `.gitattributes` and two loss
logs for an unrelated run. There is no model card, source, training configuration
or adapter configuration. All requested artifacts' last-commit records point to
the August 19
[super-squash](https://huggingface.co/xvreason/video-reasoning-generalization-diffsyn/commit/1973589b51763483215eb4e8c9a4e1c3f47653bf).
The 55 reachable commits do not recover the earlier upload/training history.

Bounded text searches covered this repository, `think-gen-conditioning`,
`vbvr-omni-train`, `vbvr-omni-training-smoke`, relevant output logs and local
checkout locations. Exact requested run identities occurred only in the new
campaign/proposal records. Older local Wan A14B manifests pin `a205acb`, rank 32,
384×384 and 209 frames, but describe a different effective-batch-4, 100K
experiment with step 24990 and different output paths. Their comment that alpha
equals rank cannot bind that setting to these exports. Their base download has no
revision pin, and their 16-fps evaluation setting does not establish training FPS.
No matching local LTX-2.3 trainer was found.

Read-only pod metadata showed no running helper with the shared `/outputs` mount;
no new helper was created and no unrelated active workload was entered. PVC-only
training logs/cache metadata were therefore not inspected. The negative search
result applies to these scopes, not every possible location.

## Exact evidence still needed

A training-run manifest or original job artifacts must bind the actual exported
adapter hashes to:

- Base transformer, text encoder and VAE repositories and immutable revisions.
- Trainer repository, exact DiffSynth commit and any local patches.
- Training alpha/rank scaling and complete target modules, distinct from inference
  merge strength.
- Frame sampling/FPS, image preprocessing, expert/noise boundaries and relevant
  scheduler settings.
- World size, batch/accumulation and checkpoint-step semantics, if the 50K/200K
  training-size comparison is to mean verified examples seen.

The owner already said they do not know the config location. The useful next
external evidence is an export receipt from the training-run maintainer, rather
than asking the owner to search again. A concise request ready to forward is:

> Please provide the launcher/config and trainer commit for the four Wan2.2 and
> LTX2.3 `209f_384x384_multinode` LoRA runs exported to the pinned repository,
> including base revisions, training alpha/scaling, temporal sampling and local
> patches. Headers confirm rank 32; Wan needs both experts and LTX includes audio
> and cross-modal factors. We have not started generation.

No message was sent. If provenance cannot be recovered, using selected defaults
would define a new, explicitly specified compatibility experiment; it cannot be
reported as reproduction of the training configuration. Such a change needs a
concrete revised proposal before model generation.

The [ten-clip, six-GPU-hour proposal](model-evaluation-proposal.md) remains
unlaunched and unapproved. Its full-campaign sensitivity estimate remains
546.9–3,281.3 GPU-hours including contingency, not measured throughput or a price
quote. Header inspection provides no basis to tighten that estimate.

Raw receipts, search scopes and reproduction script:
[remote findings](../../../outputs/evalkit-natural-20261023/semantic-continuation/checkpoint-forensics/remote/remote-findings.md),
[local findings](../../../outputs/evalkit-natural-20261023/semantic-continuation/checkpoint-forensics/local-findings.md),
and their neighboring JSON records. No credentials or signed redirect URLs are
included in the saved evidence.
