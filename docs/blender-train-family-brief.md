# Family brief: porting one VBVR family to the Blender training set

Read `docs/blender-train-1m-plan.md` first. This brief is the recipe the four pathfinder
families (O-53, G-15, O-23, O-12) established; follow it in order and stop at a failed gate.
All rendering, probes included, runs on cluster pods (`scripts/blender_train/submit.py`),
never locally.

## 1. Measure the source before writing code

Use the 200 staged clips in `outputs/omni-train/train-r1/source/<F>/` (each has
`ground_truth.mp4`, `first_frame.png`, `final_frame.png`, `params.json`).

1. Profile the parameters over all 10,000 clips (`params.iter_family`): which keys vary,
   their ranges, colour vocabularies, constants. Ranges exceed the five bench samples.
2. Measure the drawing constants from pixels: sizes, stroke widths, exact colours,
   background, draw order. Do not guess them; every pathfinder had at least one wrong guess
   (hand order, X stroke width, arrow geometry).
3. Fit the timing on 20 clips, then confirm on all 200: hold lengths, per-step frames,
   easing, and the frame-count formula. Each pathfinder's count was an exact formula of
   the parameters (O-23: it depends on the *falling* run, not the piece count).
4. For routes or choices the parameters leave open, test whether a deterministic rule
   reproduces the tracked source (G-15: BFS order L,U,D,R matched 200/200). Track only if
   no rule does.
5. List what is not in the parameters (O-23 piece size, O-12 outlines). Either the
   natural design does not need it, or calibrate it once per family from source frames
   (`scripts/blender_train/calibrate_o12_shapes.py` pattern), never per clip.

## 2. Adapter (`src/think_gen/blender_train/adapters/<f>.py`)

`build(clip) -> TaskRecord`: every entity with geometry, colour and a per-frame track;
`answer`; `events` (key frames for masks and checks); `flags` for source facts that are
not rendered or are defective. Put fitted constants and their evidence in the module
docstring. Optional `calibrate(rec, first_frame)` only for fields the parameters lack, used
by G1 only. Diagram furniture with no natural counterpart (legends) goes in
`scene["g1_ignore"]` and a flag.

Gate G1: `scripts/blender_train/gate_g1.py --family <F> --limit 200 --controls 20`. Pass is
≥ 99 % of clips and **zero** controls wrongly passed. A blind control means the check is
broken for this family; fix the check, never the threshold.

## 3. Design (`src/think_gen/blender_train/blender/designs/<f>.py`)

For an In-Domain family, transfer the eval design; do not redesign it.

1. Find its builder (`vendor_eval_r2/cards.json`, the reuse table in the plan, Appendix A).
2. Card path (`render_any` generic): synthesise the eval `input.json` and call
   `designs.generic.build` (G-15 pattern). Review scene: synthesise `P` and call
   `designs.review.build` (O-12 pattern). Hand-built: copy the construction into the design
   and generalise it (O-53, O-23 patterns).
3. Remove sample-specific inputs (per-sample tables, `int(sample)` indexing, hard-coded
   counts, recovered polygons) by deriving them from the record. Record every deviation
   from the eval card in the module docstring.
4. Physics families: simulate per clip and **refuse** the clip (raise) when the outcome or
   settling differs from the record (O-23 pattern). Never adjust the answer to the sim.
5. Return `Built`: `entity_objects` for every task entity, `anchors` that are independent
   of the animation code (e.g. record position mapped through the binder's calibration),
   `identity_objects` for colour-carrying parts, `audit["identity_entities"]`, and a
   `state_key` so repeated states render once.
6. Prompt: `phrase_map(rec.prompt, RULES)` on the v8 text. Rules must match all 10,000
   prompts of the family (check offline); never prepend a scene sentence that repeats or
   contradicts the v8 text, and never reintroduce text v8 removed.

## 4. Probe and verify

`submit.py --run <f>-probe1 --family <F> --n 8`, then
`fetch_verify.py --run <f>-probe1`. Pass is 8/8 with no blind control, and the review sheet
(source above render at the same frames) looks right to a person: objects recognisable,
setting credible, nothing clipped, motion plausible. A failed verifier check is a finding:
the four pathfinders' probes found a mask encoding bug, an outcome-flipping sign error, an
illegible mover and a colour check sampling the wrong part. Fix the cause and re-probe.

## 5. Hand-off

Modules named by convention (`G-131` -> `adapters/g131.py`, `designs/g131.py`) are found
without a registry edit. Add tests in `tests/blender_train/test_<f>.py`, and report the G1 +
probe line for the plan's status table. Do not start a pilot (200 clips) without the owner's
design approval (gate G3).

## 6. Rules when several families are ported in parallel (owner go-ahead 2026-11-21)

The owner confirmed the D1–D8 defaults on 2026-11-21. Several agents work in the same
worktree at once, so:

- **Own files only:** `adapters/<f>.py`, `adapters/data/<f>_*.json`, `blender/designs/<f>.py`,
  `tests/blender_train/test_<f>.py`, `scripts/blender_train/<f>_*.py`. Do not edit the
  registries, docs, `experiments.md`, `pyproject.toml` or `vendor_eval_r2/`.
- **Shared modules** (`record`, `raster`, `gate_g1`, `verify`, `params`, `cluster`,
  `pod_worker`, `blender/runtime`, `blender/common`, `designs/generic`, `designs/review`,
  `scripts/blender_train/*.py`): change only when the family cannot be done otherwise, keep
  the change additive and backward compatible (an opt-in attribute or parameter, default =
  old behaviour), re-read the file right before editing (another agent may have changed
  it), run `pytest tests/blender_train`, and list the change in the report. Never change a
  threshold to make a family pass.
- **Commands:** run from the worktree with `PYTHONPATH=src .venv/bin/python …`. **CPU-heavy work
  (G1, answer controls, measuring over many clips, pytest) runs on the cluster, never locally**
  (owner, 2026-11-23): `scripts/blender_train/cluster_run.py --name <f>-g1 --cpu 8 -- <command>`
  runs the command unchanged on a CPU pod with the PVC data linked in and fetches results back.
  Staged sources for all 100 families are on the PVC (`/outputs/blender-train-1m/source`). Run names `<f>-probe<N>` (lower case, no
  dash in `<f>`, e.g. `g131-probe1`). Delete your Jobs when done
  (`kubectl delete job -n svcl-self-improve bt-<run>`). If `think-gen-mon` is gone, recreate it
  with `kubectl apply -n svcl-self-improve -f ../vbvr-realignment/k8s/pod-monitor.yaml`.
- **Look reference:** the eval release frames are in
  `outputs/vbvr-domain-transfer-blender-r2/blender/<class>/<F>_*/<sample>/`; put one beside
  your probe sheet and check the look is the same design.
- Never commit, never render locally, never run more than the 8-clip probe per attempt.
