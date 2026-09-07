# VACE prompt recovery and naturalness audit

Date: 2026-09-07. Branch: `natural-omni-v2v-codex`.

The latest material-compositor experiment does not meet the requested naturalness
standard. It retains some abstract geometry well, but substitutes flat masked
textures and pasted props for a coherently photographed scene. Its Google video
request then limits changes to material detail. This is a visible regression from
the complete-scene references used by the historical VACE experiment.

## Evidence and provenance

[Exact prompt archive](natural-vace-50-exact-prompts.json) contains **all 50 original
image-edit prompts**, their saved video and negative prompts, actual inference
settings, and input hashes. The image instructions were recovered verbatim from
historical image tool calls, rather than inferred from the preparation script.
All 50 saved reference images match their VACE batch inputs by SHA-256. The five
variants within each family use byte-identical control videos.

The historical image editor was the **Codex built-in `image_gen.imagegen` tool**.
Its public backend model ID is absent from the saved calls. These references must
not be attributed to Google or a guessed image-model version. This is historical
provenance; the user's Google-only API constraint continues to govern future work.

The video model was **`alibaba-pai/Wan2.2-VACE-Fun-A14B`**, called with both
`vace_video=control_video` and `vace_reference_image=reference_image`. Actual saved
runs used 512×512 output, 16 fps, 16 denoising steps, CFG 5, and VACE scale 1.
Do not confuse these settings with the runner's higher CLI defaults.

Historical code, in the sibling `vbvr-natural-frontier` worktree:

- `scripts/themes/prepare_vace_a14b_50.py`: scene/action prompts and full abstract
  control preparation; aspect-fit without cropping, resample to 16 fps, repeat
  the last frame to satisfy the model's 4n+1 frame requirement.
- `scripts/themes/run_vace_a14b_batch.py`: actual joint video/reference invocation.

Saved inputs, prompts, outputs and reports are in the main `vbvr-realignment`
worktree at `outputs/natural-vace-50/batch/<family>/00/variants/<variant>/`.
Later reference-repair experiments are excluded from this archive.

## What changed in our latest Google experiment

| Component | Historical VACE experiment | Latest Google material-compositor experiment |
|---|---|---|
| Image edit | Whole abstract first frame becomes one complete photographed scene | Generate empty material plates and isolated props |
| Object mapping | Circle → billiard ball; walls → actual hedges; interface → optical apparatus | Source masks filled with textures; sprites pasted at measured locations |
| Lighting and depth | Image editor generates the scene's materials, scale, shadows and depth together | Local 2D compositing, approximate shadows; no full physical lighting or ball rotation |
| Video source | Full original abstract control video | Full locally composed natural draft |
| Appearance reference | Complete edited natural first frame | First frame assembled from materials and sprites |
| Video instruction | Describe photographed scene and required action | Improve material detail only, preserve the assembled video |

These are exact instructions from the latest code:

- `scripts/natural_omni/groundtruth_assets.py`: “APPEARANCE ASSET for a controlled
  compositor; it is not a finished task frame.”
- Maze soil asset: “Remove the maze, all plants, all shadows cast by plants, all
  colored markers and vehicles.”
- `scripts/natural_omni/groundtruth_render.py`, ball video: “Improve photographic
  surface detail only.”
- Stage video: “Improve the photographic stage-floor texture only.”

The visual comparison makes the consequence concrete: the old maze has coherent
hedge scale, height and contact shadows; the new maze has large leaf texture
clipped into a binary wall mask. The old optics frame depicts a laboratory
apparatus; the new frame is dominated by two flat regions and overlaid rays.
Asking the video model to preserve that composition gives it little scope to
recover the missing scene structure. This is an explanation supported by the
inputs and prompts, not a controlled estimate of one model's superiority.

The comparison sheet is saved locally as
`outputs/natural-omni-prompt-audit/vace-vs-composite.jpg`.
**It compares different benchmark instances and is only a qualitative appearance
comparison.** The historical O-18 example has a 55-degree incident angle; the
current one is about 7 degrees. Historical spotlight examples are O-16 additive
mixing; the current smoke family is O-17 subtractive mixing. The old ball prompt
specifies five bounces and a black ball; the current fixture uses a green ball
and has six measured boundary contacts. None of those old constants should be
copied into current prompts.

