# Native semantic pilot continuation — 2026-10-23

**The CPU implementation and smoke milestone is complete; semantic qualification
is not.** Five family-specific video extractors now run through a manifest-bound
interface with evidence traces. The final suite passed **181 tests, one skipped**;
all **150 real-video/control attempts** completed without instrument errors.
Only 62 attempts produced a candidate judgment; 88 abstained. These numbers measure
execution and observability, not accuracy. No family passes G3 and no official
semantic score is published.

The owner is arranging two independent human reviewers. Their
[blinded reference packets](human-review/README.md) are ready. Human labels have
not been received. The earlier [prompt decision sheet](../prompt-review/owner-decisions.md)
is unchanged: 46 wording candidates, 27 staging issues and 40 owner calls remain
unapplied. The additional [reference audit](reference-audit.md) records 14 pilot
decision topics; it does not silently apply or supersede those decisions.

## What changed

The evaluator fork now has domain-native perception for G-131 selection, O-39
routes, O-15 bounces, O-58 ordinal deletion and O-31 greedy consumption/growth.
Native annotations bind exact prompt, first-frame and reference identities;
Blender geometry is never transferred to photoreal. The shared runner retains all
500 rows per domain, with 25 annotated attempts and 475 unsupported rows. Every
score is null and every `semantic_validated` flag remains false.

The [runtime guide](../../../../../VBVR-EvalKit-natural/docs/semantic-pilot-runtime.md)
describes the actual prompt contracts and commands. In particular, O-39 does not
require shortest paths; the Blender prompt additionally requires visited-cell
discs. Photoreal O-15 has no initial-velocity arrow obligation. O-31 requires the
entire repeated greedy consumption sequence and per-event 1.4× growth, not one
endpoint size ratio. O-58 honors the released per-item fade clause rather than
inventing a common process across different prompts.

Counterexample review exposed and repaired false-pass paths involving a red
rectangle/open arc treated as a circle, teleporting suffix objects, a removed
target reappearing, and a last-frame wall contact treated as a stopped ball.
Evidence-write failures now leave the judgment null. Human screening rejects
numeric values masquerading as boolean labels and cannot count an explicit
instrument failure as a measured answer. Details and reproduction receipts are in
[the code review](../../../../outputs/evalkit-natural-20261023/semantic-continuation/reference-audit/code-review.md).

The existing upstream abstract implementation and vendored natural diagnostics
are unchanged. Earlier diagnostic results remain attached to their earlier source
commit; this continuation adds an explicitly experimental path.

## Final smoke results

Inputs comprise 50 released references, their 50 previously encoded frozen-frame
controls, and 50 newly encoded 35%-length prefixes. These represent **25 paired
source items**, not 150 independent samples. Prefixes use native resolution/FPS
and MJPG encoding; their receipts retain original/output hashes and frame counts.
No model was run to create them.

| Domain | Input | Attempts | Candidate satisfied | Candidate not satisfied | Abstain | Instrument errors |
|---|---|---:|---:|---:|---:|---:|
| Blender | Reference | 25 | 5 | 3 | 17 | 0 |
| Photoreal | Reference | 25 | 2 | 1 | 22 | 0 |
| Blender | Frozen | 25 | 0 | 19 | 6 | 0 |
| Photoreal | Frozen | 25 | 0 | 19 | 6 | 0 |
| Blender | 35% prefix | 25 | 1 | 8 | 16 | 0 |
| Photoreal | 35% prefix | 25 | 0 | 4 | 21 | 0 |
| **Total** | | **150** | **8** | **54** | **88** | **0** |

These are candidate outcomes under unvalidated mappings and thresholds. A
reference is not automatically a positive; a transformed clip is not automatically
a negative. Blender G-131/00003 already has a closed mark in prefix frames 16–20,
so its prefix receives the same candidate pass as the full clip. Calling that a
false pass solely because it is shortened would invent a ground-truth label.

