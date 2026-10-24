# Independent reference audit: five semantic pilots

**50 independent AI candidate assessments; zero human labels; G3 is not certified.** All released prompts and videos remain unchanged. The JSON preserves exact prompt text, prompt/video/first-frame hashes, criterion observations, frame intervals and blank human review fields.

[Structured audit](reference-audit.json) · [Existing prompt owner decisions](../prompt-review/owner-decisions.md)

The audit inspected every paired contact sheet, all 30 dense sheets for O-15/O-31/O-58, and native first frames for G-131 photo 00000 and O-39 photo 00001–00003. It was independent of scorer outputs, but prior prompt-review notes were available. “Candidate” never means a human gold label. Sparse frame samples cannot establish continuous legality or metric physics.

## Decisions that affect qualification

**selection_photo00000** — G-131/00000/photoreal. The back row changes from a small square tile to a rounded key fob to a large square plate. The marked front square tray does not visibly continue a clean same-shape increasing-size series. Matching candidate ordinal is insufficient.

Proposed: Restage a plainly readable increasing-size sequence and a larger same-shape answer for a future paired release; until then withhold a unique-answer positive label. Alternative: Owner may define and independently validate a different local pattern; version it separately and do not claim the original paired instance is preserved.

**selection_hoop_noun** — G-131/00004/photoreal. Existing second-checked ring-to-hoop wording candidate names the same visible red marker.

Proposed: Accept the exact existing noun edit only in a future candidate release if desired; it does not settle size calibration or G3. Alternative: Retain ring; this ordinary synonym does not by itself change the answer.

**route_photo_output** — O-39/*/photoreal. Blender requires persistent pale-yellow discs at visited cells; current photoreal prompts require a moving blue car and omit the visited-cell record.

Proposed: For a same-task cross-domain benchmark, restore an observable persistent visited-cell output in a future photoreal release. Alternative: Evaluate the current moving-car contract as a separately identified local variant, keeping equivalence false for the output contract. No shortest-path requirement may be added.

**route_photo00001_goal** — O-39/00001/photoreal. There is a small red end disc inside the maze and a much larger red disc outside it. The reachable inside disc is the strong intended referent.

Proposed: Approve the existing exact addition "inside the maze" in a future prompt version; preserve the interior goal. Alternative: Restage without the exterior duplicate. Current reference is only a candidate positive under the inside-goal interpretation.

**route_photo00002_material** — O-39/00002/photoreal. Visible walls are leafy plant-shaped rows; pixels alone do not establish whether they are plastic props. Material truth is distinct from readable wall geometry.

Proposed: Use a material-neutral visible-appearance handle such as plant maze in a future version, as the existing candidate proposes, or obtain staging metadata for plastic. Alternative: Retain plastic only if the owner can substantiate it; do not make a geometry or model-correctness inference from the noun.

**route_photo00003_start** — O-39/00003/photoreal. At native f0 the green ring is left of the car, with separate green flags near each. The released statement that the blue car sits at the green-ring start is contradictory.

Proposed: Restage car and green ring in the same start cell for a future matched release. Alternative: Approve the existing car-start/beside-ring prompt change as an explicit local start-contract decision, then verify the intended grid start independently. Do not silently bind start to the car or import source coordinates.

**bounce_photo_direction** — O-15/*/photoreal. Every photoreal prompt removes the initial-velocity-arrow clause and every inspected first frame lacks the arrow.

Proposed: Restore a visible arrow and direction requirement for a future same-task pair. Alternative: Evaluate the current unconstrained-initial-direction version separately, accepting any direction that satisfies its explicit bounce, elasticity and stopping requirements.