The historical outputs also contain fidelity errors: the illustrated billiards
output adds a ball, for example. Better appearance is not proof of correct task
transfer. Conversely, our 422 passing native-draft checks measure narrow
color/geometry properties, not naturalness, and do not qualify this pilot as a
successful natural transfer.

## VIPE sources and the distinction that matters

VIPE edits the complete task image, optionally filters candidates, then generates
a video from that image and a task instruction. It does not supply our kind of
full ground-truth control video.

Primary sources: [paper](https://arxiv.org/html/2607.25537v1),
[author prompts in the appendix](https://arxiv.org/pdf/2607.25537#page=20),
[project examples](https://visual-prompt-engineering.github.io/).

## Correction for the Google-only pipeline

1. Restore the **complete-scene first-frame edit**. Use the abstract first frame
   as the geometry reference and explicitly map every relevant element to a
   physical object in a coherent setting. Request consistent material scale,
   depth and illumination across the whole image. Do not erase task objects to
   make plates for local reconstruction.
2. Review complete-frame candidates against both appearance and task structure.
   Check counts, locations, geometry and initial state separately from coherent
   light, material scale, object integration and photographic appearance. Reject
   every candidate if none satisfies both; never substitute a flat composite as
   an accepted natural frame merely because its masks pass.
3. Give Omni the full **abstract** source video and accepted natural first-frame
   reference with explicit input roles. Describe the natural scene and physical
   correspondences positively, then give source-derived motion, event and final
   state constraints. Preserve the reasoning state while allowing the renderer
   to create consistent shadows, highlights and natural surface appearance.
4. Maintain separate realism and fidelity decisions on raw output. Endpoint
   agreement cannot compensate for wrong intermediate events. More verbose
   instructions alone do not provide VACE's dedicated control mechanism.

This restores the strongest visual ingredient of the older approach, but the
previous direct Google edits already demonstrated motion errors. It is not an
established solution to those errors. Extra ground-truth information only helps
when the model actually obeys it. The next comparison must use the same pinned
instances, accepted whole-scene references and unchanged source timestamps.
For current O-17, use a programmed stage projection with the source's specified
intersection color; do not assert that ordinary additive spotlights implement
subtractive color mixing.

No new image/video API generations were submitted for this audit.

## Exact historical prompts

The following are verbatim historical instructions, including instance-specific
constants. They are evidence, not ready-to-submit prompts for the current fixtures.

### O-15: billiards_table

Image edit (historical session line 11092):

```text
Use case: photorealistic-natural
Asset type: VACE reference frame for a controlled video-reasoning benchmark
Primary request: Transform this abstract diagram into a photorealistic locked straight-down photograph of a regulation billiards table. Replace the white background with deep green wool felt and dark walnut cushion rails. Replace the small black circle with exactly one polished black billiard ball at precisely the same center and apparent diameter. Replace the short orange velocity arrow with the tip of a real wooden cue aligned in exactly the same direction, stopping just behind the ball without touching it.
Composition/framing: square, perfectly top-down, full bounded playing surface visible, no perspective tilt, no camera movement implied
Lighting/mood: soft overhead sports-hall lighting, physically plausible contact shadow, documentary realism
Constraints: preserve the exact rectangle, ball location, ball size, and arrow direction from the input; exactly one ball; empty table otherwise; no pockets that intrude into the playing region
Avoid: illustration, CGI, miniature, toy, diagram, text, labels, watermark, extra balls, changed geometry, blur
```

Video prompt (`outputs/natural-vace-50/batch/O-15/00/variants/billiards_table/prompt.txt`):

```text
Photorealistic documentary video of a tournament billiards table with green wool felt and walnut rails. One moving object begins at the exact reference position and follows every segment, boundary collision, and final stopping point in the control video. Keep exactly one moving object and preserve the complete five-bounce timing. The camera and environment remain stable except for the controlled action. Real materials, physically plausible contact shadows, natural texture, coherent object identity.
```

### O-39: hedge_maze

Image edit (historical session line 11206):

```text
Use case: photorealistic-natural
Asset type: VACE reference frame
Primary request: Convert this exact 15x15 binary maze into a photorealistic straight-down drone photograph of a real manicured hedge maze. Every black wall in the input becomes dense dark-green hedge and every white corridor becomes pale compacted gravel. Preserve the complete maze topology pixel-for-pixel: do not add, remove, shift, widen, narrow, or connect any wall or corridor. Keep the green circular start marker and red goal marker at exactly their original cells and sizes.
Composition: square, locked orthographic aerial view, entire maze fills frame
Constraints: exact topology is the highest priority; exactly one green start and one red goal
Avoid: altered maze, softened or missing walls, perspective tilt, people, text, illustration, CGI, watermark
```

Video prompt (`outputs/natural-vace-50/batch/O-39/00/variants/hedge_maze/prompt.txt`):

```text
Photorealistic documentary video of an aerial photograph of a dense real hedge maze with gravel paths. A single route marker starts at the exact green start point, traverses the identical solution cells in the control video without crossing any wall, leaves the complete visited-route trace, and reaches the exact red goal. Preserve every wall and corridor. The camera and environment remain stable except for the controlled action. Real materials, physically plausible contact shadows, natural texture, coherent object identity.
```

### O-18: glass_slab

Image edit (historical session line 11175):

```text
Use case: photorealistic-natural
Asset type: VACE reference frame
Primary request: Edit the diagram into a photorealistic locked top-down university optics experiment with a thick crown-glass slab below a horizontal polished boundary. A thin cobalt laboratory laser travels from upper left to the exact original center at the exact 55-degree incident angle. Preserve a neat physical protractor arc and 55° marking next to the contact point.
Constraints: exact interface height, contact point and incident direction; first frame has no refracted ray below
Avoid: illustration, CGI, extra rays, wrong angle, moved boundary, watermark, blur
```

Video prompt (`outputs/natural-vace-50/batch/O-18/00/variants/glass_slab/prompt.txt`):

```text
Photorealistic documentary video of a thick crown-glass slab mounted in a university optics apparatus. The incident laboratory ray enters at the exact interface point and angle in the control, then the refracted ray grows to the exact controlled endpoint. Preserve the interface, incident ray, refracted angle, direction, and timing. The camera and environment remain stable except for the controlled action. Real materials, physically plausible contact shadows, natural texture, coherent object identity.
```

### O-16: stage_spotlights

Image edit (historical session line 11367):

```text
Use case: photorealistic-natural
Asset type: VACE reference frame
Primary request: Convert the two abstract circles into a photorealistic locked straight-on photograph of exactly two real theatrical spotlight pools projected on a dark matte stage floor. Preserve the original centers, equal diameters and colors exactly: violet-blue on the left and warm brown-amber on the right. The light circles are separate and not overlapping in this first frame.
Constraints: exactly two circular light pools, same positions/sizes/colors, dark empty stage
Avoid: visible performers, extra beams, overlap, changed hue, illustration, CGI, text, watermark
```

Video prompt (`outputs/natural-vace-50/batch/O-16/00/variants/stage_spotlights/prompt.txt`):

```text
Photorealistic documentary video of two real theatrical spotlights projected onto a dark stage floor. Two colored light regions begin at the exact controlled positions, move together at equal speed, overlap progressively, and become one region with the exact additive mixture color at the midpoint. Preserve input colors, sizes, positions, and timing. The camera and environment remain stable except for the controlled action. Real materials, physically plausible contact shadows, natural texture, coherent object identity.
```

### Shared negative video prompt

```text
animation, illustration, CGI, videogame, miniature, toy, synthetic plastic, diagram, white studio void, camera jitter, zoom, crop, geometry drift, background motion, extra object, duplicated object, missing object, changed count, changed color, wrong path, wrong collision, wrong endpoint, changed timing, text corruption, watermark, heavy blur, flicker
```
