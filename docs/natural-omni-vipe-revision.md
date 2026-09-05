# Revision after inspecting VIPE and testing image roles

2026-09-04, branch `natural-omni-v2v-codex`. The intended product remains a
photorealistic counterpart of the complete abstract ground-truth sequence.
The source must determine every task state; the edited first frame supplies
appearance. The previous detailed-prompt run does not meet this requirement.

Reading anchors: [VIPE Sections 2-4](https://arxiv.org/html/2607.25537v1#S2),
[appendix prompts, PDF page 20](https://arxiv.org/pdf/2607.25537#page=20),
[inference details](https://arxiv.org/html/2607.25537v1#A2), and
[RushHour evaluation](https://arxiv.org/html/2607.25537v1#A8.SS4).
The appendix prompt page was rendered and inspected locally. The pipeline below
is our proposed adaptation for ground-truth transfer, not a claimed reproduction
of the paper or a demonstrated fix for all five families.

## What we should change

1. **Plan a correspondence that holds throughout the video.** Inspect all source
   states before choosing the natural objects. Record each persistent object,
   static boundary and accumulating mark separately. Choose appearances whose
   projected footprints fit the source. A new physical story must not change
   what a source mark means.
2. **Generate multiple first-frame candidates and reject all invalid ones.** Use
   the Google image editor to create five candidates for one scene mapping.
   Ask a Google vision model to rank appearance and correspondence, with an
   explicit `none_valid` outcome. Check measurable geometry independently.
   The previous `diagnostic_only` references must not enter a production path.
3. **Repair one failed property at a time.** Keep the same scene and anchor;
   request a focused correction such as moving the ball back to its original
   center or removing a future beam. Recheck the entire result after each repair,
   since a local instruction can still cause unrelated changes.
4. **Keep geometry outside the prose prompt.** Extract per-frame object masks,
   centers, footprints and state transitions from the abstract video and its
   generator metadata. Keep timestamps and exact coordinates in a machine-readable
   control record. The video prompt should state the appearance mapping and only
   the few task rules that remain ambiguous visually.
5. **Test direct Omni editing against those controls.** Supply the full abstract
   video and the accepted natural anchor. Measure every output frame against the
   source presentation clock, accounting explicitly for the 16-to-24-fps change.
   An endpoint match cannot override an intermediate failure.
6. **If direct editing cannot preserve the controls, construct the motion before
   video polishing.** Extract or separately obtain a clean background and object
   appearances from the accepted Google-generated scene. Composite or render them
   at the ground-truth positions, with the source masks and state changes. This
   supplies a natural draft video whose task dynamics are already explicit.
   Optional Omni polishing then receives that draft and the natural anchor.
   Polishing can introduce drift and must pass the same complete-sequence checks.
   The draft remains a separately labeled artifact; this step has not been
   implemented or generated in this revision.

Step 6 uses ordinary local rendering/compositing, not another model API. It is the
proposed route to make the source dictate motion directly with our available
Google services. Asset extraction, shadows, rotation and visibility need their
own checks; simple sprite warping will not cover all families. If direct editing
passes the checks, this additional construction step is unnecessary.

Google documents appearance-reference and first-frame roles separately. The
current guide does not document a combined source-video/first-frame edit example
or expose a dense motion/mask control interface. Our two-role probe below tests
the combination without assuming that a successful request means both roles were
enforced. [Google Omni guide](https://ai.google.dev/gemini-api/docs/omni#using-tags-in-prompts-to-set-image-and-video-roles)

## Proposed scene mappings

These are candidates to validate before another five-family generation run.

| Family | Appearance mapping | Structure to preserve |
|---|---|---|
| G-12 | Small round inspection robot on flat courtyard tiles; three colored diamond-shaped tokens; painted start/dock tiles | Agent footprint, ten-by-ten tile grid, token centers, collection events and exact docking cell |
| O-15 | One green billiard ball on a square pocketless practice surface | Ball center/radius, inner cushion rectangle, six contacts and stop time |
| O-17 | Two programmed colored light pools on a textured stage | Both circle masks, translation, warm-only crescents and immediate teal intersection |
| O-18 | Photographic optics teaching apparatus with projected ray traces | Fixed interface, one incident trace, progressive transmitted trace and source angles/colors; avoid inventing a second physical ray |
| O-39 | Overhead garden maze with illuminated circular paving markers | Wall/corridor topology, fixed start/goal and accumulated illuminated route markers; no added vehicle story |

For O-39, the source yellow dots accumulate. Mapping them to lit paving markers
preserves that operation directly. The earlier quad-bike interpretation asked
the editor to infer a moving vehicle and a trail from those marks, adding an
unnecessary transformation and opportunities for duplicate vehicles.

## Original prompt examples for the next candidate stage

O-15 image edit:

> Give this overhead diagram the appearance of a photographed square billiards
> practice surface. Make the green disk one polished green ball, keeping its
> circular footprint, center and size. Give the interior green felt texture.
> Turn the boundary into four pocketless cushions whose inner edges coincide
> with the drawn rectangle. Preserve the existing direction arrow as a small
> training overlay. Retain the original framing and camera angle. Include only
> the objects already represented in the input. Show this initial moment only.

Candidate review instruction (paired with the original and candidate images):

> Check the identity and projected footprint of each task element against the
> original. Report added, missing, merged, displaced or resized elements, changed
> boundaries, and any visible future state. Separate natural appearance from
> task preservation. Return a candidate ID only if all required checks pass;
> otherwise return `none_valid` with the smallest specific repair needed.

O-15 video edit, after the image passes:

> Apply Image1's ball, felt and cushion appearance to Video1. Keep the same single
> ball and reproduce its complete source trajectory, cushion contacts, stop and
> final hold. Retain the source ball footprint and inner cushion geometry. Keep
> the camera and table stationary in one continuous shot. No additional objects.

These are selective prompts. Coordinates, masks and measured timing belong in
the external control/evaluation records. They are not claimed to guarantee
preservation through the hosted editor.

## Concrete role probe and measured result

The probe reuses exactly the O-17 abstract video and natural reference from the
previous run. It changes only the media-role declaration; the shorter prompt
body is identical in both new requests:

```text
Reference:
[# Sources <VIDEO_0>@Video1] [# References <IMAGE_REF_0>@Image1]

Experimental combined source roles:
[# Sources <VIDEO_0>@Video1 <FIRST_FRAME>@Image1]
```

Both requests completed with five-second videos. The combined role did not
establish a literal opening-frame lock: its central-image mean absolute error
against the supplied reference was 13.39/255, versus 3.23/255 for the appearance
reference. That pixel metric is sensitive to lighting and compression and is
not a semantic gate. Mean foreground-mask overlap with the source was 0.867
versus 0.852. Both color transitions occurred approximately 62.5 ms early,
unchanged from the previous detailed-prompt output. Final segmented areas were
within 0.6% of the source in both. There is no clear preservation fix or general
winner from this one stochastic pair.

The supplied natural reference itself has only 0.806 foreground-mask overlap with
the abstract opening under these thresholds; edge glow affects its footprint.
It must not be treated as an exact geometric anchor merely because it was
previously accepted for smoke testing.

Artifacts: `outputs/natural-omni-role-probe/`, with `index.html`, both raw outputs,
exact requests, hashes, responses, usage and `audit.json`. The two successful
video requests reserved $4 under their own $4 ceiling; this is not invoice cost.
The previous ten selected videos remain unchanged.

```bash
python -m scripts.natural_omni.role_probe prepare
python -m scripts.natural_omni.role_probe generate --role reference
python -m scripts.natural_omni.role_probe generate --role first_frame
python -m scripts.natural_omni.spotlight_audit \
  --source outputs/natural-omni-role-probe/source.mp4 \
  --reference outputs/natural-omni-role-probe/reference.png \
  --video reference outputs/natural-omni-role-probe/reference/raw.mp4 \
  --video first_frame outputs/natural-omni-role-probe/first_frame/raw.mp4 \
  --output outputs/natural-omni-role-probe/audit.json
```

The committed [probe provenance](natural-omni-role-probe-results.json) records the
executed requests and audit summaries. Eleven tests and Ruff pass, including a
synthetic case where the intermediate trajectory is wrong but the ending matches.
