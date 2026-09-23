# Owner review acceptance gates — September 22, 2026

These gates apply to every newly rendered sample, including revisions made before
the owner's consolidated feedback. Rendering completion is not visual acceptance.
All five native samples and all five natural samples must be checked per family.

1. **Recognizable objects.** Name each real substitute and verify its visible
   identifying details: cookie crumb and icing, LEGO studs and seams, car wheels
   and windows, cloth folds, lamp housing and cables, etc. A colored extruded
   polygon alone fails. Preserve source shape classes, holes, colors, count and
   identity. Contextual props must not be mistaken for task objects.
2. **Readable framing.** Use the closest fixed framing that contains every relevant
   object, its full trajectory and its destination. Verify initial, intermediate,
   event and final frames; no clipped markers or tiny task objects. Assess the camera family by family. Keep viewpoints that already work. Restore an angled perspective only where flattening has harmed realism or visible depth; do not apply a blanket camera change. Check marker attachment and trajectories after camera projection.
3. **Destinations.** Where the task has destinations, show persistent, clearly
   distinguishable outlines or labels from the first frame. Verify the marker
   geometry and final object alignment independently of the animation code.
4. **Physical consistency.** Rigid props keep identical mesh, scale and color.
   Check swept paths and contacts, support, attachment, collisions and release.
   Objects cannot pass through or merge into other solids. Use material behavior
   only when appropriate (light mixing, water, dough or putty); document any
   source animation that is a stop-motion or annotated comparison.
5. **Source fidelity.** Compare normalized trajectories, event order, starts,
   destinations, rotations, counts, visibility and timing against the actual
   abstract video. A generic family prompt does not override sample-specific
   evidence. Surface source conflicts explicitly; never silently invent a rule.
6. **A credible setting.** Relevant details make the setting recognizable without
   obscuring the task. Gardens need plants, soil and context; aquariums need tank
   walls, water and aquatic equipment; laboratories need glassware, supports,
   connections and working surfaces. Random decorative geometry fails. A bare plane with one or two props is insufficient: the visible surroundings must establish the actual setting (bakery, workshop, garden, farm, laboratory, etc.). Mountains must read as a natural landscape, with rock faces, vegetation, distant terrain and sky, rather than clay on a board.

Each sample's review record must include its source hash, rendered video hash,
mechanical checks, visual observations and one of `accepted`, `needs_revision`,
or `pending`. Missing visual review prevents acceptance. Archive render-job logs
and remove completed review jobs, while retaining outputs and source bundles.