**bounce_physics_measurement** — O-15/*/*. Visual event counts and terminal holds are candidate-consistent; metric elastic reflection and speed preservation require a native table plane and timing check.

Proposed: Human review should annotate cushion contact windows and a domain-native table plane, then verify angle and speed tolerances frozen from development data. Alternative: If metric physics is unobservable at the available resolution, record that criterion as unscorable; do not turn it into a correct or incorrect label.

**deletion_photo_lift** — O-58/00000/photoreal, O-58/00001/photoreal. The released prompts require fade-out; the references visibly lift objects with a hand/spatula. Correct endpoints do not satisfy that process.

Proposed: Retain current prompts and repair the reference process in a future release, then independently recheck. Alternative: Explicitly approve a physical-lift variant, version its prompt and reference, and exclude it from unchanged-process paired comparisons. Do not apply fade-to-lift as a wording-only fix.

**deletion_photo_omitted_fade** — O-58/00002/photoreal, O-58/00003/photoreal, O-58/00004/photoreal. Current prompts already require removal and left shift only; the visible clips plausibly satisfy those local contracts. Fade-out/reappearance is absent from the contract.

Proposed: Restore the full fade/remove/reappear/shift process in future matched pairs. Alternative: Keep these current clips as explicitly changed-process local variants. The existing item-to-object noun edit for 00003 does not restore parity.

**deletion_blender_suffix_fade** — O-58/00000/blender, O-58/00002/blender, O-58/00003/blender, O-58/00004/blender. All 23 native frames inspected: suffix objects remain opaque through f4, disappear at f5, and reappear at f13; only the target visibly fades over f6–11. A graded suffix fade is not present in these decoded frames.

Proposed: Clarify whether fade-out requires a visible temporal opacity transition for every affected object; if yes, repair suffix fade in a future reference and preserve current failure evidence. Alternative: If a one-frame disappearance is intentionally allowed, record that explicit process interpretation consistently across domains before labeling these references. Do not silently weaken the rule just to fit the references.

**consumption_measurement** — O-31/*/*. All reds disappear with visible black growth, but greedy largest-eligible choice and 1.4× growth are per-event obligations, not one endpoint ratio.

Proposed: Annotate stable pre/post-event native sizes and target identities, define the size metric and tolerance, and verify each event. Hands occlude photoreal contact; use visible bracketing intervals and abstain where measurements cannot be supported. Alternative: If the owner wants qualitative growth only, version that easier local contract separately; it cannot qualify the existing numeric 1.4× contract.

**consumption_photo00002_order** — O-31/00002/photoreal. Photo first consumes the small ball left of the largest, then the tiny upper-right ball; Blender consumes those two in the opposite order. Natural apparent sizes have changed.

Proposed: Measure native initial sizes and annotate actual event order before accepting greedy validity; restage matching size order for an unchanged-instance comparison. Alternative: Keep as a different local instance of the same greedy rule if independently valid. The existing putty noun edit neither fixes nor certifies size-order equivalence.

**consumption_putty_noun** — O-31/00002/photoreal, O-31/00004/photoreal. The existing putty noun candidates describe visibly matte deformable balls consistently with the family.

Proposed: Treat as future wording candidates only, independently of numeric growth/order verification. Alternative: Retain generic ball; it does not remove the greedy or 1.4× requirements.

## Human review sequence

1. Review each exact prompt, native initial image and source video independently before reading AI candidates or scorer output.
2. Record problem validity, reference correctness and pair equivalence separately, with timestamps and criterion-level reasons. Two reviewers and an adjudicator remain unassigned; JSON slots are blank.
3. Resolve the specific handles/process interpretations above. Preserve current hashes and create a new candidate version for approved repairs.
4. Annotate native geometry and event measurements where requested. Keep unresolved metrics unscorable; a correct endpoint is not a full process label.
5. Follow the plan’s development/held-out separation. These records do not by themselves provide counterfactual qualification or human agreement statistics.

## Record index

B = Blender; P = photoreal. The “reference” column is an AI candidate assessment under the exact current local prompt. Full reasons, criteria, allowed alternatives and missing measurements are in the JSON.

### G-131

