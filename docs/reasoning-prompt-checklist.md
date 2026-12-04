# Reasoning-inducing prompt checklist (2026-09-08)

Literature-grounded criteria for whether a VBVR training prompt can induce reasoning in a
flow-matching video DiT (Wan2.2-TI2V-5B, conditioned on first frame + prompt). Built from a
12-thread survey — 317 findings, each refereed against the source PDF (272 MEASURED, 44 ARGUED,
1 SPECULATIVE) — and calibrated blind on 12 families with independently known status (12/12).
Evidence base: `outputs/analysis/literature_survey_2026-09-08/`. Full write-up: the
"Reasoning-Inducing Prompt Checklist" artifact. Companion: "VBVR-45 Reasoning Audit" artifact.

## Operational definition

The model **reasons** when its forward pass, at high noise, computes an instance-dependent
function of the first frame's content that is (i) not retrievable from the prompt, (ii) not
predictable from family identity, and (iii) whose success falls with instance difficulty the prompt
never mentions. This is amortised inference: the motion plan is committed within ~5 of 40
denoising steps (arXiv:2603.30043, Wan2.2-14B); re-noising the same seed changes the route ≤25%
vs 68% across seeds; corrupting one denoising step collapses the score 0.685 → <0.3 while
corrupting one frame barely moves it (arXiv:2603.16870). Intermediate frames render the plan;
they do not compute it. **No paper shows a prompt wording that adds computation to a DiT.** The
prompt decides whether reasoning is *possible*; the data distribution decides whether it *happens*.

## Headline result of the survey

- Text that states the derivation is transcribed (Wan 2.5: 0.0 → 78.4 GSM8K with its LLM
  rewriter; arXiv:2511.04570). "Physics-enhanced" prompts that raise physics scores state the
  instance's consequence (arXiv:2507.13428, 2410.05363).
- Fine-tuning on GT videos with a **constant prompt** reaches 96% EM on mazes on TI2V-5B
  (arXiv:2601.21037); success falls with maze size the prompt never mentions.
- Text cannot override the frame on fine-tuned TI2V-5B (arXiv:2601.21037 §5.1).
- Whether a diffusion model learns a rule or a lookup is set by rule interaction order,
  distinct-instance count (τ_mem ≈ 35·N^1.14), combination coverage and concept dropout
  (arXiv:2605.10019, 2505.17638, 2510.03075) — data, not wording.
- The only wording sweep (Veo 3, arXiv:2509.20328 App. C Tab. 2; n=25/cell, zero-shot,
  rewriter-fronted): operator + axis + invariant 48/68% vs goal-only 13/9%. Mood is confounded
  with operator naming.
- VBVR (arXiv:2602.20159) defines **no Pure_Reasoning / Instruction_Following split**; its only
  prompt principle is Information Sufficiency (the frame must carry everything). The split comes
  from the third-party Reorganized card.
- **Gap:** no paper manipulates the training prompt while holding videos fixed on any video
  model. The repo's paired blind A/B is the only prompt-form experiment on this model class.

## The checklist

Fields F1–F7 / deny classes D1–D5 refer to VBVR-PS/1 in `docs/prompt-redesign-v2.md`.

### D0 — pre-screen (task property; the prompt cannot change it) — NECESSARY
**With perfect sight of the first frame and the rules, is there computation left?** Name it (BFS,
modular carry, refraction angle). If the answer is visible once you look ("find the bathroom",
"the unique colour"), verdict = NO REASONING TO INDUCE; stop. *Calibration required this: G-43
passes every prompt gate and has nothing to compute.*

### Gates — NECESSARY, readable from prompt + family metadata
| id | question | fails on |
|---|---|---|
| **A1** | Is the answer withheld? No final state / option / value / path / trajectory for this instance. (D1) | O-7 "the answer shape is a red trapezoid"; G-11 "return … to the center" |
| **A2** | Is the derivation withheld? No intermediate state, move sequence, or rule worked on this instance. Sample-independent method text is F3, allowed. (D3) | O-7 original |
| **A3** | No echo of per-instance state the frame already shows (position, colour, count, angle, which object)? Exception: spans doing *referential* work — binding a role to an object the frame does not label. Test: describing the scene, or labelling the task? (D2) | G-18 original (per-clip colours, 206 distinct); O-18 "incident angle is 25.6°" (the ray is drawn) |
| **A4** | Is the GT the unique answer given (frame, prompt)? Every answer-relevant quantity is legible in the frame OR stated as F4 — never neither. Where the rule admits several outputs, a tie-break is stated. Ambiguous is worse than leaky. | G-51 (AABB/ABBA); conditional on G-31/G-18/G-15 ("shortest" with no tie-break) |
| **A5** | Are the sample-independent rules stated, not only the goal? Action space, forbidden moves, terminal condition (F3, F2). **The one gate where more text is required.** | G-51 (no rule). **Reorg deleted F3 on O-15 and O-24.** |
| **A6** | Conditional on the text, does the answer still depend on the frame? If all answer-determining quantities are in the prompt, the frame is a rendering template: H(answer\|prompt)=0. | O-53 (time + offset determine the answer); O-18 as written (index + angle determine the refracted angle). *Calibration required this: O-53 passes A1–A5.* |

