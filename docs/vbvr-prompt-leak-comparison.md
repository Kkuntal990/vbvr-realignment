# VBVR vs VBVR-Reorganized: prompt-leakage head-to-head

**Purpose.** Original VBVR prompts often *describe the solution* — the reasoning
steps, the outcome, sometimes the literal answer values — so a model can satisfy
the prompt by transcription rather than reasoning.
[`May-apple/VBVR-Reorganized`](https://huggingface.co/datasets/May-apple/VBVR-Reorganized)
rewrites exactly those phrases out while keeping the media byte-identical
(hardlinks into `Video-Reason/VBVR-Dataset`). This doc pins the difference with
matched samples for reference.

**Method.** Sampled from the two *matched* training sets on the PVC
(`/outputs/vbvr/Wan2.2-TI2V-5B/metadata.csv` vs
`/outputs/vbvr-reorg/Wan2.2-TI2V-5B/metadata.csv` — same 99,958 clips, built by
`scripts/data/prepare_vbvr_reorg.py`, whose prompts come verbatim from the two HF
repos). `random.Random(20260810)`: 10 uniform samples (§2) + 5 extra from the
changed subset (§3), since a uniform draw is dominated by unchanged
Instruction_Following rows.

## 1. How much actually changes

| | rows | rewritten | share |
|---|---|---|---|
| Pure_Reasoning (PR) | 46,958 | 27,719 | **59.0%** |
| Instruction_Following (IF) | 53,000 | 0 | 0% (by design) |
| **Total (balanced 100k)** | **99,958** | **27,719** | **27.7%** |

29 of 100 generators have any rewrite. IF prompts are *supposed* to spell out the
procedure (the instruction **is** the task), so leakage is only meaningful — and
only fixed — on the PR half.

**Leakage taxonomy** (from the samples below):

1. **Procedure choreography** — the prompt scripts the reasoning steps
   ("First identify the constant size step, then select…"). → G-131
2. **Outcome disclosure** — the prompt states how the episode ends
   ("The chain will stop when it reaches a gap that is too wide… marked
   'TOO FAR!'"). → O-24
3. **Literal answer values** — the prompt contains the answer itself
   ("first change color to color_012, then change size to large"). → O-12
4. **Dynamics narration** — the full motion/physics to be "predicted" is
   described in prose (ink tendrils → swirling → uniform distribution). → O-87, G-36
5. The rewrites also *add* an explicit question ("Determine the resulting
   scene…", "Simulate the ink's motion and final state.") — turning a caption
   into a task.

⚠ The rewrite is **partial, not total**: e.g. O-24 still narrates "each domino
falls and turns red" and the green-circle annotation; it removes the stopping
condition (the answer) but keeps the rendering conventions. Reorg ≈
"answer-free", not "information-free".

## 2. Random 10 (uniform over the matched 100k, seed 20260810)

3/10 rewritten — consistent with the 27.7% base rate.

### 2.1 G-36 multiple_occlusions_horizontal · `multiple_occlusions_00003776` — PR, **rewritten**

> **Original:** The scene shows 4 objects arranged horizontally on the right side of the frame, with a dark rectangular mask initially positioned on the left side. Move the mask horizontally to the right in a continuous motion until it leaves the frame. As it moves, the mask passes in front of the objects, temporarily blocking them from view.

> **Reorganized:** The scene shows 4 **stationary** objects arranged horizontally on the right side of the frame, with a dark rectangular mask initially positioned on the left side. The mask is released and slides horizontally to the right until it leaves the frame, passing in front of the objects. **Determine the resulting scene throughout this motion.**

*Leak removed:* "temporarily blocking them from view" gave away that objects
persist unchanged behind the mask (the object-permanence answer). Reorg states
the setup and asks the question.

### 2.2 G-137 identify_figure_in_overlapping_area · `…_00004172` — IF, unchanged

> Both: The scene shows two translucent shapes that partially overlap: a polygon and a circle. First locate the region covered by both shapes (their intersection), then outline the exact boundary of that overlapping region with a red line. Show the complete outlining process step by step.

### 2.3 G-3 stable_sort · `stable_sort_00005630` — IF, unchanged

> Both: The scene contains two types of shapes, each type has three shapes of different sizes arranged randomly. Keep all shapes unchanged in appearance (type, size, and color). Only rearrange their positions: first group the shapes by type, then within each group, sort the shapes from smallest to largest (left to right), and arrange all shapes in a single horizontal line from left to right.

### 2.4 G-11 handle_object_reappearance · `…_00000594` — IF, unchanged

> Both: There is an object in the center. Move the object up off-screen, then return along the same path to the center.

### 2.5 G-9 identify_objects_in_region · `…_00003453` — IF, unchanged

> Both: Outline all trapezoids in the circular region with a green border. Only outline objects within that region.

### 2.6 G-138 spot_unique_non_repeated_color · `…_00001268` — IF, unchanged

> Both: The scene shows 4 geometric shapes with different colors. Exactly one color appears only once, while every other color appears at least twice. First find the shape whose color is unique, then outline that entire shape with a black contour. Do not add any extra marks. Show the complete marking process step by step.

### 2.7 O-24 domino_chain_gap_analysis · `…_00004108` — PR, **rewritten**

> **Original:** Analyze the domino chain to find which domino is the last to fall. Push the first domino and watch as each domino falls and turns red. **The chain will stop when it reaches a gap that is too wide. This gap will be marked "TOO FAR!" in red.** The last fallen domino will be circled in green as the answer.

> **Reorganized:** Analyze the domino chain to find which domino is the last to fall. Push the first domino and watch as each domino falls and turns red. The last fallen domino will be circled in green as the answer.

*Leak removed:* the stopping condition — that a too-wide gap halts the chain —
**is** the physical inference being tested. (Residual: fall/turn-red/green-circle
rendering conventions remain.)

### 2.8 O-29 ballcolor · `ballcolor_00009735` — PR, **rewritten** (lightly)

> **Original:** … Find the correct sequence to absorb all clusters **step by step** until all balls become red.

> **Reorganized:** … Find the correct sequence to absorb all clusters until all balls become red.

*Only the "step by step" pacing cue is dropped; setup (7 balls, TOTAL 15) stays.*

### 2.9 G-4 identify_objects · `identify_objects_00002500` — IF, unchanged

> Both: The scene contains multiple objects of different shapes and colors arranged randomly. Keep all objects unchanged in their shape, color, size, and position. Identify all rectangles and mark them by adding a thick green outline around each one.

### 2.10 G-14 grid_color_sequence · `…_00005595` — PR, unchanged

> Both: The scene shows a 10x10 grid with a green start point, a red end point, and colored cells (yellow, blue, and orange). A purple circular agent is positioned at the green start point. The agent can move to adjacent cells (up, down, left, right). Starting from the green start point, the agent must visit the colored cells in order (yellow, then blue, then orange), taking the shortest path between each consecutive pair of colored cells. […]

*A PR generator the reorg authors left alone — the prompt specifies rules, not
the path itself (the shortest path must still be computed from the frame).*

## 3. Five more from the rewritten subset (same seed)

### 3.1 G-131 select_next_figure_increasing_size_sequence · `…_00000023`

> **Original:** … In the SEQUENCE area, **the shapes are the same shape and the same color, and their sizes strictly increase from left to right. First identify the constant size step between consecutive sequence shapes, then** select the one correct option (out of 4) in the CHOICES area that continues **the same shape, color, and size-increase pattern**. Circle the correct option **and show the full process step by step**.

> **Reorganized:** … In the SEQUENCE area, the shapes form a sequence. Select the one correct option (out of 4) in the CHOICES area that continues the same pattern. Circle the correct option.

*The original names the pattern (size-increase, constant step, same shape/color)
— i.e., the abstraction the model was supposed to discover.*

### 3.2 O-13 shape_outline_then_move · `…_00007489`

> **Original:** The scene shows an analogy A→B→C :: D→?→? … On the top row, **a filled arrow first becomes an outline-only arrow (step 1), then moves up (step 2)**. On the bottom row, the rhombus starts filled. **Apply the same two-step transformation: first convert it to outline-only style, then move it up, keeping its shape and size the same** …

> **Reorganized:** The scene shows an analogy A→B→C :: D→?→? … On the top row, a filled arrow undergoes a two-step transformation. On the bottom row, the rhombus starts filled. Apply the same two-step transformation to the bottom row.

*Original spells out both transformation rules AND their application — the
complete answer. Reorg requires inducing the rules from the top row's pixels.*

### 3.3 G-21 multiple_occlusions_vertical · `…_00006167`

Same fix as G-36 (§2.1), vertical variant: "temporarily blocking them from view"
→ "Determine the resulting scene throughout this motion."

### 3.4 O-12 shape_color_then_scale · `…_00006420`

> **Original:** … Top row: color_280 oval at extra_large becomes color_012 oval at extra_large, then color_012 oval at large. **This shows two rules: first change color from color_280 to color_012, then change size from extra_large to large.** Bottom row: square starts with color_280 and extra_large. **Apply the same transformation: first change color to color_012, then change size to large.**

> **Reorganized:** … Top row: color_280 oval at extra_large becomes color_012 oval at extra_large, then color_012 oval at large. Two transformations are shown. Bottom row: square starts with color_280 and extra_large. Apply the same two-step transformation to the bottom row.

*The starkest case: the original's last sentence **is the answer key** ("change
color to color_012, then change size to large"). Note reorg still verbalizes the
top-row premise — visible evidence, arguably fine — but no longer the bottom-row
solution.*

### 3.5 O-87 fluid_diffusion_reasoning (ink_diffusion) · `…_00004839`

> **Original:** An ink droplet falls from above the center of a glass beaker filled with water. **Upon entering the water, the ink forms irregular downward-extending tendrils due to gravity and initial impact. The ink then diffuses through the water, creating swirling patterns and eddies, until it reaches a stable state of uniform color distribution throughout the entire volume of water.**

> **Reorganized:** An ink droplet falls from above the center of a glass beaker filled with water. **Simulate the ink's motion and final state in the water.**

*Original narrates the entire dynamics including the final state — the model can
"predict" physics by illustrating the text. Reorg leaves only initial conditions
+ an explicit simulation task.*

## 4. Implications for training

- Training on original VBVR optimizes **text→video transcription**; the
  reasoning signal is only clean on prompts that withhold the solution. The
  reorg swap (job `k8s/job-wan-ti2v-5b-lora-reorg.yaml`) isolates exactly this
  variable: same clips, same balance, 27.7% of prompts de-leaked.
- Any conditioning signal we add (VLM plans, etc.) should be leak-audited the
  same way — a plan that verbalizes the outcome recreates the original-VBVR
  shortcut one level up.
- Reorg is answer-free but not narration-free (O-24 residual); if the leak
  variable matters, a stricter in-house rewrite pass over the 29 changed
  generators (or the untouched PR ones like G-14) is a follow-up option.

*Raw samples + join stats:
[`vbvr-prompt-leak-comparison.samples.json`](vbvr-prompt-leak-comparison.samples.json)
(regenerable: `random.Random(20260810)` over the sorted common `video` keys of
the two metadata.csv files).*
