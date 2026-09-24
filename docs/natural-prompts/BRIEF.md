# VBVR-Natural prompt adaptation: brief (v1.1, 2026-09-23)

## What we are making

VBVR-Natural re-stages each abstract VBVR-Bench sample (coloured shapes on a plain
background) as a natural Blender scene: same task, same latent state, same answer,
different visual domain. There are 450 natural clips: 90 families with 5 samples each.

Each clip has a **source prompt**, the abstract bench prompt, written for the abstract
video. Write the **natural prompt**: the same prompt adapted so it describes and
instructs the **natural video**. It should sit at the same level as the original VBVR
prompt, carrying the same task, the same instance details, the same instructions and the
same amount of answer information, but naming the real objects and setting the natural
video shows.

The current `current_natural_description` field in each packet is **not** a model
to follow. It is renderer direction ("native frames", "1024-unit reference layout",
"use a fixed near-overhead view", "source silhouettes"), it often leaks or narrates the
solution, and it is one text shared by all five samples. Use it at most as a hint for
what an object is called, and check every noun against the frames.

## Inputs (one packet per clip)

`outputs/natural-prompts-20260923/packets/<FAMILY>/<SAMPLE>/`

| file | what |
|---|---|
| `packet.json` | `source_prompt`, `current_natural_description`, fps/frames, the video path |
| `sheet.jpg` | contact sheet (1280 wide). Row 1: abstract first and final frames, natural first and last frames. Row 2: natural frames at 20/40/60/80% |
| `natural_first.jpg`, `natural_last.jpg` | natural endpoints at 768 px |
| `natural_mid1..4.jpg` | natural middle frames at 640 px |
| `*_full.jpg` | full-resolution (1024) copies of the above. Open one ONLY when you must read small text, numbers or fine colour, since each image read makes every later request larger |
| `abstract_first.png`, `abstract_final.png` | the abstract bench frames |

Always look at `sheet.jpg` **and** `natural_first.jpg` for every sample. Check
`natural_last.jpg` or the mid frames whenever the prompt says anything about motion, order
or an end state. Five samples in one family often share a scene but differ in instance
details: colours, counts, numbers, positions, labels and even the task wording. Read
every sample's source prompt; never copy one sample's prompt to another without
checking.

## Rules

1. **Translate; do not rewrite the task.** Keep every instruction, constraint, rule,
   number, count, label, ordinal, direction and process clause in the source ("show the
   complete movement process step by step", "the marker appears with a smooth fade-in",
   "stop after the 5th bounce", "Complete in exactly 5 moves"). Keep the source's
   sentence order and structure where it reads naturally. Change only what must change
   for the natural domain.
2. **Name what is actually rendered.** Replace every abstract entity term (shape, circle,
   square, agent, object, dot, symbol, block, grid, arrow, marker, background) with the
   real object or surface the natural first frame shows: a *blue round enamel bowl*,
   *a purple transfer trolley*, *a heart-shaped iced biscuit*, *white lines painted on
   the concrete floor*. Take colours, counts and labels from the natural frames. Where the
   render adds legible text (START, DESTINATION, numbers on caps), you may refer to it.
3. **Add no information.** The natural prompt must not give away more of the answer than
   the source does. Do not describe the solution path, the result, which item is the
   answer, or how the video solves the task ("carries it along the original route", "the
   dish ends at…") unless the source says it. Do not add hints the source lacks. You may
   add a visible attribute (colour, material) only when it is needed to tell objects
   apart, and never one that performs a reasoning step for the reader. If the source says
   "the unique colour", do not name that colour.
4. **Setting: one short clause, no prop lists.** Open with where the task sits ("On a
   bakery work table, …", "On a concrete yard floor, …"), in 15 words or fewer. Background
   props (canisters, rolling pins, cones) are not part of the task; leave them out.
   If a visible tool or machine performs the motion and has no abstract counterpart (an
   overhead gantry gripper, a crane, a hand), you may name it once in a short clause. Do
   not describe its mechanics.
5. **Match VBVR's level.** Plain, declarative or imperative English in the source's
   register. Aim for roughly 0.8 to 1.5 times the source's word count. When the source
   is very short (under about 15 words, e.g. "Predict the next color in the sequence."),
   add one sentence that names the natural objects and setting, and stay under about 45
   words in total.
6. **No production language.** Never write: source, original, abstract, benchmark,
   render, Blender, native, reference layout, frame numbers, camera instructions (unless
   the source itself gives them, as in O-55 or "Keep the camera view fixed"),
   "recovered", "exact source", "task marks", "in the source sequence".
7. **The prompt must be true of the natural video.** If the render and the source
   disagree on a presentational attribute, such as a colour name, a marker's shape or a
   label, follow the render and flag it. If they disagree on something that changes the
   answer (a missing object, a different count, a wrong final state), keep the source's
   task, write the prompt as well as you can, and raise a flag. Never quietly paper over
   a mismatch.
8. **Same scene, same words.** Within a family, name the same natural object the same
   way in every sample whose render shows it the same way.

## Rulings on edge cases (from the pilot)

- **Real nouns stay.** When the source already uses a real-world noun (key, door, light,
  clock, ball, domino, brick, bookshelf, mirror, traffic light, maze) and the render
  shows that object, keep the noun and refine it with what is visible ("round
  footlights", "a wooden wall clock"). Only abstract words (shape, circle, agent, symbol,
  object, dot, background) must be replaced.
- **Rule 3 beats rule 2.** Never mention render-added text or marks that do a reasoning
  step for the reader: position numbers printed under lights, a label on the answer
  item, pre-drawn destination outlines. Leave them out of the prompt and flag
  `render_extra_cue`. Neutral labels that the source's own elements imply (START and
  DESTINATION on a start and end cell) are fine to use.
- **Visible counts.** When the source is vague ("multiple numbers", "several shapes") you
  may state a count visible in the first frame, but only when counting is not the task
  and the count is not the answer. Never state a count in a counting task (for example
  O-33) or where it would give away a reasoning step.
- **Every clip gets a prompt.** Even when the render does not show the task, write the
  best prompt you can from the source and what is visible, and flag `render_unusable`.
  The owner decides what to do with such clips.
- **The source contradicts itself.** If the source prompt disagrees with its own abstract
  frames (for example it names Red but the abstract final frame ends at the yellow door),
  keep the source's wording and flag `source_inconsistent`.

## Flags

Flags are for the human reviewer. They record facts about the video, not about the
prompt. Use these types:

- `render_cropped`: a task element, or part of the grid, lies partly outside the frame.
- `render_occluded`: a task-relevant detail (number, label, mark, cell) is hidden by
  an object or by perspective.
- `render_extra_cue`: the natural first frame shows a cue the abstract first frame
  lacks that reveals part of the answer, such as destination outlines, labelled slots or
  pre-drawn paths.
- `render_missing_element`: something the source refers to is not visible in the
  natural video.
- `render_attribute_mismatch`: a colour, count, shape or label differs from the
  source's description.
- `render_wrong_outcome`: the natural video's end state or motion contradicts the
  abstract final frame.
- `render_unusable`: the natural video does not show the task at all (its elements are
  out of view or absent), so the prompt cannot be checked against it.
- `source_inconsistent`: the source prompt contradicts its own abstract first or final
  frame. This is a bench defect, not a render defect.
- `prompt_uncertain`: you are not sure what an object is, or which object is which.

Each flag has a one-sentence `detail` a reviewer can check in the frames.

## Worked examples

**G-3 / 00000.** Source (64 words): "The scene contains two types of shapes, each type has
three shapes of different sizes arranged randomly. Keep all shapes unchanged in appearance
(type, size, and color). Only rearrange their positions: first group the shapes by type,
then within each group, sort the shapes from smallest to largest (left to right), and
arrange all shapes in a single horizontal line from left to right."

Natural (84 words): "On a bakery work table, there are two types of baking dishes: three
blue round enamel bowls and three orange square baking tins, each of a different size,
scattered at random. Keep all dishes unchanged in appearance (type, size, and color). Only
rearrange their positions using the overhead gantry gripper: first group the dishes by
type, then within each group, sort the dishes from smallest to largest (left to right),
and arrange all six dishes in a single horizontal row from left to right."

Flag: `render_extra_cue`: "Faint white circle and square outlines drawn on the table
already mark the final row positions in the first frame; the abstract first frame has
none."

**G-18 / 00000.** Source (56 words): "The scene shows a 10x10 grid with a green start
square (containing a purple circular agent) and a pink end square. Starting from the green
start square, the agent can move to adjacent cells (up, down, left, right) each step. The
goal is to move the agent to the pink end square along the shortest path."

Natural (69 words): "The scene shows a 10x10 grid of white lines painted on a concrete yard
floor, with a green-outlined start bay labelled START (containing a purple transfer
trolley) and a pink-outlined end bay labelled DESTINATION. Starting from the green start
bay, the trolley can move to adjacent cells (up, down, left, right) each step. The goal is
to move the trolley to the pink DESTINATION bay along the shortest path."

Flag: `render_cropped`: "The bottom row and right-hand column of the grid run off the
frame edge, so fewer than 10 full rows are visible."

**O-58 / 00000.** Source (54 words): "Delete the symbol ♥ at position 4 from the
sequence. First, fade out the symbol at position 4 and all symbols to its right. Then,
remove the symbol at position 4. Finally, make all the symbols that were originally to the
right of position 4 reappear and smoothly shift left to close the gap."

Natural (69 words): "On a bakery counter, a row of iced biscuits lies on a parchment strip.
Delete the heart-shaped biscuit at position 4 from the sequence. First, fade out the
biscuit at position 4 and all biscuits to its right. Then, remove the heart-shaped biscuit
at position 4. Finally, make all the biscuits that were originally to the right of
position 4 reappear and smoothly shift left to close the gap."

Note what the examples keep: every clause, number and process step. What they change:
entity nouns, bound to what is visible, plus one setting clause. What they leave out:
props, camera and any narration of the answer.

## Output files

All work for a family goes in `outputs/natural-prompts-20260923/work/<FAMILY>/`.

`draft1.json` (designer, round 1), and `draft2.json` (after revision, with the same schema
plus a `changes` list per sample):

```json
{
  "family": "G-18",
  "round": 1,
  "vocabulary": [{"abstract": "purple circular agent", "natural": "purple transfer trolley"}],
  "samples": [
    {
      "sample": "00000",
      "prompt": "The scene shows a 10x10 grid ...",
      "source_words": 56,
      "prompt_words": 70,
      "flags": [{"type": "render_cropped", "detail": "..."}],
      "notes": "one or two sentences on any judgement call"
    }
  ]
}
```

`review1.json` (reviewer), and `review2.json` (re-check of revised samples only):

```json
{
  "family": "G-18",
  "round": 1,
  "samples": [
    {
      "sample": "00000",
      "verdict": "PASS",
      "issues": [{"kind": "fidelity", "detail": "...", "fix": "..."}],
      "extra_flags": [{"type": "render_occluded", "detail": "..."}]
    }
  ]
}
```

`verdict` is `PASS` or `REVISE`. Issue `kind` is one of `fidelity` (a source
instruction, number or constraint was dropped or changed), `grounding` (a named object,
colour or count does not match the natural frames), `leak` (the prompt gives away more
than the source), `level` (length, register, prop list or production language), `language`
(grammar or awkwardness), and `consistency` (the same object is named differently across
the family). Mark a sample `REVISE` only for a concrete, checkable defect. Style
preferences alone pass.
