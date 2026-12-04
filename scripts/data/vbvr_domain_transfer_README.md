---
license: other
license_name: mixed-see-licence-section
task_categories:
- image-to-video
language:
- en
tags:
- video-reasoning
- visual-domain-shift
- benchmark
pretty_name: VBVR Domain Transfer
size_categories:
- n<1K
configs:
- config_name: default
  data_files:
  - split: test
    path: index.csv
---

# VBVR Domain Transfer

All 500 VBVR-Bench items (100 task families x 5 samples) in three visual domains, in one place.
Within an item, all three clips are twins: same task, same latent state, same answer, but a
different look.

| domain | what it is | clips | prompt set |
|---|---|---:|---|
| `abstract/` | the original VBVR-Bench clip (flat shapes, grids) | 500 | `prompts-r1` abstract twin; VBVR-Bench original kept |
| `blender/` | a Blender re-staging rebuilt analytically from the item's stored state | 500 | `prompts-r1` natural; earlier VisualShift prompt kept |
| `photoreal/` | an accepted photoreal video (Gemini Omni edits, many on exact composites) | 500 | `prompts-r15` (390 of 500 revised against r1) |

## Layout

```
<domain>/<class>/<task>/<sample>/
    abstract:  ground_truth.mp4  first_frame.png  final_frame.png  prompt.txt  prompt_original.txt
    blender:   video.mp4  first_frame.png  input.json  meta.json  prompt.txt  prompt_original.txt
    photoreal: video.mp4  first_frame.png  meta.json  prompt.txt
index.csv        one row per item: bench_id, split, class, family, task, sample + every domain's paths and prompts
families.csv     one row per family: task, split, class, reorg bucket, open photoreal issue
prompts/<domain>.jsonl   the prompt set of each domain, with the earlier prompt and its source
prompts/revision-r1/     rules, report, per-family policies and blind A/B of the r1 revision
prompts/revision-r15/open_issues.json   photoreal staging issues still open
release.json, SHA256SUMS
```

`<class>` is `Pure_Reasoning` or `Instruction_Following`. `<task>` is the VBVR-Bench task folder
name (`G-131_select_next_figure_increasing_size_sequence_data-generator`), so a path tells you
domain, class and family at a glance. The split (In-Domain_50 / Out-of-Domain_50) is in
`index.csv` and `families.csv`, and `bench_id` is the item's VBVR-Bench path.

| | Pure_Reasoning | Instruction_Following | total |
|---|---:|---:|---:|
| In-Domain_50 | 31 families / 155 items | 19 / 95 | 50 / 250 |
| Out-of-Domain_50 | 13 / 65 | 37 / 185 | 50 / 250 |
| **total** | **44 / 220** | **56 / 280** | **100 / 500** |

The class comes from `May-apple/VBVR-Test-Bench`, which sorts all 100 bench families. The same
authors' training `TASK_INVENTORY.json` agrees on all 50 In-Domain families and does not cover the
Out-of-Domain ones. For Pure_Reasoning families, `reorg_bucket` in `families.csv` records whether
VBVR-Reorganized rewrote that family's bench prompt (`rewritten`) or left it as it was (`unchanged`).
Those reorg bench prompts are **not** included: 71 to 112 of them describe a different instance
than the clip they go with.

## Using it

A model gets the domain's `prompt.txt` and that domain's `first_frame.png`, and its output is
scored against that domain's video. Only compare scores within a domain, anchored to its own
floor and ceiling: VBVR-EvalKit locates task elements by hard-coded colour, so it scores
`abstract/` only. Use the natural evaluator for `blender/` and `photoreal/`.

## Provenance

- **abstract**: byte-identical to `Video-Reason/VBVR-Bench-Data` (every file checked against its
  upstream SHA-256). `prompt_original.txt` is VBVR-Bench's own prompt; `prompt.txt` is the r1
  revision of it, which holds the same information as the Blender r1 prompt.
- **blender**: byte-identical to `xvreason/vbvr-natural-thinkgen` at tag `prompts-r1` (same clips as
  `XVReason-VisualShift/vbvr_bench_visual_shift`, only the prompt text differs). `input.json` is the
  recovered task state the clip was rendered from, and `meta.json` holds its render record.
- **photoreal**: the 500 accepted Omni videos as of 2026-10-15, published here for the first time.
  This supersedes the 409-video snapshot in `xvreason/vbvr-natural-omni` (2026-10-07). `meta.json`
  records the collector source (single take, per-step repair, re-staged composite, …), the run
  and attempt, and the video's size, rate and frame count. `first_frame.png` is frame 0 of the
  video, decoded losslessly.

## Known open issues

These are recorded per item in `photoreal_open_issue` and listed in
`prompts/revision-r15/open_issues.json`:

- **O-2**: the spotlight staging mixes light additively, so the merged colour differs from the
  abstract clip's pigment (subtractive) answer. The photoreal prompts say additive mixing.
- **O-15**: nothing in the photoreal first frame shows the ball's initial direction, so the
  prompts leave the direction out.
- **G-54**: the clear tubes are already visible in the first frame, so the route is shown before
  the liquid flows.
- **G-147/00003**: two items differ from the rest, not one.
- **O-36**: samples 00000/00003 move the boxes one at a time; 00001/00002 pull the mat instead.
- **O-6/00000, 00002**: the object turns anticlockwise to the correct end pose; the prompt says clockwise.
- **O-61**: the apple tree keeps the count but not the positions, so the prompt asks for the count only.

Many photoreal acceptances rest on deterministic checks plus our own frame review, not on an
external judge.

## Licence

VBVR-Bench is Apache-2.0, and its terms apply to `abstract/` and to everything derived from it.
The Blender scenes and renders, the photoreal videos and the revised prompts are released under
CC BY 4.0. HDRIs and PBR textures come from Poly Haven and ambientCG (CC0).