| Family | Reference results, Blender: satisfied / not / abstain | Photoreal: satisfied / not / abstain | Main remaining limitation |
|---|---|---|---|
| G-131 | 1 / 0 / 4 | 0 / 0 / 5 | Marker shape/color and object preservation often unresolved; photo 00000 has ambiguous pattern cues. |
| O-39 | 0 / 0 / 5 | 1 / 0 / 4 | Start/goal markers occlude cells; Blender disc coverage cannot always be observed; photo 00003 start needs adjudication. |
| O-15 | 3 / 0 / 2 | 1 / 1 / 3 | Plane/contact/elasticity measurement needs native human verification. Photo 00002 contradicts the current reflection tolerance, not independently established truth. |
| O-58 | 1 / 3 / 1 | 0 / 0 / 5 | Blender 00000/00002/00003 lack the candidate-required gradual suffix fade. Occlusion and disappearance cannot establish permanent removal in the photoreal clips. |
| O-31 | 0 / 0 / 5 | 0 / 0 / 5 | Complete identity/contact/growth evidence is unsupported on every actual reference. Constant image scale and equivalent radius are assumptions, not 3D size calibration. |

O-58's no-fade variant deliberately does not infer permanent removal from a missing
template alone; this is a current measurement gap. O-31 can reject some frozen
controls through visible unmet obligations, but that does not supply positive
coverage of the full task. Dense processing reduces missed-event risk without
making camera motion, occlusion or ambiguous appearance observable.

The machine-readable [summary](smoke-results.json) and [150-case inventory](screen-cases.json)
retain source and input hashes; the [CSV](smoke-results.csv) provides family/domain/control totals.
Full traces are under
`outputs/evalkit-natural-20261023/semantic-continuation/runs-final/`.
The earlier `runs/` receipts precede the evidence-write fix and are historical only.

## Reference review and qualification

The independent AI audit was frozen before viewing scorer outputs. It contains
13 candidate-consistent references, two explicit fade-versus-lift violations,
four suffix-fade interpretation cases and 31 unresolved measurement/ambiguity
cases. Its JSON SHA-256 is
`f40ddbc2520244e87e94a011406c58ba6196d61db13fc23ebb9890dd654c9ed3`.
These remain AI candidates, not independent human labels.

Samples 00000–00002 were originally calibration and 00003–00004 were originally
held out. Counterexample repairs and subsequent inspection exposed the latter
to development. Every combined current annotation and replay is therefore marked
`development_exposed`; original partitions and earlier freezes remain in the
evidence. The [pending human screen](human-screen-pending.json) reports 150
non-held-out cases, zero usable human-labeled held-out cases and a failed screen.
Human review of these references cannot retroactively restore held-out status.

The next scientific steps are to adjudicate the 50 references and mappings,
resolve the documented process/size interpretations, improve unsupported
perception, and freeze the resulting instrument before testing fresh source items
and targeted controls with independent correctness and perception labels.
Reference forms alone do not satisfy that last requirement. Valid alternative
solutions, nuisance-only changes, wrong-object cases and process violations still
need a genuinely held-out, independently adjudicated video control set. Existing
synthetic regression tests cannot substitute for it.

## Reproduction and boundaries

Run `scripts/eval/prepare_semantic_pilot_controls.py` against the frozen manifests
and existing diagnostic prediction lists to prepare controls in a new directory.
Run `python -m vbvr_domains.semantic_pilot` once per domain/control combination,
using `annotations-candidate.json`. Then run
`scripts/eval/summarize_semantic_pilot_smokes.py --runs <run-root> --annotations
<annotation-file> --out <report-directory>`. The runtime guide gives complete
evaluator/screen command forms. Summary generation asserts inventory sizes, null official scores,
input annotation hashes and identical extractor/runner hashes across all six runs.

Validation logs, JUnit, control receipts and the final source bundle are stored
under `outputs/evalkit-natural-20261023/semantic-continuation/`. Ruff passed on
the evaluator modules/tests and both preparation/report scripts. The one skipped
test requires an unavailable dataset-snapshot fixture; it is not counted as passed.

The committed evaluator is `ce5b951d32286c2c4e62842996292929670cce4c` on
`natural-eval-integration-20261023`. The local source/environment bundle contains
113 files, all verified after unpacking; both new CLI help commands and the
natural worker description succeeded from that unpacked tree. Archive SHA-256:
`b1e6d28f60b36189d9eae52bcd43cbb47022f8660803174c0e7a37c83cf2b015`.
The full frozen release checksum verification also passed. This is a source
bundle with environment version locks, not a container or offline dependency bundle.

WP4 reference adjudication and WP5 G3 qualification remain open. WP7 packages the
diagnostic and experimental scope only. The user-selected 14 configurations and
two missing revised-50K cells are unchanged. Training-config investigation follows
these engineering smokes; real-model generation still requires recovered provenance
and the separate approval described in the [proposal](../model-evaluation-proposal.md).
No release edit, GPU job, upload or push occurred.
