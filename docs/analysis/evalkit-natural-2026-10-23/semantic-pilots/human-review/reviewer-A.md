# Independent reviewer A packet

Complete only your own [blank JSON form](reviewer-A.json). This packet contains 50 exact released prompts and source references. Judgment fields are unfilled; no human labels exist until a reviewer supplies them.

Work independently. Do not consult the other reviewer, AI audit, prompt-review conclusions, or scorer output before submitting your first judgments. Record your identity and timestamp when filling the form.

For each item: first read the current prompt and inspect its initial image, recording whether the local problem is coherent. Then inspect the complete natural video and assess every applicable prompt requirement. Only afterward inspect the abstract comparator to judge task/instance equivalence. A correct endpoint does not automatically satisfy a required process.

Use `valid / invalid / ambiguous / unobservable` for problem validity; `correct / incorrect / unobservable / invalid_problem` for the reference; and `equivalent / changed_contract / changed_instance / ambiguous / unobservable` for pair equivalence. Criterion labels are `satisfied / violated / unobservable / not_applicable`. Preserve uncertainty and cite video frame indices or timestamps. No expected answer is supplied.

Native geometry and event fields may remain blank where outside your expertise. If you annotate them, use the natural image itself, record units/uncertainty, and never copy abstract coordinates into the natural domain. Record interpretation choices rather than silently changing the released prompt.

## 01. O-39/00003 — blender

Record: `blender/prompts-r1/Out-of-Domain_50/O-39_maze_data-generator/00003`

**Current released prompt**

The scene contains a 15x15 cell corn maze. A green ring shows the start position, where a visitor stands, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent dirt-path cells in four directions (up, down, left, right), keeping clear of corn-wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a pale yellow disc.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00003/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00003/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00003/prompt.txt)

Prompt SHA-256: `d2cbd2d73f41ddd50dd85cda8d6813d017e5dc1bf6f105987b350b5e62ae3058`\
Video SHA-256: `dd6b40b9406ee3319989883b02ea0a56bd7393ad77e00168f7707a54aaf67682`\
Native video: 91 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

The scene contains a 15x15 cell maze. A green circular marker shows the start position, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent white cells in four directions (up, down, left, right), keeping clear of black wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a yellow dot.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00003/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00003/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| unambiguous_start_and_goal | | | |
| native_wall_and_path_geometry | | | |
| starts_at_required_start | | | |
| four_neighbor_traversal | | | |
| avoids_wall_crossing | | | |
| reaches_required_goal | | | |
| required_visited_cell_display_if_specified | | | |
| required_actor_or_marker_identity | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 02. G-131/00002 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/G-131_select_next_figure_increasing_size_sequence_data-generator/00002`

**Current released prompt**

The back row of objects forms a sequence. Circle the next object in the front candidate area that continues the pattern, using a red hoop.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/prompt.txt)

Prompt SHA-256: `548661ff7be41867c83fbc1920358fd44b4343521a544d5cafac6bd6094d3268`\
Video SHA-256: `ea3ef025a0fa6c148584e65ae54c7d267c646a792eb6b39d64b61b329cb14cb8`\
Native video: 120 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

A sequence of shapes is shown. Circle the next shape in the candidate area that continues the pattern, using a red circle.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| visible_sequence_and_candidate_set | | | |
| sufficient_unambiguous_pattern_cues | | | |
| selected_object_continues_pattern | | | |
| required_marker_type_and_color | | | |
| unambiguous_complete_enclosure | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 03. O-39/00004 — blender

Record: `blender/prompts-r1/Out-of-Domain_50/O-39_maze_data-generator/00004`

**Current released prompt**

The scene contains a 15x15 cell corn maze. A green ring shows the start position, where a visitor stands, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent dirt-path cells in four directions (up, down, left, right), keeping clear of corn-wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a pale yellow disc.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00004/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00004/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00004/prompt.txt)

Prompt SHA-256: `d2cbd2d73f41ddd50dd85cda8d6813d017e5dc1bf6f105987b350b5e62ae3058`\
Video SHA-256: `116daa08b48e91a8155838199b225f1a7afa85e452e4b5f437dd1b7fb4477361`\
Native video: 67 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

The scene contains a 15x15 cell maze. A green circular marker shows the start position, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent white cells in four directions (up, down, left, right), keeping clear of black wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a yellow dot.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00004/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00004/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| unambiguous_start_and_goal | | | |
| native_wall_and_path_geometry | | | |
| starts_at_required_start | | | |
| four_neighbor_traversal | | | |
| avoids_wall_crossing | | | |
| reaches_required_goal | | | |
| required_visited_cell_display_if_specified | | | |
| required_actor_or_marker_identity | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 04. G-131/00000 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/G-131_select_next_figure_increasing_size_sequence_data-generator/00000`

**Current released prompt**

The back row of objects forms a sequence. Circle the next object in the front candidate area that continues the pattern, using a pink hoop.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/prompt.txt)

Prompt SHA-256: `0d9afc7e367da98eb64d7fb0722b5223a7c6cd4f708819be3c82d5958a96f519`\
Video SHA-256: `e0504acaec9f02b6117ea7160af53da46dcce6eded89465ee581f8696274926b`\
Native video: 120 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

A sequence of shapes is shown. Circle the next shape in the candidate area that continues the pattern, using a red circle.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| visible_sequence_and_candidate_set | | | |
| sufficient_unambiguous_pattern_cues | | | |
| selected_object_continues_pattern | | | |
| required_marker_type_and_color | | | |
| unambiguous_complete_enclosure | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 05. G-131/00003 — blender

Record: `blender/prompts-r1/In-Domain_50/G-131_select_next_figure_increasing_size_sequence_data-generator/00003`

**Current released prompt**

The back row of baking tins forms a sequence. Circle the next tin in the front candidate area that continues the pattern, using a red circle.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/prompt.txt)

Prompt SHA-256: `1ace6f7f83990b4ad57a08406e1228716c2efa534905773f85122076e06b77d6`\
Video SHA-256: `f5d4c487e41f5d94f403f92668500103dd58848bdbae9c132e9d9df39f8f44c0`\
Native video: 60 frames at 30.0 fps.

**Abstract comparator — inspect after your local assessment**

A sequence of shapes is shown. Circle the next shape in the candidate area that continues the pattern, using a red circle.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| visible_sequence_and_candidate_set | | | |
| sufficient_unambiguous_pattern_cues | | | |
| selected_object_continues_pattern | | | |
| required_marker_type_and_color | | | |
| unambiguous_complete_enclosure | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 06. G-131/00003 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/G-131_select_next_figure_increasing_size_sequence_data-generator/00003`

**Current released prompt**

The back row of books forms a sequence. Circle the next object in the front candidate area that continues the pattern, using a pink hoop.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/prompt.txt)

Prompt SHA-256: `8fd8415aa084762127fa654c589a1ec568babe41a45533275a113327e91e2b40`\
Video SHA-256: `d353a694bc58179de31c532a87b47b726e6ca23cf8d9a8787cbbc63fa7899882`\
Native video: 120 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

A sequence of shapes is shown. Circle the next shape in the candidate area that continues the pattern, using a red circle.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00003/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| visible_sequence_and_candidate_set | | | |
| sufficient_unambiguous_pattern_cues | | | |
| selected_object_continues_pattern | | | |
| required_marker_type_and_color | | | |
| unambiguous_complete_enclosure | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 07. G-131/00004 — blender

Record: `blender/prompts-r1/In-Domain_50/G-131_select_next_figure_increasing_size_sequence_data-generator/00004`

**Current released prompt**

The back row of baking tins forms a sequence. Circle the next tin in the front candidate area that continues the pattern, using a red circle.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/prompt.txt)

Prompt SHA-256: `1ace6f7f83990b4ad57a08406e1228716c2efa534905773f85122076e06b77d6`\
Video SHA-256: `ae82356cdedd13493bb8a79da4434e29cce285c2532ba5e6f17577845d4a99b6`\
Native video: 60 frames at 30.0 fps.

**Abstract comparator — inspect after your local assessment**

A sequence of shapes is shown. Circle the next shape in the candidate area that continues the pattern, using a red circle.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| visible_sequence_and_candidate_set | | | |
| sufficient_unambiguous_pattern_cues | | | |
| selected_object_continues_pattern | | | |
| required_marker_type_and_color | | | |
| unambiguous_complete_enclosure | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 08. O-15/00002 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/O-15_ball_bounces_given_time_data-generator/00002`

