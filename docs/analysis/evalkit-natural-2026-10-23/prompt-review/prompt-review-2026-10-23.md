# Prompt review of VBVR Domain Transfer — 2026-10-23

> Update 2026-10-26: the 36 outstanding **Blender** cases below are now closed in
> the local `blender-closure-r2` revision (33 reference repairs, 13 prompt edits).
> See the [closure report](../../blender-closure-2026-10-26.md).
> The October 23 findings below remain historical; photoreal decisions are unchanged.

**Prompt-proposal second check complete; release changes pending owner approval.** All 100 families / 500 items were first-reviewed in both natural domains. The prior run checked 50 flagged item-domains in 25 families. Codex now independently inspected all five paired sheets for each of the remaining 27 families and adjudicated all 81 remaining proposals; full-size frames were pulled where sheets were insufficient. No edit, video repair, upload or release change was applied.

| Domain | Final OK | Verified edit candidates | Staging issues | Owner calls | Unverified proposals |
|---|---:|---:|---:|---:|---:|
| blender | 464 | 1 | 11 | 24 | 0 |
| photoreal | 423 | 45 | 16 | 16 | 0 |

All skeptic decisions: `{'confirm': 99, 'refute': 18, 'amend': 14}`. New-pass outcomes: 22 EDIT, 14 STAGING_ISSUE, 35 OWNER_CALL, 10 OK. The 24 previously checked edits plus 22 new edits make 46 candidates. The final counts account for exactly 1,000 item-domains. An OK verdict means no demonstrated prompt edit was required, not semantic validation of the clip.

Read [owner-decisions.md](owner-decisions.md) for every pending decision, exact before/after text, evidence and recommendations. [edits.json](edits.json) remains `r16-candidate`; one candidate is Blender and must not be applied as photoreal r16. [review.json](review.json) retains original reviewer findings and adds the independent skeptic findings. [second-check-input.json](second-check-input.json) archives the 81 proposals; [second-check.json](second-check.json) preserves all new decisions and additional observations. [unverified_proposals.json](unverified_proposals.json) is now empty.

## Material adjudications

- G-273 picture-frame edits were refuted: full-size frames show beveled physical frames. O-32 hand-naming proposals were refuted because the prompt already permits the observed motion. O-59 entry-direction edits were refuted where physical above-and-lower placement remains a reasonable reading.
- O-25 missing destination cues, O-16 additive-light/process mismatch, O-58 missing fades, O-59 misplaced insertion, and O-54 endpoint/scale defects remain video issues; their instructions were not weakened to fit failures.
- O-29 recoloring versus mixed-color merging, O-30 insertion order, G-21 occlusion staging, G-222 multiple tangencies, O-61 index conventions and O-65 answer-revealing slots require explicit contract choices.
- New single-pass observations are recorded separately and are not promoted to verified edit candidates or automatic exclusions.

## Limits

This pass closes the unfinished prompt proposals, not a full temporal correctness audit. Sheets sample events, and exact numeric measurements from the prior reviewer were not silently re-certified. Reasons explicitly distinguish directly observed evidence from retained prior findings. Human reference/spec adjudication and held-out scorer validation remain separate work packages.
