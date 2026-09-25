# Native source timing evidence

The first three inspected production plans and source contracts had correct object
counts and selected endpoints, but inaccurate transition descriptions. G-131/00001
described an abrupt ring at 0.875 seconds; the visible ring grows from approximately
0.700 to 0.967 seconds. G-134/00001 placed its ring onset at 0.500 seconds; changed red
pixels are already present at 0.333 seconds. G-138/00001 described an instant black
border at 1.033 seconds; the border gradually darkens from 0.533 through 1.267 seconds.
That source lasts 1.300 seconds: its last-frame timestamp is not its full duration.

These are thresholded visible-pixel measurements. The earlier manual audit's stricter
red-on-white threshold detected G-131/00001 at 0.733 seconds and G-134/00001 at 0.367
seconds. Both measurements and their criteria are retained; neither estimates hidden
renderer timing behind an opaque target.

`source_marker_audit.py` reads every native frame and verifies the pinned source SHA.
Its v3 scan checked all 500 sources in 92.7 seconds. It accepted 45 gradual static-scene
annotations across 10 families and abstained on 455 sources. It does not infer counts,
solve tasks, certify generated video, or silently label every ring as expanding.

Red expansion requires a thin circular ring, a non-filled final interior, a stable
center, monotonic measurable radial growth and no other significant changing regions.
Darkening borders must follow an existing shape boundary and change monotonically.
The JSON records all thresholds, actual native frame indices, bounding boxes and
per-frame measurements. Dynamic scenes, fixed-radius appearances, ambiguous contours,
disappearance and unsupported color changes abstain. Versioned previous outcomes are
retained, and stricter abstentions retire earlier active automatic measurements.

One additional source, G-131/00004, has a separately labeled manual validation. Its
triangle touches the final ring at two corners, defeating the generic closed-hole
test. A native-frame visual check and independent circle fit established the ring
geometry. The unchanged full-video static/radial tests then measured onset at 0.400
seconds and final growth at 0.967 seconds. `source_marker_manual.py` accepts only this
exact source SHA; it retains the generic abstention and cannot override a failed
full-video check. Reapply this explicit manual measurement after a fresh automatic scan.

The supplements live in `inputs/FAMILY/SAMPLE/recovered-geometry.json` and point to
SHA-pinned measurement artifacts. Existing source-review inputs already load this
evidence, so independent source contracts must be regenerated as new attempts when
their input hashes change. Provider response JSON and the frozen reviewer protocol
are not edited.

`source_plan_revision.py` creates `reviewed-plan.json` only for completed, unfrozen
plans with applicable measurements. It changes only `events` and `video_instruction`,
preserving the exact image prompt, scene, mappings, inventory, target, ending and
camera fields. Provenance records the old provider output, source, measurement and
revised-plan hashes. The helper requires production generation-spec absence and
defers G-131/00003 until the root agent explicitly authorizes its supersession.
The controller must remain drained while revisions are staged and source hashes,
provider hashes and absence of a new freeze must be checked again at staging.

Run the offline evidence and local revisions, without Google API calls:

```sh
python -m scripts.natural_omni.source_marker_audit
python -m scripts.natural_omni.source_marker_manual
python -m scripts.natural_omni.source_plan_revision
python -m pytest tests/natural_omni/test_source_marker_audit.py -q
```

The staging manifest and detailed audit notes are under the campaign's `preflight/`
directory. All measurements remain evidence with explicit scope, not broad validation
of the remaining families or a claim of pixel-accurate generated motion.