| Sample/domain | Problem | Reference | Pair equivalence | Evidence |
|---|---|---|---|---|
| 00000/B | candidate_valid | candidate_consistent | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/G-131/00000/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/first_frame.png) |
| 00000/P | ambiguous_pattern | unverified_answer | changed_or_ambiguous_initial_cues | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/G-131/00000/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/first_frame.png) |
| 00001/B | candidate_valid | candidate_consistent | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/G-131/00001/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/first_frame.png) |
| 00001/P | candidate_valid | candidate_consistent | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/G-131/00001/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/first_frame.png) |
| 00002/B | candidate_valid | candidate_consistent | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/G-131/00002/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/first_frame.png) |
| 00002/P | candidate_valid | candidate_consistent | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/G-131/00002/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/first_frame.png) |
| 00003/B | candidate_valid | candidate_consistent | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/G-131/00003/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/first_frame.png) |
| 00003/P | candidate_valid | candidate_consistent | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/G-131/00003/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/first_frame.png) |
| 00004/B | candidate_valid | candidate_consistent | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/G-131/00004/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/first_frame.png) |
| 00004/P | candidate_valid | candidate_consistent | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/G-131/00004/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/first_frame.png) |

**00000/blender:** Front candidate 1 (square tin) is visibly enclosed by the requested marker in final frame f59 (1.967s).

**00000/photoreal:** Pink hoop encloses front candidate 1, but problem validity and unique answer remain unresolved.

**00001/blender:** Front candidate 3 (largest red round tin) is visibly enclosed by the requested marker in final frame f59 (1.967s).

**00001/photoreal:** Front candidate 3 (largest red round object) is visibly enclosed by the requested marker in final frame f119 (4.958s).

**00002/blender:** Front candidate 3 (largest blue round tin) is visibly enclosed by the requested marker in final frame f59 (1.967s).

**00002/photoreal:** Front candidate 3 (largest blue round object) is visibly enclosed by the requested marker in final frame f119 (4.958s).

**00003/blender:** Front candidate 2 (larger triangular tin) is visibly enclosed by the requested marker in final frame f59 (1.967s).

**00003/photoreal:** Front candidate 2 (larger book) is visibly enclosed by the requested marker in final frame f119 (4.958s).

**00004/blender:** Front candidate 3 (large red triangular tin) is visibly enclosed by the requested marker in final frame f59 (1.967s).

**00004/photoreal:** Front candidate 3 (large red triangular tin) is visibly enclosed by the requested marker in final frame f119 (4.958s).

### O-39

| Sample/domain | Problem | Reference | Pair equivalence | Evidence |
|---|---|---|---|---|
| 00000/B | candidate_valid | needs_route_verification | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-39/00000/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00000/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00000/first_frame.png) |
| 00000/P | candidate_valid | needs_route_verification | changed_output_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-39/00000/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00000/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00000/first_frame.png) |
| 00001/B | candidate_valid | needs_route_verification | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-39/00001/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00001/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00001/first_frame.png) |
| 00001/P | ambiguous_goal_handle | needs_route_verification | changed_output_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-39/00001/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00001/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00001/first_frame.png) |
| 00002/B | candidate_valid | needs_route_verification | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-39/00002/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00002/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00002/first_frame.png) |
| 00002/P | candidate_valid_material_unverified | needs_route_verification | changed_output_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-39/00002/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00002/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00002/first_frame.png) |
| 00003/B | candidate_valid | needs_route_verification | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-39/00003/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00003/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00003/first_frame.png) |
| 00003/P | contradictory_start_handle | unverified_start_contract | changed_output_and_ambiguous_start | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-39/00003/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00003/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00003/first_frame.png) |
| 00004/B | candidate_valid | needs_route_verification | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-39/00004/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00004/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00004/first_frame.png) |
| 00004/P | candidate_valid | needs_route_verification | changed_output_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-39/00004/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00004/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00004/first_frame.png) |

**00000/blender:** Sheet shows traversal and arrival at red endpoint by f68 (6.800s); sparse frames alone cannot prove all intermediate moves avoid walls.

**00000/photoreal:** Sheet shows traversal and arrival at red endpoint by f191 (7.958s); sparse frames alone cannot prove all intermediate moves avoid walls.

**00001/blender:** Sheet shows traversal and arrival at red endpoint by f85 (8.500s); sparse frames alone cannot prove all intermediate moves avoid walls.

**00001/photoreal:** Sheet shows traversal and arrival at red endpoint by f239 (9.958s); sparse frames alone cannot prove all intermediate moves avoid walls. Arrival is at the small interior disc, conditional on that interpretation.

