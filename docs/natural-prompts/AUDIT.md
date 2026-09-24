# Accuracy audit of the v1 natural prompts (2026-09-24)

The owner is keeping our v1 prompts and wants every one audited against its video, with
every inaccuracy corrected. This is a claim-by-claim audit, not a style review. The rules
for what a prompt must be are unchanged: read `BRIEF.md` (rules 1–8 and the rulings).

## Inputs per family

- `work/<F>/audit_input.json`: per sample, the `current_prompt` (the one being audited),
  the bench `source_prompt`, `flags_so_far`, and `other_author_description`. The last is a
  description written independently by another author. It is **not** a candidate
  prompt. It is often wrong, and the owner has rejected that set. Use it only as a
  prompt to look harder: where it names an object, colour or count differently from the
  current prompt, settle the question from the frames.
- `packets/<F>/<S>/`: `sheet.jpg`, `natural_first.jpg`, `natural_last.jpg`,
  `natural_mid1..4.jpg`, the `*_full.jpg` originals (1024 px) and the abstract frames.

## Procedure, one sample per turn

1. Look at `sheet.jpg` and `natural_first.jpg`. When the prompt says anything about
   motion, order or an end state, also look at `natural_last.jpg` and the mid frames. When
   a claim depends on small text, a number or a fine colour, open the matching
   `*_full.jpg`.
2. **List every factual claim in the current prompt**: each named object and what it is,
   colour, count, size relation, label or text, position (left/right/top/row/column),
   state (on/off, filled/outline, open/closed), setting, and any described motion or
   end state. Check each claim against the frames. A claim is inaccurate if the video
   shows something different, or shows nothing that supports it.
3. **Check fidelity to the source**: every instruction, number, ordinal, rule and process
   clause of the bench prompt is present with the same meaning, and nothing reveals more
   of the answer than the bench prompt does.
4. If anything is inaccurate, **correct the prompt**. Make the smallest edit that makes
   it true of the video and faithful to the source, keeping the VBVR level (BRIEF rule 5)
   and the family's vocabulary (rule 8). If an object is genuinely ambiguous, name it by
   what is unambiguous (shape, colour, material, position) rather than guessing its
   identity. Never correct the prompt toward the video on something that changes the
   task. That is a render problem: add a flag instead.
5. Write the sample into `work/<F>/audit.json` straight away (see the schema below),
   before moving to the next sample.

## `audit.json`

```json
{
  "family": "O-12",
  "samples": [
    {
      "sample": "00000",
      "verdict": "ACCURATE",
      "claims_checked": 9,
      "issues": [{"kind": "grounding", "claim": "silver kettles", "evidence": "domed steel pieces with a side crank; no spout", "fix": "..."}],
      "prompt": "the final prompt (unchanged if ACCURATE)",
      "new_flags": [{"type": "render_...", "detail": "..."}]
    }
  ]
}
```

`verdict` is `ACCURATE` (the prompt is unchanged) or `CORRECTED` (the prompt changed).
Issue `kind` is one of `grounding`, `fidelity`, `leak` or `language`. Record every issue
you fixed, with the frame evidence.

## Verification (`audit_check.json`, same schema)

A fresh verifier re-checks only the CORRECTED samples, using the same claim-by-claim
procedure on the corrected prompt. The verifier has the final say: if a correction is
still wrong or introduced a new error, it fixes the prompt and records why
(`verdict: CORRECTED`). Otherwise it copies the prompt with `verdict: ACCURATE`.
