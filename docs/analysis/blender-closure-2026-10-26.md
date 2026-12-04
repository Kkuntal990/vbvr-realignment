# Blender prompt and reference closure

Status: complete locally. All 36 outstanding Blender review cases are closed.

The owner selected “Finalize prompts and repair affected Blender reference videos.”
This closes the outstanding Blender cases from the October 23 prompt review. It
is separate from model evaluation and natural-domain EvalKit qualification. The
previous WAN smoke Job was deleted at the owner's request; no model generation
is being resumed here.

The review contained 464 OK, 1 EDIT, 11 STAGING_ISSUE and 24 OWNER_CALL decisions.
The 36 unresolved cases are recorded with their original evidence and final
resolution in `outputs/blender-closure-20261026/ledger.json`. Earlier render flags
for all 500 clips are preserved in `legacy-flags.json`; those historical flags
are not silently deleted or counted as newly reviewed clips.

| Family | Outstanding clips | Resolution |
|---|---:|---|
| G-167 | 5 | Use a distinct matte red marker material; the original name collided with an emissive material and rendered pink. |
| G-217 | 1 | Aim the camera at the selected button and verify it projects to the exact image center. |
| G-222 | 1 | Separate the teal distractor; preserve the intended tangent pair and its contact marker. |
| G-240 | 2 | Recover the omitted pale circle and its border growth in 00002. Retain 00003 as a valid already-bordered no-action control. |
| G-3 | 5 | Remove all answer-derived sorting outlines; retain the dishes and sorting animation. |
| O-23 | 2 | Place the START cue above the initiating phone, clear of foreground occlusion. |
| O-24 | 1 | Highlight the fourth, last-fallen domino from native frame index 83 onward. |
| O-25 | 3 | Correct arrow/outline wording; show the destination guide on the upper brick surface and frame the incoming motion. |
| O-29 | 5 | Turn each absorbed target group red at contact, preserve exact group counts, and retain non-interpenetrating motion. |
| O-30 | 5 | Insert cartons in left-to-right destination order, preserving final slots and output indices. |
| O-61 | 1 | Preserve positions 4 and 7. Clarify sequential slot counting and final gap closing consistently across all five prompts. |
| O-65 | 5 | Remove pre-sorted outlines and animal-name destination labels, restore a plain baseline, and frame all moving silhouettes. |

The final artifact delta is 33 videos and 13 prompts across 39 distinct items. Four of the prompt edits
are otherwise-OK O-61 siblings receiving the same indexing clarification. The
no-action G-240 control needs no changed artifact. Nothing substitutes a weaker
task description for a known incorrect reference outcome.

O-61/00000 was checked temporally: at frame 40 the second new diamond occupies
slot 7 with slot 6 empty. At frame 41 the row closes the gap. The final sixth-place
position therefore does not justify changing the instruction from 7 to 6.
Evidence: `outputs/blender-closure-20261026/o61-slot-audit.jpg` and the saved r1
prompt-review rationale. G-3 retains the source's unspecified order between the
two type groups; each group must be internally sorted. Neither valid reference
is being represented as the only possible answer.

Implementation lives in `scripts/blender_closure/`. `prepare.py` makes an isolated
source snapshot, records source hashes, applies context-checked patches and saves
the exact diff. It never edits the frozen release or the existing scene modules.
`repairs.py` contains scene corrections; `recover_circle.py` recovers the missing
component from the pinned abstract reference. `audit.py` checks decoded media and
scene contracts. `finalize.py` requires hash-bound visual acceptance, validates
prompt preconditions, preserves other-domain files byte-for-byte, synchronizes
all prompt representations and regenerates the release checksum manifest.

All 33 samples passed the final preview sweep. The full batch uses native frame
counts, native frame rates, 1024-square output and 96 Cycles samples. The final
bundle also strengthens the small LEGO placement outline and matches the domino
highlight onset to the source video. GPU rendering uses one permitted generic
GPU, two concurrent Blender processes, 2 CPUs and 4 GiB RAM, with matching CPU and
memory requests/limits. No A100/H100, priority class or tolerations are requested.
All cluster resources belong to namespace `svcl-self-improve`; immutable source
and outputs are under `/outputs/blender-closure-20261026/`.