**00002/blender:** Sheet shows traversal and arrival at red endpoint by f83 (8.300s); sparse frames alone cannot prove all intermediate moves avoid walls.

**00002/photoreal:** Sheet shows traversal and arrival at red endpoint by f215 (8.958s); sparse frames alone cannot prove all intermediate moves avoid walls.

**00003/blender:** Sheet shows traversal and arrival at red endpoint by f90 (9.000s); sparse frames alone cannot prove all intermediate moves avoid walls.

**00003/photoreal:** Sheet shows traversal and arrival at red endpoint by f239 (9.958s); sparse frames alone cannot prove all intermediate moves avoid walls. Which initial cell is authoritative remains unresolved.

**00004/blender:** Sheet shows traversal and arrival at red endpoint by f66 (6.600s); sparse frames alone cannot prove all intermediate moves avoid walls.

**00004/photoreal:** Sheet shows traversal and arrival at red endpoint by f191 (7.958s); sparse frames alone cannot prove all intermediate moves avoid walls.

### O-15

| Sample/domain | Problem | Reference | Pair equivalence | Evidence |
|---|---|---|---|---|
| 00000/B | candidate_valid | needs_physics_measurement | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-15/00000/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-15-00000-blender-dense.jpg) |
| 00000/P | candidate_valid | needs_physics_measurement | changed_initial_direction_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-15/00000/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-15-00000-photoreal-dense.jpg) |
| 00001/B | candidate_valid | needs_physics_measurement | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-15/00001/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-15-00001-blender-dense.jpg) |
| 00001/P | candidate_valid | needs_physics_measurement | changed_initial_direction_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-15/00001/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-15-00001-photoreal-dense.jpg) |
| 00002/B | candidate_valid | needs_physics_measurement | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-15/00002/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-15-00002-blender-dense.jpg) |
| 00002/P | candidate_valid | needs_physics_measurement | changed_initial_direction_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-15/00002/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-15-00002-photoreal-dense.jpg) |
| 00003/B | candidate_valid | needs_physics_measurement | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-15/00003/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-15-00003-blender-dense.jpg) |
| 00003/P | candidate_valid | needs_physics_measurement | changed_initial_direction_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-15/00003/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-15-00003-photoreal-dense.jpg) |
| 00004/B | candidate_valid | needs_physics_measurement | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-15/00004/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-15-00004-blender-dense.jpg) |
| 00004/P | candidate_valid | needs_physics_measurement | changed_initial_direction_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-15/00004/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-15-00004-photoreal-dense.jpg) |

**00000/blender:** Dense native frames visually support 5 contact/reversal events and a final hold. Elastic angle/speed tolerances are not established by this visual audit.

**00000/photoreal:** Dense native frames visually support 5 contact/reversal events and a final hold. Elastic angle/speed tolerances are not established by this visual audit.

**00001/blender:** Dense native frames visually support 2 contact/reversal events and a final hold. Elastic angle/speed tolerances are not established by this visual audit.

**00001/photoreal:** Dense native frames visually support 2 contact/reversal events and a final hold. Elastic angle/speed tolerances are not established by this visual audit.

**00002/blender:** Dense native frames visually support 3 contact/reversal events and a final hold. Elastic angle/speed tolerances are not established by this visual audit.

**00002/photoreal:** Dense native frames visually support 3 contact/reversal events and a final hold. Elastic angle/speed tolerances are not established by this visual audit.

**00003/blender:** Dense native frames visually support 5 contact/reversal events and a final hold. Elastic angle/speed tolerances are not established by this visual audit.

**00003/photoreal:** Dense native frames visually support 5 contact/reversal events and a final hold. Elastic angle/speed tolerances are not established by this visual audit.

**00004/blender:** Dense native frames visually support 5 contact/reversal events and a final hold. Elastic angle/speed tolerances are not established by this visual audit.

**00004/photoreal:** Dense native frames visually support 5 contact/reversal events and a final hold. Elastic angle/speed tolerances are not established by this visual audit.

### O-58

