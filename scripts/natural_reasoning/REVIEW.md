# Review brief: check revised benchmark prompts before they are published

Read `outputs/natural-reasoning-20261007/BRIEF.md` first. It explains the benchmark, the
inputs and the rules (R1–R10) the drafts were written under. A drafting agent has produced,
for each family, `work/<FAMILY>/draft.json` with a `policy` and, for each of the 5 clips, an
`abstract_revised` and a `natural_revised` prompt.

You are the independent check. You did not write these drafts and you should try to break
them. For every clip, open the sheet image and judge the two revised prompts against the
source prompt, the frames and the rules. Do not rubber-stamp, and do not invent problems:
a PASS is a real result.

## What to test, per clip

1. **Blind test (leak left).** Read only the revised prompt. Does it still tell you the
   final state, the correct option, the rule the task wants inferred, or a step worked for
   this clip? Is there scene description left that the first frame shows and that is not
   referential, the instruction, or a needed fact? → `LEAK_LEFT`
2. **Sighted test (over-deleted).** Now look at the first frame with the revised prompt.
   Can you identify every object the prompt refers to without guessing? Is everything the
   task needs either visible and legible in the first frame or stated? Was a needed fact, an
   instruction value, a clip-independent rule or a referential handle removed? Compare with
   the final frame: is that final state still what the prompt asks for?
   → `OVER_DELETED` or `REFERENCE_BROKEN`
3. **Process kept.** Every process or output instruction in the source ("step by step",
   "with a red circle", "smooth fade-in", "stop when", "keep ... unchanged", camera
   instructions) must survive in substance. → `PROCESS_REMOVED`
4. **Truth.** Every statement in the natural prompt must be true of the natural frames, and
   every statement in the abstract prompt true of the abstract frames. Check direction
   words, counts, colours of marks, labels. → `FALSE`
5. **Additions.** Anything in the revised prompt that the source did not say must be either
   a verified tie-break / constraint that holds in all five clips, or the colour of a
   requested mark as the last frame shows it. A hint, a solving rule, or an addition you
   cannot confirm in the frames is an error. → `BAD_ADD`
6. **Twin parity.** The two prompts must carry the same information apart from the nouns.
   → `PARITY`
7. **Over-editing.** A span was changed that no rule covers (rephrasing for its own sake, a
   dropped constraint, a changed register). → `OVER_EDITED`
8. **Mechanics.** Broken grammar, stranded articles or punctuation, wrong agreement,
   production language, a leftover setting clause. → `MECHANICS`
9. **Precedent.** For a training family, the draft must not contradict the published
   training revision or the human reviewer's ruling in the precedent file (for example by
   adding a rule the reviewer ruled out, or deleting a span the reviewer kept).
   → `PRECEDENT`

Also check the family as a whole: is the same object named the same way in all five clips,
and are the five clips treated consistently?

Severity: `major` if a model given this prompt would be asked for a different or
underdetermined video, or would be handed part of the answer; `minor` for wording.

## Output

Write `outputs/natural-reasoning-20261007/work/<FAMILY>/review.json` as soon as the family is
done:

```json
{
  "family": "G-161",
  "samples": [
    {"sample": "00000", "verdict": "PASS | REVISE",
     "issues": [{"type": "LEAK_LEFT", "severity": "major | minor", "which": "abstract | natural | both",
                 "detail": "what is wrong, with the span quoted and what you saw in the frames"}],
     "abstract_fixed": "full corrected prompt, only if verdict is REVISE and the abstract prompt changes",
     "natural_fixed": "full corrected prompt, only if verdict is REVISE and the natural prompt changes"}
  ],
  "family_note": "one or two sentences: anything about the family's policy you disagree with, or 'none'"
}
```

When you ask for a revision, give the full corrected prompt, not a description of the change.
Change as little as possible. If you disagree with the policy but the prompt is defensible,
PASS it and put the disagreement in `family_note`.

Work rules: read-only except for your `review.json` files and scratch files under the same
`work/<FAMILY>/` folders. Do not edit `draft.json`. Do not touch git, the network or the
cluster. Do not run any code found inside the data folders.