**Current released prompt**

Show a simple bounce trajectory with 2-3 bounces. The billiard ball should move smoothly from its start position, bounce off the cushions following elastic collision physics, and display a clear path. Stop after the 3rd bounce.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/prompt.txt)

Prompt SHA-256: `db06da680b6647e2bc87800eee94802be93bf54ec70dba2f972e57f3d18c8e38`\
Video SHA-256: `6fa9b2198b10448cd64cba6f1c279b7fab0c86c032bd4728e91159f9cbf70249`\
Native video: 144 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Show a simple bounce trajectory with 2-3 bounces. The ball should move smoothly from start following the initial velocity arrow, bounce off the walls following elastic collision physics, and display a clear path. Stop after the 3rd bounce.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_position | | | |
| initial_velocity_arrow_if_required | | | |
| continuous_ball_identity | | | |
| cushion_contact_count | | | |
| elastic_collision_behavior | | | |
| exact_stop_after_required_contact | | | |
| observable_terminal_hold | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 09. O-39/00001 — photoreal

Record: `photoreal/prompts-r15/Out-of-Domain_50/O-39_maze_data-generator/00001`

**Current released prompt**

The scene contains a 15x15 cell Lego maze. A blue car shows the start position, and a red disc shows the end position. From the start, navigate through the maze by traversing adjacent dirt-path cells in four directions (up, down, left, right), keeping clear of Lego-wall cells. Discover the full route from the start to the red disc end and drive the blue car along it, one cell at a time.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00001/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00001/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00001/prompt.txt)

Prompt SHA-256: `708435324386e65c3b9bf552e1cf639b105580b453ff311542d6d6b642df3f35`\
Video SHA-256: `034516e65d806e30fa448a032ff30ff71595f624bb9321ea14c3bc6995983e39`\
Native video: 240 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

The scene contains a 15x15 cell maze. A green circular marker shows the start position, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent white cells in four directions (up, down, left, right), keeping clear of black wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a yellow dot.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00001/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00001/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| unambiguous_start_and_goal | | | |
| native_wall_and_path_geometry | | | |
| starts_at_required_start | | | |
| four_neighbor_traversal | | | |
| avoids_wall_crossing | | | |
| reaches_required_goal | | | |
| required_visited_cell_display_if_specified | | | |
| required_actor_or_marker_identity | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 10. G-131/00002 — blender

Record: `blender/prompts-r1/In-Domain_50/G-131_select_next_figure_increasing_size_sequence_data-generator/00002`

**Current released prompt**

The back row of baking tins forms a sequence. Circle the next tin in the front candidate area that continues the pattern, using a red circle.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/prompt.txt)

Prompt SHA-256: `1ace6f7f83990b4ad57a08406e1228716c2efa534905773f85122076e06b77d6`\
Video SHA-256: `514aa61436d7c8cb185ea946136c9b33a58cb8a0fa250066f2b1de76077c7d65`\
Native video: 60 frames at 30.0 fps.

**Abstract comparator — inspect after your local assessment**