Eight release-guard and source-packaging tests pass. They cover stale prompt rejection, domain scope,
duplicate edits, reproducible content-sensitive archives, decoded first-frame identity, wrong media dimensions/frame
count/frame rate, modified video bytes and missing visual acceptance. Renderer
checks additionally examine every absorption material on every frame, insertion
order, all-frame framing, source geometry and collision constraints. Numerical
scene checks complement visual inspection; they do not establish evaluator
accuracy or guarantee the absence of every possible dataset defect.

Research context: reused the shared literature review and a targeted Paper
Lantern survey (108 papers explored, not individually verified). MoVer
(arxiv:2502.13372, via Paper Lantern) motivates checking temporal predicates
instead of accepting only final-state agreement. No learned video editor or
performance claim from that paper is used here. The raw survey is archived in
`outputs/blender-closure-20261026/paper-lantern.json`.

The completed release is [`outputs/vbvr-domain-transfer-blender-r2`](../../outputs/vbvr-domain-transfer-blender-r2/).
It retains all 500 Blender items and the paired abstract/photoreal domains. The
frozen `outputs/vbvr-domain-transfer` release remains unchanged. No publication,
upload, commit or model evaluation was performed.

Final validation decoded all 1,812 repaired frames at the original dimensions,
frame counts and frame rates. All 33 repairs passed their scene contracts and
sampled visual acceptance. Visual review used first/middle/last comparisons for
all repairs, expanded temporal sheets for the scene/visibility repairs, and event
boundaries for absorption, insertion and endpoint highlighting. This is AI visual
review with deterministic checks, not independent human annotation or visual
inspection of every frame. Existing O-65 transit overlap and the source's valid
G-3 group-order ambiguity were not redefined as new correctness guarantees.

All 7,512 original release files passed the original checksum manifest. The new
release passes all 7,559 manifest entries; 7,357 existing files are unchanged and
155 changes are confined to the explicit Blender/root metadata allowlist. All
4,502 abstract/photoreal files and prompt manifests remain byte-identical. All 500
Blender prompts match across text files, CSV and JSONL; the 33 replacement I2V
first-frame PNGs exactly match the decoded first frames of their new videos.
Eight focused tests and Ruff pass.

The source bundle SHA-256 is
`b463e186d624a89d360395cf9ed885d65455bd40439c4d3eedee0cbb4aefe054`;
the release manifest SHA-256 is
`f75c41407c3df706b32aa5006c60bc0e036e9f95cffa83740ccf497caa610b8c`.
The release includes the source archive, exact patch, acceptance receipts, original
review evidence, prompt diffs and full-render review sheets under
`prompts/blender-closure-r2/`. Additional execution and verification records live
in `outputs/blender-closure-20261026/`: `completed-job.json`, `completed-pod.json`,
`production.log`, `release-verification.json`, `source-review.json` and
`legacy-flags.json`.

The full Job completed successfully in approximately 38 minutes on one Quadro
RTX 6000. Live checks showed 100% GPU utilization; per-clip reports retain sampled
aggregate utilization across both concurrent processes. All closure Jobs and the
CPU staging pod were removed, and absence was verified in `svcl-self-improve`.
The earlier WAN smoke remains stopped. Any future generation bundle must be
regenerated against the r2 root and its hashes; the old staged r1 bundle does not
pick up these changes automatically. VBVR EvalKit's natural-domain perception
adaptation remains a separate unfinished task.

To recheck the saved media, run:

```bash
.venv/bin/pytest tests/test_blender_closure.py -q
.venv/bin/ruff check scripts/blender_closure tests/test_blender_closure.py
.venv/bin/python scripts/blender_closure/audit.py --renders outputs/blender-closure-20261026/blender-closure-videos-r5/videos
```

`audit.py` records numerical checks separately from `acceptance.json`; it never
promotes an unreviewed video to accepted. `finalize.py --destination <new-path>`
can rebuild from the retained accepted bundle. Do not overwrite the pinned source
archive with `prepare.py` when reproducing this exact release.
