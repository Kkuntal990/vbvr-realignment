# Omni reasoning evaluation prompts r1

The frozen 409-video Omni release now has a corresponding revised reasoning prompt
for every item. These prompts start from the reviewed 500-item Blender reasoning
revision and adapt its nouns, labels and marking instructions to the selected Omni
videos. Production prompts, which contain solved plans and end states, are not used
as evaluation instructions.

The set contains 97 families, 208 In-Domain items and 201 Out-of-Domain items.
The source selection is pinned to SHA-256
`35d55b4480b95dc2d3c77eb4683ff0fea2b4adb21cddf6e98622fcef5f850652`.
It retains all 409 items and their video bytes; the remaining 91 canonical benchmark
items are outside this release. Family coverage is uneven.

## Published dataset

The prompts and conditioning first frames are uploaded to the existing private
[xvreason/vbvr-natural-omni](https://huggingface.co/datasets/xvreason/vbvr-natural-omni)
dataset at commit `f88e419bd1f763c980519a41c96e182a948c5916`.
The upload adds per-item prompt files, first frames, model/evaluation manifests and
revision records. The root `data.jsonl`, `metadata.csv` and dataset card expose the
revised prompts; every original provenance field is preserved. All 409 video files
and production evidence remain unchanged.

The local upload receipt is `outputs/omni-reasoning-20261007/upload-receipt.json`.
All 831 uploaded files were checked against remote Git/LFS hashes, 16,815 checksum
entries were verified, and key manifests plus a prompt/frame pair were downloaded
and checked byte for byte. The combined repository checksum index was updated.
`scripts/omni_reasoning/publish.py` prepares and publishes the additive update with
a pinned-parent check; it refuses a changed remote baseline.

## Deliverables

- Checked-in prompt records: `configs/omni_reasoning/prompts-r1.jsonl`.
- Evaluation bundle: `outputs/omni-reasoning-20261007/repo/`.
- Generation inputs: `repo/model_inputs.jsonl`, containing only item identity, split,
  first-frame path and revised `prompt`.
- Ground-truth references: `repo/eval_items.jsonl`.
- Per-item prompt files: `repo/prompts/<family>/<sample>.txt`.
- Lossless decoded first frames: `repo/first_frames/<family>/<sample>.png`.
- Full audit: `outputs/omni-reasoning-20261007/review.html` and `REPORT.md`.
- Integrity receipt: `repo/revision/validation.json` and `media-verification.jsonl`.

Paths in the two input manifests are relative to `repo/`. Keep source records and
the review page out of the generation model's context: they include source prompts,
review findings and ground-truth information. The full records' production paths
refer to the original release under `outputs/omni-release-20261007/repo/`.

## Revision policy

The task objective, admissible operations, given indices and order, numeric facts,
stopping condition and preservation constraints remain binding. No inferred color,
solved option number, route, count or arithmetic step is added. Omni-specific object
names and marker colors come from inspection of the selected clips' first, middle
and final frames, checked against the task revision.

Physical placement or carry may replace abstract drawing or opacity effects when
recorded as a domain adaptation. A logical intermediate stage remains required:
clearing a suffix, returning survivors and closing a gap are distinct operations.
The corresponding prompts retain those stages even where a selected Omni video
omits them. Other source process requirements, including simultaneous movement,
wave oscillation and expanding selection marks, also stay explicit.

Two task facts omitted by the Omni input imagery were restored from the original
abstract **first** frames: the prescribed target stack in O-22/00000, and clockwise
171-degree rotation in O-85/00002. This restores given input information without
supplying a computed move sequence.

## Validation and limits

The build checks exact item coverage and IDs, source-prompt correspondence, splits,
protected task clauses and numeric inputs, prompt completeness, and production-language
contamination. It verifies every video against the frozen release hash and checks that
each PNG first frame is a lossless readback of the selected video's decoded first frame.
Regression tests exercise missing/duplicate items, wrong media, dropped task facts,
oracle-field contamination and retained process requirements.

This is a Codex frame and text review. Independent prompt review, human review and an
empirical blind/sighted reasoning probe have not been run. Structural validation does
not establish model reasoning performance.

There are 35 recorded reference-process conflicts and two output conflicts, listed
item by item in the report. Keep these visible when adapting the evaluator. Also
retain inherited source-task ambiguities as source caveats; they have not been
independently re-proven for every Omni redesign. None of these flags automatically
exclude an item or waive a scoring requirement. The release's acceptance scores are
production review judgments, not VBVR reasoning evaluation scores.

## Reproduce locally

```bash
.venv/bin/python scripts/omni_reasoning/build.py
.venv/bin/pytest -q tests/test_omni_reasoning_prompts.py
.venv/bin/ruff check scripts/omni_reasoning tests/test_omni_reasoning_prompts.py
```

The build requires the pinned local Omni release and Blender prompt revision.
`--prompts-only` skips media packaging. The normal build also writes audit thumbnails
and a review page. It creates a separate local bundle and does not generate videos,
publish a dataset, or alter the evaluation kit.