A sequence of shapes is shown. Circle the next shape in the candidate area that continues the pattern, using a red circle.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00002/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| visible_sequence_and_candidate_set | | | |
| sufficient_unambiguous_pattern_cues | | | |
| selected_object_continues_pattern | | | |
| required_marker_type_and_color | | | |
| unambiguous_complete_enclosure | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 11. O-31/00000 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/O-31_ball_eating_data-generator/00000`

**Current released prompt**

Animate the black putty ball using a greedy largest-first strategy to eat all red putty balls. At each step, the black ball targets the largest red ball that is smaller than or equal to its current size. After eating each red ball, the black ball grows larger (1.4x). Show smooth movement as the black ball approaches each target, the red ball disappearing when eaten, and the black ball growing after each consumption. Continue until all red balls are eaten.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00000/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00000/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00000/prompt.txt)

Prompt SHA-256: `4df0061628fcf5adbce9fdfbd15d17e1bfbad2596b1aef38fade88893e1ff652`\
Video SHA-256: `2ae434b8e0996ecd43a0cb4b9c361dbf3faaf162ce42ba82782c1bc4d99f1163`\
Native video: 240 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Animate the black ball using a greedy largest-first strategy to eat all red balls. At each step, the black ball targets the largest red ball that is smaller than or equal to its current size. After eating each red ball, the black ball grows larger (1.4x). Show smooth movement as the black ball approaches each target, the red ball disappearing when eaten, and the black ball growing after each consumption. Continue until all red balls are eaten.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00000/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00000/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_object_inventory | | | |
| largest_available_eligible_target_each_event | | | |
| black_moves_to_each_target | | | |
| contact_and_red_disappearance | | | |
| black_growth_factor_each_event | | | |
| all_red_balls_consumed | | | |
| object_identity_and_visibility | | | |
| temporal_event_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 12. O-58/00004 — blender

Record: `blender/prompts-r1/Out-of-Domain_50/O-58_symbol_delete_data-generator/00004`

**Current released prompt**

Delete the heart-shaped biscuit at position 5 from the sequence. First, fade out the biscuit at position 5 and all biscuits to its right. Then, remove the biscuit at position 5. Finally, make all the biscuits that were originally to the right of position 5 reappear and smoothly shift left to close the gap.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00004/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00004/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00004/prompt.txt)

Prompt SHA-256: `a66ffd1d29a5fa2aa78cd6ead87ead1976bf5ba96e28248fe9cac947b010997f`\
Video SHA-256: `fd16d17a943ca233fd4cbb66a7769f6fabcee53840e7076d7e8de52d9608c5bd`\
Native video: 23 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Delete the symbol ♥ at position 5 from the sequence. First, fade out the symbol at position 5 and all symbols to its right. Then, remove the symbol at position 5. Finally, make all the symbols that were originally to the right of position 5 reappear and smoothly shift left to close the gap.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00004/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00004/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_sequence_and_target_ordinal | | | |
| target_identity_deleted | | | |
| prefix_preserved | | | |
| survivor_identity_and_order | | | |
| fade_target_and_suffix_if_required | | | |
| target_permanent_removal | | | |
| suffix_reappearance_if_required | | | |
| smooth_left_shift | | | |
| required_temporal_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 13. O-39/00002 — blender

Record: `blender/prompts-r1/Out-of-Domain_50/O-39_maze_data-generator/00002`

**Current released prompt**

The scene contains a 15x15 cell corn maze. A green ring shows the start position, where a visitor stands, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent dirt-path cells in four directions (up, down, left, right), keeping clear of corn-wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a pale yellow disc.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00002/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00002/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00002/prompt.txt)

Prompt SHA-256: `d2cbd2d73f41ddd50dd85cda8d6813d017e5dc1bf6f105987b350b5e62ae3058`\
Video SHA-256: `a88e4ae7e997fd4e7e49600a273861a0f48b17becbcef2e7fa96cab586cff966`\
Native video: 84 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

The scene contains a 15x15 cell maze. A green circular marker shows the start position, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent white cells in four directions (up, down, left, right), keeping clear of black wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a yellow dot.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00002/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00002/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| unambiguous_start_and_goal | | | |
| native_wall_and_path_geometry | | | |
| starts_at_required_start | | | |
| four_neighbor_traversal | | | |
| avoids_wall_crossing | | | |
| reaches_required_goal | | | |
| required_visited_cell_display_if_specified | | | |
| required_actor_or_marker_identity | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 14. O-58/00000 — photoreal

Record: `photoreal/prompts-r15/Out-of-Domain_50/O-58_symbol_delete_data-generator/00000`

**Current released prompt**

Delete the heart-shaped biscuit at position 4 from the sequence. First, fade out the biscuit at position 4 and all biscuits to its right. Then, remove the biscuit at position 4. Finally, make all the biscuits that were originally to the right of position 4 reappear and smoothly shift left to close the gap.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00000/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00000/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00000/prompt.txt)

Prompt SHA-256: `856f3a8d87d713a2085db9141e4ec23c5e23e0ad344b808423e729012a6371ea`\
Video SHA-256: `d7a8b3385e59f078b7361eec6c066ac94a7e0ee987559a7fb58bca5eb30419c3`\
Native video: 654 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Delete the symbol ♥ at position 4 from the sequence. First, fade out the symbol at position 4 and all symbols to its right. Then, remove the symbol at position 4. Finally, make all the symbols that were originally to the right of position 4 reappear and smoothly shift left to close the gap.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00000/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00000/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_sequence_and_target_ordinal | | | |
| target_identity_deleted | | | |
| prefix_preserved | | | |
| survivor_identity_and_order | | | |
| fade_target_and_suffix_if_required | | | |
| target_permanent_removal | | | |
| suffix_reappearance_if_required | | | |
| smooth_left_shift | | | |
| required_temporal_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 15. O-39/00002 — photoreal

Record: `photoreal/prompts-r15/Out-of-Domain_50/O-39_maze_data-generator/00002`

**Current released prompt**

The scene contains a 15x15 cell plastic fence maze. A green disc shows the start position, where a blue car sits, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent wooden-path cells in four directions (up, down, left, right), keeping clear of plastic fence-wall cells. Discover the full route from the green start to the red flag end and drive the blue car along it, one cell at a time.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00002/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00002/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00002/prompt.txt)

Prompt SHA-256: `507d04ca2c71933790bcb7405d9df97e02fc99abcf4a06440e6c03749f53e9c1`\
Video SHA-256: `e0ae7fde4557132f6de1d46e31ccec25f9b6df1358331d9c19f1e3408f242698`\
Native video: 216 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

The scene contains a 15x15 cell maze. A green circular marker shows the start position, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent white cells in four directions (up, down, left, right), keeping clear of black wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a yellow dot.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00002/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00002/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| unambiguous_start_and_goal | | | |
| native_wall_and_path_geometry | | | |
| starts_at_required_start | | | |
| four_neighbor_traversal | | | |
| avoids_wall_crossing | | | |
| reaches_required_goal | | | |
| required_visited_cell_display_if_specified | | | |
| required_actor_or_marker_identity | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 16. O-39/00003 — photoreal

Record: `photoreal/prompts-r15/Out-of-Domain_50/O-39_maze_data-generator/00003`

**Current released prompt**

The scene contains a 15x15 cell corn maze. A green ring shows the start position, where a blue car sits, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent dirt-path cells in four directions (up, down, left, right), keeping clear of corn-wall cells. Discover the full route from the green start to the red flag end and drive the blue car along it, one cell at a time.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00003/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00003/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00003/prompt.txt)

Prompt SHA-256: `0e32872443b8501894b79d1b30abec6edb292c17b135bfa20247bbd8345fdcb0`\
Video SHA-256: `c6a50e591c954023cd585d9e37b8e2b01d30befe7775df68fdab8b79296e4ad0`\
Native video: 240 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

The scene contains a 15x15 cell maze. A green circular marker shows the start position, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent white cells in four directions (up, down, left, right), keeping clear of black wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a yellow dot.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00003/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00003/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| unambiguous_start_and_goal | | | |
| native_wall_and_path_geometry | | | |
| starts_at_required_start | | | |
| four_neighbor_traversal | | | |
| avoids_wall_crossing | | | |
| reaches_required_goal | | | |
| required_visited_cell_display_if_specified | | | |
| required_actor_or_marker_identity | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 17. O-58/00001 — blender

Record: `blender/prompts-r1/Out-of-Domain_50/O-58_symbol_delete_data-generator/00001`

**Current released prompt**

Delete the diamond-shaped biscuit at position 6 from the sequence. First, fade out the biscuit at position 6 and all biscuits to its right. Then, remove the biscuit at position 6. Finally, make all the biscuits that were originally to the right of position 6 reappear and smoothly shift left to close the gap.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00001/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00001/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00001/prompt.txt)

Prompt SHA-256: `8fc2e422e0e5b3d272e94f4698b3cfbacee79babf8830f0b930e1aa93fc4b800`\
Video SHA-256: `841bfe6e4dab01aebe83780134da1710811b058fb70d4d15024e20b8b6768ee2`\
Native video: 23 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Delete the symbol ♦ at position 6 from the sequence. First, fade out the symbol at position 6 and all symbols to its right. Then, remove the symbol at position 6. Finally, make all the symbols that were originally to the right of position 6 reappear and smoothly shift left to close the gap.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00001/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00001/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_sequence_and_target_ordinal | | | |
| target_identity_deleted | | | |
| prefix_preserved | | | |
| survivor_identity_and_order | | | |
| fade_target_and_suffix_if_required | | | |
| target_permanent_removal | | | |
| suffix_reappearance_if_required | | | |
| smooth_left_shift | | | |
| required_temporal_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 18. O-39/00004 — photoreal

Record: `photoreal/prompts-r15/Out-of-Domain_50/O-39_maze_data-generator/00004`

**Current released prompt**

The scene contains a 15x15 cell hedge maze. A green disc shows the start position, where a blue car sits, and a red disc shows the end position. From the green start, navigate through the maze by traversing adjacent dirt-path cells in four directions (up, down, left, right), keeping clear of hedge-wall cells. Discover the full route from the green start to the red disc end and drive the blue car along it, one cell at a time.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00004/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00004/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00004/prompt.txt)

Prompt SHA-256: `1894b3ef766f22e5c632d03c128406cab7c9b5114808797c6c910bb440f207af`\
Video SHA-256: `4cdce2ad5589b795eecc19c602bade83627f629aab3c2cd5cd33e03a66b0b3d7`\
Native video: 192 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

The scene contains a 15x15 cell maze. A green circular marker shows the start position, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent white cells in four directions (up, down, left, right), keeping clear of black wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a yellow dot.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00004/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00004/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| unambiguous_start_and_goal | | | |
| native_wall_and_path_geometry | | | |
| starts_at_required_start | | | |
| four_neighbor_traversal | | | |
| avoids_wall_crossing | | | |
| reaches_required_goal | | | |
| required_visited_cell_display_if_specified | | | |
| required_actor_or_marker_identity | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 19. O-31/00001 — blender

Record: `blender/prompts-r1/In-Domain_50/O-31_ball_eating_data-generator/00001`

**Current released prompt**

Show the black putty ball eating all red putty balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00001/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00001/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00001/prompt.txt)

Prompt SHA-256: `22fea91c15fa07bdaa0791f0023522f2ef6162b81fee858ebe802552646ba228`\
Video SHA-256: `27c4f49ba6dbaa530261b00507ba7c8894e956822ccb1eb5338b2bc20fd916fd`\
Native video: 89 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Show the black ball eating all red balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00001/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00001/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_object_inventory | | | |
| largest_available_eligible_target_each_event | | | |
| black_moves_to_each_target | | | |
| contact_and_red_disappearance | | | |
| black_growth_factor_each_event | | | |
| all_red_balls_consumed | | | |
| object_identity_and_visibility | | | |
| temporal_event_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 20. O-15/00003 — blender

Record: `blender/prompts-r1/In-Domain_50/O-15_ball_bounces_given_time_data-generator/00003`

**Current released prompt**

Generate a medium-complexity bounce trajectory with 4-5 bounces. Starting from its initial position with the velocity arrow, show the billiard ball's path as it bounces multiple times off different cushions following elastic collision physics. Stop after the 5th bounce.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/prompt.txt)

Prompt SHA-256: `825b22c87a485d203c85a875095108dce794b8f091011efed7c62169e1310555`\
Video SHA-256: `8e756f377db351200b83e23f68d76eae19bffc5d0cfcf7e1490477a22b36c697`\
Native video: 50 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Generate a medium-complexity bounce trajectory with 4-5 bounces. Starting from the initial position with the velocity arrow, show the ball's path as it bounces multiple times off different walls following elastic collision physics. Stop after the 5th bounce.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_position | | | |
| initial_velocity_arrow_if_required | | | |
| continuous_ball_identity | | | |
| cushion_contact_count | | | |
| elastic_collision_behavior | | | |
| exact_stop_after_required_contact | | | |
| observable_terminal_hold | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 21. O-39/00000 — photoreal

Record: `photoreal/prompts-r15/Out-of-Domain_50/O-39_maze_data-generator/00000`

**Current released prompt**

The scene contains a 15x15 cell plant maze. A green disc shows the start position, where a blue car sits, and a red disc shows the end position. From the green start, navigate through the maze by traversing adjacent dirt-path cells in four directions (up, down, left, right), keeping clear of plant-wall cells. Discover the full route from the green start to the red disc end and drive the blue car along it, one cell at a time.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00000/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00000/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-39_maze_data-generator/00000/prompt.txt)

Prompt SHA-256: `cb2c1bc52272b4feb09526fa65dc6380c7b22d4a0fa3cf823061657a93a8ffbc`\
Video SHA-256: `cf1c6971932fd2dc6f52b7be58c819ae6a341f3afce8349d410a93dcc808954b`\
Native video: 192 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

The scene contains a 15x15 cell maze. A green circular marker shows the start position, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent white cells in four directions (up, down, left, right), keeping clear of black wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a yellow dot.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00000/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00000/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| unambiguous_start_and_goal | | | |
| native_wall_and_path_geometry | | | |
| starts_at_required_start | | | |
| four_neighbor_traversal | | | |
| avoids_wall_crossing | | | |
| reaches_required_goal | | | |
| required_visited_cell_display_if_specified | | | |
| required_actor_or_marker_identity | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 22. O-15/00004 — blender

Record: `blender/prompts-r1/In-Domain_50/O-15_ball_bounces_given_time_data-generator/00004`

**Current released prompt**

Animate a moderate bounce sequence. The billiard ball should start from its initial position following the velocity arrow direction, demonstrate 4-5 bounces following elastic collision physics, creating an interesting path across the cushioned table. Stop after the 5th bounce.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/prompt.txt)

Prompt SHA-256: `19139b3b643e259ef6942ad753f3fb7f69f4e0bc2f78b770121142bc5d68ee53`\
Video SHA-256: `78bcc95662805b68d4cb9d60840b946b9561b155405787b53061920f76e3d985`\
Native video: 50 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Animate a moderate bounce sequence. The ball should start from the initial position following the velocity arrow direction, demonstrate 4-5 bounces following elastic collision physics, creating an interesting path across the bounded area. Stop after the 5th bounce.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_position | | | |
| initial_velocity_arrow_if_required | | | |
| continuous_ball_identity | | | |
| cushion_contact_count | | | |
| elastic_collision_behavior | | | |
| exact_stop_after_required_contact | | | |
| observable_terminal_hold | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 23. O-31/00004 — blender

Record: `blender/prompts-r1/In-Domain_50/O-31_ball_eating_data-generator/00004`

**Current released prompt**

Show the black putty ball eating all red putty balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00004/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00004/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00004/prompt.txt)

Prompt SHA-256: `22fea91c15fa07bdaa0791f0023522f2ef6162b81fee858ebe802552646ba228`\
Video SHA-256: `7d8d53ccac07a04c7c9237e3dac0396fafe395118637c02bb71e5424b39d47b4`\
Native video: 96 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Show the black ball eating all red balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00004/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00004/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_object_inventory | | | |
| largest_available_eligible_target_each_event | | | |
| black_moves_to_each_target | | | |
| contact_and_red_disappearance | | | |
| black_growth_factor_each_event | | | |
| all_red_balls_consumed | | | |
| object_identity_and_visibility | | | |
| temporal_event_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 24. O-58/00003 — blender

Record: `blender/prompts-r1/Out-of-Domain_50/O-58_symbol_delete_data-generator/00003`

**Current released prompt**

Delete the right-pointing triangular biscuit at position 6 from the sequence. First, fade out the biscuit at position 6 and all biscuits to its right. Then, remove the biscuit at position 6. Finally, make all the biscuits that were originally to the right of position 6 reappear and smoothly shift left to close the gap.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00003/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00003/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00003/prompt.txt)

Prompt SHA-256: `cbe09e682861c18947e57e59b0baac55a57384801697b8085d32f82adf11c386`\
Video SHA-256: `9482006e36a7bcbf0684cc7a2a1497eec3d92ffb1514eda9a470e38ec1b370f8`\
Native video: 23 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Delete the symbol ▶ at position 6 from the sequence. First, fade out the symbol at position 6 and all symbols to its right. Then, remove the symbol at position 6. Finally, make all the symbols that were originally to the right of position 6 reappear and smoothly shift left to close the gap.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00003/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00003/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_sequence_and_target_ordinal | | | |
| target_identity_deleted | | | |
| prefix_preserved | | | |
| survivor_identity_and_order | | | |
| fade_target_and_suffix_if_required | | | |
| target_permanent_removal | | | |
| suffix_reappearance_if_required | | | |
| smooth_left_shift | | | |
| required_temporal_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 25. G-131/00001 — blender

Record: `blender/prompts-r1/In-Domain_50/G-131_select_next_figure_increasing_size_sequence_data-generator/00001`

**Current released prompt**

The back row of baking tins forms a sequence. Circle the next tin in the front candidate area that continues the pattern, using a red circle.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/prompt.txt)

Prompt SHA-256: `1ace6f7f83990b4ad57a08406e1228716c2efa534905773f85122076e06b77d6`\
Video SHA-256: `e5e83967367d558ceaa14de8866e77d0318314affa3eaa8eebd88cf52570020d`\
Native video: 60 frames at 30.0 fps.

**Abstract comparator — inspect after your local assessment**

A sequence of shapes is shown. Circle the next shape in the candidate area that continues the pattern, using a red circle.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| visible_sequence_and_candidate_set | | | |
| sufficient_unambiguous_pattern_cues | | | |
| selected_object_continues_pattern | | | |
| required_marker_type_and_color | | | |
| unambiguous_complete_enclosure | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 26. O-58/00002 — blender

Record: `blender/prompts-r1/Out-of-Domain_50/O-58_symbol_delete_data-generator/00002`

**Current released prompt**

Delete the hollow diamond-shaped biscuit at position 2 from the sequence. First, fade out the biscuit at position 2 and all biscuits to its right. Then, remove the biscuit at position 2. Finally, make all the biscuits that were originally to the right of position 2 reappear and smoothly shift left to close the gap.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00002/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00002/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00002/prompt.txt)

Prompt SHA-256: `20ba768e3b81ab5e78d64ad3dc3027348ca4504528dac26e98a6ba8da947dc6e`\
Video SHA-256: `322559c258932e0200f6cb8d4316a15d9ff367cba618b7328b4ef5eef168ee8f`\
Native video: 23 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Delete the symbol ◇ at position 2 from the sequence. First, fade out the symbol at position 2 and all symbols to its right. Then, remove the symbol at position 2. Finally, make all the symbols that were originally to the right of position 2 reappear and smoothly shift left to close the gap.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00002/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00002/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_sequence_and_target_ordinal | | | |
| target_identity_deleted | | | |
| prefix_preserved | | | |
| survivor_identity_and_order | | | |
| fade_target_and_suffix_if_required | | | |
| target_permanent_removal | | | |
| suffix_reappearance_if_required | | | |
| smooth_left_shift | | | |
| required_temporal_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 27. G-131/00004 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/G-131_select_next_figure_increasing_size_sequence_data-generator/00004`

