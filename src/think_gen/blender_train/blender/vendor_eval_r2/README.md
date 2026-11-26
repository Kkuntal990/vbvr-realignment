# Vendored eval scene library (frozen)

Exact copy of the `.py` files and `cards.json` from the Blender closure source bundle that
produced the `vbvr-domain-transfer-blender-r2` release:

- archive: `outputs/blender-closure-20261026/bundle.tar.gz`
- SHA-256: `b463e186d624a89d360395cf9ed885d65455bd40439c4d3eedee0cbb4aefe054`
- recovered input directories were not copied (training builds input from parameters).

Do not edit these files. Training designs import their primitives and materials
(`render_designs`, `stage`, `kits`, `review_objects`, ...) by putting this directory on
`sys.path` inside Blender, and copy a family's construction code into
`think_gen/blender_train/blender/designs/<family>.py` when it needs generalising.
Family builder functions here were checked byte-identical to the per-family bundles for
O-53 (`bb1c47d1…`), O-23 (`f48f618c…`); shared modules (`stage`, `kits`, `review_objects`)
are newer than those bundles, so gate G2 re-checks the look against the release frames.
