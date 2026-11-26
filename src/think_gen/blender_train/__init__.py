"""Blender natural-domain training set built from VBVR generator parameters.

Plan: ``docs/blender-train-1m-plan.md``. The package is split by where code runs:

* host Python (no ``bpy``): task records, adapters, rasteriser, gates, cluster tooling;
* ``think_gen.blender_train.blender``: code imported inside Blender 4.3.2.

The task record (:mod:`think_gen.blender_train.record`) is the single source of truth for
one clip. The abstract rasteriser, the Blender builder, the verifier and the prompt all read
it, so they cannot disagree about what the clip contains.
"""