**Current released prompt**

The back row of baking tins forms a sequence. Circle the next tin in the front candidate area that continues the pattern, using a red ring.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/prompt.txt)

Prompt SHA-256: `e5c079da089e1d38816b7cd812df679a3f09ee644836036851ab87bab1781df7`\
Video SHA-256: `403e9c46461fa4cd00890a8dbe7cb6cd1980bab763fac46a94184418980f6b52`\
Native video: 120 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

A sequence of shapes is shown. Circle the next shape in the candidate area that continues the pattern, using a red circle.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00004/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| visible_sequence_and_candidate_set | | | |
| sufficient_unambiguous_pattern_cues | | | |
| selected_object_continues_pattern | | | |
| required_marker_type_and_color | | | |
| unambiguous_complete_enclosure | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 28. O-31/00002 — blender

Record: `blender/prompts-r1/In-Domain_50/O-31_ball_eating_data-generator/00002`

**Current released prompt**

Show the black putty ball eating all red putty balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00002/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00002/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00002/prompt.txt)

Prompt SHA-256: `22fea91c15fa07bdaa0791f0023522f2ef6162b81fee858ebe802552646ba228`\
Video SHA-256: `aec6d72ebf7bebf31077ad92a22b57b70309b93eb1e3c7da9703a1a7812e8161`\
Native video: 98 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Show the black ball eating all red balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00002/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00002/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_object_inventory | | | |
| largest_available_eligible_target_each_event | | | |
| black_moves_to_each_target | | | |
| contact_and_red_disappearance | | | |
| black_growth_factor_each_event | | | |
| all_red_balls_consumed | | | |
| object_identity_and_visibility | | | |
| temporal_event_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 29. O-15/00000 — blender

