# Blinded human reference review

> **Owner direction, 2026-10-26:** the
> [upstream adaptation](../../../evalkit-natural-2026-10-26/upstream-alignment.md)
> is the core task. Completing these full packets is not a prerequisite for its
> implementation or smoke tests. Retain the packets for optional validation and
> use targeted review where a concrete reference/mapping ambiguity remains.

The owner confirmed that they will arrange two human reviewers. The packets are
prepared; no completed human labels have been received.

These are blank forms for 50 references: G-131, O-39, O-15, O-58 and O-31; five samples in Blender and photoreal. They contain exact released prompts, initial images, natural reference videos and abstract comparators. They contain no AI conclusions or scorer output. Nothing here is a human annotation until completed and attributed.

Give reviewer A only [packet A](reviewer-A.md) and [form A](reviewer-A.json). Give reviewer B only [packet B](reviewer-B.md) and [form B](reviewer-B.json). Their order differs; the record IDs bind the same 50 items. Reviewers should not inspect each other's answers or the existing AI audit before submitting independent forms.

1. Each reviewer records identity, reviewer kind `human`, timestamps and independent completion. First assess the current prompt/initial scene, then the complete natural reference, then the abstract comparison. Do not assume a supplied reference is correct.
2. Record problem validity, reference correctness and pair equivalence separately. Use criterion-level evidence and leave unobservable measurements unresolved. Full native geometry/event fields are available but optional; explain missing information rather than guessing it.
3. Submit the completed JSON and any Markdown notes. Preserve the original submissions and hash them. The coordinator checks all 50 IDs and exact prompt/video/image hashes, retaining missing/uncertain cases.
4. A third person independently adjudicates disagreements using [the blank adjudication form](adjudication.json), records the evidence and both prior judgments, and retains unresolved cases. The third adjudicator must differ from both reviewers. Do not overwrite either independent submission.
5. If wording or video repairs are approved, create a separate candidate version with new hashes and review it again. Keep current-release judgments attached to current hashes.

Label choices: problem `valid / invalid / ambiguous / unobservable`; reference `correct / incorrect / unobservable / invalid_problem`; equivalence `equivalent / changed_contract / changed_instance / ambiguous / unobservable`; criteria `satisfied / violated / unobservable / not_applicable`. Use the exact prompt to decide applicability. Source geometry, object size and event timing must be measured in each natural domain rather than imported from abstract or Blender coordinates.

These forms assess references and task equivalence. They do not replace independent labels for generated/counterfactual controls, perception-trace validation, development/held-out separation, or later semantic qualification. Completing the reference forms alone does not certify G3.

## Protocol clarification — 2026-10-26

The [reviewer-bias audit](../../../evalkit-natural-2026-10-26/reviewer-bias-audit.md)
adds disagreement and score-sensitivity requirements to the plan. All current pilot
references are development-exposed. Their review can improve the task contract and
identify problems, but cannot establish held-out extractor accuracy.

The local browser's ten-item quick pass is a convenience sample for initial triage.
It is not a completed 50-item packet or a representative accuracy/agreement study.
The same person completing both packets does not supply two independent reviewers.
Preserve independent first-pass labels, prior exposure, uncertainties and evidence;
third-person adjudication need not force a binary answer. Fresh validation and a
separate probability-sampling design remain to be prepared before G3 claims.
