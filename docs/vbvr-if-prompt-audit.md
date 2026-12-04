# VBVR Instruction-Following prompt audit

**Date:** 2026-08-11  
**Scope:** all 530,000 rows in `csvs/new_prompts_IF.csv`, 53 training families  
**Source SHA-256:** `de08741b16444c9657a49d522796249d73b148b67309b593a5e174f5f2547680`  
**Reproduce:**

```bash
python scripts/data/audit_vbvr_if_prompts.py \
  --prompts-csv /path/to/new_prompts_IF.csv \
  --out /tmp/vbvr-if-audit.json
```

## Executive result

The audit does **not** support rewriting all Instruction-Following prompts.
The operation, predicate, query, and output contract are legitimate inputs in an
IF task. A prompt such as “circle every horizontal line” is therefore not an
answer leak.

The full-corpus scan and family-template review found:

| Finding | Families | Rows | Interpretation |
|---|---:|---:|---|
| Confirmed sample-specific answer/instance disclosure (L5) | **0** | **0** | No prompt names the resolved objects, numeric answer, or completed ordering. |
| P0 grounding-shortcut candidates | **3** | **30,000** | G-22, G-26, and G-39 unnecessarily verbalize source/identity state that can be read from the frame. |
| P1 visible-state/redundancy candidates | **3** | **30,000** | O-36, O-37, and O-55 repeat visible or derived state beyond what is needed to state the instruction. |
| Explicit procedural sequencing | **19** | **190,000** | “First…then,” “one by one,” or “step by step.” Legitimate IF wording, but worth a separate style/scaffolding ablation. |
| Literal “step by step” | **12** | **120,000** | A strict subset of the procedural group. |
| Exact numeric answer literals | **0** | **0** | `Count: N` is a placeholder, not a leaked value. |
| Literal completed final-order lists | **0** | **0** | Ordering rules are stated, but no resolved sample-specific ordering is printed. |

Thus the strict answer-leak conclusion remains **0/53 IF families confirmed**,
but the stronger “the prompt must require the actual first frame” criterion
does identify a small intervention set.

## Rubric used

### 1. Legitimate IF information — keep

- The requested operation: move, sort, circle, replace, resize, or transform.
- The selection predicate: horizontal lines, trapezoids in a region, the maximum
  value, or the majority color.
- Nonvisual parameters: move upward two cells, replace with a blue circle, sort
  largest-to-smallest.
- The output contract: preserve other objects, draw a red outline, use a fixed
  camera, or show the requested transition.

### 2. Strict answer leakage (L5) — remove

- The particular objects or locations that satisfy the predicate.
- A resolved numeric answer, final ordering, destination, or completed state that
  should be derived from the image.
- A stable identifying attribute that directly reveals which instance must be
  tracked or selected.

### 3. Grounding redundancy — revise or ablate

- Sample-specific initial state already visible in the first frame.
- Both a source/target description and a visual marker that already identifies
  them.
- Multiple equivalent motion specifications, such as start angle, end angle, and
  their derived rotation amount.

This third class is not automatically an IF answer leak. It is still undesirable
when the training objective is to force visual grounding rather than let the
model reconstruct the task state from text.

## P0: grounding-shortcut candidates

### G-22 — attention shift, identical objects

Current prompts state the object shape, which side currently carries the green
attention box, and the destination side:

> The scene shows two identical square objects, one on the left and one on the
> right, with a green attention box around the right object. ... Move the green
> attention box from the right object to the left object.

This is a valid instruction, but it needlessly makes the initial attention state
and destination text-recoverable.

**Proposed v2:** “Move the green attention box shown in the first frame to the
other object. Keep both objects fixed and unchanged.”

### G-39 — attention shift, different objects

All 10,000 prompts likewise state the source and target side even though the
green box visually identifies the source.

**Proposed v2:** “Move the green attention box shown in the first frame to the
other object. Keep both objects fixed and unchanged.”

### G-26 — maintain identity through a swap