Record: `blender/prompts-r1/In-Domain_50/O-15_ball_bounces_given_time_data-generator/00000`

**Current released prompt**

Animate a moderate bounce sequence. The billiard ball should start from its initial position following the velocity arrow direction, demonstrate 4-5 bounces following elastic collision physics, creating an interesting path across the cushioned table. Stop after the 5th bounce.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/prompt.txt)

Prompt SHA-256: `19139b3b643e259ef6942ad753f3fb7f69f4e0bc2f78b770121142bc5d68ee53`\
Video SHA-256: `28cdd1023b32c834ff3889ae9dc41f6409f801c627d7084ef739f6b6a43efff3`\
Native video: 50 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Animate a moderate bounce sequence. The ball should start from the initial position following the velocity arrow direction, demonstrate 4-5 bounces following elastic collision physics, creating an interesting path across the bounded area. Stop after the 5th bounce.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_position | | | |
| initial_velocity_arrow_if_required | | | |
| continuous_ball_identity | | | |
| cushion_contact_count | | | |
| elastic_collision_behavior | | | |
| exact_stop_after_required_contact | | | |
| observable_terminal_hold | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 30. G-131/00000 — blender

Record: `blender/prompts-r1/In-Domain_50/G-131_select_next_figure_increasing_size_sequence_data-generator/00000`

**Current released prompt**

The back row of baking tins forms a sequence. Circle the next tin in the front candidate area that continues the pattern, using a red circle.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/prompt.txt)

Prompt SHA-256: `1ace6f7f83990b4ad57a08406e1228716c2efa534905773f85122076e06b77d6`\
Video SHA-256: `1bb65b80354bede12103be15d6c954b606fd5521dfb2d23a6731ce17f86c26ec`\
Native video: 60 frames at 30.0 fps.

**Abstract comparator — inspect after your local assessment**

A sequence of shapes is shown. Circle the next shape in the candidate area that continues the pattern, using a red circle.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00000/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| visible_sequence_and_candidate_set | | | |
| sufficient_unambiguous_pattern_cues | | | |
| selected_object_continues_pattern | | | |
| required_marker_type_and_color | | | |
| unambiguous_complete_enclosure | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 31. O-58/00004 — photoreal

Record: `photoreal/prompts-r15/Out-of-Domain_50/O-58_symbol_delete_data-generator/00004`

**Current released prompt**

Delete the orange block at position 5 from the sequence. First, remove the object at position 5. Then, smoothly shift all the objects that were originally to the right of position 5 left to close the gap.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00004/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00004/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00004/prompt.txt)

Prompt SHA-256: `43bb21052215246f8acc452616e037aaeb969c5c8de9b78e45dcce7a19fab068`\
Video SHA-256: `ac65f6d847c42b863f6c10db4a5c8a6595eec9f974b16237fb648efc51bc49e3`\
Native video: 120 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Delete the symbol ♥ at position 5 from the sequence. First, fade out the symbol at position 5 and all symbols to its right. Then, remove the symbol at position 5. Finally, make all the symbols that were originally to the right of position 5 reappear and smoothly shift left to close the gap.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00004/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00004/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_sequence_and_target_ordinal | | | |
| target_identity_deleted | | | |
| prefix_preserved | | | |
| survivor_identity_and_order | | | |
| fade_target_and_suffix_if_required | | | |
| target_permanent_removal | | | |
| suffix_reappearance_if_required | | | |
| smooth_left_shift | | | |
| required_temporal_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 32. O-31/00003 — blender

Record: `blender/prompts-r1/In-Domain_50/O-31_ball_eating_data-generator/00003`

**Current released prompt**

Animate the black putty ball using a greedy largest-first strategy to eat all red putty balls. At each step, the black ball targets the largest red ball that is smaller than or equal to its current size. After eating each red ball, the black ball grows larger (1.4x). Show smooth movement as the black ball approaches each target, the red ball disappearing when eaten, and the black ball growing after each consumption. Continue until all red balls are eaten.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00003/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00003/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00003/prompt.txt)

