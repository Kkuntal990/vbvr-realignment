# VBVR-Natural prompts

Writes, audits and publishes one VBVR-style prompt per clip of the natural dataset
`xvreason/vbvr-natural-2500`. Each prompt is the clip's abstract VBVR-Bench prompt adapted
to the natural video. It keeps the same task, numbers, ordinals and process clauses, names
the real objects the frames show, and reveals no more of the answer than the bench prompt
does. The rules are in `docs/natural-prompts/BRIEF.md`, and the accuracy audit is
described in `docs/natural-prompts/AUDIT.md`.

**This pipeline owns the dataset's `prompt` column** (root `metadata.csv` and
`meta/<family>.jsonl`, since tag `natural-prompts-v2`). Video uploaders in
`scripts/pilot_real/` and `scripts/blender_natural_2500/hf_upload.py` keep the Hub's
prompt for unchanged videos. A new or re-rendered clip goes up with an empty prompt,
which you then fill with the steps below. See `scripts/pilot_real/prompt_guard.py`.

## Steps

The work root holds packets, per-family work files and the compiled set, for example
`outputs/natural-prompts-20260923`.

1. **Packets.** `build_packets.py --snapshot <hf snapshot> --bench-root <vbvr-bench> --out <root>/packets [--families F1,F2]`
   joins each clip to its bench sample by family and sample, and verifies the ground-truth
   hash and the prompt text. It writes the abstract and natural key frames, a contact
   sheet, small working images (`*_full.jpg` are the originals) and `packet.json`.
2. **Design → review → revise → re-check.** `workflows/design_review_lanes.js`, a Workflow
   script, runs sequential lanes of per-family agents that write
   `work/<F>/{draft1,review1,draft2,review2}.json`. Run agents at `medium` effort, one clip
   per turn, and save after every clip: a turn that thinks for more than about 3 minutes
   gets dropped by the connection.
3. **Accuracy audit.** `workflows/accuracy_audit.js` checks every claim in each prompt
   against the frames, corrects inaccuracies (`work/<F>/audit.json`), and has a fresh
   verifier confirm each correction (`audit_check.json`).
4. **Compile and lint.** `compile_prompts.py --root <root> --out <root>/final` writes
   `prompts.jsonl`, `metadata.csv` and `lint.json`. The verifier's text wins, then the
   auditor's, then the drafts.
5. **Owner review page.** `build_review_page.py --root <root> --final <root>/final --pinned <rev> --out page.html`
   builds a single page (`review_page/`) with a verdict per clip, stored in the page's
   database. Clips are matched to uploaded videos by their unique byte size.
6. **Publish.** `publish_root_prompts.py --final <root>/final --version vN [--apply]` writes
   the prompt column into `metadata.csv` and `meta/*.jsonl` in one commit, tags it
   `natural-prompts-vN` and reads it back. It refuses to commit if any video on the Hub has
   changed since the prompts were written, or if any row would be left without a prompt.
   `publish_hf.py` is the older side-folder publisher (`prompts/v1/`).

## Replacing published videos

Every change to a published video is logged in the dataset's `CHANGES.md` and `changes.jsonl`
(`changelog.py backfill` rebuilt the history from the Hub's commits). A re-render ships
only through `publish_video_update.py`: one commit carries the new videos, their
`metadata.csv` and `meta/<family>.jsonl` rows, prompts written against the new files'
SHA-256, and the change-log entry. A second commit stamps the entry with the first commit's
id. The script refuses a clip whose prompt was written for another render.

`update_family.py` drives one family through this, using the family's latest unpublished
entry in the work root's `revision-queue-*.json` (its `render_out/<F>/<S>/{video.mp4,render.json}`):

1. `update_family.py prepare F` writes `spec-F.json`, stages the new videos, moves the
   superseded samples' packets, web clips and work entries to `superseded-<HEAD>/`, and
   builds packets for the new renders. Unchanged samples keep their work.
2. Run `workflows/design_review_lanes.js` for `F`.
3. `update_family.py audit-input F`, then run `workflows/accuracy_audit.js` for `F`.
4. `update_family.py finish F --apply` publishes, reads the result back, and transcodes web
   clips whose byte sizes are unique (the review page matches clips to assets by size).
   Upload them to the page, then rebuild it with `--pinned <new HEAD>`. The page shows the
   published version of any sample whose re-render is still in the pipeline.

Edit the spec's `title` and `details` before `finish`: they become the public change-log
entry. `hf_watch.py` exits when the dataset gets a commit this pipeline did not make, for
example from another uploader.