| Sample/domain | Problem | Reference | Pair equivalence | Evidence |
|---|---|---|---|---|
| 00000/B | candidate_valid | needs_suffix_fade_interpretation | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-58/00000/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00000/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00000/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-58-00000-blender-dense.jpg) |
| 00000/P | candidate_valid | invalid_required_process | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-58/00000/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00000/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00000/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-58-00000-photoreal-dense.jpg) |
| 00001/B | candidate_valid | candidate_consistent | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-58/00001/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00001/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00001/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-58-00001-blender-dense.jpg) |
| 00001/P | candidate_valid | invalid_required_process | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-58/00001/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00001/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00001/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-58-00001-photoreal-dense.jpg) |
| 00002/B | candidate_valid | needs_suffix_fade_interpretation | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-58/00002/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00002/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00002/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-58-00002-blender-dense.jpg) |
| 00002/P | candidate_valid | candidate_consistent | changed_process_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-58/00002/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00002/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00002/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-58-00002-photoreal-dense.jpg) |
| 00003/B | candidate_valid | needs_suffix_fade_interpretation | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-58/00003/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00003/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00003/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-58-00003-blender-dense.jpg) |
| 00003/P | candidate_valid | candidate_consistent | changed_process_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-58/00003/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00003/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00003/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-58-00003-photoreal-dense.jpg) |
| 00004/B | candidate_valid | needs_suffix_fade_interpretation | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-58/00004/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00004/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00004/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-58-00004-blender-dense.jpg) |
| 00004/P | candidate_valid | candidate_consistent | changed_process_contract | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-58/00004/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00004/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00004/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-58-00004-photoreal-dense.jpg) |

**00000/blender:** All 23 frames inspected: target visibly fades over f6–11; surviving prefix is stationary and final deletion is correct. Suffix jumps from opaque f4 to absent f5, then reappears f13 and shifts through f22; a graded suffix fade is not visible.

**00000/photoreal:** Hand physically lifts last triangle then star, then heart; star and triangle are returned and slid left. No optical target/suffix fade is visible.

**00001/blender:** All 23 frames inspected: target visibly fades over f6–11; surviving prefix is stationary and final deletion is correct.

**00001/photoreal:** Spatula slides under the last diamond, lifts it, and carries it away. The target does not visibly fade; the empty suffix does not waive target fade.

**00002/blender:** All 23 frames inspected: target visibly fades over f6–11; surviving prefix is stationary and final deletion is correct. Suffix jumps from opaque f4 to absent f5, then reappears f13 and shifts through f22; a graded suffix fade is not visible.

**00002/photoreal:** Dense frames show target physically removed, then surviving suffix moved left in order; prefix remains in place. This supports the current remove/shift local contract.

**00003/blender:** All 23 frames inspected: target visibly fades over f6–11; surviving prefix is stationary and final deletion is correct. Suffix jumps from opaque f4 to absent f5, then reappears f13 and shifts through f22; a graded suffix fade is not visible.

**00003/photoreal:** Dense frames show target physically removed, then surviving suffix moved left in order; prefix remains in place. This supports the current remove/shift local contract.

**00004/blender:** All 23 frames inspected: target visibly fades over f6–11; surviving prefix is stationary and final deletion is correct. Suffix jumps from opaque f4 to absent f5, then reappears f13 and shifts through f22; a graded suffix fade is not visible.

**00004/photoreal:** Dense frames show target physically removed, then surviving suffix moved left in order; prefix remains in place. This supports the current remove/shift local contract.

### O-31