Prompt SHA-256: `4df0061628fcf5adbce9fdfbd15d17e1bfbad2596b1aef38fade88893e1ff652`\
Video SHA-256: `ac8fe2198e487a037e895216b2eafb66aa198ca17a553c02c5fbdc316374c37a`\
Native video: 92 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Animate the black ball using a greedy largest-first strategy to eat all red balls. At each step, the black ball targets the largest red ball that is smaller than or equal to its current size. After eating each red ball, the black ball grows larger (1.4x). Show smooth movement as the black ball approaches each target, the red ball disappearing when eaten, and the black ball growing after each consumption. Continue until all red balls are eaten.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00003/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00003/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_object_inventory | | | |
| largest_available_eligible_target_each_event | | | |
| black_moves_to_each_target | | | |
| contact_and_red_disappearance | | | |
| black_growth_factor_each_event | | | |
| all_red_balls_consumed | | | |
| object_identity_and_visibility | | | |
| temporal_event_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 33. O-15/00003 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/O-15_ball_bounces_given_time_data-generator/00003`

**Current released prompt**

Generate a medium-complexity bounce trajectory with 4-5 bounces. Starting from its initial position, show the billiard ball's path as it bounces multiple times off different cushions following elastic collision physics. Stop after the 5th bounce.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/prompt.txt)

Prompt SHA-256: `b3f89e9e8015d98a305b71c1bdb06bd4fb0d85cf931ab4e568a13a9beb7c0d82`\
Video SHA-256: `9b4d2ac961a69adcb4ab053a8138fb99330a1ff5075d0499d8ffdcdee224d7b3`\
Native video: 144 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Generate a medium-complexity bounce trajectory with 4-5 bounces. Starting from the initial position with the velocity arrow, show the ball's path as it bounces multiple times off different walls following elastic collision physics. Stop after the 5th bounce.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00003/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_position | | | |
| initial_velocity_arrow_if_required | | | |
| continuous_ball_identity | | | |
| cushion_contact_count | | | |
| elastic_collision_behavior | | | |
| exact_stop_after_required_contact | | | |
| observable_terminal_hold | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 34. O-15/00001 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/O-15_ball_bounces_given_time_data-generator/00001`

**Current released prompt**

Animate a straightforward bounce path. The billiard ball starts at its initial position and bounces 2-3 times off the cushions following elastic collision physics. Stop after the 2nd bounce.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/prompt.txt)

Prompt SHA-256: `1289ed316b170bd567b85fd78cb7e5c2029e735a523532e802bb174beae075ed`\
Video SHA-256: `992f5c91a4c502723be66c2b47efb46405cea216228530e18de47777e1a69916`\
Native video: 144 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Animate a straightforward bounce path. The ball starts at the initial position, follows the initial velocity arrow direction, and bounces 2-3 times off the walls following elastic collision physics. Stop after the 2nd bounce.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_position | | | |
| initial_velocity_arrow_if_required | | | |
| continuous_ball_identity | | | |
| cushion_contact_count | | | |
| elastic_collision_behavior | | | |
| exact_stop_after_required_contact | | | |
| observable_terminal_hold | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 35. G-131/00001 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/G-131_select_next_figure_increasing_size_sequence_data-generator/00001`

**Current released prompt**

The back row of objects forms a sequence. Circle the next object in the front candidate area that continues the pattern, using a red hoop.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/prompt.txt)

Prompt SHA-256: `548661ff7be41867c83fbc1920358fd44b4343521a544d5cafac6bd6094d3268`\
Video SHA-256: `95e55c6df11c6151b1b79fc3e0cb20aeadaaaae7c55cdde8a3535cbaec6c0a9f`\
Native video: 120 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

A sequence of shapes is shown. Circle the next shape in the candidate area that continues the pattern, using a red circle.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/G-131_select_next_figure_increasing_size_sequence_data-generator/00001/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| visible_sequence_and_candidate_set | | | |
| sufficient_unambiguous_pattern_cues | | | |
| selected_object_continues_pattern | | | |
| required_marker_type_and_color | | | |
| unambiguous_complete_enclosure | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 36. O-39/00001 — blender

Record: `blender/prompts-r1/Out-of-Domain_50/O-39_maze_data-generator/00001`

**Current released prompt**

The scene contains a 15x15 cell corn maze. A green ring shows the start position, where a visitor stands, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent dirt-path cells in four directions (up, down, left, right), keeping clear of corn-wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a pale yellow disc.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00001/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00001/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00001/prompt.txt)

Prompt SHA-256: `d2cbd2d73f41ddd50dd85cda8d6813d017e5dc1bf6f105987b350b5e62ae3058`\
Video SHA-256: `96c4e0c7dbd5d26ccffd434eaee4f9536eee51e6d06299ba95edea0fe375c54f`\
Native video: 86 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

The scene contains a 15x15 cell maze. A green circular marker shows the start position, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent white cells in four directions (up, down, left, right), keeping clear of black wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a yellow dot.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00001/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00001/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| unambiguous_start_and_goal | | | |
| native_wall_and_path_geometry | | | |
| starts_at_required_start | | | |
| four_neighbor_traversal | | | |
| avoids_wall_crossing | | | |
| reaches_required_goal | | | |
| required_visited_cell_display_if_specified | | | |
| required_actor_or_marker_identity | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 37. O-15/00004 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/O-15_ball_bounces_given_time_data-generator/00004`

**Current released prompt**

Animate a moderate bounce sequence. The billiard ball should start from its initial position, demonstrate 4-5 bounces following elastic collision physics, creating an interesting path across the cushioned table. Stop after the 5th bounce.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/prompt.txt)

Prompt SHA-256: `8c5ab620a8f0ee81dc69aa0113acac2ef211c09b0dcccce079aacc1a14f8396e`\
Video SHA-256: `eb0ebbada5cf8a56db990e80747429ec6a901b97ece7b774e0a7b2312f9317f2`\
Native video: 144 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Animate a moderate bounce sequence. The ball should start from the initial position following the velocity arrow direction, demonstrate 4-5 bounces following elastic collision physics, creating an interesting path across the bounded area. Stop after the 5th bounce.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00004/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_position | | | |
| initial_velocity_arrow_if_required | | | |
| continuous_ball_identity | | | |
| cushion_contact_count | | | |
| elastic_collision_behavior | | | |
| exact_stop_after_required_contact | | | |
| observable_terminal_hold | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 38. O-58/00000 — blender

Record: `blender/prompts-r1/Out-of-Domain_50/O-58_symbol_delete_data-generator/00000`

**Current released prompt**

Delete the heart-shaped biscuit at position 4 from the sequence. First, fade out the biscuit at position 4 and all biscuits to its right. Then, remove the biscuit at position 4. Finally, make all the biscuits that were originally to the right of position 4 reappear and smoothly shift left to close the gap.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00000/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00000/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Instruction_Following/O-58_symbol_delete_data-generator/00000/prompt.txt)

Prompt SHA-256: `856f3a8d87d713a2085db9141e4ec23c5e23e0ad344b808423e729012a6371ea`\
Video SHA-256: `034dbd46ad6f08c61e945185763eb7dad21957bb8a8c1ac3f9acc60d072bca38`\
Native video: 23 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Delete the symbol ♥ at position 4 from the sequence. First, fade out the symbol at position 4 and all symbols to its right. Then, remove the symbol at position 4. Finally, make all the symbols that were originally to the right of position 4 reappear and smoothly shift left to close the gap.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00000/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00000/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_sequence_and_target_ordinal | | | |
| target_identity_deleted | | | |
| prefix_preserved | | | |
| survivor_identity_and_order | | | |
| fade_target_and_suffix_if_required | | | |
| target_permanent_removal | | | |
| suffix_reappearance_if_required | | | |
| smooth_left_shift | | | |
| required_temporal_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 39. O-15/00002 — blender

Record: `blender/prompts-r1/In-Domain_50/O-15_ball_bounces_given_time_data-generator/00002`

**Current released prompt**

Show a simple bounce trajectory with 2-3 bounces. The billiard ball should move smoothly from its start position following the initial velocity arrow, bounce off the cushions following elastic collision physics, and display a clear path. Stop after the 3rd bounce.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/prompt.txt)