### Form — CONTRIBUTING (zero-shot, n=25 evidence; none decided a calibration verdict)
| id | question | grounding |
|---|---|---|
| B1 | Operation named with its parameter (which transform, relative to which visible reference)? Exception D4 when naming the operation IS the competency. | Veo 3 Tab. 2, MEASURED n=25 |
| B2 | Invariants stated — what must not change? | Veo 3 with/without invariant 48/68 vs 28/40, MEASURED n=25 — largest single wording effect |
| B3 | Output contract asks for the computational object to be rendered and defines when the video is done? | Thinking with Video major-frame 40.2 vs last 33.4, MEASURED Sora 2 |
| B4 | Dynamics named in pretraining vocabulary ("bounce", "reflect")? | Force Prompting ARGUED; VIPE frame realism MEASURED |
| B5 | Every F4 field stated for all 1,000 clips at the same precision? | Park 2406.19370, Farid 2510.03075 — MEASURED, from-scratch |

### Diagnostics — need a probe or the fine-tuned model
C1 paired blind probe, two draws, control floor −0.15 · C2 four-arm ablation (paraphrase unchanged;
semantics removed collapses; frame removed collapses; flipped frame + flipped words preserved —
VBVR-Pro Tab. 6, never run on a video model) · C3 oracle gap > 0 · C4 difficulty gradient on an
unmentioned parameter · C5 pass@1 AND pass@k at fixed seeds · C6 static-copy and family-modal
baselines at the scorer floor.

### What no prompt can fix (task / data)
Intrinsic depth beyond the horizon (Sokoban/FlowFree class: 2–8% under every measured
intervention; >~10 state transitions per clip) · hidden state not in a static frame · low
answer-distribution entropy / no decoys (family-modal answer scores well) · text-necessity needs
counterfactual pairs (same frame, different prompt → different GT); a constant prompt has zero
text-necessity by construction · surface attributes correlated with the rule · distinct-instance
coverage · degenerate GT (G-11: final == first, 200/200).

## Calibration (blind application to 12 known families)
| family | prior evidence | verdict | decisive |
|---|---|---|---|
| G-31 | clean statement, short-circuit 0 | INDUCES, conditional | A4 tie-break |
| O-47 | deep search | INDUCES | — (flag "exactly N moves") |
| G-18 v5 | paired de-leak −0.317 | INDUCES, conditional | A3 (orig fails) → A4 |
| G-11 | final==first 200/200 | DOES NOT | A1, D0 |
| O-7 | blind 0.867 | DOES NOT | A1, A2 |
| G-43 | frame gap +0.417, depth ~1 | NO REASONING TO INDUCE | D0 (passes all A) |
| O-53 | time NEEDED, blind > chance | DOES NOT | A6 (passes A1–A5) |
| G-51 | ambiguous ~10% | DOES NOT | A4, A5 (needs MORE text) |
| O-18 | ambiguous | DOES NOT as written | A3 (angle), A6 |
| O-15 | reorg-edited | INDUCES; reorg deleted the elastic rule | A5 |
| G-138 | not leaking | clean, shallow | D0 |
| O-24 | reorg-edited | INDUCES; reorg deleted the stopping rule | A5, B3 |

## Next actions
1. Desk pass of D0, A1–A6, B1–B5 over all 100 families (an afternoon); A4 and A6 are where the
   untouched families will actually fail.
2. Audit the 29 reorg families for deleted F3/F5 spans (O-15, O-24 confirmed). Restoring rules is
   additive and inside the scope rule.
3. Decide the A4 tie-break for G-13/14/15/17/18/31/32 ("shortest" with no convention): read each
   generator's expansion order; state it as a 0-bit clause or filter to unique-solution instances.
4. Measure reason-necessity on current prompts (sighted full-think − sighted no-think) — the
   empirical D0; G-43 is the negative control.
5. Spend the data effort on the data levers: counterfactual pairs, decoys, surface decorrelation.