| Sample/domain | Problem | Reference | Pair equivalence | Evidence |
|---|---|---|---|---|
| 00000/B | candidate_valid | needs_growth_and_order_measurement | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-31/00000/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00000/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00000/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-31-00000-blender-dense.jpg) |
| 00000/P | candidate_valid | needs_growth_and_order_measurement | same_rule_instance_equivalence_unverified | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-31/00000/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00000/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00000/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-31-00000-photoreal-dense.jpg) |
| 00001/B | candidate_valid | needs_growth_and_order_measurement | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-31/00001/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00001/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00001/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-31-00001-blender-dense.jpg) |
| 00001/P | candidate_valid | needs_growth_and_order_measurement | same_rule_instance_equivalence_unverified | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-31/00001/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00001/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00001/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-31-00001-photoreal-dense.jpg) |
| 00002/B | candidate_valid | needs_growth_and_order_measurement | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-31/00002/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00002/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00002/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-31-00002-blender-dense.jpg) |
| 00002/P | candidate_valid | needs_growth_and_order_measurement | changed_instance_size_order | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-31/00002/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00002/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00002/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-31-00002-photoreal-dense.jpg) |
| 00003/B | candidate_valid | needs_growth_and_order_measurement | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-31/00003/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00003/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00003/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-31-00003-blender-dense.jpg) |
| 00003/P | candidate_valid | needs_growth_and_order_measurement | same_rule_instance_equivalence_unverified | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-31/00003/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00003/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00003/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-31-00003-photoreal-dense.jpg) |
| 00004/B | candidate_valid | needs_growth_and_order_measurement | same_task_candidate | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-31/00004/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00004/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00004/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-31-00004-blender-dense.jpg) |
| 00004/P | candidate_valid | needs_growth_and_order_measurement | same_rule_instance_equivalence_unverified | [pair](../../../../outputs/evalkit-natural-20261023/review-packets/O-31/00004/sheet.jpg) · [video](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00004/video.mp4) · [first](../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00004/first_frame.png) · [dense](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/O-31-00004-photoreal-dense.jpg) |

**00000/blender:** All 3 red balls disappear and black visibly grows. Candidate observed order: lower small → adjacent medium → upper-left large. Per-event native size/rank and exact 1.4× remain unmeasured.

**00000/photoreal:** All 3 red balls disappear and black visibly grows. Candidate observed order: lower small → adjacent medium → upper-left large. Per-event native size/rank and exact 1.4× remain unmeasured.

**00001/blender:** All 3 red balls disappear and black visibly grows. Candidate observed order: lower-right small → left large → upper-right medium. Per-event native size/rank and exact 1.4× remain unmeasured.

**00001/photoreal:** All 3 red balls disappear and black visibly grows. Candidate observed order: lower-right small → left large → upper-right medium. Per-event native size/rank and exact 1.4× remain unmeasured.

**00002/blender:** All 5 red balls disappear and black visibly grows. Candidate observed order: tiny upper-right → small left-of-largest → tiny lower-left → lower large → largest. Per-event native size/rank and exact 1.4× remain unmeasured.

**00002/photoreal:** All 5 red balls disappear and black visibly grows. Candidate observed order: small left-of-largest → tiny upper-right → tiny lower-left → lower large → largest. Per-event native size/rank and exact 1.4× remain unmeasured.

**00003/blender:** All 6 red balls disappear and black visibly grows. Candidate observed order: small below-largest → bottom-left small → right medium → upper-left large → largest → remaining central tiny. Per-event native size/rank and exact 1.4× remain unmeasured.

**00003/photoreal:** All 6 red balls disappear and black visibly grows. Candidate observed order: small below-largest → bottom-left small → right medium → upper-left large → largest → remaining central tiny. Per-event native size/rank and exact 1.4× remain unmeasured.

**00004/blender:** All 4 red balls disappear and black visibly grows. Candidate observed order: bottom small → top small → middle large → lower large. Per-event native size/rank and exact 1.4× remain unmeasured.

**00004/photoreal:** All 4 red balls disappear and black visibly grows. Candidate observed order: bottom small → top small → middle large → lower large. Per-event native size/rank and exact 1.4× remain unmeasured.

## Provenance and limits

All 50 prompt texts agree with the existing manifest and CSV; actual video and first-frame SHA-256 values were recomputed and checked against each manifest. Hashes bind this audit to the frozen release. Prompt-file bytes are hashed separately from normalized prompt text. Dense extraction receipts retain each native frame index, time and crop; they are evidence, not scorer output.

No source latent state or renderer coordinates were used as photoreal geometry. The audit contains no model generations, scoring results, threshold tuning, applied edits, human agreement claims, or qualification certificate.