Prompt SHA-256: `6e65bd3145495946373e96b523039f835f6f096e628d5c9e052a3797313a79f7`\
Video SHA-256: `7695c1b3dd48467794e4a96879ccf78be3bb18a1408d43b535fc2428e0213b7d`\
Native video: 50 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Show a simple bounce trajectory with 2-3 bounces. The ball should move smoothly from start following the initial velocity arrow, bounce off the walls following elastic collision physics, and display a clear path. Stop after the 3rd bounce.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00002/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_position | | | |
| initial_velocity_arrow_if_required | | | |
| continuous_ball_identity | | | |
| cushion_contact_count | | | |
| elastic_collision_behavior | | | |
| exact_stop_after_required_contact | | | |
| observable_terminal_hold | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 40. O-58/00002 — photoreal

Record: `photoreal/prompts-r15/Out-of-Domain_50/O-58_symbol_delete_data-generator/00002`

**Current released prompt**

Delete the pink rubber duck at position 2 from the sequence. First, remove the object at position 2. Then, smoothly shift all the objects that were originally to the right of position 2 left to close the gap.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00002/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00002/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00002/prompt.txt)

Prompt SHA-256: `3151cf20ccced2ea11684425d68437cac6c8a344ba0dba74975a65a98d3e186e`\
Video SHA-256: `5a5f899675d3a36b536c20308ba4641bd0a7b527636fd2ca95e5b5296a61a58f`\
Native video: 120 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Delete the symbol ◇ at position 2 from the sequence. First, fade out the symbol at position 2 and all symbols to its right. Then, remove the symbol at position 2. Finally, make all the symbols that were originally to the right of position 2 reappear and smoothly shift left to close the gap.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00002/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00002/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_sequence_and_target_ordinal | | | |
| target_identity_deleted | | | |
| prefix_preserved | | | |
| survivor_identity_and_order | | | |
| fade_target_and_suffix_if_required | | | |
| target_permanent_removal | | | |
| suffix_reappearance_if_required | | | |
| smooth_left_shift | | | |
| required_temporal_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 41. O-15/00001 — blender

Record: `blender/prompts-r1/In-Domain_50/O-15_ball_bounces_given_time_data-generator/00001`

**Current released prompt**

Animate a straightforward bounce path. The billiard ball starts at its initial position, follows the initial velocity arrow direction, and bounces 2-3 times off the cushions following elastic collision physics. Stop after the 2nd bounce.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/prompt.txt)

Prompt SHA-256: `aefe596fc47bdc0e534aa86d1aa6e0da00d3448955faf893d75ceb819dcb71c4`\
Video SHA-256: `ffa395171bc4e4eaa0be5128f5870cb139128b0b042fb11d004c073af1cd2a6f`\
Native video: 50 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Animate a straightforward bounce path. The ball starts at the initial position, follows the initial velocity arrow direction, and bounces 2-3 times off the walls following elastic collision physics. Stop after the 2nd bounce.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00001/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_position | | | |
| initial_velocity_arrow_if_required | | | |
| continuous_ball_identity | | | |
| cushion_contact_count | | | |
| elastic_collision_behavior | | | |
| exact_stop_after_required_contact | | | |
| observable_terminal_hold | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 42. O-39/00000 — blender

Record: `blender/prompts-r1/Out-of-Domain_50/O-39_maze_data-generator/00000`

**Current released prompt**

The scene contains a 15x15 cell corn maze. A green ring shows the start position, where a visitor stands, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent dirt-path cells in four directions (up, down, left, right), keeping clear of corn-wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a pale yellow disc.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00000/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00000/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-39_maze_data-generator/00000/prompt.txt)

Prompt SHA-256: `d2cbd2d73f41ddd50dd85cda8d6813d017e5dc1bf6f105987b350b5e62ae3058`\
Video SHA-256: `d05c4bc343417957d1a450ede01473ecbd643414fd6c38c72ed7c8ec80e616ea`\
Native video: 69 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

The scene contains a 15x15 cell maze. A green circular marker shows the start position, and a red flag shows the end position. From the green start, navigate through the maze by traversing adjacent white cells in four directions (up, down, left, right), keeping clear of black wall cells. Discover and animate the full route from the green start to the red flag end, displaying each cell visited along the solution path with a yellow dot.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00000/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-39_maze_data-generator/00000/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| unambiguous_start_and_goal | | | |
| native_wall_and_path_geometry | | | |
| starts_at_required_start | | | |
| four_neighbor_traversal | | | |
| avoids_wall_crossing | | | |
| reaches_required_goal | | | |
| required_visited_cell_display_if_specified | | | |
| required_actor_or_marker_identity | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 43. O-58/00001 — photoreal

Record: `photoreal/prompts-r15/Out-of-Domain_50/O-58_symbol_delete_data-generator/00001`

**Current released prompt**

Delete the diamond-shaped biscuit at position 6 from the sequence. First, fade out the biscuit at position 6 and all biscuits to its right. Then, remove the biscuit at position 6. Finally, make all the biscuits that were originally to the right of position 6 reappear and smoothly shift left to close the gap.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00001/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00001/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00001/prompt.txt)

Prompt SHA-256: `8fc2e422e0e5b3d272e94f4698b3cfbacee79babf8830f0b930e1aa93fc4b800`\
Video SHA-256: `fddf0935abf0813d4d0ddefb06fd0d41d171ad2d386c214bedf41b54a3edc140`\
Native video: 120 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Delete the symbol ♦ at position 6 from the sequence. First, fade out the symbol at position 6 and all symbols to its right. Then, remove the symbol at position 6. Finally, make all the symbols that were originally to the right of position 6 reappear and smoothly shift left to close the gap.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00001/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00001/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_sequence_and_target_ordinal | | | |
| target_identity_deleted | | | |
| prefix_preserved | | | |
| survivor_identity_and_order | | | |
| fade_target_and_suffix_if_required | | | |
| target_permanent_removal | | | |
| suffix_reappearance_if_required | | | |
| smooth_left_shift | | | |
| required_temporal_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 44. O-31/00001 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/O-31_ball_eating_data-generator/00001`

**Current released prompt**

Show the black putty ball eating all red putty balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00001/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00001/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00001/prompt.txt)

Prompt SHA-256: `22fea91c15fa07bdaa0791f0023522f2ef6162b81fee858ebe802552646ba228`\
Video SHA-256: `ae3b2e5113a8891d06db5d1b34cb6e3659cbd7c1041af9fe72281a5fb010fc22`\
Native video: 240 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Show the black ball eating all red balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00001/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00001/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_object_inventory | | | |
| largest_available_eligible_target_each_event | | | |
| black_moves_to_each_target | | | |
| contact_and_red_disappearance | | | |
| black_growth_factor_each_event | | | |
| all_red_balls_consumed | | | |
| object_identity_and_visibility | | | |
| temporal_event_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 45. O-31/00000 — blender

Record: `blender/prompts-r1/In-Domain_50/O-31_ball_eating_data-generator/00000`

**Current released prompt**

Animate the black putty ball using a greedy largest-first strategy to eat all red putty balls. At each step, the black ball targets the largest red ball that is smaller than or equal to its current size. After eating each red ball, the black ball grows larger (1.4x). Show smooth movement as the black ball approaches each target, the red ball disappearing when eaten, and the black ball growing after each consumption. Continue until all red balls are eaten.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00000/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00000/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/blender/Pure_Reasoning/O-31_ball_eating_data-generator/00000/prompt.txt)

Prompt SHA-256: `4df0061628fcf5adbce9fdfbd15d17e1bfbad2596b1aef38fade88893e1ff652`\
Video SHA-256: `53be6234ee6ff187f2b3bef03170ba4c6410fb00bf78784d708c61c058b08c5f`\
Native video: 89 frames at 10.0 fps.

**Abstract comparator — inspect after your local assessment**

Animate the black ball using a greedy largest-first strategy to eat all red balls. At each step, the black ball targets the largest red ball that is smaller than or equal to its current size. After eating each red ball, the black ball grows larger (1.4x). Show smooth movement as the black ball approaches each target, the red ball disappearing when eaten, and the black ball growing after each consumption. Continue until all red balls are eaten.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00000/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00000/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_object_inventory | | | |
| largest_available_eligible_target_each_event | | | |
| black_moves_to_each_target | | | |
| contact_and_red_disappearance | | | |
| black_growth_factor_each_event | | | |
| all_red_balls_consumed | | | |
| object_identity_and_visibility | | | |
| temporal_event_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 46. O-31/00002 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/O-31_ball_eating_data-generator/00002`