All 10,000 prompts begin by spelling out both objects' colors and sides. In
**8,830** rows the colors differ, giving a stable textual identity cue before the
objects swap:

> The left object is dark blue and the right object is yellow. ... Swap the
> positions ... draw an arrow below the object that was originally on the left.

The swap and which original side to mark are legitimate instructions. The color
sentence is unnecessary visible-state duplication and weakens the identity-
tracking signal.

**Proposed v2:** remove the first color sentence. Keep the swap, the original-side
query, and the arrow output contract.

These three families affect **30,000/530,000 IF prompts (5.7%)**.

## P1: visible-state and derived-state redundancy

| Family | Redundancy | Proposed treatment |
|---|---|---|
| **O-36** grid shift | Repeats grid size, block count, and block color before giving direction and step count. | Refer to “the blocks shown in the first frame”; keep direction, steps, simultaneous motion, and boundary constraint. |
| **O-37** light sequence | Repeats light count and on/off appearance while fully specifying the requested target-state rule. | Refer to the visible light row; keep the target rule and state-change convention. |
| **O-55** camera rotation | Gives start azimuth/elevation, final azimuth, and the derived rotation amount. | Choose one unambiguous representation—prefer delta plus fixed elevation, or final azimuth—not all three. |

These are not confirmed answer leaks. They are clean candidates for testing
whether removing redundant state increases visual dependence without lowering
instruction fidelity.

## Procedure scaffolding is a separate variable

Nineteen families, 190,000 prompts, explicitly sequence the execution with
“first…then,” “one by one,” or “step by step”:

`G-137, G-138, G-143, G-146, G-158, G-162, G-165, G-195, G-198, G-25,
G-3, G-33, G-34, G-40, G-49, G-50, O-3, O-30, O-4`.

Twelve of those families use the literal phrase “step by step” in all 10,000
prompts:

`G-137, G-138, G-143, G-146, G-158, G-162, G-165, G-195, G-198, G-49,
G-50, O-30`.

For IF tasks this is normally legal: the sequence is part of the requested
behavior. It should not be mixed into the answer-leak treatment. Instead compare
two surface forms with the same information:

- **Choreographed:** explicit ordered micro-steps.
- **Compact:** operation + predicate + constraints + output contract.

If compact wording improves transfer without reducing task completion, adopt it
as a style change rather than claiming it removed answer leakage.

## Remaining 47 families

No sample-specific answer disclosure was found in the remaining families:

`G-1, G-11, G-137, G-138, G-141, G-143, G-146, G-158, G-162, G-163,
G-165, G-166, G-19, G-194, G-195, G-198, G-199, G-2, G-200, G-25,
G-27, G-29, G-3, G-30, G-33, G-34, G-37, G-38, G-4, G-40, G-49, G-5,
G-50, G-6, G-7, G-8, G-9, O-25, O-3, O-30, O-32, O-33, O-34, O-38,
O-4, O-66, O-83`.

Several contain visible-scene narration or procedural language, but their target
instances still have to be located in the frame. Examples include finding the
maximum chart cell, majority color, right-angled triangles, line intersections,
or the correct bookshelf gap.

## Recommended experiment

Do not revise all IF prompts. Build two small, controlled cohorts:

1. **IF-G1:** rewrite G-22, G-26, and G-39 only.
2. **IF-G2:** add O-36, O-37, and O-55 redundancy removal.
3. Keep the 19-family choreography experiment separate.

Evaluate each with:

- **Blind:** prompt without the first frame. Task-specific accuracy should fall.
- **Sighted:** prompt plus the correct first frame. Accuracy should remain stable.
- **Shuffled-frame:** prompt plus a wrong frame from the same family. Accuracy
  should fall relative to Sighted.
- **Answer invariance:** change the sample while holding the instruction constant;
  no sample-derived text field should change.

Adopt a rewrite only if it lowers Blind/Shuffled performance, preserves Sighted
solvability, and does not reduce instruction fidelity.
