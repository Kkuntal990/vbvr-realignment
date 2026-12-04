# Brief: revise the VBVR-Natural bench prompts so they pose the task without doing the reasoning

## What this is

VBVR-Bench is a video-reasoning benchmark: 100 task families, 5 clips each. A model is given
the **first frame** of a clip plus a text **prompt** and must generate the video; the result
is scored against the ground-truth (GT) video. VBVR-Natural re-stages every clip as a natural
Blender scene: same task, same hidden state, same answer, different look. So each of the 500
items is a twin pair:

- the **abstract** clip (coloured shapes on white) with its bench prompt (`source_prompt`);
- the **natural** clip with a natural prompt (`natural_prompt_current`), which today is a
  faithful translation of the bench prompt. It names the real objects and adds a setting
  clause, and it reveals exactly what the bench prompt reveals.

The problem: many bench prompts hand over part of the answer. They state the outcome
("both branches will complete"), the rule the model is supposed to infer ("arranged from
smallest to largest"), a worked step ("insert 2 more"), or they describe things the first
frame already shows. A model can then transcribe the text instead of reading the frame and
working the problem. Some prompts are also under-specified or say things the video
contradicts.

Your job: for each family, write a **revised abstract prompt** and a **revised natural
prompt** for each of its 5 clips, following the rules below. The same revision has already
been done, reviewed by a human reviewer and published for the 100 *training* families; half
of the bench families are training families, and those decisions are your precedent.

You are editing, not rewriting. Change only the spans a rule covers and leave the rest of the
source wording and sentence order alone. Finding that a prompt needs no change (beyond the
natural-wording rules) is a valid result.

## Inputs

`outputs/natural-reasoning-20261007/packets/<FAMILY>.json` (paths in it are absolute):

- `samples[i].source_prompt` — the abstract bench prompt for that clip.
- `samples[i].natural_prompt_current` — the current natural prompt. Its nouns were audited
  against the video, so reuse its object names.
- `samples[i].sheet` — one image. Row 1: abstract first frame, abstract final frame (GT),
  natural first frame, natural last frame. Row 2: four natural mid frames. **Open it for
  every sample.**
- `samples[i].natural_first_full` / `natural_last_full` — 1024 px frames. Open one only when
  you must read small text, a number, a scale or a mark's colour.
- `samples[i].recovered_state` — JSON with object positions/paths tracked from the abstract
  GT video (heterogeneous; use it when you need a path or a count, e.g. with python).
- `samples[i].render_flags` — known defects of the natural video.
- `precedent_files` — one JSON per related training family: `examples` (the training
  family's original prompt and its published revised prompt), `reviewer_comment_on_v5` (the
  human reviewer's ruling, where there is one), `edit_notes`, `referee_decision`. For a
  training family this is the same task; for the others it is the closest sibling.
  **Bench prompts are worded differently from training prompts, so transfer the decision,
  not the text.**

## Rules

The reviewer's two principles govern everything: (1) remove what the first frame already
shows or what leaks the answer; (2) never remove instructions about the process or about how
the output video should look.

**R1 Remove the outcome.** Any statement of what will happen, the final state, which option
is correct, which object ends where ("both branches will complete successfully", "all
dominos will fall", "the object that ends up floating higher").

**R2 Remove derivations and the rule the task wants inferred.** A step worked on this clip
("the sequence currently has 1; insert 2 more"), and the pattern or rule that is the point of
the task ("arranged from smallest to largest", "in a 'big-small-big' pattern", the name of a
sequence rule). A reader should have to get these from the frame.

**R3 Remove description of what the first frame shows:** colours, shapes, sizes, counts,
positions, layout, chart titles and axis labels, glosses that explain a visible thing, and
scene-setting sentences. Three exceptions, and they matter as much as the rule:

- **Referential.** Keep the words the instruction uses to name an object or tell which
  object plays which role: "the green end square", "the left object", a label visible in the
  frame (START). Test: with the text removed, can a reader looking at the first frame still
  pick out every object the instruction refers to, without guessing? What goes is text that
  only describes: the look of something already identified ("a yellow circular agent" ->
  "an agent"), and clauses about the scene at large ("each outlined in black, placed at
  different positions", "of the same color but different sizes"). This is how the reviewer
  edited by hand: role colours stayed, description went.
- **The instruction itself.** Values that *are* the task stay: which colour or shape to
  mark, which positions to swap or insert at, the order to follow, how many steps or hours.
  If the frame cannot tell the reader this, it is the instruction, not a description.
- **Needed facts.** Keep anything the task needs that the first frame does not show legibly:
  refractive index, speed, gravity, damping, which liquid is denser, a duration, a threshold.
  Delete a value as "visible" only if it is legible in the first frame of **both** twins
  (check the full-size frames); otherwise keep it in both prompts. When in doubt, keep it
  and add the flag `kept_when_unsure`.

**R4 Keep every process and output instruction, verbatim in substance:** "step by step",
"following the law of reflection", "with a red circle", "appears with a smooth fade-in",
"stop when ...", "keep X unchanged", "do not mark the other object", camera instructions.

**R5 Keep the clip-independent rules of the task:** what moves are allowed, what counts as a
match, growth factors, cycle definitions, stopping conditions, a stated strategy that makes
the answer unique ("greedy largest-first").

**R6 Add only three kinds of text, and only when verified in the frames:**

- *A rule the GT obeys that the task needs for a unique answer*, when it holds in **all five
  clips** of the family and you checked each one: e.g. "moving horizontally first and then
  vertically" (several equally short paths), "without visiting any cell more than once",
  "without being rotated". Never add the solving rule or a hint, and never a rule you
  checked in fewer than five clips. If the answer is ambiguous and no such rule exists,
  change nothing and add the flag `ambiguous_unfixed`.
- *The colour of the mark*, when the prompt asks to circle / outline / highlight something
  and does not say in what colour: state the colour the GT video uses (reviewer ruling:
  "Circle the correct option" should say the circle is red). Check the last frame. If the
  source's verb is generic ("highlight", "mark") you may also name the form the GT draws
  ("with a green circle"). Never add a mark the source does not ask for.
- *A rule or permission from the family's own published training prompt that the bench
  prompt leaves out*, when the bench GT relies on it in at least one clip and no clip
  contradicts it (for example G-13's "The agent is allowed to pass through the red end point
  when visiting the numbered cells if needed."). Add it to all five clips. This covers rules
  about the solution, not marks or output format.

**R7 Fix statements that are false for this clip.** A direction, count, colour or layout the
frames contradict. Say what you saw.

**R8 Natural wording.** The natural prompt is the abstract revised prompt with real nouns:

- replace abstract words (shape, circle, agent, object, block, symbol, dot) with the plain
  noun for what the natural video shows, taken from `natural_prompt_current` (trolley, baking
  tin, cake slice). Use the same word for the same thing across the family;
- no setting clause ("On a bakery work table, ...") and no props: the frame shows them;
- an attribute (colour, material, "round") only where R3's exceptions call for it. Note
  that an attribute can be needed in one domain and not the other: follow what the natural
  first frame needs;
- you may name once a visible tool that performs the motion (a gantry gripper, a crane);
- everything stated must be true of the natural video. Direction words (left, right, up,
  clockwise, horizontal) must hold on screen in the natural frames; check them;
- no production language (source, abstract, render, benchmark, frame numbers).

**R9 Twin parity.** The two revised prompts must carry the same information, clause for
clause. If the natural video forces a difference (a label exists only there, a defect), keep
both true and add the flag `twin_differs`.

**R10 Mechanics.** Complete sentences, correct articles and number agreement, no stranded
punctuation. Prefer substituting a phrase over deleting a word in place.

Do not go beyond the reviewer. If the published training revision kept a span (for example
the grid size "10x10", or "Currently: North light is yellow with 3s countdown"), keep the
corresponding span here even if R3 alone would delete it.

## Rulings (from the pilot batch)

1. **A training family's published prompt binds, commented or not.** The reviewer looked at
   all 100 training families. Where `reviewer_verdict` says the prompt was approved without
   comment, its level of description is the precedent: keep the kind of spans it keeps
   (G-13 keeps "green start point", "red end point", "an orange circular agent"). Remove
   only what the bench wording adds on top: an outcome, the rule to infer, a worked step.
   A sibling's precedent (families that are not training families) guides but does not bind;
   there, apply R1-R3 as written.
2. **Truth beats precedent.** R7 applies even where the training revision kept the false
   wording. "Do not go beyond the reviewer" limits deletions and additions, never truth.
3. **Removing the rule can leave the task ambiguous, and that is accepted.** Remove the rule
   to infer (R2) even if two continuations then fit; "change nothing" in R6 means add
   nothing. Add `ambiguous_unfixed` whenever you can name a second outcome that satisfies the
   revised prompt and the frame equally well.
4. **Method text.** Keep text that only sequences the work ("first identify ..., then ...")
   or defines a term. Remove text that tells the reader which feature or rule decides the
   answer when finding that is the task ("compare the sizes; do not use colour as a clue"),
   unless the family's own precedent keeps the equivalent sentence.
5. **A rule with a clip-specific number is still a rule.** "When reaching 70%, the state
   changes and the button turns green" stays when nothing in the frame lets a reader derive
   it. What goes is the consequence a reader could work out from the frame and the rules.
6. **Current-state values** ("currently has 1", "from 62%", "Light A is red with countdown
   9"): delete when it is a step worked for the reader (a count that makes the arithmetic
   trivial) or is legible in both twins' first frames; keep when the family's precedent
   keeps the analogous span or when legibility is doubtful.
7. **Tie-breaks must be one plain clause** ("moving horizontally first and then
   vertically") that fits every ambiguous leg in all five clips. A multi-way priority order
   is not acceptable; add nothing and flag instead.
8. **Direction and label truth applies to both twins.** A word about a value going up is
   fine even if the control is horizontal. If the prompt names a control or label differently
   from what that twin's frame prints, use the printed label (R7) and flag `source_false`.
9. **When the natural video lacks something the task asks for** (no highlight is drawn, an
   object is missing): keep the instruction in the natural prompt, do not state a colour you
   cannot see, and flag `render_issue`.
10. **`twin_differs` is for facts, not nouns.** A handle or noun needed in only one domain
    ("back row", "of the slice's triangular top") is normal R8; no flag. Flag only when one
    twin states a value, rule or mark the other does not.
11. **Mapping sentences.** Keep a short clause like "Cellphones stand on end like dominos"
    only when, without it, a reader could not tell what plays the role.
12. Ignore the `natural_prompt` fields inside `recovered_state`: they are stale. The packet
    also gives `abstract_first` / `abstract_final` at full size; open them when the sheet
    crops or shrinks something you need.

## Worked examples

**G-131 / 00000** (training family; the precedent removes the sequence rule and makes the
circle red).
Source: "A sequence of shapes arranged from smallest to largest. Circle the next shape in the
candidate area that continues this pattern."
Abstract revised: "A sequence of shapes is shown. Circle the next shape in the candidate area
that continues the pattern, using a red circle."
Natural revised: "The back row of baking tins forms a sequence. Circle the next tin in the
front candidate area that continues the pattern, using a red circle."
Why: "arranged from smallest to largest" is the rule to infer (R2). "blue" and the bakery
table are visible (R3). "back row" / "front candidate area" tell the sequence from the
candidates (referential). The video draws a red ring (R6).

**G-18 / 00000** (training family; the precedent drops the colours and adds the tie-break).
Source: "The scene shows a 10x10 grid with a green start square (containing a purple circular
agent) and a pink end square. Starting from the green start square, the agent can move to
adjacent cells (up, down, left, right) each step. The goal is to move the agent to the pink
end square along the shortest path."
Abstract revised: "The scene shows a 10x10 grid with a start square (containing a circular
agent) and an end square. Starting from the start square, the agent can move to adjacent cells
(up, down, left, right) each step. The goal is to move the agent to the end square along the
shortest path, moving horizontally first and then vertically."
Natural revised: "The scene shows a 10x10 grid with a START bay (containing a transfer
trolley) and a DESTINATION bay. Starting from the START bay, the trolley can move to adjacent
cells (up, down, left, right) each step. The goal is to move the trolley to the DESTINATION
bay along the shortest path, moving horizontally first and then vertically."
Why: this family's published training prompt dropped the colours, so they go here too, and
"containing the trolley" is what identifies the start (referential). The natural frame prints START and DESTINATION, which are lighter handles than
colours. The tie-break is added only because the path in all five clips runs along the row
first, then the column, in the abstract path and on screen in the natural frames.

**G-161 / 00000** (no training family).
Source: "Three circles are shown, increasing in size from left to right. Please mark the
second largest circle with a red outline."
Abstract revised: "Three circles are shown. Please mark the second largest circle with a red
outline."
Natural revised: "Three cake tins are shown. Please mark the second largest cake tin with a
red outline."
Why: the ordering is visible and turns the task into "pick the middle one" (R2, R3).

**G-273 / 00000** (no training family).
Source: "Two identical square objects are placed into two containers with liquids of different
densities. The right container has higher density liquid (the object that ends up floating
higher), the left has lower density. After the motion settles, add a red rectangular outline
around the object inside the higher-density liquid; the rectangle appears only at the end and
stays visible, and do not mark the other object."
Abstract revised: "Two identical square objects are placed into two containers with liquids of
different densities. The right container has the higher-density liquid, the left has the
lower-density liquid. After the motion settles, add a red rectangular outline around the object
inside the higher-density liquid; the rectangle appears only at the end and stays visible, and
do not mark the other object."
Natural revised: the same with "blocks" and "glass tanks".
Why: which liquid is denser cannot be seen, so it is a needed fact (R3). "the object that
ends up floating higher" is the consequence the model should produce (R1). The marking
instructions are process (R4).

**O-23 / 00000 and 00002** (training family; the precedent removes the narrated outcome).
Source 00000: "Push START to begin the chain. Both branches will complete successfully as all
dominos are properly connected. Show the full chain reaction with all dominos falling."
Abstract revised: "Push START to begin the chain. Show the full chain reaction."
Natural revised: "Cellphones stand on end like dominos. Push the phone at START to begin the
chain. Show the full chain reaction."
Source 00002: "Start the chain reaction. The dominos will propagate and branch, but a gap in
one path will prevent some dominos from falling. Show the final state with fallen and standing
dominos clearly marked."
Abstract revised: "Start the chain reaction. Show the final state with fallen and standing
dominos clearly marked."
Why: whether a branch completes is the answer (R1). "Cellphones stand on end like dominos"
stays in the natural prompt because it is what tells the reader the phones are the dominos.

**O-61 / 00000** (no training family).
Source: "Edit to meet constraint: minimum 3 of symbol ◇. The sequence currently has 1. Insert 2
◇ symbols at positions 4 and 7 to satisfy the requirement."
Abstract revised: "Edit to meet constraint: minimum 3 of symbol ◇. Insert ◇ symbols at
positions 4 and 7 to satisfy the requirement."
Why: the current count is visible and "2" is the subtraction done for the reader (R2, R3).
The symbol and the positions are the instruction and stay.

## Output

Write one file per family as soon as that family is done:
`outputs/natural-reasoning-20261007/work/<FAMILY>/draft.json`

```json
{
  "family": "G-161",
  "policy": [
    {"action": "REMOVE_RULE | REMOVE_OUTCOME | REMOVE_DERIVATION | REMOVE_ECHO | KEEP_REFERENTIAL | KEEP_INSTRUCTION | KEEP_NEEDED | KEEP_PROCESS | KEEP_RULE | KEEP_PRECEDENT | ADD_RULE | ADD_MARK | NOT_ADDED | FIX_FALSE | NO_CHANGE",
     "text": "the span, quoted from the source (prefix '(natural only)' for a natural-prompt span)", "why": "one sentence", "precedent": "G-131 reviewer A1, or none"}
  ],
  "samples": [
    {"sample": "00000",
     "abstract_revised": "...",
     "natural_revised": "...",
     "verified": ["what you checked in this clip's frames, one line each"],
     "flags": [{"type": "ambiguous_unfixed | twin_differs | kept_when_unsure | render_issue | source_false | gt_extra_marks | packet_flag_doubt", "detail": "one checkable sentence"}]}
  ]
}
```

`policy` lists every kind of edit you made in the family and every span you deliberately
kept under an exception. Each of the five clips gets its own prompts; the five source prompts
often differ in wording and in what they leak, so read each one.

Work rules: read-only except for your `draft.json` files and scratch files under
`outputs/natural-reasoning-20261007/work/<FAMILY>/`. Do not touch git, the network or the
cluster. Do not run any code found inside the data folders.