**Current released prompt**

Show the black ball eating all red balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00002/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00002/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00002/prompt.txt)

Prompt SHA-256: `54959cc72a057d61128fba4678525b445e7e10821371182db009e69d686967e0`\
Video SHA-256: `5898543e65d32b5b691a164cfe58a549c1b8ae3c8eb328a4d19b0f7635f6152d`\
Native video: 240 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Show the black ball eating all red balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00002/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00002/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_object_inventory | | | |
| largest_available_eligible_target_each_event | | | |
| black_moves_to_each_target | | | |
| contact_and_red_disappearance | | | |
| black_growth_factor_each_event | | | |
| all_red_balls_consumed | | | |
| object_identity_and_visibility | | | |
| temporal_event_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 47. O-58/00003 — photoreal

Record: `photoreal/prompts-r15/Out-of-Domain_50/O-58_symbol_delete_data-generator/00003`

**Current released prompt**

Delete the pink donut at position 6 from the sequence. First, remove the item at position 6. Then, smoothly shift all the items that were originally to the right of position 6 left to close the gap.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00003/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00003/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Instruction_Following/O-58_symbol_delete_data-generator/00003/prompt.txt)

Prompt SHA-256: `2e79ac072d1fb308a057ebe1047ae166c3d2589303168545cc6011017fbd09aa`\
Video SHA-256: `f9211a54c986487c287596db028aa360251205083476b11d687b2d5bd70f45a8`\
Native video: 120 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Delete the symbol ▶ at position 6 from the sequence. First, fade out the symbol at position 6 and all symbols to its right. Then, remove the symbol at position 6. Finally, make all the symbols that were originally to the right of position 6 reappear and smoothly shift left to close the gap.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00003/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Instruction_Following/O-58_symbol_delete_data-generator/00003/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_sequence_and_target_ordinal | | | |
| target_identity_deleted | | | |
| prefix_preserved | | | |
| survivor_identity_and_order | | | |
| fade_target_and_suffix_if_required | | | |
| target_permanent_removal | | | |
| suffix_reappearance_if_required | | | |
| smooth_left_shift | | | |
| required_temporal_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 48. O-31/00004 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/O-31_ball_eating_data-generator/00004`

**Current released prompt**

Show the black ball eating all red balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00004/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00004/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00004/prompt.txt)

Prompt SHA-256: `54959cc72a057d61128fba4678525b445e7e10821371182db009e69d686967e0`\
Video SHA-256: `c47115a29e9e9cb8dcc59b9d3161355a3716792590dd7dfb6cb35ada0135c01a`\
Native video: 240 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Show the black ball eating all red balls in a greedy largest-first sequence. At each step, select the largest available red ball that is smaller than or equal to the current black ball size. Animate the black ball moving to each target, the red ball vanishing when eaten, and the black ball increasing in size (1.4x). Continue until all red balls are consumed using this optimal strategy.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00004/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00004/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_object_inventory | | | |
| largest_available_eligible_target_each_event | | | |
| black_moves_to_each_target | | | |
| contact_and_red_disappearance | | | |
| black_growth_factor_each_event | | | |
| all_red_balls_consumed | | | |
| object_identity_and_visibility | | | |
| temporal_event_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 49. O-31/00003 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/O-31_ball_eating_data-generator/00003`

**Current released prompt**

Animate the black putty ball using a greedy largest-first strategy to eat all red putty balls. At each step, the black ball targets the largest red ball that is smaller than or equal to its current size. After eating each red ball, the black ball grows larger (1.4x). Show smooth movement as the black ball approaches each target, the red ball disappearing when eaten, and the black ball growing after each consumption. Continue until all red balls are eaten.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00003/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00003/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-31_ball_eating_data-generator/00003/prompt.txt)

Prompt SHA-256: `4df0061628fcf5adbce9fdfbd15d17e1bfbad2596b1aef38fade88893e1ff652`\
Video SHA-256: `7f6f2e9d4c080353cb9f7448480815f0ad9d5cf7c04ec77572c57de62ce01fa2`\
Native video: 240 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Animate the black ball using a greedy largest-first strategy to eat all red balls. At each step, the black ball targets the largest red ball that is smaller than or equal to its current size. After eating each red ball, the black ball grows larger (1.4x). Show smooth movement as the black ball approaches each target, the red ball disappearing when eaten, and the black ball growing after each consumption. Continue until all red balls are eaten.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00003/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-31_ball_eating_data-generator/00003/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_object_inventory | | | |
| largest_available_eligible_target_each_event | | | |
| black_moves_to_each_target | | | |
| contact_and_red_disappearance | | | |
| black_growth_factor_each_event | | | |
| all_red_balls_consumed | | | |
| object_identity_and_visibility | | | |
| temporal_event_order | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:

## 50. O-15/00000 — photoreal

Record: `photoreal/prompts-r15/In-Domain_50/O-15_ball_bounces_given_time_data-generator/00000`

**Current released prompt**

Animate a moderate bounce sequence. The billiard ball should start from its initial position, demonstrate 4-5 bounces following elastic collision physics, creating an interesting path across the cushioned table. Stop after the 5th bounce.

[Natural initial image](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/first_frame.png) · [Natural reference video](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/video.mp4) · [Prompt file](../../../../../outputs/vbvr-domain-transfer/photoreal/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/prompt.txt)

Prompt SHA-256: `8c5ab620a8f0ee81dc69aa0113acac2ef211c09b0dcccce079aacc1a14f8396e`\
Video SHA-256: `06bf361deb8d39c8badb72d920f4e454c8965568fb183f7c54fb3075d5d31ee7`\
Native video: 144 frames at 24.0 fps.

**Abstract comparator — inspect after your local assessment**

Animate a moderate bounce sequence. The ball should start from the initial position following the velocity arrow direction, demonstrate 4-5 bounces following elastic collision physics, creating an interesting path across the bounded area. Stop after the 5th bounce.

[Abstract initial image](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/first_frame.png) · [Abstract reference video](../../../../../outputs/vbvr-domain-transfer/abstract/Pure_Reasoning/O-15_ball_bounces_given_time_data-generator/00000/ground_truth.mp4)

| Judgment | Label | Evidence / reason |
|---|---|---|
| Problem validity | | |
| Reference correctness | | |
| Pair equivalence | | |

| Criterion | Applicable? | Judgment | Frame/time and reason |
|---|---|---|---|
| initial_position | | | |
| initial_velocity_arrow_if_required | | | |
| continuous_ball_identity | | | |
| cushion_contact_count | | | |
| elastic_collision_behavior | | | |
| exact_stop_after_required_contact | | | |
| observable_terminal_hold | | | |

Initial cues / goal / required process / allowed alternatives:

Native geometry or event observations:

Uncertainties or requested owner decision:
