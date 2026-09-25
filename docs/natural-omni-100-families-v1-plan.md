# Two natural examples for each of 100 VBVR benchmark families

Requested 2026-09-13. Worktree: `vbvr-natural-omni-v2v-codex`; branch:
`natural-omni-v2v-codex`. Run directory: `outputs/natural-omni-100-families-v1`.

## Scope and selection

Produce **200 natural videos**, one for each of two distinct original abstract
examples in every family: 50 in-domain families and 50 out-of-domain families.
Select the first two IDs with different source-video hashes in each family before
inspecting generated quality. These are `00000` and `00001`, except traffic lights
(O-52): its first two source videos are byte-identical, so select `00000` and `00002`.
The excluded duplicate's source files and analysis are retained in the log.
These are different source instances, not two seeds or two settings of
one source. The complete 500-example benchmark remains the parent dataset.

Use the authors' [VBVR-Bench-Data](https://huggingface.co/datasets/Video-Reason/VBVR-Bench-Data),
pinned to revision `006728f928df27191e98c285d3e825298fb1d7cf`. Save the inventory,
source files and checksums. Do not use training examples or the 540-example
reorganized test superset as substitutes. If an input is unsupported, record its
reason explicitly instead of silently changing sample, trimming or changing speed.

## Method

1. Inspect each complete abstract video, its first and last decoded frames, the
   original task prompt and available source metadata. Draft a concrete natural
   setting, an object-by-object correspondence, opening geometry, the intermediate
   events with timestamps, and the required final state. Use Google multimodal
   analysis to scale this inspection, retaining its evidence and uncertainties.
2. Edit the abstract first frame with **`gemini-3.1-flash-image`**. Preserve the
   original projected geometry and task information while adding coherent real
   materials, lighting and furnished background details outside the task footprint.
   Every sample gets its own source-aligned reference. Existing smoke coordinates
   are never copied to different instances.
3. Review the natural frame against the source. Track object count, placement,
   dimensions, identity, color and whether it reveals the answer prematurely.
   Keep realism separate from structural fidelity. A machine review is advisory,
   not an independently established correctness certificate.
4. Pass the **complete original abstract video** (only spatially padded) as
   `VIDEO_0` and the natural appearance image as `IMAGE_REF_0` to
   **`gemini-omni-1.1-flash`**, edit task, 720p, seed 202. Use concise natural
   replacement instructions plus sample-specific event and final-state constraints.
   Preserve source duration, frame clock, framing and background stability except
   where the source itself requires camera motion.
   For source clips longer than 10 seconds, use consecutive native-frame segments,
   each within the upload limit. Use the selected natural frame for the first
   segment and the preceding natural segment's last frame as the next appearance
   reference. Join all returned frames without cuts to their content, speed changes,
   fades or frozen-frame padding. This exception preserves the full source's frame
   coverage but requires a separate continuity check at the joins; provider timing
   differences remain measured and visible.
5. Decode each full output and compare opening, intermediate events and the actual
   final frame. Retain the provider's uncut video, exact prompts, model/seed,
   request/input/output hashes, provider failures and review findings per sample
   and per family. Provide a browsable gallery of all 200 slots, showing failures
   or pending work explicitly.

## Family adaptation rules

- Physical motion: preserve trajectories, contact times, object footprints and
  all intermediate motion; collection requires contact and domino counts must be
  conserved throughout, not only at the end.
- Occlusion: use a single continuous finite sheet when the source has one panel;
  provide physical clearance past furniture and preserve the entire hide/reveal
  sequence. No splitting, rolling, table penetration or extra sheet.
- Rigid 3D structures: preserve connected geometry and hidden components. Use real
  LEGO or construction materials where appropriate; distinguish camera orbit from
  an object turning on a plinth.
- Color/optics: preserve the source color rule. Use stage projection for programmed
  color effects or pigments where subtractive mixing is actually the source law.
  Partial intersections must already show the appropriate result.
- Symbol, geometry, selection and chart families: retain the actual reasoning
  information as real marked boards, drafting tools, printed displays, tokens or
  measurement demonstrations in a furnished setting. Do not turn symbolic tasks
  into unrelated activities or erase task-relevant text.
- Dynamic answer marking can be a projected indicator or physical display change;
  avoid adding hands, actors or apparatus that change task geometry or introduce
  unscripted motion. The opening never exposes the later answer.

## Execution and review

The user has authorized the 200-example generation. Run bounded, resumable API
workers with modest concurrency. Completed identical requests reuse saved outputs.
Failures without a recoverable interaction ID remain recorded; any reviewed retry
uses a new attempt directory. Do not blindly repeat an ambiguous POST.

The first pass requires 200 image and 200 video successes, plus Google analysis
and advisory reviews. The existing client reserves $0.50/image, $2/video and
$0.25/text internally. These figures are **request-count planning allowances, not
Google prices or an invoice**. The run's internal ceiling is $900, including
analysis and a bounded allowance for repairs/retries; record actual provider usage
when returned. Do not expand the requested 200 selected outputs into a seed sweep.

The previous 25-video revision improved appearance but still exhibited substantial
count, motion, depth and camera errors. This run measures family coverage and
provides reviewable candidates; it must not be described as 200 validated benchmark
conversions unless corresponding fidelity checks support that conclusion.

## Verified API limitations

Rechecked on 2026-09-13 against the [Google Omni documentation](https://ai.google.dev/gemini-api/docs/omni)
and the configured key's model catalog. Both image and Omni model IDs above are
available. Uploaded editing videos are limited to 10 seconds. `IMAGE_REF_0` is an
appearance reference; it does not enforce a literal starting frame. The documented
API exposes no pixel-exact per-frame motion lock. Prompts request source fidelity,
and outputs still need independent verification.
